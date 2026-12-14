"""
Scheduled Multi-Domain Question Bank Collection Runner.
Can be executed once via cron/Windows Task Scheduler (--once) or as a continuous
interval scheduler (--daemon) using INGESTION_SCHEDULE_INTERVAL_HOURS from .env.

Example usage:
    python -m services.scheduled_collector --once --max-targets 12
    python -m services.scheduled_collector --daemon --interval-hours 24
"""
import argparse
import logging
import time

from config.settings import INGESTION_BATCH_SIZE, INGESTION_SCHEDULE_INTERVAL_HOURS
from database.connection import check_connection
from services.ingestion_pipeline import run_ingestion_job

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


def run_scheduled_cycle(
    batch_size: int = INGESTION_BATCH_SIZE,
    max_targets: int = 12,
    field_category: str = None,
) -> dict:
    """Executes one complete automated ingestion cycle into Real MongoDB."""
    ok, _, conn_msg = check_connection()
    if not ok:
        logger.error(f"Scheduled collector aborted — MongoDB offline: {conn_msg}")
        return {"success": False, "error": conn_msg}

    mode = "By Category" if field_category else "Bulk (All Categories)"
    res = run_ingestion_job(
        mode=mode,
        field_category=field_category,
        batch_size=batch_size,
        max_targets=max_targets,
        triggered_by="scheduled_collector",
    )
    logger.info(
        f"Scheduled collection finished ({res.get('status')}): "
        f"collected={res.get('collected_count', 0)}, saved={res.get('saved_count', 0)}, "
        f"duplicates={res.get('duplicates_skipped', 0)}, rejected={res.get('rejected_count', 0)}"
    )
    return res


def main():
    parser = argparse.ArgumentParser(description="Automated Multi-Domain Interview Question Ingestion Scheduler")
    parser.add_argument("--once", action="store_true", help="Run a single batch collection cycle and exit")
    parser.add_argument("--daemon", action="store_true", help="Run continuously on interval schedule")
    parser.add_argument("--batch-size", type=int, default=INGESTION_BATCH_SIZE)
    parser.add_argument("--max-targets", type=int, default=12)
    parser.add_argument("--interval-hours", type=int, default=INGESTION_SCHEDULE_INTERVAL_HOURS)
    parser.add_argument("--category", type=str, default=None)
    args = parser.parse_args()

    if args.daemon:
        interval_sec = max(60, args.interval_hours * 3600)
        logger.info(f"Starting scheduled ingestion daemon (interval: {args.interval_hours}h)...")
        while True:
            run_scheduled_cycle(batch_size=args.batch_size, max_targets=args.max_targets, field_category=args.category)
            time.sleep(interval_sec)
    else:
        run_scheduled_cycle(batch_size=args.batch_size, max_targets=args.max_targets, field_category=args.category)


if __name__ == "__main__":
    main()
