"""
Automated, Resumable Multi-Domain Online Question Ingestion Pipeline.
Tracks configured providers in MongoDB `question_sources`, syncs expandable categories
in `question_categories`, and orchestrates checkpointed batch jobs in `ingestion_jobs`
with permanent duplicate-safe storage in `interview_questions`.
"""
from datetime import datetime, timezone
import logging
import time
import uuid
from typing import Dict, Any, List, Optional

from pymongo.errors import PyMongoError

from config.settings import (
    INGESTION_BATCH_SIZE,
    INGESTION_REQUEST_DELAY_SECONDS,
    ONLINE_FETCH_TIMEOUT_SECONDS,
)
from database.collections import (
    get_sources_collection,
    get_ingestion_jobs_collection,
    get_database,
    init_db_indexes,
)
from database.taxonomy import (
    DIFFICULTY_LEVELS,
    get_category_names,
    get_fields_for_category,
    get_subjects_for_field,
    get_topics_for_field_subject,
    get_question_types_for_category,
    sync_categories_collection,
)
from database.question_repository import save_fetched_questions
from services.online_question_fetcher import PROVIDER_CATALOG, fetch_online_questions
from services.question_validator import validate_fetched_batch

logger = logging.getLogger(__name__)


def sync_default_sources() -> int:
    """Idempotently registers default permitted online sources into MongoDB `question_sources`."""
    col = get_sources_collection()
    if col is None:
        return 0
    now = datetime.now(timezone.utc)
    synced = 0
    for prov in PROVIDER_CATALOG:
        try:
            col.update_one(
                {"source_id": prov["source_id"]},
                {
                    "$set": {
                        "name": prov["name"],
                        "display_name": prov["display_name"],
                        "source_type": prov["source_type"],
                        "base_url": prov["base_url"],
                        "domains": prov["domains"],
                        "requires_key": prov["requires_key"],
                        "robots_respected": prov["robots_respected"],
                        "updated_at": now,
                    },
                    "$setOnInsert": {
                        "enabled": prov["enabled"],
                        "total_collected": 0,
                        "last_run": None,
                        "last_status": "Registered",
                        "created_at": now,
                    },
                },
                upsert=True,
            )
            synced += 1
        except PyMongoError as e:
            logger.warning(f"Failed syncing source '{prov['source_id']}': {e}")
    return synced


def get_registered_sources() -> List[Dict[str, Any]]:
    """Lists all registered online question sources from MongoDB `question_sources`."""
    col = get_sources_collection()
    if col is None:
        return list(PROVIDER_CATALOG)
    sync_default_sources()
    try:
        return list(col.find({}).sort("name", 1))
    except PyMongoError:
        return list(PROVIDER_CATALOG)


