"""
question_sources/engineering_sources.py
---------------------------------------
Connectors for Civil, Mechanical, Electrical, Electronics, and Chemical Engineering.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from question_sources.base_source import BaseQuestionSource, SourceMetadata
from services.online_question_fetcher import fetch_online_questions


class GATEEngineeringSource(BaseQuestionSource):
    metadata = SourceMetadata(
        source_id="gate_engineering_papers",
        source_name="IIT GATE Engineering Question Papers (2023–2025)",
        base_url="https://gate2026.iitg.ac.in/download.html",
        discovery_urls=["https://gate2026.iitg.ac.in/download.html"],
        access_method="PDF",
        domain_module="engineering_sources",
        field_categories=["Engineering"],
        specific_fields=[
            "Civil Engineering",
            "Mechanical Engineering",
            "Electrical Engineering",
            "Electronics Engineering",
            "Chemical Engineering",
            "Computer Engineering",
        ],
        subjects=["Structural Engineering", "Thermodynamics", "Power Systems", "Control Systems", "Circuit Theory"],
        pyq_capable=True,
        license_note="Official IIT Guwahati GATE 2026 archive of 2023–2025 official engineering papers and final keys.",
    )


class WikibooksEngineeringSource(BaseQuestionSource):
    metadata = SourceMetadata(
        source_id="wikibooks_open",
        source_name="Wikibooks Open Textbooks API",
        base_url="https://en.wikibooks.org/w/api.php",
        discovery_urls=["https://en.wikibooks.org/w/api.php"],
        access_method="API",
        domain_module="engineering_sources",
        field_categories=["Engineering"],
        specific_fields=["Civil Engineering", "Mechanical Engineering", "Electrical Engineering", "Electronics Engineering"],
        subjects=["Structural Engineering", "Fluid Mechanics", "Digital Electronics", "Power Systems"],
        pyq_capable=False,
        license_note="CC BY-SA 4.0 Wikimedia Open Textbooks API.",
    )

    def probe_connection(self) -> Dict[str, Any]:
        orig = self.metadata.base_url
        self.metadata.base_url = "https://en.wikibooks.org/w/api.php?action=query&meta=siteinfo&format=json"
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
            field_category=field_category or "Engineering",
            specific_field=specific_field or "Civil Engineering",
            subject=subject or "Structural Engineering",
            difficulty="Intermediate",
            question_types=["Subjective", "Conceptual Questions"],
            max_results=limit,
            timeout=self.timeout,
            selected_sources=["Wikibooks"],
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
