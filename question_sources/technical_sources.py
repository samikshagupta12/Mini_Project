"""
question_sources/technical_sources.py
-------------------------------------
Connectors for Technical, Software/IT, Open Trivia, StackExchange, GeeksforGeeks,
and IIT GATE official Computer Science / Data Science PDF archives.
"""

from __future__ import annotations

import html
import os
import re
import time
import urllib.parse
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from question_sources.base_source import BaseQuestionSource, SourceMetadata
from services.online_question_fetcher import _http_get_json, fetch_online_questions


def _clean_html(raw: str) -> str:
    txt = html.unescape(raw or "")
    txt = re.sub(r"<[^>]+>", " ", txt)
    return re.sub(r"\s+", " ", txt).strip()


class GeeksforGeeksInterviewSource(BaseQuestionSource):
    metadata = SourceMetadata(
        source_id="geeksforgeeks_prep",
        source_name="GeeksforGeeks Interview Preparation",
        base_url="https://www.geeksforgeeks.org/interview-prep/",
        discovery_urls=[
            "https://www.geeksforgeeks.org/interview-prep/",
            "https://www.geeksforgeeks.org/",
        ],
        access_method="manual_review_required",
        domain_module="technical_sources",
        field_categories=["Technical and IT"],
        specific_fields=[
            "Software Developer",
            "Python Developer",
            "Java Developer",
            "Data Structures and Algorithms",
        ],
        subjects=["Python", "Java", "Data Structures and Algorithms", "DBMS", "Operating System"],
        pyq_capable=False,
        license_note="Protected educational site; strict TLS & robots checks enforced.",
    )


class GATEOfficialPortalSource(BaseQuestionSource):
    metadata = SourceMetadata(
        source_id="gate_iit_official",
        source_name="Official IIT GATE Question Papers & Keys",
        base_url="https://gate2026.iitg.ac.in/download.html",
        discovery_urls=[
            "https://gate2026.iitg.ac.in/download.html",
            "https://gate2025.iitr.ac.in/question-papers.html",
        ],
        access_method="PDF",
        domain_module="technical_sources",
        field_categories=["Technical and IT", "Engineering"],
        specific_fields=[
            "Software Developer",
            "Data Scientist",
            "AI/ML Engineer",
            "Computer Engineering",
            "Civil Engineering",
            "Mechanical Engineering",
            "Electrical Engineering",
            "Electronics Engineering",
        ],
        subjects=[
            "Data Structures and Algorithms",
            "Computer Networks",
            "Operating System",
            "DBMS",
            "Machine Learning",
        ],
        pyq_capable=True,
        license_note="Official IIT GATE previous year question papers + final answer keys (MCQ/MSQ/NAT).",
    )