def build_ingestion_targets(
    mode: str = "Bulk (All Categories)",
    field_category: Optional[str] = None,
    specific_field: Optional[str] = None,
    subject: Optional[str] = None,
    difficulty: Optional[str] = None,
    max_targets: int = 24,
    question_format: str = "both",
) -> List[Dict[str, Any]]:
    """
    Constructs ordered multi-domain checkpoints covering BOTH Objective (MCQ) and
    Subjective descriptive questions depending on `question_format` ('both'|'mcq'|'subjective').
    """
    targets: List[Dict[str, Any]] = []
    diffs = [difficulty] if (difficulty and difficulty in DIFFICULTY_LEVELS) else list(DIFFICULTY_LEVELS)

    def _types_for(cat_name: str) -> List[str]:
        cat_types = get_question_types_for_category(cat_name)
        if question_format == "mcq":
            return ["Multiple Choice Questions (MCQ)"]
        if question_format == "subjective":
            return ["Subjective"] + [qt for qt in cat_types if "mcq" not in qt.lower()][:2]
        return ["Multiple Choice Questions (MCQ)", "Subjective"] + [qt for qt in cat_types if "mcq" not in qt.lower()][:2]

    if mode == "By Field" and specific_field:
        from database.taxonomy import get_category_for_field
        cat = field_category or get_category_for_field(specific_field) or "Technical and IT"
        subjs = [subject] if subject else get_subjects_for_field(cat, specific_field)
        qtypes = _types_for(cat)
        for s in subjs:
            topics = get_topics_for_field_subject(specific_field, s)
            for idx, d in enumerate(diffs):
                targets.append({
                    "category": cat,
                    "field": specific_field,
                    "subject": s,
                    "topic": topics[idx % len(topics)] if topics else s,
                    "difficulty": d,
                    "question_types": qtypes,
                })
    elif mode == "By Category" and field_category:
        fields = get_fields_for_category(field_category, include_expanded=True)
        qtypes = _types_for(field_category)
        for f in fields:
            subjs = get_subjects_for_field(field_category, f)
            for s in subjs[:2]:
                topics = get_topics_for_field_subject(f, s)
                for idx, d in enumerate(diffs):
                    targets.append({
                        "category": field_category,
                        "field": f,
                        "subject": s,
                        "topic": topics[idx % len(topics)] if topics else s,
                        "difficulty": d,
                        "question_types": qtypes,
                    })
    elif mode == "By Subject" and subject:
        cat = field_category or "Technical and IT"
        field = specific_field or (get_fields_for_category(cat, include_expanded=True)[0] if get_fields_for_category(cat, include_expanded=True) else "Software Developer")
        qtypes = _types_for(cat)
        topics = get_topics_for_field_subject(field, subject)
        for idx, t in enumerate(topics[:4]):
            for d in diffs:
                targets.append({
                    "category": cat,
                    "field": field,
                    "subject": subject,
                    "topic": t,
                    "difficulty": d,
                    "question_types": qtypes,
                })
    else:
        for cat in get_category_names():
            fields = get_fields_for_category(cat, include_expanded=True)
            qtypes = _types_for(cat)
            for f in fields[:4]:
                subjs = get_subjects_for_field(cat, f)
                if not subjs:
                    continue
                s = subjs[0]
                topics = get_topics_for_field_subject(f, s)
                for idx, d in enumerate(diffs):
                    targets.append({
                        "category": cat,
                        "field": f,
                        "subject": s,
                        "topic": topics[idx % len(topics)] if topics else s,
                        "difficulty": d,
                        "question_types": qtypes,
                    })

    return targets[:max_targets]


