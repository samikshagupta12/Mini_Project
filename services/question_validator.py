"""
Online Question Quality Validation & Classification Service.
Filters out noisy search snippets, duplicates, off-domain leaks, and unverified answers
BEFORE any online-fetched question is persisted into Real MongoDB.
Never invents or fabricates answers when a reliable answer cannot be verified.
"""
import html
import re
from datetime import datetime, timezone
from difflib import SequenceMatcher
from typing import Dict, Any, List, Optional, Tuple

from config.settings import SIMILARITY_DUPLICATE_THRESHOLD
from database.taxonomy import (
    DIFFICULTY_LEVELS,
    get_category_for_field,
    get_question_types_for_category,
    normalize_difficulty,
    normalize_question_type,
    normalize_subject_name,
)
from database.question_repository import compute_question_fingerprint, normalize_question_text
from services.question_classifier import classify_question


SNIPPET_JUNK_PATTERNS = (
    "click here",
    "read more",
    "subscribe now",
    "accept cookies",
    "sign in to continue",
    "privacy policy",
    "terms of service",
    "404 not found",
    "page not found",
    "javascript is disabled",
    "enable javascript",
)

TRIVIA_EXCLUSIONS = (
    "who founded",
    "which company was established",
    "stock symbol",
    "ceo of",
    "video game",
    "nintendo",
    "playstation",
    "xbox",
    "mascot",
    "box office",
    "net worth",
    "actor",
    "actress",
    "character from",
)

PURE_CODE_INDICATORS = (
    "python",
    "javascript",
    "flexbox",
    "pointer arithmetic",
    "malloc(",
    "css grid",
    "java collections",
    "garbage collection",
    "sql join",
    "binary search tree",
    "kubernetes",
    "docker container",
)


