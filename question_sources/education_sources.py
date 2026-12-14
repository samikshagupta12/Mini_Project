"""
question_sources/education_sources.py
-------------------------------------
Connectors for Education, Teaching (CTET, School Teacher, Lecturer, Assistant Professor).
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from question_sources.base_source import BaseQuestionSource, SourceMetadata
from services.online_question_fetcher import fetch_online_questions


class CTETArchiveSource(BaseQuestionSource):
    metadata = SourceMetadata(
        source_id="ctet_archive",
        source_name="CTET Official Archive",
        base_url="https://ctet.nic.in/archive/",
        discovery_urls=["https://ctet.nic.in/archive/"],
        access_method="manual_review_required",
        domain_module="education_sources",
        field_categories=["Teaching and Education"],
        specific_fields=["School Teacher", "PGT", "TGT", "PRT", "Teaching Interviews"],
        subjects=["Child Development and Pedagogy", "Teaching Aptitude", "Educational Psychology"],
        pyq_capable=True,
        license_note="Official CBSE CTET archive portal.",
    )


class WikiversityEducationSource(BaseQuestionSource):
    metadata = SourceMetadata(
        source_id="wikiversity_open",
        source_name="Wikiversity Open Courseware API",
        base_url="https://en.wikiversity.org/w/api.php",
        discovery_urls=["https://en.wikiversity.org/w/api.php"],
        access_method="API",
        domain_module="education_sources",
        field_categories=["Teaching and Education"],
        specific_fields=["School Teacher", "College Lecturer", "Assistant Professor", "Research and Academic Interviews"],
        subjects=["Pedagogy and Teaching Methods", "Classroom Assessment", "Curriculum Design", "Educational Psychology"],
        pyq_capable=False,
        license_note="CC BY-SA 4.0 Wikimedia Educational API.",
    )

    def probe_connection(self) -> Dict[str, Any]:
        orig = self.metadata.base_url
        self.metadata.base_url = "https://en.wikiversity.org/w/api.php?action=query&meta=siteinfo&format=json"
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
            field_category=field_category or "Teaching and Education",
            specific_field=specific_field or "School Teacher",
            subject=subject or "Pedagogy and Teaching Methods",
            difficulty="Intermediate",
            question_types=["Subjective", "Conceptual Questions"],
            max_results=limit,
            timeout=self.timeout,
            selected_sources=["Wikiversity"],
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
