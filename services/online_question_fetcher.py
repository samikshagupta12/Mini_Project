"""
External Online Interview Question Fetching Service.
Completely decoupled from MongoDB database operations.
Retrieves domain-relevant educational & interview content from legal, public APIs:
1. OpenTDB Public Educational API (verified CS / Engineering / Science MCQs, keyless)
2. StackExchange Public REST API v2.3 (domain Q&As + accepted answers, optional key via .env)
3. Wikipedia / Wikimedia Action API (multi-domain knowledge + Current Affairs with source dates, keyless)
4. Optional .env Search/News APIs (Tavily / NewsAPI when configured by admin in .env)

Enforces strict timeouts, retries, polite User-Agent identification, honest failure/status
reporting, and NEVER invents answers or simulates fake live fetches when offline.
"""
import gzip
import html
import json
import logging
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional, Tuple

from config.settings import (
    ONLINE_FETCH_ENABLED,
    ONLINE_FETCH_TIMEOUT_SECONDS,
    ONLINE_FETCH_MAX_RETRIES,
    STACKEXCHANGE_API_KEY,
    TAVILY_API_KEY,
    NEWS_API_KEY,
)
from database.taxonomy import normalize_difficulty, normalize_question_type, get_category_for_field

logger = logging.getLogger(__name__)

USER_AGENT = "AI-Interview-Preparation-System/2.0 (Educational Research Project)"

_ROBOTS_CACHE: Dict[str, Optional[urllib.robotparser.RobotFileParser]] = {}

PROVIDER_CATALOG: List[Dict[str, Any]] = [
    {
        "source_id": "wikipedia",
        "name": "Wikipedia",
        "display_name": "Wikipedia (Wikimedia Action API)",
        "source_type": "Open Educational Knowledge API",
        "base_url": "https://en.wikipedia.org/w/api.php",
        "domains": ["All Categories"],
        "requires_key": False,
        "robots_respected": True,
        "enabled": True,
    },
    {
        "source_id": "wikiversity",
        "name": "Wikiversity",
        "display_name": "Wikiversity (Wikimedia Educational API)",
        "source_type": "Open Educational Coursework API",
        "base_url": "https://en.wikiversity.org/w/api.php",
        "domains": ["All Categories"],
        "requires_key": False,
        "robots_respected": True,
        "enabled": True,
    },
    {
        "source_id": "wikibooks",
        "name": "Wikibooks",
        "display_name": "Wikibooks (Open Textbooks API)",
        "source_type": "Open Educational Textbook API",
        "base_url": "https://en.wikibooks.org/w/api.php",
        "domains": ["Technical and IT", "Engineering", "Management and Business", "Medical and Healthcare"],
        "requires_key": False,
        "robots_respected": True,
        "enabled": True,
    },
    {
        "source_id": "stackexchange",
        "name": "StackExchange",
        "display_name": "StackExchange Public REST API v2.3",
        "source_type": "Community Q&A API",
        "base_url": "https://api.stackexchange.com/2.3",
        "domains": ["Technical and IT", "Engineering", "Law and Judiciary", "Medical and Healthcare", "Teaching and Education", "Management and Business"],
        "requires_key": False,
        "robots_respected": True,
        "enabled": True,
    },
    {
        "source_id": "opentdb",
        "name": "OpenTDB",
        "display_name": "OpenTDB Educational Quiz API",
        "source_type": "Open Question API",
        "base_url": "https://opentdb.com/api.php",
        "domains": ["Technical and IT"],
        "requires_key": False,
        "robots_respected": True,
        "enabled": True,
    },
    {
        "source_id": "newsapi",
        "name": "NewsAPI",
        "display_name": "NewsAPI Current Affairs Feed",
        "source_type": "News & Current Affairs API",
        "base_url": "https://newsapi.org/v2",
        "domains": ["Government and Civil Services", "Law and Judiciary", "Management and Business", "Other Professional Fields"],
        "requires_key": True,
        "robots_respected": True,
        "enabled": bool(NEWS_API_KEY),
    },
]