def _strip_html_and_whitespace(text: Any) -> str:
    if not text or not isinstance(text, str):
        return ""
    cleaned = html.unescape(text)
    cleaned = re.sub(r"<[^>]+>", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def _normalize_four_mcq_options(raw_options: Any, raw_correct: Any) -> Tuple[Optional[Dict[str, str]], str, bool]:
    """
    Strictly validates and normalizes Objective (MCQ) options into 4 keys {'A','B','C','D'}
    and resolves the correct answer strictly to 'A', 'B', 'C', or 'D'.
    Returns: (options_dict_or_none, correct_letter, is_valid_mcq)
    """
    opts_dict: Dict[str, str] = {}
    if isinstance(raw_options, dict):
        for k in ("A", "B", "C", "D"):
            v = _strip_html_and_whitespace(raw_options.get(k, ""))
            if not v:
                return None, "", False
            opts_dict[k] = v
    elif isinstance(raw_options, list):
        cleaned = [_strip_html_and_whitespace(x) for x in raw_options if _strip_html_and_whitespace(x)]
        if len(cleaned) != 4:
            return None, "", False
        for k, txt in zip(("A", "B", "C", "D"), cleaned):
            # Strip optional leading "A) " / "A. " prefix so option dict values stay clean
            stripped = re.sub(r"^[A-Da-d][\).]\s+", "", txt).strip()
            opts_dict[k] = stripped or txt
    else:
        return None, "", False

    # Require 4 non-empty distinct options
    if len(set(v.lower() for v in opts_dict.values())) < 4:
        return None, "", False

    corr_raw = _strip_html_and_whitespace(raw_correct or "")
    if not corr_raw:
        return None, "", False

    # Match letter key ('A'..'D' or 'A) ...' / 'A. ...')
    letter_match = re.match(r"^([A-Da-d])(?:[\).]\s*(.*))?$", corr_raw)
    if letter_match:
        letter = letter_match.group(1).upper()
        remainder = (letter_match.group(2) or "").strip()
        if not remainder or remainder.lower() == opts_dict[letter].lower():
            return opts_dict, letter, True

    # Match full option value
    for k, v in opts_dict.items():
        if v.lower() == corr_raw.lower():
            return opts_dict, k, True

    return None, "", False


def _is_valid_url(url: Any) -> bool:
    if not url or not isinstance(url, str):
        return False
    u = url.strip().lower()
    return u.startswith("http://") or u.startswith("https://")


def _matches_domain_guard(q_lower: str, target_category: str, target_field: str) -> Tuple[bool, str]:
    """Prevents cross-domain leaks (e.g. Python/CSS questions inside UPSC or Civil Engineering)."""
    if target_category not in ("Technical and IT",) and target_field != "Computer Engineering":
        for kw in PURE_CODE_INDICATORS:
            if kw in q_lower:
                return False, f"Off-domain programming keyword '{kw}' rejected for field '{target_field}'."
    return True, ""


def is_similar_duplicate(text_a: str, text_b: str, threshold: float = SIMILARITY_DUPLICATE_THRESHOLD) -> bool:
    """Checks near-duplicate similarity using normalized token overlap and SequenceMatcher."""
    na = normalize_question_text(text_a)
    nb = normalize_question_text(text_b)
    if not na or not nb:
        return False
    if na == nb:
        return True
    toks_a = set(na.split())
    toks_b = set(nb.split())
    if not toks_a or not toks_b:
        return False
    jaccard = len(toks_a & toks_b) / len(toks_a | toks_b)
    if jaccard >= threshold:
        return True
    if jaccard >= 0.65 and SequenceMatcher(None, na, nb).ratio() >= threshold:
        return True
    return False


def validate_online_question(
    raw_q: Dict[str, Any],
    target_category: Optional[str] = None,
    target_field: Optional[str] = None,
    target_subject: Optional[str] = None,
    target_topic: Optional[str] = None,
    target_difficulty: Optional[str] = None,
    target_qtype: Optional[str] = None,
) -> Tuple[bool, Optional[Dict[str, Any]], str]:
    """
    Validates, cleans, classifies, and safely marks verification status for a single online question.
    Returns: (is_valid: bool, normalized_doc: Optional[Dict], rejection_reason: str)
    """
    if not isinstance(raw_q, dict):
        return False, None, "Malformed candidate object."

    raw_q_val = raw_q.get("question") or raw_q.get("question_text") or ""
    q_text = _strip_html_and_whitespace(raw_q_val)
    if len(q_text) < 15:
        return False, None, "Question text too short (< 15 characters)."

    # Reject raw truncated search snippets
    if q_text.endswith("...") or q_text.endswith("…"):
        return False, None, "Truncated search snippet rejected."

    q_lower = q_text.lower()
    for junk in SNIPPET_JUNK_PATTERNS:
        if junk in q_lower:
            return False, None, f"Web UI boilerplate rejected ('{junk}')."

    for triv in TRIVIA_EXCLUSIONS:
        if triv in q_lower:
            return False, None, f"Non-interview trivia rejected ('{triv}')."

    # Provenance verification: source must be identifiable
    source_name = _strip_html_and_whitespace(raw_q.get("source_name") or raw_q.get("source") or "")
    source_url = str(raw_q.get("source_url") or "").strip()
    if not source_name:
        return False, None, "Missing identifiable source_name."
    if not _is_valid_url(source_url):
        return False, None, "Missing or invalid HTTP/HTTPS source_url."

    # Resolve category & field strictly
    resolved_field = str(raw_q.get("specific_field") or target_field or "Software Developer").strip()
    resolved_cat = (
        str(raw_q.get("field_category") or target_category or get_category_for_field(resolved_field) or "Technical and IT")
        .strip()
    )

    ok_domain, domain_err = _matches_domain_guard(q_lower, resolved_cat, resolved_field)
    if not ok_domain:
        return False, None, domain_err

    resolved_subject = normalize_subject_name(_strip_html_and_whitespace(raw_q.get("subject") or target_subject or "Core Concepts"))
    resolved_topic = _strip_html_and_whitespace(raw_q.get("topic") or target_topic or resolved_subject)
    if not resolved_subject or not resolved_topic:
        return False, None, "Subject or topic could not be assigned."

    # Run automatic classifier to validate/refine metadata & detect uncertain classifications
    clf_res = classify_question(
        question_text=q_text,
        answer_text=str(raw_q.get("correct_answer") or raw_q.get("explanation") or ""),
        hint_category=resolved_cat,
        hint_field=resolved_field,
        hint_subject=resolved_subject,
        hint_topic=resolved_topic,
        hint_difficulty=raw_q.get("difficulty") or target_difficulty,
        hint_question_type=raw_q.get("question_type") or target_qtype,
        has_options=isinstance(raw_q.get("options"), list) and len(raw_q.get("options") or []) >= 2,
    )

    resolved_diff = normalize_difficulty(raw_q.get("difficulty") or target_difficulty or clf_res["difficulty"])
    if resolved_diff not in DIFFICULTY_LEVELS:
        resolved_diff = "Intermediate"

    allowed_qtypes = get_question_types_for_category(resolved_cat)
    raw_qtype = raw_q.get("question_type") or target_qtype or clf_res["question_type"]
    resolved_qtype = normalize_question_type(raw_qtype)
    if resolved_qtype != "Subjective" and resolved_qtype not in allowed_qtypes:
        resolved_qtype = allowed_qtypes[0] if allowed_qtypes else "Subjective"

    is_mcq = resolved_qtype in ("Multiple Choice Questions (MCQ)", "MCQ")
    explanation = _strip_html_and_whitespace(raw_q.get("explanation") or "")

    answer_verified = bool(raw_q.get("answer_verified", False))
    candidate_ans = _strip_html_and_whitespace(
        raw_q.get("correct_answer") or raw_q.get("expected_answer") or raw_q.get("answer") or ""
    )
    candidate_sample = _strip_html_and_whitespace(raw_q.get("sample_answer") or "")

    if is_mcq:
        mcq_opts, corr_letter, ok_mcq = _normalize_four_mcq_options(raw_q.get("options"), candidate_ans)
        if not ok_mcq or mcq_opts is None:
            return False, None, "MCQ requires exactly 4 distinct non-empty options (A, B, C, D) and a matching correct_answer."
        if len(explanation) < 10:
            return False, None, "MCQ requires a clear explanation (>= 10 characters)."
        clean_options: Any = mcq_opts
        if answer_verified:
            is_verified = True
            verification_status = "Approved"
            correct_ans: Optional[str] = corr_letter
            expected_ans: Optional[str] = corr_letter
            sample_ans: Optional[str] = candidate_sample or f"{corr_letter}. {mcq_opts[corr_letter]}"
        else:
            is_verified = False
            verification_status = "Pending"
            correct_ans = corr_letter
            expected_ans = None
            sample_ans = None
    else:
        # Subjective question: preserve original wording, NEVER invent options or single letter correct_answer
        clean_options = None
        if len(explanation) < 10:
            explanation = f"Reference context ({source_name}) covering {resolved_topic} for {resolved_field}."
        if answer_verified and len(candidate_ans) >= 10:
            is_verified = True
            verification_status = "Approved"
            correct_ans = None
            expected_ans = candidate_ans
            sample_ans = candidate_sample or candidate_ans
        else:
            is_verified = False
            verification_status = "Pending"
            correct_ans = None
            expected_ans = None
            sample_ans = None

    now = datetime.now(timezone.utc)
    fetched_at = raw_q.get("fetched_at") if isinstance(raw_q.get("fetched_at"), datetime) else now
    fingerprint = compute_question_fingerprint(q_text)

    normalized_doc = {
        "field_category": resolved_cat,
        "specific_field": resolved_field,
        "subject": resolved_subject,
        "topic": resolved_topic,
        "subtopic": raw_q.get("subtopic") or clf_res.get("subtopic") or resolved_topic,
        "difficulty": resolved_diff,
        "question_type": resolved_qtype,
        "target_role": raw_q.get("target_role") or resolved_field,
        "question": q_text,
        "question_text": q_text,
        "options": clean_options,
        "correct_answer": correct_ans,
        "expected_answer": expected_ans,
        "sample_answer": sample_ans,
        "explanation": explanation,
        "sample_code": raw_q.get("sample_code"),
        "expected_output": raw_q.get("expected_output"),
        "tags": raw_q.get("tags") or [resolved_field.lower().replace(" ", "-"), "online-fetched"],
        "marks": 1 if clean_options else 5,
        "estimated_time": int(raw_q.get("estimated_time", 2 if clean_options else 6)),
        "source_name": source_name,
        "source_url": source_url,
        "source_type": raw_q.get("source_type") or "Online",
        "is_ai_generated": bool(raw_q.get("is_ai_generated", False)),
        "is_original_pyq": False,
        "source_date": raw_q.get("source_date"),
        "source_published_date": raw_q.get("source_date"),
        "fingerprint": fingerprint,
        "content_fingerprint": fingerprint,
        "classification_confidence": clf_res["classification_confidence"],
        "verified": is_verified,
        "verification_status": verification_status,
        "fetched_at": fetched_at,
        "collected_at": fetched_at,
        "is_active": True,
    }
    return True, normalized_doc, ""


def validate_fetched_batch(
    raw_questions: List[Dict[str, Any]],
    target_category: Optional[str] = None,
    target_field: Optional[str] = None,
    target_subject: Optional[str] = None,
    target_topic: Optional[str] = None,
    target_difficulty: Optional[str] = None,
    target_qtype: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Validates a batch of online candidate questions and removes exact & near-duplicate items.
    Returns: {"valid": List[Dict], "rejected": List[Dict]}
    """
    valid: List[Dict[str, Any]] = []
    rejected: List[Dict[str, Any]] = []
    seen_fps = set()
    seen_texts: List[str] = []

    for item in raw_questions:
        ok, doc, reason = validate_online_question(
            item,
            target_category=target_category,
            target_field=target_field,
            target_subject=target_subject,
            target_topic=target_topic,
            target_difficulty=target_difficulty,
            target_qtype=target_qtype,
        )
        if not ok or doc is None:
            rejected.append({"raw": item, "reason": reason})
            continue

        fp = doc["fingerprint"]
        if fp in seen_fps or any(is_similar_duplicate(doc["question"], prev_t) for prev_t in seen_texts[-200:]):
            rejected.append({"raw": item, "reason": "Duplicate or high-similarity duplicate within fetched batch."})
            continue

        seen_fps.add(fp)
        seen_texts.append(doc["question"])
        valid.append(doc)

    return {"valid": valid, "rejected": rejected}
