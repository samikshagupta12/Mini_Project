"""
services/question_collector.py
------------------------------
Coordinates collection across modular `question_sources/` connectors, runs
classification + validation + duplicate detection, persists valid items into
Real MongoDB `interview_questions`, and updates per-source metrics/statuses in
`question_sources`.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from pymongo.errors import PyMongoError

from database.collections import get_sources_collection
from database.question_repository import save_fetched_questions
from question_sources.registry import get_all_connectors, get_connector, sync_registry_to_mongodb
from services.question_validator import validate_fetched_batch

logger = logging.getLogger(__name__)


def _update_source_telemetry(
    source_id: str,
    *,
    connection_status: str,
    access_method: Optional[str] = None,
    imported_delta: int = 0,
    duplicates_delta: int = 0,
    error_message: str = "",
    http_status: Optional[int] = None,
) -> None:
    col = get_sources_collection()
    if col is None:
        return
    now = datetime.now(timezone.utc)
    set_fields: Dict[str, Any] = {
        "connection_status": connection_status,
        "last_checked_at": now,
        "error_message": error_message,
        "updated_at": now,
    }
    if access_method:
        set_fields["access_method"] = access_method
    if http_status is not None:
        set_fields["http_status"] = http_status
    if connection_status == "connected":
        set_fields["last_sync_at"] = now

    try:
        col.update_one(
            {"source_id": source_id},
            {
                "$set": set_fields,
                "$inc": {
                    "imported_count": max(0, int(imported_delta)),
                    "duplicates_skipped": max(0, int(duplicates_delta)),
                },
            },
            upsert=True,
        )
    except PyMongoError as exc:
        logger.warning(f"Failed telemetry update for source '{source_id}': {exc}")


def collect_from_source(source_id: str, limit: int = 15) -> Dict[str, Any]:
    """Run probe + collection for one registered source connector."""
    sync_registry_to_mongodb(probe=False)
    connector = get_connector(source_id)
    if connector is None:
        return {
            "source_id": source_id,
            "connection_status": "unknown_source",
            "inserted": 0,
            "duplicates_skipped": 0,
            "rejected": 0,
            "error_message": f"Connector '{source_id}' is not registered.",
        }

    result = connector.collect_questions(limit=limit)
    conn_status = result.get("connection_status", "unknown")
    access_method = result.get("access_method", connector.metadata.access_method)
    raw_questions = result.get("questions") or []
    err_msg = result.get("error_message", "")

    inserted = 0
    dup_skipped = 0
    rejected = 0

    if raw_questions:
        val_res = validate_fetched_batch(raw_questions)
        valid_docs = val_res.get("valid") or []
        rejected = len(val_res.get("rejected") or [])
        if valid_docs:
            save_res = save_fetched_questions(valid_docs)
            inserted = int(save_res.get("inserted", 0))
            dup_skipped = int(save_res.get("duplicates_skipped", 0))

    _update_source_telemetry(
        source_id=connector.metadata.source_id,
        connection_status=conn_status,
        access_method=access_method,
        imported_delta=inserted,
        duplicates_delta=dup_skipped,
        error_message=err_msg,
    )

    return {
        "source_id": connector.metadata.source_id,
        "source_name": connector.metadata.source_name,
        "connection_status": conn_status,
        "access_method": access_method,
        "collected": len(raw_questions),
        "inserted": inserted,
        "duplicates_skipped": dup_skipped,
        "rejected": rejected,
        "error_message": err_msg,
    }


def collect_from_sources(
    source_ids: Optional[List[str]] = None,
    *,
    per_source_limit: int = 12,
    only_failed: bool = False,
) -> Dict[str, Any]:
    """Collect incrementally across registered online sources and update telemetry."""
    sync_registry_to_mongodb(probe=False)
    col = get_sources_collection()
    wanted = {s.strip().lower() for s in source_ids} if source_ids else None

    failed_ids: Optional[set] = None
    if only_failed and col is not None:
        failed_docs = col.find(
            {
                "connection_status": {
                    "$in": [
                        "http_error",
                        "tls_verification_failed",
                        "timeout",
                        "connection_failed",
                        "robots_blocked",
                        "parse_error",
                        "not_checked",
                    ]
                }
            },
            {"source_id": 1},
        )
        failed_ids = {d["source_id"] for d in failed_docs if d.get("source_id")}

    outcomes: List[Dict[str, Any]] = []
    totals = {
        "sources_processed": 0,
        "connected": 0,
        "failed_or_manual": 0,
        "inserted": 0,
        "duplicates_skipped": 0,
        "rejected": 0,
    }

    for connector in get_all_connectors():
        sid = connector.metadata.source_id
        if wanted and sid.lower() not in wanted:
            continue
        if failed_ids is not None and sid not in failed_ids:
            continue

        res = collect_from_source(sid, limit=per_source_limit)
        outcomes.append(res)
        totals["sources_processed"] += 1
        if res["connection_status"] == "connected":
            totals["connected"] += 1
        else:
            totals["failed_or_manual"] += 1
        totals["inserted"] += res.get("inserted", 0)
        totals["duplicates_skipped"] += res.get("duplicates_skipped", 0)
        totals["rejected"] += res.get("rejected", 0)

    return {"totals": totals, "sources": outcomes}


STACKEXCHANGE_SUBJECT_PLAN: List[Dict[str, Any]] = [
    {"site": "stackoverflow", "tag": "html", "field_category": "Technical and IT", "specific_field": "Web Developer", "subject": "HTML", "topic": "HTML Structure & Semantics", "pages": 3},
    {"site": "stackoverflow", "tag": "css", "field_category": "Technical and IT", "specific_field": "Web Developer", "subject": "CSS", "topic": "CSS Layout, Flexbox & Selectors", "pages": 3},
    {"site": "stackoverflow", "tag": "javascript", "field_category": "Technical and IT", "specific_field": "Web Developer", "subject": "JavaScript", "topic": "JavaScript Core & Async Programming", "pages": 3},
    {"site": "networkengineering", "tag": "routing", "field_category": "Technical and IT", "specific_field": "Software Developer", "subject": "Computer Networks", "topic": "Routing, Switching & Network Layer", "pages": 2},
    {"site": "serverfault", "tag": "networking", "field_category": "Technical and IT", "specific_field": "Software Developer", "subject": "Computer Networks", "topic": "TCP/IP, DNS & Protocols", "pages": 2},
    {"site": "stackoverflow", "tag": "networking", "field_category": "Technical and IT", "specific_field": "Software Developer", "subject": "Computer Networks", "topic": "Socket & HTTP Networking", "pages": 1},
    {"site": "stackoverflow", "tag": "sql", "field_category": "Technical and IT", "specific_field": "Database Administrator", "subject": "SQL", "topic": "Queries, Joins & Aggregation", "pages": 3},
    {"site": "dba", "tag": "sql", "field_category": "Technical and IT", "specific_field": "Database Administrator", "subject": "SQL", "topic": "SQL Optimization & Indexing", "pages": 1},
    {"site": "dba", "tag": "database-design", "field_category": "Technical and IT", "specific_field": "Database Administrator", "subject": "Database Management System", "topic": "Normalization & Schema Design", "pages": 2},
    {"site": "stackoverflow", "tag": "database", "field_category": "Technical and IT", "specific_field": "Software Developer", "subject": "Database Management System", "topic": "Transactions, Indexing & ACID", "pages": 1},
    {"site": "stackoverflow", "tag": "operating-system", "field_category": "Technical and IT", "specific_field": "Software Developer", "subject": "Operating System", "topic": "Processes, Scheduling & Memory", "pages": 2},
    {"site": "unix", "tag": "kernel", "field_category": "Technical and IT", "specific_field": "Software Developer", "subject": "Operating System", "topic": "System Calls, Paging & File Systems", "pages": 1},
    {"site": "stackoverflow", "tag": "algorithm", "field_category": "Technical and IT", "specific_field": "Software Developer", "subject": "Data Structures and Algorithms", "topic": "Algorithms & Complexity", "pages": 2},
    {"site": "stackoverflow", "tag": "data-structures", "field_category": "Technical and IT", "specific_field": "Software Developer", "subject": "Data Structures and Algorithms", "topic": "Trees, Graphs & Hashing", "pages": 1},
    {"site": "stackoverflow", "tag": "python", "field_category": "Technical and IT", "specific_field": "Python Developer", "subject": "Python", "topic": "Core Python, Data Structures & OOP", "pages": 3},
    {"site": "stackoverflow", "tag": "java", "field_category": "Technical and IT", "specific_field": "Java Developer", "subject": "Java", "topic": "Core Java, Collections & Concurrency", "pages": 3},
    {"site": "softwareengineering", "tag": "design-patterns", "field_category": "Technical and IT", "specific_field": "Software Developer", "subject": "Software Engineering", "topic": "Architecture & Design Patterns", "pages": 2},
    {"site": "softwareengineering", "tag": "architecture", "field_category": "Technical and IT", "specific_field": "Software Developer", "subject": "Software Engineering", "topic": "SDLC, Testing & Clean Design", "pages": 1},
    {"site": "stackoverflow", "tag": "c++", "field_category": "Technical and IT", "specific_field": "Software Developer", "subject": "C++", "topic": "Memory, STL & OOP in C++", "pages": 1},
    {"site": "stackoverflow", "tag": "c", "field_category": "Technical and IT", "specific_field": "Software Developer", "subject": "C Programming", "topic": "Pointers & Memory Management", "pages": 1},
    {"site": "stackoverflow", "tag": "oop", "field_category": "Technical and IT", "specific_field": "Software Developer", "subject": "Object-Oriented Programming", "topic": "Classes, Inheritance & Polymorphism", "pages": 1},
    {"site": "stats", "tag": "machine-learning", "field_category": "Technical and IT", "specific_field": "Data Scientist", "subject": "Machine Learning", "topic": "Supervised Learning & Evaluation", "pages": 1},
    {"site": "stackoverflow", "tag": "data-science", "field_category": "Technical and IT", "specific_field": "Data Scientist", "subject": "Data Science", "topic": "Feature Engineering & Modeling", "pages": 1},
]


def run_comprehensive_online_expansion(
    *,
    include_stackexchange: bool = True,
    include_bharatboard: bool = True,
    include_sbi_pdf: bool = True,
    include_opentdb: bool = True,
    include_gate_pyqs: bool = True,
    se_pages_cap: int = 3,
    bharatboard_max_sets: int = 128,
) -> Dict[str, Any]:
    """Run full-scale, legally permitted collection across StackExchange, BharatBoard,
    SBI Official PDF, OpenTDB, and IIT GATE 2023-2025 official PYQ papers.
    Saves checkpoints after every batch so progress persists in Real MongoDB.
    """
    from question_sources.government_sources import BharatBoardPracticeSource, SBIBankingPDFSource
    from question_sources.technical_sources import StackExchangeSourceConnector
    from services.online_question_fetcher import fetch_online_questions
    from services.pyq_service import PYQ_PAPER_CATALOG, import_pyq_from_catalog

    sync_registry_to_mongodb(probe=False)
    report: Dict[str, Any] = {
        "subject_inserts": {},
        "total_inserted": 0,
        "total_duplicates": 0,
        "total_rejected": 0,
        "pyq_inserted": 0,
        "pyq_duplicates": 0,
        "pyq_papers": [],
        "errors": [],
    }

    # 1. High-Yield Technical Q&As from StackExchange REST API v2.3
    if include_stackexchange:
        se_conn = StackExchangeSourceConnector()
        quota_low = False
        for plan in STACKEXCHANGE_SUBJECT_PLAN:
            if quota_low:
                break
            pages_to_pull = min(int(plan["pages"]), int(se_pages_cap))
            batch = se_conn.collect_subject_batch(
                site=plan["site"],
                tag=plan["tag"],
                field_category=plan["field_category"],
                specific_field=plan["specific_field"],
                subject=plan["subject"],
                topic=plan["topic"],
                pages=pages_to_pull,
                pagesize=100,
            )
            raw_qs = batch.get("questions") or []
            if batch.get("error"):
                report["errors"].append(f"SE {plan['site']}/{plan['tag']}: {batch['error']}")
            if raw_qs:
                val = validate_fetched_batch(
                    raw_qs,
                    target_category=plan["field_category"],
                    target_field=plan["specific_field"],
                    target_subject=plan["subject"],
                    target_topic=plan["topic"],
                )
                valid_docs = val.get("valid") or []
                report["total_rejected"] += len(val.get("rejected") or [])
                if valid_docs:
                    s_res = save_fetched_questions(valid_docs)
                    ins = int(s_res.get("inserted", 0))
                    dup = int(s_res.get("skipped_duplicates", 0))
                    report["total_inserted"] += ins
                    report["total_duplicates"] += dup
                    report["subject_inserts"][plan["subject"]] = report["subject_inserts"].get(plan["subject"], 0) + ins
                    _update_source_telemetry(
                        "stackexchange_api",
                        connection_status="connected",
                        imported_delta=ins,
                        duplicates_delta=dup,
                    )
            q_rem = batch.get("quota_remaining")
            if q_rem is not None and int(q_rem) <= 15:
                quota_low = True
                report["errors"].append(f"StackExchange daily quota guard triggered (quota_remaining={q_rem}).")

    # 2. Full BharatBoard Schema.org Quiz JSON-LD sweep (chunked every 15 sets for incremental commits)
    if include_bharatboard:
        bb_conn = BharatBoardPracticeSource()
        for start_i in range(0, bharatboard_max_sets, 15):
            bb_res = bb_conn.collect_questions(limit=250, max_sets=15, start_index=start_i)
            bb_raw = bb_res.get("questions") or []
            if not bb_raw:
                if start_i > 0:
                    break
                continue
            val = validate_fetched_batch(bb_raw)
            valid_docs = val.get("valid") or []
            report["total_rejected"] += len(val.get("rejected") or [])
            if valid_docs:
                s_res = save_fetched_questions(valid_docs)
                ins = int(s_res.get("inserted", 0))
                dup = int(s_res.get("skipped_duplicates", 0))
                report["total_inserted"] += ins
                report["total_duplicates"] += dup
                _update_source_telemetry(
                    "bharatboard_practice",
                    connection_status=bb_res.get("connection_status", "connected"),
                    imported_delta=ins,
                    duplicates_delta=dup,
                )
            logger.info(f"BharatBoard chunk start={start_i}: extracted={len(bb_raw)}, valid={len(valid_docs)}, total_inserted={report['total_inserted']}")

    # 3. Full SBI Official Banking Awareness PDF sweep
    if include_sbi_pdf:
        sbi_conn = SBIBankingPDFSource()
        sbi_res = sbi_conn.collect_questions(limit=60)
        sbi_raw = sbi_res.get("questions") or []
        if sbi_raw:
            val = validate_fetched_batch(sbi_raw)
            valid_docs = val.get("valid") or []
            if valid_docs:
                s_res = save_fetched_questions(valid_docs)
                ins = int(s_res.get("inserted", 0))
                dup = int(s_res.get("skipped_duplicates", 0))
                report["total_inserted"] += ins
                report["total_duplicates"] += dup
                _update_source_telemetry(
                    "sbi_banking_pdf",
                    connection_status="connected",
                    imported_delta=ins,
                    duplicates_delta=dup,
                )

    # 4. OpenTDB Computers/Knowledge 4-option MCQs across difficulties
    if include_opentdb:
        for subj, fld, cat, diffs in [
            ("Computer Fundamentals", "Software Developer", "Technical and IT", ["Beginner", "Intermediate", "Advanced"]),
            ("Operating System", "Software Developer", "Technical and IT", ["Intermediate"]),
            ("History and Geography", "UPSC Civil Services", "Government and Civil Services", ["Beginner", "Intermediate"]),
        ]:
            for df in diffs:
                ot_res = fetch_online_questions(
                    field_category=cat,
                    specific_field=fld,
                    subject=subj,
                    difficulty=df,
                    question_types=["Multiple Choice Questions (MCQ)"],
                    max_results=30,
                    selected_sources=["OpenTDB"],
                )
                ot_raw = ot_res.get("questions") or []
                if ot_raw:
                    val = validate_fetched_batch(ot_raw, target_category=cat, target_field=fld, target_subject=subj, target_difficulty=df, target_qtype="Multiple Choice Questions (MCQ)")
                    vdocs = val.get("valid") or []
                    if vdocs:
                        s_res = save_fetched_questions(vdocs)
                        ins = int(s_res.get("inserted", 0))
                        dup = int(s_res.get("skipped_duplicates", 0))
                        report["total_inserted"] += ins
                        report["total_duplicates"] += dup
                        report["subject_inserts"][subj] = report["subject_inserts"].get(subj, 0) + ins

    # 5. Full Official IIT GATE 2023-2025 PYQs import (resumable / duplicate-safe)
    if include_gate_pyqs:
        for cat_entry in PYQ_PAPER_CATALOG:
            if cat_entry.get("parser") != "gate_pdf_pair":
                continue
            p_res = import_pyq_from_catalog(cat_entry["catalog_id"], max_questions=65, triggered_by="comprehensive_expansion")
            if p_res.get("success"):
                p_ins = int(p_res.get("inserted", 0))
                p_dup = int(p_res.get("duplicates_skipped", 0))
                report["pyq_inserted"] += p_ins
                report["pyq_duplicates"] += p_dup
                report["pyq_papers"].append({"catalog_id": cat_entry["catalog_id"], "extracted": p_res.get("extracted", 0), "inserted": p_ins, "duplicates": p_dup})
            else:
                report["errors"].append(f"PYQ {cat_entry['catalog_id']}: {p_res.get('error')}")

    return report
