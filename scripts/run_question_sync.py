"""
scripts/run_question_sync.py
----------------------------
Standalone CLI runner for periodic & incremental question synchronization
against Real MongoDB. Never depends on Streamlit.

Usage examples (Windows PowerShell):
    .\\venv\\Scripts\\python.exe scripts/run_question_sync.py --once
    .\\venv\\Scripts\\python.exe scripts/run_question_sync.py --probe-only
    .\\venv\\Scripts\\python.exe scripts/run_question_sync.py --retry-failed
    .\\venv\\Scripts\\python.exe scripts/run_question_sync.py --daemon --interval-hours 24
"""

from __future__ import annotations

import argparse
import logging
import os
import sys

# Ensure workspace root is importable when invoked as `python scripts/run_question_sync.py`
ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from services.sync_scheduler import (
    DEFAULT_SYNC_INTERVAL_HOURS,
    run_incremental_sync,
    run_sync_daemon,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("run_question_sync")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="AI INTERVIEW PREPARATION SYSTEM — Real MongoDB Online Question Sync"
    )
    parser.add_argument("--once", action="store_true", help="Run a single incremental sync cycle and exit")
    parser.add_argument("--daemon", action="store_true", help="Run continuously on interval schedule")
    parser.add_argument("--interval-hours", type=int, default=DEFAULT_SYNC_INTERVAL_HOURS)
    parser.add_argument("--retry-failed", action="store_true", help="Retry only sources with failed/untested connections")
    parser.add_argument("--probe-only", action="store_true", help="Check live HTTP/robots/TLS status of every registered source")
    parser.add_argument("--source-id", type=str, default=None, help="Target a specific source_id from registry")
    parser.add_argument("--limit", type=int, default=12, help="Max items per source connector per sync")
    parser.add_argument("--with-pipeline", action="store_true", help="Also run multi-domain curriculum ingestion targets")
    parser.add_argument("--expand", action="store_true", help="Run full-scale online + GATE PYQ expansion across core subjects & fields")
    args = parser.parse_args()

    if args.expand:
        from services.question_collector import run_comprehensive_online_expansion

        logger.info("Starting comprehensive multi-source expansion into Real MongoDB...")
        exp_res = run_comprehensive_online_expansion()
        logger.info(
            f"Expansion complete: practice_inserted={exp_res['total_inserted']}, "
            f"duplicates_skipped={exp_res['total_duplicates']}, rejected={exp_res['total_rejected']}, "
            f"pyq_inserted={exp_res['pyq_inserted']}, pyq_duplicates={exp_res['pyq_duplicates']}"
        )
        for subj, cnt in sorted(exp_res.get("subject_inserts", {}).items()):
            logger.info(f"  + {subj}: {cnt} new questions stored")
        for err in exp_res.get("errors", []):
            logger.warning(f"  ! {err}")
        return 0

    source_list = [args.source_id] if args.source_id else None

    if args.daemon:
        run_sync_daemon(
            interval_hours=args.interval_hours,
            source_ids=source_list,
            retry_failed=args.retry_failed,
            per_source_limit=args.limit,
            include_pipeline_targets=args.with_pipeline,
            triggered_by="daemon_sync",
        )
        return 0

    res = run_incremental_sync(
        source_ids=source_list,
        retry_failed=args.retry_failed,
        probe_only=args.probe_only,
        per_source_limit=args.limit,
        include_pipeline_targets=args.with_pipeline,
        triggered_by="cli_sync",
    )

    if not res.get("success"):
        logger.error(f"Sync did not complete: {res.get('error')}")
        return 1

    if args.probe_only:
        for s in res.get("probed", []):
            logger.info(
                f"[{s.get('source_id')}] status={s.get('connection_status')} | "
                f"method={s.get('access_method')} | http={s.get('http_status')} | "
                f"err={s.get('error_message') or 'none'}"
            )
    else:
        src_res = res.get("source_results") or {}
        totals = src_res.get("totals") or {}
        logger.info(
            f"Sync completed (job_id={res.get('job_id')}): "
            f"sources={totals.get('sources_processed', 0)}, connected={totals.get('connected', 0)}, "
            f"manual/failed={totals.get('failed_or_manual', 0)}, inserted={res.get('inserted', 0)}, "
            f"duplicates_skipped={res.get('duplicates_skipped', 0)}"
        )
        for item in src_res.get("sources") or []:
            logger.info(
                f"  - {item['source_id']}: {item['connection_status']} | "
                f"collected={item.get('collected', 0)}, inserted={item.get('inserted', 0)}, "
                f"dups={item.get('duplicates_skipped', 0)}"
                + (f" | note={item['error_message']}" if item.get("error_message") else "")
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