def _execute_job_checkpoints(
    job_id: str,
    targets: List[Dict[str, Any]],
    start_index: int,
    selected_sources: Optional[List[str]],
    batch_size: int,
    request_delay: float,
    timeout: int,
) -> Dict[str, Any]:
    """Core checkpointed executor shared by fresh runs and resumed failed/interrupted jobs."""
    jobs_col = get_ingestion_jobs_collection()
    sources_col = get_sources_collection()
    if jobs_col is None:
        return {"success": False, "error": "Real MongoDB ingestion_jobs collection unavailable."}

    existing_job = jobs_col.find_one({"job_id": job_id}) or {}
    collected_total = int(existing_job.get("collected_count", 0))
    saved_total = int(existing_job.get("saved_count", 0))
    mcq_saved_total = int(existing_job.get("mcq_saved_count", 0))
    subj_saved_total = int(existing_job.get("subjective_saved_count", 0))
    dups_total = int(existing_job.get("duplicates_skipped", 0))
    rejected_total = int(existing_job.get("rejected_count", 0))
    pending_total = int(existing_job.get("pending_count", 0))
    errors_list = list(existing_job.get("errors", []))
    target_failures = 0

    for idx in range(start_index, len(targets)):
        tgt = targets[idx]
        now = datetime.now(timezone.utc)
        try:
            fetch_res = fetch_online_questions(
                field_category=tgt["category"],
                specific_field=tgt["field"],
                subject=tgt["subject"],
                topic=tgt.get("topic"),
                difficulty=tgt["difficulty"],
                question_types=tgt.get("question_types"),
                max_results=batch_size,
                timeout=timeout,
                selected_sources=selected_sources,
            )
            raw_items = fetch_res.get("questions", [])
            collected_total += len(raw_items)

            if fetch_res.get("errors"):
                errors_list.extend(fetch_res["errors"][:2])

            if raw_items:
                val_res = validate_fetched_batch(
                    raw_items,
                    target_category=tgt["category"],
                    target_field=tgt["field"],
                    target_subject=tgt["subject"],
                    target_topic=tgt.get("topic"),
                    target_difficulty=tgt["difficulty"],
                    target_qtype=(tgt.get("question_types") or [None])[0],
                )
                valid_docs = val_res["valid"]
                rejected_total += len(val_res["rejected"])

                if valid_docs:
                    save_res = save_fetched_questions(valid_docs)
                    newly_saved = save_res.get("inserted", 0)
                    saved_total += newly_saved
                    inserted_id_set = set(save_res.get("inserted_ids", []))
                    for vd in valid_docs:
                        if vd.get("question_type") in ("Multiple Choice Questions (MCQ)", "MCQ"):
                            mcq_saved_total += 1
                        else:
                            subj_saved_total += 1
                    dups_total += save_res.get("skipped_duplicates", 0)
                    pending_total += sum(
                        1 for d in valid_docs
                        if d.get("verification_status") in ("Pending", "pending_verification")
                    )

                    # Update source telemetry in question_sources
                    if sources_col is not None and newly_saved > 0:
                        for pname, pstat in fetch_res.get("provider_statuses", {}).items():
                            if pstat == "ok":
                                sources_col.update_one(
                                    {"name": pname},
                                    {"$set": {"last_run": now, "last_status": "ok"}, "$inc": {"total_collected": 1}},
                                )

            # Checkpoint completed target to MongoDB so interruption never loses progress
            jobs_col.update_one(
                {"job_id": job_id},
                {
                    "$set": {
                        "processed_targets": idx + 1,
                        "checkpoint_index": idx + 1,
                        "last_checkpoint_field": f"{tgt['field']} ({tgt['subject']} - {tgt['difficulty']})",
                        "collected_count": collected_total,
                        "saved_count": saved_total,
                        "mcq_saved_count": mcq_saved_total,
                        "subjective_saved_count": subj_saved_total,
                        "duplicates_skipped": dups_total,
                        "rejected_count": rejected_total,
                        "pending_count": pending_total,
                        "errors": errors_list[-20:],
                        "updated_at": now,
                    }
                },
            )
        except Exception as exc:
            target_failures += 1
            err_msg = f"Target {idx + 1} ({tgt['field']}): {exc}"
            errors_list.append(err_msg)
            logger.warning(f"Ingestion checkpoint failure: {err_msg}")
            jobs_col.update_one(
                {"job_id": job_id},
                {
                    "$set": {
                        "status": "partial",
                        "checkpoint_index": idx,
                        "last_checkpoint_field": f"{tgt['field']} (interrupted)",
                        "collected_count": collected_total,
                        "saved_count": saved_total,
                        "duplicates_skipped": dups_total,
                        "rejected_count": rejected_total,
                        "pending_count": pending_total,
                        "errors": errors_list[-20:],
                        "updated_at": datetime.now(timezone.utc),
                    }
                },
            )
            return {
                "success": False,
                "job_id": job_id,
                "status": "partial",
                "processed_targets": idx,
                "total_targets": len(targets),
                "collected_count": collected_total,
                "saved_count": saved_total,
                "duplicates_skipped": dups_total,
                "rejected_count": rejected_total,
                "pending_count": pending_total,
                "errors": errors_list,
            }

        if request_delay > 0 and idx < len(targets) - 1:
            time.sleep(request_delay)

    final_status = "completed" if target_failures == 0 else "partial"
    fin_time = datetime.now(timezone.utc)
    jobs_col.update_one(
        {"job_id": job_id},
        {
            "$set": {
                "status": final_status,
                "completed_at": fin_time,
                "updated_at": fin_time,
            }
        },
    )

    return {
        "success": True,
        "job_id": job_id,
        "status": final_status,
        "processed_targets": len(targets),
        "total_targets": len(targets),
        "collected_count": collected_total,
        "saved_count": saved_total,
        "mcq_saved_count": mcq_saved_total,
        "subjective_saved_count": subj_saved_total,
        "duplicates_skipped": dups_total,
        "rejected_count": rejected_total,
        "pending_count": pending_total,
        "errors": errors_list,
    }