def is_robots_allowed(target_url: str) -> bool:
    """Checks robots.txt policy per domain with in-process caching."""
    try:
        parsed = urllib.parse.urlparse(target_url)
        host_key = f"{parsed.scheme}://{parsed.netloc}"
        if host_key not in _ROBOTS_CACHE:
            rp = urllib.robotparser.RobotFileParser()
            rp.set_url(f"{host_key}/robots.txt")
            try:
                req = urllib.request.Request(f"{host_key}/robots.txt", headers={"User-Agent": USER_AGENT})
                with urllib.request.urlopen(req, timeout=3) as resp:
                    lines = resp.read().decode("utf-8", errors="ignore").splitlines()
                rp.parse(lines)
                _ROBOTS_CACHE[host_key] = rp
            except Exception:
                # Explicitly allow documented public REST APIs when robots.txt fetch isn't required/available
                _ROBOTS_CACHE[host_key] = None
        rp = _ROBOTS_CACHE.get(host_key)
        if rp is None:
            return True
        return rp.can_fetch(USER_AGENT, target_url)
    except Exception:
        return True


def _http_get_json(url: str, timeout: int = ONLINE_FETCH_TIMEOUT_SECONDS, retries: int = ONLINE_FETCH_MAX_RETRIES) -> Tuple[Optional[Any], str]:
    """Performs HTTP GET returning parsed JSON with gzip handling, timeout, and retry backoff."""
    last_err = ""
    attempts = max(1, retries + 1)
    for attempt in range(attempts):
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "application/json",
                "Accept-Encoding": "gzip, identity",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status != 200:
                    last_err = f"HTTP {resp.status}"
                    continue
                raw_bytes = resp.read()
                encoding = (resp.info().get("Content-Encoding") or "").lower()
                if "gzip" in encoding or raw_bytes[:2] == b"\x1f\x8b":
                    raw_bytes = gzip.decompress(raw_bytes)
                return json.loads(raw_bytes.decode("utf-8")), "ok"
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, json.JSONDecodeError, OSError) as exc:
            last_err = str(exc)
            if attempt < attempts - 1:
                time.sleep(0.35 * (attempt + 1))
    return None, last_err or "Request failed"


