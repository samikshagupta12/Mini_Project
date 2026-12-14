"""
services/sync_scheduler.py
--------------------------
Periodic & incremental synchronization scheduler across registered online
sources with duplicate-job lock prevention, retry for failed connections,
checkpoint logging in `ingestion_jobs`, and background-safe execution.
"""

from __future__ import annotations

import logging
import os
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from pymongo.errors import PyMongoError

from database.collections import get_database, get_ingestion_jobs_collection, init_db_indexes
from database.connection import check_connection
from question_sources.registry import probe_all_sources, sync_registry_to_mongodb
from services.ingestion_pipeline import resume_ingestion_job, run_ingestion_job
from services.question_collector import collect_from_sources

logger = logging.getLogger(__name__)

STALE_LOCK_MINUTES = int(os.getenv("QUESTION_SYNC_LOCK_MINUTES", "30"))
DEFAULT_SYNC_INTERVAL_HOURS = int(os.getenv("INGESTION_SCHEDULE_INTERVAL_HOURS", "24"))


def _acquire_sync_lock(job_id: str, mode: str, triggered_by: str) -> Optional[str]:
    """Ensure only one question sync job runs at a time (prevents duplicate jobs).

    Returns None if acquired cleanly, otherwise returns the conflicting active job_id.
    """
    jobs_col = get_ingestion_jobs_collection()
    if jobs_col is None:
        return None
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(minutes=STALE_LOCK_MINUTES)

    # Mark stale crashed locks cleanly so interrupted syncs can recover
    try:
        jobs_col.update_many(
            {"job_type": "source_sync", "status": "running", "updated_at": {"$lt": cutoff}},
            {"$set": {"status": "interrupted_stale", "updated_at": now}},
        )
        active = jobs_col.find_one({"job_type": "source_sync", "status": "running"})
        if active:
            return str(active.get("job_id"))

        jobs_col.insert_one(
            {
                "job_id": job_id,
                "job_type": "source_sync",
                "mode": mode,
                "triggered_by": triggered_by,
                "status": "running",
                "started_at": now,
                "updated_at": now,
                "completed_at": None,
                "inserted_count": 0,
                "duplicates_skipped": 0,
                "sources_checked": 0,
                "error_message": "",
            }
        )
    except PyMongoError as exc:
        logger.warning(f"Sync lock acquisition warning: {exc}")
    return None


def _finalize_sync_lock(
    job_id: str,
    *,
    status: str,
    inserted_count: int = 0,
    duplicates_skipped: int = 0,
    sources_checked: int = 0,
    details: Optional[Dict[str, Any]] = None,
    error_message: str = "",
) -> None:
    jobs_col = get_ingestion_jobs_collection()
    if jobs_col is None:
        return
    now = datetime.now(timezone.utc)
    try:
        jobs_col.update_one(
            {"job_id": job_id},
            {
                "$set": {
                    "status": status,
                    "completed_at": now,
                    "updated_at": now,
                    "inserted_count": int(inserted_count),
                    "duplicates_skipped": int(duplicates_skipped),
                    "sources_checked": int(sources_checked),
                    "details": details or {},
                    "error_message": error_message,
                }
            },
        )
    except PyMongoError as exc:
        logger.warning(f"Failed updating sync job '{job_id}': {exc}")


def run_incremental_sync(
    *,
    source_ids: Optional[List[str]] = None,
    retry_failed: bool = False,
    probe_only: bool = False,
    per_source_limit: int = 12,
    include_pipeline_targets: bool = False,
    max_pipeline_targets: int = 6,
    triggered_by: str = "cli_sync",
) -> Dict[str, Any]:
    """Execute one incremental online source sync cycle into Real MongoDB."""
    ok, _, conn_msg = check_connection()
    if not ok:
        return {"success": False, "error": f"MongoDB offline: {conn_msg}"}

    db = get_database()
    if db is not None:
        init_db_indexes(db)
    sync_registry_to_mongodb(probe=False)

    job_id = f"sync_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
    mode = "retry_failed" if retry_failed else ("probe_only" if probe_only else "incremental_sync")
    conflict_id = _acquire_sync_lock(job_id, mode, triggered_by)
    if conflict_id:
        return {
            "success": False,
            "skipped": True,
            "error": f"Another sync job ({conflict_id}) is already running.",
        }

    try:
        if probe_only:
            probed = probe_all_sources(source_ids=source_ids)
            _finalize_sync_lock(
                job_id,
                status="completed",
                sources_checked=len(probed),
                details={"probed_sources": len(probed)},
            )
            return {
                "success": True,
                "job_id": job_id,
                "mode": mode,
                "probed": probed,
                "inserted": 0,
                "duplicates_skipped": 0,
            }

        # Resume any interrupted batch ingestion job first
        resumed_res = None
        jobs_col = get_ingestion_jobs_collection()
        if jobs_col is not None and not retry_failed:
            interrupted = jobs_col.find_one(
                {"status": {"$in": ["interrupted", "failed"]}, "checkpoint_index": {"$gt": 0}},
                sort=[("updated_at", -1)],
            )
            if interrupted and interrupted.get("job_id"):
                try:
                    resumed_res = resume_ingestion_job(interrupted["job_id"])
                except Exception as exc:
                    logger.warning(f"Resume job failed cleanly: {exc}")

        source_res = collect_from_sources(
            source_ids=source_ids,
            per_source_limit=per_source_limit,
            only_failed=retry_failed,
        )
        totals = source_res.get("totals") or {}
        total_inserted = int(totals.get("inserted", 0))
        total_dups = int(totals.get("duplicates_skipped", 0))

        pipeline_res = None
        if include_pipeline_targets:
            pipeline_res = run_ingestion_job(
                mode="Bulk (All Categories)",
                max_targets=max_pipeline_targets,
                triggered_by=triggered_by,
            )
            total_inserted += int(pipeline_res.get("saved_count", 0))
            total_dups += int(pipeline_res.get("duplicates_skipped", 0))

        _finalize_sync_lock(
            job_id,
            status="completed",
            inserted_count=total_inserted,
            duplicates_skipped=total_dups,
            sources_checked=int(totals.get("sources_processed", 0)),
            details={
                "source_totals": totals,
                "resumed_job": resumed_res.get("job_id") if resumed_res else None,
                "pipeline_job": pipeline_res.get("job_id") if pipeline_res else None,
            },
        )
        return {
            "success": True,
            "job_id": job_id,
            "mode": mode,
            "inserted": total_inserted,
            "duplicates_skipped": total_dups,
            "source_results": source_res,
            "pipeline_result": pipeline_res,
        }
    except Exception as exc:
        logger.exception("Incremental sync error")
        _finalize_sync_lock(job_id, status="failed", error_message=str(exc))
        return {"success": False, "job_id": job_id, "error": str(exc)}


def run_sync_daemon(interval_hours: int = DEFAULT_SYNC_INTERVAL_HOURS, **sync_kwargs: Any) -> None:
    """Blocking periodic loop intended strictly for standalone script execution."""
    sleep_secs = max(300, int(interval_hours) * 3600)
    logger.info(f"Starting question sync scheduler daemon (every {interval_hours}h)...")
    while True:
        res = run_incremental_sync(**sync_kwargs)
        logger.info(
            f"Sync cycle done: success={res.get('success')}, "
            f"inserted={res.get('inserted', 0)}, duplicates={res.get('duplicates_skipped', 0)}"
        )
        time.sleep(sleep_secs)
