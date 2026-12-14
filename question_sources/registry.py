"""
question_sources/registry.py
----------------------------
Centralized source registry unifying all domain connectors across government,
technical, education, engineering, medical, and management portals, with live
connectivity probing and Real MongoDB `question_sources` persistence.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from database.collections import get_sources_collection
from question_sources.base_source import BaseQuestionSource, utc_now
from question_sources.education_sources import (
    CTETArchiveSource,
    WikiversityEducationSource,
)
from question_sources.engineering_sources import (
    GATEEngineeringSource,
    WikibooksEngineeringSource,
)
from question_sources.government_sources import (
    BharatBoardPracticeSource,
    ExamsMitraSource,
    IBPSOfficialSource,
    JeeMainNTASource,
    NTAOfficialSource,
    SBIBankingPDFSource,
    SBIOfficialSource,
    SSCOfficialSource,
    UPSCOfficialSource,
)
from question_sources.management_sources import WikipediaManagementLawSource
from question_sources.medical_sources import WikipediaMedicalSource
from question_sources.technical_sources import (
    GATEOfficialPortalSource,
    GeeksforGeeksInterviewSource,
    OpenTDBSourceConnector,
    StackExchangeSourceConnector,
)

SOURCE_REGISTRY: List[type[BaseQuestionSource]] = [
    # Government & Civil Services
    UPSCOfficialSource,
    SSCOfficialSource,
    NTAOfficialSource,
    JeeMainNTASource,
    SBIOfficialSource,
    SBIBankingPDFSource,
    IBPSOfficialSource,
    ExamsMitraSource,
    BharatBoardPracticeSource,
    # Technical & IT
    GeeksforGeeksInterviewSource,
    GATEOfficialPortalSource,
    StackExchangeSourceConnector,
    OpenTDBSourceConnector,
    # Education
    CTETArchiveSource,
    WikiversityEducationSource,
    # Engineering
    GATEEngineeringSource,
    WikibooksEngineeringSource,
    # Medical
    WikipediaMedicalSource,
    # Management / Law / Professional
    WikipediaManagementLawSource,
]


def get_all_connectors() -> List[BaseQuestionSource]:
    """Instantiate all registered online question source connectors."""
    return [cls() for cls in SOURCE_REGISTRY]


def get_connector(source_id: str) -> Optional[BaseQuestionSource]:
    """Return a single registered connector instance by `source_id`."""
    sid = (source_id or "").strip().lower()
    for cls in SOURCE_REGISTRY:
        if cls.metadata.source_id.lower() == sid:
            return cls()
    return None


def sync_registry_to_mongodb(probe: bool = False) -> List[Dict[str, Any]]:
    """Upsert all registered online sources into `question_sources` collection.

    When `probe=True`, performs live HTTP/robots/TLS checks and records honest
    connection statuses and timestamps without fabricating connections.
    """
    col = get_sources_collection()
    now = utc_now()
    docs: List[Dict[str, Any]] = []

    for connector in get_all_connectors():
        meta_doc = connector.metadata.to_mongo_doc()
        meta_doc["updated_at"] = now

        if probe:
            diag = connector.probe_connection()
            meta_doc.update(
                {
                    "connection_status": diag.get("connection_status", "unknown"),
                    "http_status": diag.get("http_status"),
                    "robots_allowed": diag.get("robots_allowed"),
                    "access_method": diag.get("access_method", meta_doc["access_method"]),
                    "last_checked_at": diag.get("last_checked_at", now),
                    "error_message": diag.get("error_message", ""),
                }
            )
            update_doc: Dict[str, Any] = {"$set": meta_doc}
        else:
            update_doc = {
                "$set": meta_doc,
                "$setOnInsert": {
                    "connection_status": "not_checked",
                    "imported_count": 0,
                    "duplicates_skipped": 0,
                    "last_sync_at": None,
                    "error_message": "",
                    "created_at": now,
                },
            }

        col.update_one({"source_id": connector.metadata.source_id}, update_doc, upsert=True)
        stored = col.find_one({"source_id": connector.metadata.source_id}, {"_id": 0})
        if stored:
            docs.append(stored)

    return docs


def probe_all_sources(source_ids: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    """Run live connection probes for all (or selected) sources and update MongoDB."""
    col = get_sources_collection()
    now = utc_now()
    wanted = {s.strip().lower() for s in source_ids} if source_ids else None
    results: List[Dict[str, Any]] = []

    for connector in get_all_connectors():
        sid = connector.metadata.source_id
        if wanted and sid.lower() not in wanted:
            continue
        diag = connector.probe_connection()
        meta_doc = connector.metadata.to_mongo_doc()
        meta_doc.update(
            {
                "connection_status": diag.get("connection_status", "unknown"),
                "http_status": diag.get("http_status"),
                "robots_allowed": diag.get("robots_allowed"),
                "access_method": diag.get("access_method", meta_doc["access_method"]),
                "last_checked_at": diag.get("last_checked_at", now),
                "error_message": diag.get("error_message", ""),
                "updated_at": now,
            }
        )
        col.update_one(
            {"source_id": sid},
            {
                "$set": meta_doc,
                "$setOnInsert": {
                    "imported_count": 0,
                    "duplicates_skipped": 0,
                    "last_sync_at": None,
                    "created_at": now,
                },
            },
            upsert=True,
        )
        results.append(meta_doc)
    return results
