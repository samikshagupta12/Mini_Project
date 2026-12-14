"""
question_sources/management_sources.py
--------------------------------------
Connectors for Management & Business, Law & Judiciary, and Other Professional Fields.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from question_sources.base_source import BaseQuestionSource, SourceMetadata
from services.online_question_fetcher import fetch_online_questions


class WikipediaManagementLawSource(BaseQuestionSource):
    metadata = SourceMetadata(
        source_id="wikipedia_management_law",
        source_name="Wikipedia Business, Economics & Law API",
        base_url="https://en.wikipedia.org/w/api.php",
        discovery_urls=["https://en.wikipedia.org/w/api.php"],
        access_method="API",
        domain_module="management_sources",
        field_categories=["Management and Business", "Law and Judiciary", "Other Professional Fields"],
        specific_fields=[
            "MBA Interviews",
            "Human Resources",
            "Marketing",
            "Finance",
            "Business Analyst",
            "Judiciary",
            "Corporate Law",
            "Journalism",
        ],
        subjects=[
            "Business Strategy",
            "Corporate Finance",
            "Constitutional Law",
            "Human Resource Management",
            "Media Ethics",
        ],
        pyq_capable=False,
        license_note="CC BY-SA 4.0 Wikimedia Action API.",
    )

    def probe_connection(self) -> Dict[str, Any]:
        orig = self.metadata.base_url
        self.metadata.base_url = "https://en.wikipedia.org/w/api.php?action=query&meta=siteinfo&format=json"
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
        limit: int = 8,
    ) -> Dict[str, Any]:
        res = fetch_online_questions(
            field_category=field_category or "Management and Business",
            specific_field=specific_field or "MBA Interviews",
            subject=subject or "Business Strategy",
            difficulty="Intermediate",
            question_types=["Subjective", "Conceptual Questions"],
            max_results=limit,
            timeout=self.timeout,
            selected_sources=["Wikipedia"],
        )
        items = res.get("questions") or []
        errs = res.get("errors") or []
        return {
            "source_id": self.metadata.source_id,
            "source_name": self.metadata.source_name,
            "connection_status": "connected" if (items or not errs) else "http_error",
            "access_method": self.metadata.access_method,
            "questions": items,
            "error_message": "; ".join(errs),
        }
