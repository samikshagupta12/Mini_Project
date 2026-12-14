"""
Centralized Real MongoDB Repository Layer for Multi-Domain & Online-Fetched Questions.
Reuses existing collection accessors and query builders from database.question_service
while adding:
- Normalized text fingerprinting & duplicate-safe MongoDB upsert persistence
- BSON UTC timestamps and provenance metadata (source_name, source_url, source_type, fetched_at)
- Verification workflow support (pending_verification / approved / rejected)
- Admin extended repository statistics (online counts, pending queue, source breakdown)
- Current-affairs freshness checks without deleting historical records
"""
from datetime import datetime, timezone, timedelta
import hashlib
import re
import logging
from typing import Dict, Any, List, Optional, Tuple, Union

from pymongo.errors import PyMongoError, DuplicateKeyError

from database.collections import (
    get_questions_collection,
    get_ingestion_jobs_collection,
    get_reviews_collection,
)
from database.question_service import (
    build_filter_query,
    retrieve_questions,
    count_matching_questions,
    get_question_bank_statistics,
)
from config.settings import SIMILARITY_DUPLICATE_THRESHOLD
from database.taxonomy import (
    normalize_difficulty,
    normalize_question_type,
    get_category_for_field,
)

logger = logging.getLogger(__name__)


def normalize_question_text(text: str) -> str:
    """Normalizes question wording for reliable duplicate detection and fingerprinting."""
    if not text or not isinstance(text, str):
        return ""
    cleaned = re.sub(r"\s+", " ", text.strip().lower())
    cleaned = re.sub(r"[^\w\s]", "", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def compute_question_fingerprint(text: str) -> str:
    """Computes deterministic SHA-256 fingerprint for normalized question text."""
    norm = normalize_question_text(text)
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()


def _make_online_question_id(specific_field: Optional[str], fingerprint: str) -> str:
    """Generates a deterministic, readable unique business ID for an online question."""
    prefix = "GEN"
    if specific_field:
        alpha = re.sub(r"[^A-Za-z]", "", specific_field).upper()
        if alpha:
            prefix = alpha[:4]
    return f"ONL-{prefix}-{fingerprint[:8].upper()}"


def query_questions(
    field_category: Optional[Union[str, List[str]]] = None,
    specific_field: Optional[Union[str, List[str]]] = None,
    subjects: Optional[Union[str, List[str]]] = None,
    topics: Optional[Union[str, List[str]]] = None,
    difficulties: Optional[Union[str, List[str]]] = None,
    question_types: Optional[Union[str, List[str]]] = None,
    count: int = 10,
    shuffle: bool = True,
    exclude_ids: Optional[List[str]] = None,
    skip: int = 0,
    limit: Optional[int] = None,
    search_query: Optional[str] = None,
    is_active: Optional[bool] = True,
) -> List[Dict[str, Any]]:
    """Queries matching questions from Real MongoDB via shared question_service."""
    return retrieve_questions(
        field_category=field_category,
        specific_field=specific_field,
        subjects=subjects,
        topics=topics,
        difficulties=difficulties,
        question_types=question_types,
        count=count,
        shuffle=shuffle,
        exclude_ids=exclude_ids,
        skip=skip,
        limit=limit,
        search_query=search_query,
        is_active=is_active,
    )


def count_questions(
    field_category: Optional[Union[str, List[str]]] = None,
    specific_field: Optional[Union[str, List[str]]] = None,
    subjects: Optional[Union[str, List[str]]] = None,
    topics: Optional[Union[str, List[str]]] = None,
    difficulties: Optional[Union[str, List[str]]] = None,
    question_types: Optional[Union[str, List[str]]] = None,
    is_active: Optional[bool] = True,
    search_query: Optional[str] = None,
) -> int:
    """Counts matching active questions in Real MongoDB without loading payloads."""
    return count_matching_questions(
        field_category=field_category,
        specific_field=specific_field,
        subjects=subjects,
        topics=topics,
        difficulties=difficulties,
        question_types=question_types,
        is_active=is_active,
        search_query=search_query,
    )


def has_fresh_current_affairs(
    specific_field: Optional[str],
    max_age_days: int = 14,
) -> bool:
    """
    Checks whether Real MongoDB already holds active Current Affairs Questions fetched
    within `max_age_days` for the selected career field (never deletes older records).
    """
    col = get_questions_collection()
    if col is None or not specific_field:
        return False
    cutoff = datetime.now(timezone.utc) - timedelta(days=max_age_days)
    try:
        count = col.count_documents({
            "specific_field": specific_field,
            "question_type": "Current Affairs Questions",
            "is_active": True,
            "$or": [
                {"fetched_at": {"$gte": cutoff}},
                {"created_at": {"$gte": cutoff}},
            ],
        })
        return count > 0
    except PyMongoError:
        return False


def save_fetched_questions(validated_questions: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Persists validated online questions into Real MongoDB using duplicate-safe upsert operations.
    - Deduplicates using normalized SHA-256 fingerprint and normalized text matching.
    - Preserves existing curated answers/explanations on collision while refreshing provenance metadata.
    - Stores native BSON UTC datetime objects for fetched_at, created_at, and updated_at.
    """
    col = get_questions_collection()
    if col is None:
        return {
            "success": False,
            "inserted": 0,
            "skipped_duplicates": 0,
            "updated_metadata": 0,
            "inserted_ids": [],
            "errors": ["Real MongoDB connection unavailable."],
        }

    now = datetime.now(timezone.utc)
    inserted = 0
    skipped_duplicates = 0
    updated_metadata = 0
    inserted_ids: List[str] = []
    errors: List[str] = []

    # Fast batch pre-check for fingerprints to avoid unnecessary per-item lookups
    batch_fps = [
        (r.get("fingerprint") or compute_question_fingerprint(str(r.get("question") or r.get("question_text") or "").strip()))
        for r in validated_questions
        if str(r.get("question") or r.get("question_text") or "").strip()
    ]
    existing_fp_set = set()
    if batch_fps:
        try:
            existing_fp_set = {
                d["fingerprint"]
                for d in col.find({"fingerprint": {"$in": batch_fps}}, {"fingerprint": 1})
                if d.get("fingerprint")
            }
        except PyMongoError:
            existing_fp_set = set()

    subject_tokens_cache: Dict[tuple, List[set]] = {}

    for raw in validated_questions:
        q_text = str(raw.get("question") or raw.get("question_text") or "").strip()
        if not q_text:
            continue

        fingerprint = raw.get("fingerprint") or compute_question_fingerprint(q_text)
        specific_field = raw.get("specific_field")
        field_category = raw.get("field_category") or (get_category_for_field(specific_field) if specific_field else "Technical and IT")
        candidate_qid = (raw.get("question_id") or "").strip() or _make_online_question_id(specific_field, fingerprint)

        existing = None
        if fingerprint in existing_fp_set:
            existing = col.find_one({"fingerprint": fingerprint}, {"_id": 1, "question_id": 1, "fingerprint": 1, "source_url": 1, "source_name": 1})
        else:
            try:
                existing = col.find_one({"question_id": candidate_qid}, {"_id": 1, "question_id": 1, "fingerprint": 1, "source_url": 1, "source_name": 1})
            except PyMongoError as e:
                errors.append(f"Lookup error for '{candidate_qid}': {e}")
                continue

        if existing:
            skipped_duplicates += 1
            meta_updates: Dict[str, Any] = {
                "fetched_at": now,
                "updated_at": now,
            }
            if not existing.get("fingerprint"):
                meta_updates["fingerprint"] = fingerprint
            if raw.get("source_url") and not existing.get("source_url"):
                meta_updates["source_url"] = raw["source_url"]
            if raw.get("source_name") and not existing.get("source_name"):
                meta_updates["source_name"] = raw["source_name"]

            try:
                col.update_one({"_id": existing["_id"]}, {"$set": meta_updates})
                updated_metadata += 1
            except PyMongoError as e:
                errors.append(f"Metadata refresh error for '{existing.get('question_id')}': {e}")
            continue

        is_verified = bool(raw.get("verified", False))
        raw_status = raw.get("verification_status")
        if raw_status in ("Approved", "approved"):
            verification_status = "Approved"
            is_verified = True
        elif raw_status in ("Rejected", "rejected"):
            verification_status = "Rejected"
            is_verified = False
        elif raw_status in ("Pending", "pending_verification"):
            verification_status = "Pending"
            is_verified = False
        else:
            verification_status = "Approved" if is_verified else "Pending"

        expected_ans = raw.get("expected_answer")
        sample_ans = raw.get("sample_answer")
        canon_ans = raw.get("correct_answer")
        norm_qtype = str(raw.get("question_type", "Conceptual Questions"))
        is_mcq = norm_qtype in ("Multiple Choice Questions (MCQ)", "MCQ")

        if is_mcq:
            canon_val = str(canon_ans or "").strip() if is_verified else ""
        else:
            # Subjective questions: preserve None for correct_answer and None for options
            canon_val = None
            if not is_verified:
                expected_ans = None
                sample_ans = None

        fetched_ts = raw.get("fetched_at") or raw.get("collected_at")
        if not isinstance(fetched_ts, datetime):
            fetched_ts = now

        # Cached in-DB similarity check against active questions in the same field/subject
        subj_key = (specific_field, str(raw.get("subject", "General")).strip())
        if subj_key not in subject_tokens_cache:
            try:
                existing_field_texts = [
                    d.get("question", "")
                    for d in col.find(
                        {"specific_field": subj_key[0], "subject": subj_key[1]},
                        {"question": 1},
                    ).limit(200)
                ]
                subject_tokens_cache[subj_key] = [
                    set(normalize_question_text(et).split())
                    for et in existing_field_texts
                    if et
                ]
            except PyMongoError:
                subject_tokens_cache[subj_key] = []

        toks_new = set(normalize_question_text(q_text).split())
        sim_dup = False
        if toks_new:
            for toks_old in subject_tokens_cache[subj_key]:
                if toks_old and (len(toks_new & toks_old) / len(toks_new | toks_old)) >= SIMILARITY_DUPLICATE_THRESHOLD:
                    sim_dup = True
                    break
        if sim_dup:
            skipped_duplicates += 1
            continue

        doc = {
            "question_id": candidate_qid,
            "field_category": field_category,
            "specific_field": specific_field,
            "subject": str(raw.get("subject", "General")).strip(),
            "topic": str(raw.get("topic", "Core Concepts")).strip(),
            "subtopic": raw.get("subtopic") or raw.get("topic"),
            "difficulty": normalize_difficulty(raw.get("difficulty")),
            "question_type": normalize_question_type(raw.get("question_type")),
            "target_role": raw.get("target_role") or specific_field,
            "question": q_text,
            "question_text": q_text,
            "options": raw.get("options") if is_mcq else None,
            "correct_answer": canon_val,
            "expected_answer": expected_ans,
            "sample_answer": sample_ans,
            "answer": canon_val or expected_ans or "",
            "explanation": str(raw.get("explanation") or "").strip() or None,
            "sample_code": raw.get("sample_code"),
            "expected_output": raw.get("expected_output"),
            "tags": raw.get("tags") or [],
            "marks": raw.get("marks", 1 if raw.get("options") else 5),
            "estimated_time": raw.get("estimated_time", 5),
            "source_name": raw.get("source_name"),
            "source_url": raw.get("source_url"),
            "source_type": raw.get("source_type", "Online"),
            "is_ai_generated": bool(raw.get("is_ai_generated", False)),
            "is_original_pyq": bool(raw.get("is_original_pyq", False)),
            "source_date": raw.get("source_date") or raw.get("source_published_date"),
            "source_published_date": raw.get("source_published_date") or raw.get("source_date"),
            "fingerprint": fingerprint,
            "content_fingerprint": fingerprint,
            "classification_confidence": raw.get("classification_confidence"),
            "verified": is_verified,
            "verification_status": verification_status,
            "fetched_at": fetched_ts,
            "collected_at": fetched_ts,
            "last_verified_at": now if is_verified else None,
            "is_active": bool(raw.get("is_active", True)),
            "created_at": now,
            "updated_at": now,
        }

        try:
            res = col.update_one(
                {"fingerprint": fingerprint},
                {"$setOnInsert": doc},
                upsert=True,
            )
            if res.upserted_id is not None:
                inserted += 1
                inserted_ids.append(candidate_qid)
                existing_fp_set.add(fingerprint)
                if toks_new:
                    subject_tokens_cache[subj_key].append(toks_new)
            else:
                skipped_duplicates += 1
        except DuplicateKeyError:
            skipped_duplicates += 1
        except PyMongoError as e:
            errors.append(f"Insert error for '{candidate_qid}': {e}")

    return {
        "success": len(errors) == 0,
        "inserted": inserted,
        "skipped_duplicates": skipped_duplicates,
        "duplicates_skipped": skipped_duplicates,
        "updated_metadata": updated_metadata,
        "inserted_ids": inserted_ids,
        "errors": errors,
    }


def get_pending_verification_questions(
    field_category: Optional[str] = None,
    specific_field: Optional[str] = None,
    verification_status: str = "Pending",
    skip: int = 0,
    limit: int = 25,
) -> List[Dict[str, Any]]:
    """Retrieves online-fetched questions matching the specified verification state for Admin review."""
    col = get_questions_collection()
    if col is None:
        return []

    query: Dict[str, Any] = {}
    if verification_status in ("Pending", "pending_verification"):
        query["$or"] = [
            {"verification_status": {"$in": ["Pending", "pending_verification"]}},
            {"source_type": "Online", "verified": False, "verification_status": {"$nin": ["Rejected", "rejected"]}},
        ]
    elif verification_status in ("Approved", "approved"):
        query["verification_status"] = {"$in": ["Approved", "approved"]}
    elif verification_status in ("Rejected", "rejected"):
        query["verification_status"] = {"$in": ["Rejected", "rejected"]}
    elif verification_status and verification_status != "All":
        query["verification_status"] = verification_status

    if field_category and field_category != "All Categories":
        query["field_category"] = field_category
    if specific_field and specific_field != "All Fields":
        query["specific_field"] = specific_field

    try:
        return list(col.find(query).sort("fetched_at", -1).skip(skip).limit(limit))
    except PyMongoError as e:
        logger.error(f"Error loading pending verification queue: {e}")
        return []


def _record_question_review_audit(
    question_id: str,
    action: str,
    reviewer_email: str = "admin@interviewprep.com",
    notes: str = "",
    updated_values: Optional[Dict[str, Any]] = None,
):
    """Logs admin approval/rejection decisions permanently in MongoDB `question_reviews`."""
    rev_col = get_reviews_collection()
    if rev_col is None:
        return
    try:
        rev_col.insert_one({
            "question_id": question_id,
            "action": action,
            "reviewer_email": reviewer_email,
            "notes": notes,
            "updated_fields": list((updated_values or {}).keys()),
            "reviewed_at": datetime.now(timezone.utc),
        })
    except PyMongoError:
        pass


def approve_question(
    question_id: str,
    updates: Optional[Dict[str, Any]] = None,
    reviewer_email: str = "admin@interviewprep.com",
) -> Tuple[bool, str]:
    """Approves an online-fetched question, persists edits, and writes an audit record to `question_reviews`."""
    col = get_questions_collection()
    if col is None:
        return False, "Real MongoDB connection unavailable."

    now = datetime.now(timezone.utc)
    payload: Dict[str, Any] = {
        "verified": True,
        "verification_status": "Approved",
        "is_active": True,
        "last_verified_at": now,
        "updated_at": now,
    }
    if updates:
        for k, v in updates.items():
            if v is not None:
                payload[k] = v
        if "expected_answer" in payload and not payload.get("correct_answer"):
            payload["correct_answer"] = payload["expected_answer"]
            payload["answer"] = payload["expected_answer"]
        elif "correct_answer" in payload:
            payload["answer"] = payload["correct_answer"]
            payload.setdefault("expected_answer", payload["correct_answer"])

    try:
        res = col.update_one({"question_id": question_id}, {"$set": payload})
        if res.matched_count == 0:
            return False, f"Question '{question_id}' not found."
        _record_question_review_audit(question_id, "Approved", reviewer_email=reviewer_email, updated_values=updates)
        return True, f"Question '{question_id}' approved and published!"
    except PyMongoError as e:
        return False, f"Database error approving question: {e}"


def reject_question(
    question_id: str,
    reason: str = "",
    reviewer_email: str = "admin@interviewprep.com",
) -> Tuple[bool, str]:
    """Rejects and deactivates an unsuitable fetched question and logs the audit decision in `question_reviews`."""
    col = get_questions_collection()
    if col is None:
        return False, "Real MongoDB connection unavailable."

    now = datetime.now(timezone.utc)
    updates: Dict[str, Any] = {
        "verified": False,
        "verification_status": "Rejected",
        "is_active": False,
        "updated_at": now,
    }
    if reason and reason.strip():
        updates["rejection_reason"] = reason.strip()

    try:
        res = col.update_one({"question_id": question_id}, {"$set": updates})
        if res.matched_count == 0:
            return False, f"Question '{question_id}' not found."
        _record_question_review_audit(question_id, "Rejected", reviewer_email=reviewer_email, notes=reason)
        return True, f"Question '{question_id}' rejected and deactivated."
    except PyMongoError as e:
        return False, f"Database error rejecting question: {e}"


def get_extended_question_stats() -> Dict[str, Any]:
    """
    Returns multi-domain question bank statistics extended with:
    - online_fetched_count, pending_verification_count, approved_count, rejected_count
    - source_breakdown, last_collection_date, active_jobs_count, failed_jobs_count
    """
    base = get_question_bank_statistics()
    col = get_questions_collection()
    if col is None:
        base.update({
            "online_fetched_count": 0,
            "pending_verification_count": 0,
            "approved_count": 0,
            "rejected_count": 0,
            "source_breakdown": {},
            "last_collection_date": None,
            "active_jobs_count": 0,
            "failed_jobs_count": 0,
        })
        return base

    try:
        online_count = col.count_documents({"source_type": "Online"})
        pending_count = col.count_documents({
            "$or": [
                {"verification_status": {"$in": ["Pending", "pending_verification"]}},
                {"source_type": "Online", "verified": False, "verification_status": {"$nin": ["Rejected", "rejected"]}},
            ]
        })
        rejected_count = col.count_documents({"verification_status": {"$in": ["Rejected", "rejected"]}})
        approved_count = col.count_documents({
            "is_active": True,
            "verification_status": {"$nin": ["Pending", "pending_verification", "Rejected", "rejected"]},
            "$or": [
                {"verified": True},
                {"source_type": {"$ne": "Online"}},
            ],
        })

        source_pipeline = [
            {"$group": {"_id": {"$ifNull": ["$source_name", "Curated Repository"]}, "count": {"$sum": 1}}},
            {"$sort": {"count": -1}},
        ]
        source_breakdown = {r["_id"]: r["count"] for r in col.aggregate(source_pipeline)}

        latest_online = col.find_one({"source_type": "Online"}, sort=[("fetched_at", -1)], projection={"fetched_at": 1, "collected_at": 1})
        last_coll_date = (latest_online.get("collected_at") or latest_online.get("fetched_at")) if latest_online else None

        jobs_col = get_ingestion_jobs_collection()
        active_jobs = jobs_col.count_documents({"status": "running"}) if jobs_col is not None else 0
        failed_jobs = jobs_col.count_documents({"status": {"$in": ["failed", "partial"]}}) if jobs_col is not None else 0
        dup_agg = list(jobs_col.aggregate([{"$group": {"_id": None, "total_dups": {"$sum": "$duplicates_skipped"}}}])) if jobs_col is not None else []
        total_dups_skipped = int(dup_agg[0]["total_dups"]) if dup_agg else 0
        last_completed_job = jobs_col.find_one({"status": {"$in": ["completed", "partial"]}}, sort=[("updated_at", -1)], projection={"completed_at": 1, "updated_at": 1}) if jobs_col is not None else None
        last_seeding_date = (last_completed_job.get("completed_at") or last_completed_job.get("updated_at")) if last_completed_job else last_coll_date

        mcq_filter = {"question_type": {"$in": ["Multiple Choice Questions (MCQ)", "MCQ"]}}
        total_mcqs = col.count_documents(mcq_filter)
        total_subjective = col.count_documents({"question_type": {"$nin": ["Multiple Choice Questions (MCQ)", "MCQ"]}})
        ai_generated_count = col.count_documents({
            "is_active": True,
            "$or": [
                {"is_ai_generated": True},
                {"source_type": "AI_Generated_Practice"},
                {"source_name": {"$regex": "Wikipedia|Wikiversity|Wikibooks", "$options": "i"}},
            ],
        })

        topic_pipeline = [
            {"$match": {"is_active": True}},
            {"$group": {"_id": "$topic", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}},
            {"$limit": 40},
        ]
        topic_breakdown = {r["_id"]: r["count"] for r in col.aggregate(topic_pipeline) if r.get("_id")}

        format_pipeline = [
            {"$match": {"is_active": True}},
            {"$group": {"_id": "$question_type", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}},
        ]
        format_breakdown = {r["_id"]: r["count"] for r in col.aggregate(format_pipeline) if r.get("_id")}

        base.update({
            "total_mcqs": total_mcqs,
            "total_subjective": total_subjective,
            "ai_generated_count": ai_generated_count,
            "online_fetched_count": online_count,
            "pending_verification_count": pending_count,
            "approved_count": approved_count,
            "rejected_count": rejected_count,
            "total_duplicates_skipped": total_dups_skipped,
            "source_breakdown": source_breakdown,
            "topic_breakdown": topic_breakdown,
            "format_breakdown": format_breakdown,
            "last_collection_date": last_coll_date,
            "last_seeding_date": last_seeding_date,
            "active_jobs_count": active_jobs,
            "failed_jobs_count": failed_jobs,
        })
        return base
    except PyMongoError as e:
        logger.error(f"Error computing extended stats: {e}")
        base.update({
            "online_fetched_count": 0,
            "pending_verification_count": 0,
            "approved_count": 0,
            "rejected_count": 0,
            "source_breakdown": {},
            "last_collection_date": None,
            "active_jobs_count": 0,
            "failed_jobs_count": 0,
        })
        return base


def export_question_bank(
    field_category: Optional[str] = None,
    specific_field: Optional[str] = None,
    verification_status: Optional[str] = None,
    limit: int = 2000,
) -> List[Dict[str, Any]]:
    """Exports active Real MongoDB questions cleanly (serialized without ObjectIds)."""
    from database.collections import serialize_doc
    col = get_questions_collection()
    if col is None:
        return []
    query = build_filter_query(
        field_category=field_category,
        specific_field=specific_field,
        is_active=True,
    )
    if verification_status == "Approved":
        query["verification_status"] = {"$in": ["Approved", "approved", None]}
    elif verification_status == "Pending":
        query["verification_status"] = {"$in": ["Pending", "pending_verification"]}

    try:
        docs = list(col.find(query).sort("created_at", -1).limit(limit))
        return [serialize_doc(d) for d in docs]
    except PyMongoError:
        return []