def run_ingestion_job(
    mode: str = "Bulk (All Categories)",
    field_category: Optional[str] = None,
    specific_field: Optional[str] = None,
    subject: Optional[str] = None,
    difficulty: Optional[str] = None,
    selected_sources: Optional[List[str]] = None,
    batch_size: int = INGESTION_BATCH_SIZE,
    max_targets: int = 12,
    request_delay: float = INGESTION_REQUEST_DELAY_SECONDS,
    timeout: int = ONLINE_FETCH_TIMEOUT_SECONDS,
    triggered_by: str = "admin",
    question_format: str = "both",
) -> Dict[str, Any]:
    """Starts a new tracked, checkpointed online question ingestion job in Real MongoDB."""
    db = get_database()
    if db is not None:
        init_db_indexes(db)
    sync_default_sources()
    sync_categories_collection()

    jobs_col = get_ingestion_jobs_collection()
    if jobs_col is None:
        return {"success": False, "error": "Real MongoDB connection unavailable."}

    targets = build_ingestion_targets(
        mode=mode,
        field_category=field_category,
        specific_field=specific_field,
        subject=subject,
        difficulty=difficulty,
        max_targets=max_targets,
        question_format=question_format,
    )
    if not targets:
        return {"success": False, "error": "No valid ingestion targets matched the selection."}

    job_id = f"JOB-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{str(uuid.uuid4())[:6].upper()}"
    now = datetime.now(timezone.utc)

    jobs_col.insert_one({
        "job_id": job_id,
        "mode": mode,
        "target_category": field_category,
        "target_field": specific_field,
        "target_subject": subject,
        "target_difficulty": difficulty,
        "selected_sources": selected_sources or [p["name"] for p in PROVIDER_CATALOG],
        "status": "running",
        "total_targets": len(targets),
        "processed_targets": 0,
        "checkpoint_index": 0,
        "last_checkpoint_field": None,
        "targets": targets,
        "collected_count": 0,
        "saved_count": 0,
        "duplicates_skipped": 0,
        "rejected_count": 0,
        "pending_count": 0,
        "errors": [],
        "triggered_by": triggered_by,
        "started_at": now,
        "completed_at": None,
        "updated_at": now,
    })

    return _execute_job_checkpoints(
        job_id=job_id,
        targets=targets,
        start_index=0,
        selected_sources=selected_sources,
        batch_size=batch_size,
        request_delay=request_delay,
        timeout=timeout,
    )


def resume_ingestion_job(
    job_id: str,
    batch_size: int = INGESTION_BATCH_SIZE,
    request_delay: float = INGESTION_REQUEST_DELAY_SECONDS,
    timeout: int = ONLINE_FETCH_TIMEOUT_SECONDS,
) -> Dict[str, Any]:
    """Resumes an interrupted, partial, or failed ingestion job from its saved checkpoint_index."""
    jobs_col = get_ingestion_jobs_collection()
    if jobs_col is None:
        return {"success": False, "error": "Real MongoDB connection unavailable."}

    job = jobs_col.find_one({"job_id": job_id})
    if not job:
        return {"success": False, "error": f"Job '{job_id}' not found."}

    targets = job.get("targets") or []
    ckpt = int(job.get("checkpoint_index", 0))
    if ckpt >= len(targets):
        jobs_col.update_one(
            {"job_id": job_id},
            {"$set": {"status": "completed", "updated_at": datetime.now(timezone.utc)}},
        )
        return {
            "success": True,
            "job_id": job_id,
            "status": "completed",
            "processed_targets": len(targets),
            "total_targets": len(targets),
            "collected_count": job.get("collected_count", 0),
            "saved_count": job.get("saved_count", 0),
            "duplicates_skipped": job.get("duplicates_skipped", 0),
            "rejected_count": job.get("rejected_count", 0),
            "pending_count": job.get("pending_count", 0),
            "errors": job.get("errors", []),
        }

    jobs_col.update_one(
        {"job_id": job_id},
        {"$set": {"status": "running", "updated_at": datetime.now(timezone.utc)}},
    )

    return _execute_job_checkpoints(
        job_id=job_id,
        targets=targets,
        start_index=ckpt,
        selected_sources=job.get("selected_sources"),
        batch_size=batch_size,
        request_delay=request_delay,
        timeout=timeout,
    )


def get_recent_ingestion_jobs(limit: int = 15) -> List[Dict[str, Any]]:
    """Retrieves recent ingestion job records from MongoDB `ingestion_jobs`."""
    jobs_col = get_ingestion_jobs_collection()
    if jobs_col is None:
        return []
    try:
        return list(jobs_col.find({}, {"targets": 0}).sort("started_at", -1).limit(limit))
    except PyMongoError:
        return []