class StackExchangeSourceConnector(BaseQuestionSource):
    metadata = SourceMetadata(
        source_id="stackexchange_api",
        source_name="StackExchange Public Q&A API v2.3",
        base_url="https://api.stackexchange.com/2.3/info?site=stackoverflow",
        discovery_urls=["https://api.stackexchange.com/2.3"],
        access_method="API",
        domain_module="technical_sources",
        field_categories=["Technical and IT", "Engineering"],
        specific_fields=[
            "Software Developer",
            "Python Developer",
            "Java Developer",
            "Web Developer",
            "Data Scientist",
            "Database Administrator",
            "Cloud Computing",
            "Cybersecurity",
        ],
        subjects=["Python", "Java", "C++", "JavaScript", "SQL", "DBMS", "Operating System"],
        pyq_capable=False,
        license_note="Official StackExchange JSON REST API v2.3 (CC BY-SA).",
    )

    def collect_questions(
        self,
        *,
        field_category: Optional[str] = None,
        specific_field: Optional[str] = None,
        subject: Optional[str] = None,
        limit: int = 10,
    ) -> Dict[str, Any]:
        res = fetch_online_questions(
            field_category=field_category or "Technical and IT",
            specific_field=specific_field or "Software Developer",
            subject=subject or "Python",
            topic=None,
            difficulty="Intermediate",
            question_types=["Subjective", "Technical Questions"],
            max_results=limit,
            timeout=self.timeout,
            selected_sources=["StackExchange"],
        )
        items = res.get("questions") or []
        errs = res.get("errors") or []
        st_msg = (res.get("provider_statuses") or {}).get("StackExchange", "")
        return {
            "source_id": self.metadata.source_id,
            "source_name": self.metadata.source_name,
            "connection_status": "connected" if (items or not errs) else "http_error",
            "access_method": self.metadata.access_method,
            "questions": items,
            "error_message": "; ".join(errs) if errs else ("" if items else st_msg),
        }

    def collect_subject_batch(
        self,
        *,
        site: str,
        tag: str,
        field_category: str,
        specific_field: str,
        subject: str,
        topic: str,
        pages: int = 3,
        pagesize: int = 100,
    ) -> Dict[str, Any]:
        """High-yield quota-aware StackExchange collector (up to 100 Q&As per 2 API calls)."""
        collected: List[Dict[str, Any]] = []
        quota_remaining = None
        api_key = os.getenv("STACKEXCHANGE_API_KEY", "").strip()
        qtypes_cycle = ["Technical Interview Questions", "Conceptual Questions", "Problem-Solving Questions", "Subjective"]
        diffs_cycle = ["Beginner", "Intermediate", "Advanced"]
        now = datetime.now(timezone.utc)

        for page in range(1, max(1, pages) + 1):
            params: Dict[str, Any] = {
                "page": page,
                "pagesize": min(100, max(10, int(pagesize))),
                "order": "desc",
                "sort": "votes",
                "tagged": tag,
                "accepted": "True",
                "site": site,
            }
            if api_key:
                params["key"] = api_key
            url = f"https://api.stackexchange.com/2.3/search/advanced?{urllib.parse.urlencode(params)}"
            data, st_msg = _http_get_json(url, timeout=self.timeout)
            if data is None:
                return {"questions": collected, "quota_remaining": quota_remaining, "error": st_msg}

            quota_remaining = data.get("quota_remaining")
            time.sleep(min(int(data.get("backoff", 0)), 5) + 0.25)

            raw_items = [it for it in (data.get("items") or []) if it.get("accepted_answer_id") and it.get("title")]
            if not raw_items:
                break

            ans_ids = [str(it["accepted_answer_id"]) for it in raw_items]
            answers_map: Dict[int, str] = {}
            for start_i in range(0, len(ans_ids), 100):
                chunk = ";".join(ans_ids[start_i:start_i + 100])
                ap: Dict[str, Any] = {
                    "pagesize": 100,
                    "order": "desc",
                    "sort": "votes",
                    "site": site,
                    "filter": "withbody",
                }
                if api_key:
                    ap["key"] = api_key
                ans_url = f"https://api.stackexchange.com/2.3/answers/{chunk}?{urllib.parse.urlencode(ap)}"
                ans_data, _ = _http_get_json(ans_url, timeout=self.timeout)
                if ans_data:
                    quota_remaining = ans_data.get("quota_remaining", quota_remaining)
                    time.sleep(min(int(ans_data.get("backoff", 0)), 5) + 0.25)
                    for a_it in ans_data.get("items") or []:
                        aid = a_it.get("answer_id")
                        body = _clean_html(a_it.get("body", ""))
                        if aid and body:
                            answers_map[int(aid)] = body[:1100]

            for idx, it in enumerate(raw_items):
                title = _clean_html(it.get("title", ""))
                aid = it.get("accepted_answer_id")
                link = it.get("link", "")
                if len(title) < 15 or not link or not aid or int(aid) not in answers_map:
                    continue
                ans_body = answers_map[int(aid)]
                if len(ans_body) < 20:
                    continue
                score = int(it.get("score", 0))
                # Distribute deterministically across Beginner / Intermediate / Advanced
                diff = diffs_cycle[idx % 3]
                if not title.endswith("?") and not title.endswith("."):
                    title = f"{title}?"
                collected.append({
                    "field_category": field_category,
                    "specific_field": specific_field,
                    "subject": subject,
                    "topic": topic,
                    "subtopic": ", ".join((it.get("tags") or [])[:3]) or topic,
                    "difficulty": diff,
                    "question_type": qtypes_cycle[idx % len(qtypes_cycle)],
                    "question": title,
                    "question_text": title,
                    "options": None,
                    "correct_answer": None,
                    "expected_answer": ans_body,
                    "sample_answer": ans_body,
                    "explanation": f"Accepted community solution (score: {score}) from {site}.stackexchange.com covering {subject}.",
                    "answer_verified": True,
                    "source_name": f"StackExchange ({site})",
                    "source_url": link,
                    "source_type": "Online",
                    "is_ai_generated": False,
                    "is_original_pyq": False,
                    "tags": list(it.get("tags") or [])[:5],
                    "fetched_at": now,
                })

            if not data.get("has_more") or (quota_remaining is not None and int(quota_remaining) <= 15):
                break

        return {"questions": collected, "quota_remaining": quota_remaining, "error": ""}


class OpenTDBSourceConnector(BaseQuestionSource):
    metadata = SourceMetadata(
        source_id="opentdb_api",
        source_name="Open Trivia Database MCQ API",
        base_url="https://opentdb.com/api.php",
        discovery_urls=["https://opentdb.com/api.php?amount=1&type=multiple"],
        access_method="API",
        domain_module="technical_sources",
        field_categories=["Technical and IT", "Government and Civil Services", "Medical and Healthcare"],
        specific_fields=["Software Developer", "Python Developer", "General Knowledge"],
        subjects=["Computer Fundamentals", "Operating System", "Geography", "Indian History"],
        pyq_capable=False,
        license_note="CC BY-SA 4.0 Open Trivia API (4-option MCQs).",
    )

    def probe_connection(self) -> Dict[str, Any]:
        orig = self.metadata.base_url
        self.metadata.base_url = "https://opentdb.com/api.php?amount=1&type=multiple"
        try:
            return super().probe_connection()
        finally:
            self.metadata.base_url = orig

    def collect_questions(
        self,
        *,
        field_category: Optional[str] = None,
        specific_field: Optional[str] = None,
        subject: Optional[str] = None,
        limit: int = 10,
    ) -> Dict[str, Any]:
        res = fetch_online_questions(
            field_category=field_category or "Technical and IT",
            specific_field=specific_field or "Software Developer",
            subject=subject or "Computer Fundamentals",
            topic=None,
            difficulty="Intermediate",
            question_types=["Multiple Choice Questions (MCQ)"],
            max_results=limit,
            timeout=self.timeout,
            selected_sources=["OpenTDB"],
        )
        items = res.get("questions") or []
        errs = res.get("errors") or []
        st_msg = (res.get("provider_statuses") or {}).get("OpenTDB", "")
        return {
            "source_id": self.metadata.source_id,
            "source_name": self.metadata.source_name,
            "connection_status": "connected" if (items or not errs) else "http_error",
            "access_method": self.metadata.access_method,
            "questions": items,
            "error_message": "; ".join(errs) if errs else ("" if items else st_msg),
        }
