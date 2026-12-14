"""
Standalone Bulk Online Question Collection & Real MongoDB Seeding Script.
Collects BOTH Objective (4-option A/B/C/D MCQ) and Subjective (Descriptive) interview
questions from permitted public online sources across all career fields, validates them,
deduplicates via normalized SHA-256 fingerprints & similarity checks, and stores them
permanently in Real MongoDB.

Usage:
    python scripts/seed_question_bank.py --bulk --max-targets 24 --batch-size 8
    python scripts/seed_question_bank.py --field "UPSC Civil Services (IAS, IPS, IFS, etc.)" --question-format both
    python scripts/seed_question_bank.py --category "Engineering" --target-per-field 500
    python scripts/seed_question_bank.py --resume JOB-20261214150000-ABCDEF
"""
import argparse
import json
import sys
from pathlib import Path

# Ensure project root is on sys.path when executed directly as python scripts/seed_question_bank.py
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from database.connection import check_connection
from database.question_repository import get_extended_question_stats
from services.ingestion_pipeline import run_ingestion_job, resume_ingestion_job


def main():
    parser = argparse.ArgumentParser(
        description="Bulk seed Real MongoDB with both Objective (MCQ) and Subjective interview questions."
    )
    parser.add_argument("--bulk", action="store_true", help="Collect across all 8 career categories")
    parser.add_argument("--category", type=str, default=None, help="Target a specific career category")
    parser.add_argument("--field", type=str, default=None, help="Target a specific career field")
    parser.add_argument("--subject", type=str, default=None, help="Target a specific subject")
    parser.add_argument("--difficulty", type=str, default=None, help="Beginner, Intermediate, or Advanced")
    parser.add_argument(
        "--question-format",
        choices=["both", "mcq", "subjective"],
        default="both",
        help="Collect objective (4-option MCQ), subjective descriptive, or both",
    )
    parser.add_argument("--batch-size", type=int, default=8, help="Questions to fetch per target batch")
    parser.add_argument("--max-targets", type=int, default=24, help="Maximum checkpoint targets for this run")
    parser.add_argument(
        "--target-per-field",
        type=int,
        default=None,
        help="Optional target ceiling used to scale checkpoints safely across permitted sources",
    )
    parser.add_argument("--delay", type=float, default=0.35, help="Polite delay (seconds) between targets")
    parser.add_argument("--resume", type=str, default=None, help="Resume an interrupted/partial job ID")
    args = parser.parse_args()

    ok_conn, _, conn_msg = check_connection()
    if not ok_conn:
        print(f"[ERROR] Real MongoDB connection failed: {conn_msg}")
        sys.exit(1)

    if args.resume:
        print(f"Resuming interrupted seeding job: {args.resume}...")
        res = resume_ingestion_job(args.resume, batch_size=args.batch_size, request_delay=args.delay)
    else:
        if args.field:
            mode = "By Field"
        elif args.category:
            mode = "By Category"
        elif args.subject:
            mode = "By Subject"
        else:
            mode = "Bulk (All Categories)"

        max_targets = args.max_targets
        if args.target_per_field and args.target_per_field > 0:
            max_targets = max(max_targets, min(120, max(12, args.target_per_field // max(1, args.batch_size))))

        print(
            f"Starting Real MongoDB bulk seeding | mode={mode} | format={args.question_format} | "
            f"max_targets={max_targets} | batch_size={args.batch_size}"
        )
        res = run_ingestion_job(
            mode=mode,
            field_category=args.category,
            specific_field=args.field,
            subject=args.subject,
            difficulty=args.difficulty,
            batch_size=args.batch_size,
            max_targets=max_targets,
            request_delay=args.delay,
            triggered_by="scripts/seed_question_bank.py",
            question_format=args.question_format,
        )

    stats = get_extended_question_stats()
    summary = {
        "job_id": res.get("job_id"),
        "job_status": res.get("status"),
        "processed_targets": res.get("processed_targets"),
        "total_targets": res.get("total_targets"),
        "collected_raw": res.get("collected_count"),
        "inserted_new": res.get("saved_count"),
        "duplicates_skipped": res.get("duplicates_skipped"),
        "rejected_validation": res.get("rejected_count"),
        "mongodb_totals": {
            "total_questions": stats.get("total_questions"),
            "total_mcqs": stats.get("total_mcqs"),
            "total_subjective": stats.get("total_subjective"),
            "approved": stats.get("approved_count"),
            "pending": stats.get("pending_verification_count"),
            "source_breakdown": stats.get("source_breakdown"),
        },
    }
    print(json.dumps(summary, indent=2, default=str))


if __name__ == "__main__":
    main()