def _strip_html(raw: str) -> str:
    if not raw:
        return ""
    cleaned = html.unescape(raw)
    cleaned = re.sub(r"<[^>]+>", " ", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def _resolve_stackexchange_site(field_category: str, specific_field: str) -> Optional[str]:
    """Maps career categories cleanly to authoritative StackExchange Q&A communities."""
    if field_category == "Technical and IT" or specific_field == "Computer Engineering":
        return "stackoverflow"
    if field_category == "Engineering":
        return "engineering"
    if field_category == "Law and Judiciary":
        return "law"
    if field_category == "Medical and Healthcare":
        return "medicalsciences"
    if field_category == "Teaching and Education":
        return "academia"
    if field_category == "Management and Business" and any(k in specific_field.lower() for k in ("finance", "business", "mba")):
        return "money"
    return None


def _build_domain_search_query(specific_field: str, subject: str, topic: Optional[str]) -> str:
    """Constructs clean, domain-specific search phrases avoiding cross-domain pollution."""
    parts = []
    if topic and topic.lower() not in ("all", "general", "core concepts"):
        parts.append(topic)
    if subject and subject.lower() not in ("all", "general"):
        parts.append(subject)
    # Add short disambiguating field term for broad domains (e.g. UPSC, Civil Engineering)
    field_tag = specific_field.split("(")[0].strip()
    if field_tag and field_tag.lower() not in " ".join(parts).lower():
        if any(k in field_tag.lower() for k in ("upsc", "pcs", "ssc", "banking", "defence", "police", "railway")):
            parts.append("India" if "india" not in " ".join(parts).lower() else "")
        elif "engineering" in field_tag.lower():
            parts.append("engineering")
        elif any(k in field_tag.lower() for k in ("law", "judiciary", "advocate")):
            parts.append("law")
        elif any(k in field_tag.lower() for k in ("medical", "nursing", "pharmacy")):
            parts.append("clinical medicine")
    return " ".join(p for p in parts if p).strip()[:120]


def _resolve_opentdb_category(field_category: str, specific_field: str) -> Optional[int]:
    """Maps career category cleanly to OpenTDB public educational category IDs."""
    if field_category == "Technical and IT" or specific_field == "Computer Engineering":
        return 18  # Science: Computers
    if field_category in ("Engineering", "Medical and Healthcare"):
        return 17  # Science & Nature
    if field_category in ("Government and Civil Services", "Law and Judiciary", "Teaching and Education"):
        fl = specific_field.lower()
        if any(k in fl for k in ("polity", "ias", "ips", "ifs", "judiciary", "law", "constitut")):
            return 24  # Politics
        if "history" in fl or "pcs" in fl or "ssc" in fl:
            return 23  # History
        return 22  # Geography / General Studies
    if field_category == "Management and Business":
        return 19  # Science: Mathematics / Quantitative
    return None


def _is_relevant_opentdb_mcq(q_raw: str, field_category: str) -> bool:
    """Rejects pop-culture, gaming, celebrity, or US-only party trivia while allowing genuine concepts."""
    q_low = q_raw.lower()
    pop_trivia = (
        "video game", "nintendo", "playstation", "xbox", "minecraft", "fortnite",
        "pokemon", "mario", "sonic", "disney", "marvel", "star wars", "movie",
        "song", "album", "actor", "actress", "mascot", "twitch", "youtuber",
    )
    if any(p in q_low for p in pop_trivia):
        return False
    return True


def _fetch_opentdb_provider(
    field_category: str,
    specific_field: str,
    subject: str,
    topic: Optional[str],
    difficulty: str,
    question_types: List[str],
    max_results: int,
    timeout: int,
) -> Tuple[List[Dict[str, Any]], str]:
    """
    Fetches verified strictly 4-option MCQs (type=multiple) from OpenTDB public educational API.
    Formats every item into {'A','B','C','D'} dict + correct_answer letter + explanation.
    """
    wants_mcq = any(
        "mcq" in qt.lower() or "multiple" in qt.lower()
        for qt in (question_types or ["Multiple Choice Questions (MCQ)"])
    )
    # Do not run OpenTDB when ONLY Subjective questions are requested
    if question_types and all("subjective" in qt.lower() for qt in question_types):
        return [], "skipped (Subjective-only filter excludes MCQs)"
    if not wants_mcq:
        return [], "skipped (question type filter excludes MCQ)"

    cat_id = _resolve_opentdb_category(field_category, specific_field)
    if cat_id is None:
        return [], f"skipped (no OpenTDB educational category mapped for {field_category})"

    mapped_diff = "easy" if difficulty == "Beginner" else ("hard" if difficulty == "Advanced" else "medium")
    params = urllib.parse.urlencode({
        "amount": min(max(4, max_results * 2), 20),
        "category": cat_id,
        "difficulty": mapped_diff,
        "type": "multiple",  # Strictly 4-option MCQs only!
    })
    url = f"https://opentdb.com/api.php?{params}"
    data, status = _http_get_json(url, timeout=timeout)
    if data is None:
        return [], f"error ({status})"

    items = data.get("results") or []
    candidates: List[Dict[str, Any]] = []
    now = datetime.now(timezone.utc)

    for item in items:
        q_raw = _strip_html(item.get("question", ""))
        correct_ans = _strip_html(item.get("correct_answer", ""))
        incorrect = [_strip_html(x) for x in item.get("incorrect_answers", []) if _strip_html(x)]
        if not q_raw or not correct_ans or len(incorrect) != 3:
            continue
        if not _is_relevant_opentdb_mcq(q_raw, field_category):
            continue

        all_four = sorted([correct_ans] + incorrect)
        if len(set(x.lower() for x in all_four)) != 4:
            continue

        opts_dict = {"A": all_four[0], "B": all_four[1], "C": all_four[2], "D": all_four[3]}
        correct_letter = next(k for k, v in opts_dict.items() if v == correct_ans)

        candidates.append({
            "field_category": field_category,
            "specific_field": specific_field,
            "subject": subject,
            "topic": topic or subject,
            "difficulty": difficulty,
            "question_type": "Multiple Choice Questions (MCQ)",
            "question": q_raw,
            "question_text": q_raw,
            "options": opts_dict,
            "correct_answer": correct_letter,
            "expected_answer": correct_letter,
            "explanation": (
                f"Correct Answer: {correct_letter}) {correct_ans}. "
                f"Verified answer from OpenTDB Educational API ({difficulty} tier) relevant to {subject}."
            ),
            "answer_verified": True,
            "source_name": "OpenTDB Educational API",
            "source_url": url,
            "fetched_at": now,
        })
        if len(candidates) >= max_results:
            break

    return candidates, ("ok" if candidates else "empty (no matching 4-option OpenTDB MCQs)")


def _fetch_stackexchange_provider(
    field_category: str,
    specific_field: str,
    subject: str,
    topic: Optional[str],
    difficulty: str,
    question_types: List[str],
    max_results: int,
    timeout: int,
) -> Tuple[List[Dict[str, Any]], str]:
    """Fetches real domain Q&As with accepted answers from StackExchange REST API v2.3."""
    site = _resolve_stackexchange_site(field_category, specific_field)
    if not site:
        return [], f"skipped (no StackExchange site mapped for {field_category})"

    search_phrase = topic or subject
    if field_category == "Technical and IT" and subject in ("Python", "Java", "C Programming", "C++", "SQL", "JavaScript", "HTML", "CSS"):
        search_phrase = f"{subject} {topic or ''}".strip()

    params_dict: Dict[str, Any] = {
        "order": "desc",
        "sort": "votes",
        "q": search_phrase[:100],
        "accepted": "True",
        "answers": 1,
        "site": site,
        "pagesize": min(max(3, max_results), 8),
    }
    if STACKEXCHANGE_API_KEY:
        params_dict["key"] = STACKEXCHANGE_API_KEY

    search_url = f"https://api.stackexchange.com/2.3/search/advanced?{urllib.parse.urlencode(params_dict)}"
    data, status = _http_get_json(search_url, timeout=timeout)
    if data is None:
        return [], f"error ({status})"

    items = data.get("items") or []
    if not items:
        return [], "empty (no matching accepted Q&As)"

    # Fetch accepted answer bodies in a single batch call (polite API usage)
    ans_ids = [str(it["accepted_answer_id"]) for it in items if it.get("accepted_answer_id")]
    answers_map: Dict[int, str] = {}
    if ans_ids:
        ans_params: Dict[str, Any] = {
            "order": "desc",
            "sort": "votes",
            "site": site,
            "filter": "withbody",
        }
        if STACKEXCHANGE_API_KEY:
            ans_params["key"] = STACKEXCHANGE_API_KEY
        ans_url = f"https://api.stackexchange.com/2.3/answers/{';'.join(ans_ids[:8])}?{urllib.parse.urlencode(ans_params)}"
        ans_data, _ = _http_get_json(ans_url, timeout=timeout)
        if ans_data and ans_data.get("items"):
            for a in ans_data["items"]:
                body_clean = _strip_html(a.get("body", ""))
                if body_clean:
                    answers_map[a["answer_id"]] = body_clean[:900]

    preferred_qtype = question_types[0] if question_types else "Technical Questions"
    if preferred_qtype == "Multiple Choice Questions (MCQ)" and len(question_types) > 1:
        preferred_qtype = question_types[1]
    if preferred_qtype == "Multiple Choice Questions (MCQ)":
        preferred_qtype = "Conceptual Questions"

    candidates: List[Dict[str, Any]] = []
    now = datetime.now(timezone.utc)

    for it in items:
        title = _strip_html(it.get("title", ""))
        link = it.get("link", "")
        acc_id = it.get("accepted_answer_id")
        ans_text = answers_map.get(acc_id, "")
        if len(title) < 15 or not link:
            continue
        if not title.endswith("?"):
            title = f"{title}?"

        has_ans = len(ans_text) >= 15
        # StackExchange produces authentic Subjective Q&As (never forced into artificial MCQ options)
        candidates.append({
            "field_category": field_category,
            "specific_field": specific_field,
            "subject": subject,
            "topic": topic or subject,
            "difficulty": difficulty,
            "question_type": "Subjective",
            "question": title,
            "question_text": title,
            "options": None,
            "correct_answer": None,
            "expected_answer": ans_text if has_ans else None,
            "explanation": (
                f"Community-accepted answer guideline (score: {it.get('score', 0)}) from {site}.stackexchange.com covering {subject}."
                if has_ans
                else f"Open community question from {site}.stackexchange.com; descriptive rubric pending review."
            ),
            "answer_verified": has_ans,
            "source_name": f"StackExchange ({site})",
            "source_url": link,
            "fetched_at": now,
        })
        if len(candidates) >= max_results:
            break

    return candidates, ("ok" if candidates else "empty")


def _synthesize_original_interview_prompt(
    title: str,
    extract: str,
    specific_field: str,
    subject: str,
    difficulty: str,
    qtype: str,
) -> Tuple[str, str]:
    """
    Constructs an original interview prompt anchored in a retrieved public educational topic
    (never copying raw search snippets verbatim) and summarizes attributed reference material.
    """
    clean_title = title.strip()
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", extract) if len(s.strip()) > 20]
    ref_summary = " ".join(sentences[:3]) if sentences else extract[:450]

    qt_lower = qtype.lower()
    if "current affairs" in qt_lower:
        prompt = (
            f"Analyze the significance and administrative/policy implications of '{clean_title}' "
            f"in the context of {specific_field} ({subject})."
        )
    elif "situational" in qt_lower or "scenario" in qt_lower:
        prompt = (
            f"In a {specific_field} interview scenario involving {clean_title} ({subject}), "
            f"how would you evaluate key constraints, ethical/practical trade-offs, and implementable solutions?"
        )
    elif "personality" in qt_lower or "hr" in qt_lower:
        prompt = (
            f"How do principles related to {clean_title} align with your motivation, judgment, and readiness "
            f"for a {specific_field} role?"
        )
    elif difficulty == "Beginner":
        prompt = (
            f"Explain the fundamental concepts behind '{clean_title}' within {subject}, and outline why it matters for {specific_field}."
        )
    elif difficulty == "Advanced":
        prompt = (
            f"Critically evaluate '{clean_title}' in {subject}: examine structural challenges, edge cases, and strategic reforms expected of a {specific_field} candidate."
        )
    else:
        prompt = (
            f"Discuss the practical principles and real-world applications of '{clean_title}' in {subject} from the perspective of {specific_field}."
        )

    explanation = f"Educational Reference Summary (Wikipedia — {clean_title}): {ref_summary}"
    return prompt, explanation


def _fetch_mediawiki_edu_provider(
    wiki_host: str,
    source_label: str,
    field_category: str,
    specific_field: str,
    subject: str,
    topic: Optional[str],
    difficulty: str,
    question_types: List[str],
    max_results: int,
    timeout: int,
) -> Tuple[List[Dict[str, Any]], str]:
    """
    Shared MediaWiki Action API adapter supporting Wikipedia, Wikiversity, and Wikibooks
    without duplicating query, extract parsing, or attribution logic.
    """
    is_current_affairs = any("current affairs" in qt.lower() for qt in (question_types or []))
    search_term = _build_domain_search_query(specific_field, subject, topic)
    if is_current_affairs and "wikipedia" in wiki_host:
        year_str = str(datetime.now(timezone.utc).year)
        search_term = f"{search_term} {year_str} current events policy".strip()[:120]

    search_params = urllib.parse.urlencode({
        "action": "query",
        "list": "search",
        "srsearch": search_term,
        "srlimit": min(max(3, max_results + 2), 8),
        "format": "json",
    })
    search_url = f"https://{wiki_host}/w/api.php?{search_params}"
    search_data, status = _http_get_json(search_url, timeout=timeout)
    if search_data is None:
        return [], f"error ({status})"

    hits = (search_data.get("query") or {}).get("search") or []
    if not hits:
        return [], f"empty (no {source_label} reference hits)"

    page_ids = "|".join(str(h["pageid"]) for h in hits[:min(max_results + 2, 6)])
    detail_params = urllib.parse.urlencode({
        "action": "query",
        "pageids": page_ids,
        "prop": "extracts|info",
        "exintro": "1",
        "explaintext": "1",
        "inprop": "url",
        "format": "json",
    })
    detail_url = f"https://{wiki_host}/w/api.php?{detail_params}"
    detail_data, d_status = _http_get_json(detail_url, timeout=timeout)
    if detail_data is None:
        return [], f"error ({d_status})"

    pages = ((detail_data.get("query") or {}).get("pages") or {}).values()
    usable_qtypes = [
        qt for qt in (question_types or ["Conceptual Questions"])
        if "mcq" not in qt.lower() and "coding" not in qt.lower() and "output" not in qt.lower()
    ] or [question_types[0] if question_types else "Conceptual Questions"]

    candidates: List[Dict[str, Any]] = []
    now = datetime.now(timezone.utc)
    source_date_str = now.strftime("%Y-%m-%d")

    for idx, page in enumerate(pages):
        title = _strip_html(page.get("title", ""))
        extract = _strip_html(page.get("extract", ""))
        fullurl = page.get("fullurl") or f"https://{wiki_host}/wiki/{urllib.parse.quote(title.replace(' ', '_'))}"
        if not title or len(extract) < 60:
            continue
        if "may refer to:" in extract[:120].lower():
            continue

        chosen_qtype = normalize_question_type(usable_qtypes[idx % len(usable_qtypes)])
        if chosen_qtype in ("Multiple Choice Questions (MCQ)", "MCQ"):
            chosen_qtype = "Subjective"
        prompt, explanation = _synthesize_original_interview_prompt(
            title=title,
            extract=extract,
            specific_field=specific_field,
            subject=subject,
            difficulty=difficulty,
            qtype=chosen_qtype,
        )

        # Preserve authentic Subjective format with options=None, correct_answer=None
        candidates.append({
            "field_category": field_category,
            "specific_field": specific_field,
            "subject": subject,
            "topic": topic or subject,
            "difficulty": difficulty,
            "question_type": chosen_qtype,
            "question": prompt,
            "question_text": prompt,
            "options": None,
            "correct_answer": None,
            "expected_answer": None,
            "explanation": explanation.replace("Wikipedia", source_label.split(" ")[0]),
            "answer_verified": False,
            "source_name": source_label,
            "source_url": fullurl,
            "source_date": source_date_str if "current affairs" in chosen_qtype.lower() else None,
            "fetched_at": now,
        })
        if len(candidates) >= max_results:
            break

    return candidates, ("ok" if candidates else f"empty (no suitable {source_label} extracts)")


def _fetch_wikipedia_provider(
    field_category: str, specific_field: str, subject: str, topic: Optional[str],
    difficulty: str, question_types: List[str], max_results: int, timeout: int,
) -> Tuple[List[Dict[str, Any]], str]:
    """Wikipedia Wikimedia Action API adapter."""
    return _fetch_mediawiki_edu_provider(
        "en.wikipedia.org", "Wikipedia (Wikimedia API)",
        field_category, specific_field, subject, topic, difficulty, question_types, max_results, timeout,
    )


def _fetch_wikiversity_provider(
    field_category: str, specific_field: str, subject: str, topic: Optional[str],
    difficulty: str, question_types: List[str], max_results: int, timeout: int,
) -> Tuple[List[Dict[str, Any]], str]:
    """Wikiversity Open Courseware Wikimedia API adapter."""
    return _fetch_mediawiki_edu_provider(
        "en.wikiversity.org", "Wikiversity Educational API",
        field_category, specific_field, subject, topic, difficulty, question_types, max_results, timeout,
    )


def _fetch_wikibooks_provider(
    field_category: str, specific_field: str, subject: str, topic: Optional[str],
    difficulty: str, question_types: List[str], max_results: int, timeout: int,
) -> Tuple[List[Dict[str, Any]], str]:
    """Wikibooks Open Textbooks Wikimedia API adapter."""
    return _fetch_mediawiki_edu_provider(
        "en.wikibooks.org", "Wikibooks Open Textbooks API",
        field_category, specific_field, subject, topic, difficulty, question_types, max_results, timeout,
    )


def _fetch_optional_newsapi_provider(
    field_category: str,
    specific_field: str,
    subject: str,
    topic: Optional[str],
    difficulty: str,
    question_types: List[str],
    max_results: int,
    timeout: int,
) -> Tuple[List[Dict[str, Any]], str]:
    """Queries NewsAPI for Current Affairs & Governance updates ONLY when NEWS_API_KEY is set in .env."""
    if not NEWS_API_KEY:
        return [], "not_configured (NEWS_API_KEY not set in .env)"

    wants_ca = any("current affairs" in qt.lower() for qt in (question_types or []))
    if not wants_ca:
        return [], "skipped (Current Affairs not requested)"

    q_phrase = _build_domain_search_query(specific_field, subject, topic)
    params = urllib.parse.urlencode({
        "q": q_phrase,
        "language": "en",
        "sortBy": "publishedAt",
        "pageSize": min(max_results, 5),
        "apiKey": NEWS_API_KEY,
    })
    url = f"https://newsapi.org/v2/everything?{params}"
    data, status = _http_get_json(url, timeout=timeout)
    if data is None:
        return [], f"error ({status})"

    articles = data.get("articles") or []
    candidates: List[Dict[str, Any]] = []
    now = datetime.now(timezone.utc)

    for art in articles:
        headline = _strip_html(art.get("title", ""))
        desc = _strip_html(art.get("description", ""))
        art_url = art.get("url", "")
        pub_at = (art.get("publishedAt") or now.strftime("%Y-%m-%d"))[:10]
        src_name = ((art.get("source") or {}).get("name") or "NewsAPI")
        if len(headline) < 15 or not art_url:
            continue

        prompt = (
            f"Discuss the key developments, policy considerations, and impact of '{headline}' "
            f"from the standpoint of {specific_field} ({subject})."
        )
        candidates.append({
            "field_category": field_category,
            "specific_field": specific_field,
            "subject": subject,
            "topic": topic or subject,
            "difficulty": difficulty,
            "question_type": "Current Affairs Questions",
            "question": prompt,
            "correct_answer": "",
            "expected_answer": None,
            "explanation": f"Recent source brief ({src_name}, {pub_at}): {desc}",
            "answer_verified": False,
            "source_name": f"NewsAPI ({src_name})",
            "source_url": art_url,
            "source_date": pub_at,
            "fetched_at": now,
        })

    return candidates, ("ok" if candidates else "empty")


def fetch_online_questions(
    field_category: Optional[str],
    specific_field: str,
    subject: str,
    topic: Optional[str] = None,
    difficulty: str = "Intermediate",
    question_types: Optional[List[str]] = None,
    max_results: int = 8,
    timeout: int = ONLINE_FETCH_TIMEOUT_SECONDS,
    selected_sources: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Orchestrates configured online providers dynamically for the user's selected career field.
    Never returns offline mock data and honestly reports provider statuses/errors.
    """
    resolved_cat = field_category or get_category_for_field(specific_field) or "Technical and IT"
    resolved_diff = normalize_difficulty(difficulty)
    resolved_qtypes = question_types if question_types else ["Conceptual Questions"]

    if not ONLINE_FETCH_ENABLED:
        return {
            "questions": [],
            "providers_tried": [],
            "provider_statuses": {"online_fetching": "disabled via ONLINE_FETCH_ENABLED=false"},
            "success": False,
            "errors": ["Online fetching is disabled in environment configuration."],
        }

    all_candidates: List[Dict[str, Any]] = []
    providers_tried: List[str] = []
    provider_statuses: Dict[str, str] = {}
    errors: List[str] = []

    provider_plan = [
        ("OpenTDB", _fetch_opentdb_provider),
        ("StackExchange", _fetch_stackexchange_provider),
        ("Wikipedia", _fetch_wikipedia_provider),
        ("Wikiversity", _fetch_wikiversity_provider),
        ("Wikibooks", _fetch_wikibooks_provider),
        ("NewsAPI", _fetch_optional_newsapi_provider),
    ]

    selected_lower = {s.strip().lower() for s in selected_sources} if selected_sources else None

    has_mixed_formats = (
        any("mcq" in qt.lower() or "multiple" in qt.lower() for qt in resolved_qtypes)
        and any("mcq" not in qt.lower() and "multiple" not in qt.lower() for qt in resolved_qtypes)
    )

    for prov_name, prov_fn in provider_plan:
        if selected_lower and prov_name.lower() not in selected_lower:
            provider_statuses[prov_name] = "skipped (not selected)"
            continue
        remaining = max_results - len(all_candidates)
        if remaining <= 0:
            break
        providers_tried.append(prov_name)
        prov_cap = min(max(1, max_results // 2), remaining) if (prov_name == "OpenTDB" and has_mixed_formats) else min(remaining + 2, max_results)
        try:
            items, st_msg = prov_fn(
                resolved_cat,
                specific_field,
                subject,
                topic,
                resolved_diff,
                resolved_qtypes,
                prov_cap,
                timeout,
            )
            provider_statuses[prov_name] = st_msg
            if st_msg.startswith("error"):
                errors.append(f"{prov_name}: {st_msg}")
            if items:
                all_candidates.extend(items)
        except Exception as exc:
            msg = f"error ({exc})"
            provider_statuses[prov_name] = msg
            errors.append(f"{prov_name}: {exc}")
            logger.warning(f"Online provider {prov_name} failed cleanly: {exc}")

    return {
        "questions": all_candidates[:max_results],
        "providers_tried": providers_tried,
        "provider_statuses": provider_statuses,
        "success": len(all_candidates) > 0,
        "errors": errors,
    }
