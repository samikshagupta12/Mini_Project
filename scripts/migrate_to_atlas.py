"""
Safe, Repeatable Data Migration Utility & CLI for MongoDB Atlas.

Migrates all existing local project data into the active Real MongoDB target
(MongoDB Atlas `ai_interview_system` when configured) without overwriting or
deleting any existing Atlas records and without modifying or deleting any
local JSON files.

Sources migrated (in order):
1. Local MongoDB (`mongodb://localhost:27017` / `ai_interview_system`), if reachable:
   - interview_questions, pyq_questions, students, user_sessions, assessments,
     practice_sessions, learning_roadmaps, readiness_predictions, active_mock_tests,
     question_categories, question_reviews, question_sources, ingestion_jobs,
     pyq_import_jobs, pyq_bookmarks, anonymized_research_data
2. Local JSON store (`data/db_store/*.json`):
   - students.json, user_sessions.json, assessments.json, interview_questions.json
     (normalizing legacy question schema fields while preserving IDs and content)

Usage:
    python scripts/migrate_to_atlas.py
    python scripts/migrate_to_atlas.py --dry-run
    python scripts/migrate_to_atlas.py --source-uri mongodb://localhost:27017
"""
from __future__ import annotations

import argparse
import copy
import json
import logging
import os
import sys
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Set, Tuple

import bson.json_util
from pymongo import MongoClient
from pymongo.database import Database
from pymongo.errors import BulkWriteError, DuplicateKeyError

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from config.settings import MONGODB_DATABASE
from database.question_repository import compute_question_fingerprint
from database.taxonomy import normalize_difficulty, normalize_question_type

logger = logging.getLogger(__name__)

# Canonical topic -> (subject, specific_field) mapping for legacy db_store/interview_questions.json
LEGACY_TOPIC_MAPPING: Dict[str, Tuple[str, str]] = {
    "Python Programming": ("Python", "Python Developer"),
    "Data Structures and Algorithms": ("Data Structures and Algorithms", "Software Developer"),
    "Object-Oriented Programming": ("Object-Oriented Programming", "Software Developer"),
    "Database Management Systems": ("Database Management System", "Database Administrator"),
    "Database Management System": ("Database Management System", "Database Administrator"),
    "SQL and MongoDB": ("SQL", "Database Administrator"),
    "Operating Systems": ("Operating System", "Software Developer"),
    "Operating System": ("Operating System", "Software Developer"),
    "Computer Networks": ("Computer Networks", "Software Developer"),
    "Machine Learning": ("Machine Learning", "AI/ML Engineer"),
    "Data Analysis": ("Data Science", "Data Scientist"),
    "Problem-Solving Skills": ("Data Structures and Algorithms", "Software Developer"),
}

# Ordered list of collections managed by the application (preserving dependencies first)
MIGRATION_COLLECTIONS: List[str] = [
    "students",
    "user_sessions",
    "assessments",
    "interview_questions",
    "pyq_questions",
    "practice_sessions",
    "learning_roadmaps",
    "readiness_predictions",
    "active_mock_tests",
    "question_categories",
    "question_reviews",
    "question_sources",
    "ingestion_jobs",
    "pyq_import_jobs",
    "pyq_bookmarks",
    "anonymized_research_data",
]


def normalize_legacy_question_doc(raw_doc: Dict[str, Any]) -> Dict[str, Any]:
    """
    Normalizes a legacy `data/db_store/interview_questions.json` question document
    so it satisfies the active `interview_questions` schema and query filters
    while preserving its original `_id`, `question_id`, `topic`, `answer`, and metadata.
    Does not mutate the input dictionary.
    """
    doc = copy.deepcopy(raw_doc)
    raw_topic = str(doc.get("topic") or "General").strip()
    mapped_subj, mapped_field = LEGACY_TOPIC_MAPPING.get(raw_topic, (raw_topic, "Software Developer"))

    if not doc.get("subject"):
        doc["subject"] = mapped_subj
    if not doc.get("field_category"):
        doc["field_category"] = "Technical and IT"
    if not doc.get("specific_field"):
        doc["specific_field"] = mapped_field
    if not doc.get("target_role"):
        doc["target_role"] = doc.get("job_role") or mapped_field

    doc["difficulty"] = normalize_difficulty(doc.get("difficulty"))
    doc["question_type"] = normalize_question_type(doc.get("question_type"))

    if "options" not in doc or doc.get("options") is None:
        doc["options"] = []

    answer_text = doc.get("answer")
    if not doc.get("correct_answer") and answer_text:
        doc["correct_answer"] = str(answer_text)
    if not doc.get("expected_answer") and answer_text:
        doc["expected_answer"] = str(answer_text)

    if "is_active" not in doc:
        doc["is_active"] = True

    q_text = str(doc.get("question") or "").strip()
    if q_text and not doc.get("question_text"):
        doc["question_text"] = q_text

    fp = doc.get("fingerprint") or (compute_question_fingerprint(q_text) if q_text else None)
    if fp:
        doc["fingerprint"] = fp
        doc.setdefault("content_fingerprint", fp)

    if not doc.get("source_type"):
        doc["source_type"] = "Seed" if not doc.get("source") else "Online"
    if not doc.get("source_name") and doc.get("source"):
        doc["source_name"] = str(doc["source"])

    return doc


def _build_dedup_checker(target_db: Database, collection_name: str) -> Tuple[Callable[[Dict[str, Any]], bool], Callable[[Dict[str, Any]], None]]:
    """
    Loads existing unique keys from `target_db[collection_name]` into memory
    and returns `(is_duplicate(doc), register_inserted(doc))` closures so
    migration never overwrites or duplicates existing Atlas records.
    """
    col = target_db[collection_name]

    projection: Dict[str, int] = {"_id": 1}
    if collection_name == "interview_questions":
        projection.update({"question_id": 1, "fingerprint": 1, "content_fingerprint": 1, "question": 1})
    elif collection_name == "pyq_questions":
        projection.update({"question_id": 1, "pyq_fingerprint": 1})
    elif collection_name == "students":
        projection["email"] = 1
    elif collection_name == "user_sessions":
        projection["session_token"] = 1
    elif collection_name == "active_mock_tests":
        projection["attempt_id"] = 1
    elif collection_name == "question_sources":
        projection["source_id"] = 1
    elif collection_name in ("ingestion_jobs", "pyq_import_jobs"):
        projection["job_id"] = 1
    elif collection_name == "question_categories":
        projection.update({"category_name": 1, "field_name": 1})
    elif collection_name == "pyq_bookmarks":
        projection.update({"student_id": 1, "pyq_id": 1})

    seen_ids: Set[Any] = set()
    seen_qids: Set[str] = set()
    seen_fps: Set[str] = set()
    seen_emails: Set[str] = set()
    seen_tokens: Set[str] = set()
    seen_attempts: Set[str] = set()
    seen_sources: Set[str] = set()
    seen_jobs: Set[str] = set()
    seen_cat_pairs: Set[Tuple[str, str]] = set()
    seen_bookmarks: Set[Tuple[Any, Any]] = set()

    for existing in col.find({}, projection):
        if "_id" in existing:
            seen_ids.add(existing["_id"])
        if collection_name == "interview_questions":
            if existing.get("question_id"):
                seen_qids.add(str(existing["question_id"]))
            for fp_key in ("fingerprint", "content_fingerprint"):
                if existing.get(fp_key):
                    seen_fps.add(str(existing[fp_key]))
            if existing.get("question"):
                text_fp = compute_question_fingerprint(str(existing["question"]))
                if text_fp:
                    seen_fps.add(text_fp)
        elif collection_name == "pyq_questions":
            if existing.get("question_id"):
                seen_qids.add(str(existing["question_id"]))
            if existing.get("pyq_fingerprint"):
                seen_fps.add(str(existing["pyq_fingerprint"]))
        elif collection_name == "students" and existing.get("email"):
            seen_emails.add(str(existing["email"]).strip().lower())
        elif collection_name == "user_sessions" and existing.get("session_token"):
            seen_tokens.add(str(existing["session_token"]))
        elif collection_name == "active_mock_tests" and existing.get("attempt_id"):
            seen_attempts.add(str(existing["attempt_id"]))
        elif collection_name == "question_sources" and existing.get("source_id"):
            seen_sources.add(str(existing["source_id"]))
        elif collection_name in ("ingestion_jobs", "pyq_import_jobs") and existing.get("job_id"):
            seen_jobs.add(str(existing["job_id"]))
        elif collection_name == "question_categories":
            pair = (str(existing.get("category_name") or ""), str(existing.get("field_name") or ""))
            if any(pair):
                seen_cat_pairs.add(pair)
        elif collection_name == "pyq_bookmarks":
            pair_b = (existing.get("student_id"), existing.get("pyq_id"))
            if all(pair_b):
                seen_bookmarks.add(pair_b)

    def is_duplicate(doc: Dict[str, Any]) -> bool:
        if "_id" in doc and doc["_id"] in seen_ids:
            return True
        if collection_name == "interview_questions":
            qid = doc.get("question_id")
            if qid and str(qid) in seen_qids:
                return True
            for fp_key in ("fingerprint", "content_fingerprint"):
                fp_val = doc.get(fp_key)
                if fp_val and str(fp_val) in seen_fps:
                    return True
            if doc.get("question"):
                tfp = compute_question_fingerprint(str(doc["question"]))
                if tfp and tfp in seen_fps:
                    return True
        elif collection_name == "pyq_questions":
            if doc.get("question_id") and str(doc["question_id"]) in seen_qids:
                return True
            if doc.get("pyq_fingerprint") and str(doc["pyq_fingerprint"]) in seen_fps:
                return True
        elif collection_name == "students":
            email = str(doc.get("email") or "").strip().lower()
            if email and email in seen_emails:
                return True
        elif collection_name == "user_sessions":
            tok = doc.get("session_token")
            if tok and str(tok) in seen_tokens:
                return True
        elif collection_name == "active_mock_tests":
            att = doc.get("attempt_id")
            if att and str(att) in seen_attempts:
                return True
        elif collection_name == "question_sources":
            sid = doc.get("source_id")
            if sid and str(sid) in seen_sources:
                return True
        elif collection_name in ("ingestion_jobs", "pyq_import_jobs"):
            jid = doc.get("job_id")
            if jid and str(jid) in seen_jobs:
                return True
        elif collection_name == "question_categories":
            pair = (str(doc.get("category_name") or ""), str(doc.get("field_name") or ""))
            if any(pair) and pair in seen_cat_pairs:
                return True
        elif collection_name == "pyq_bookmarks":
            pair_b = (doc.get("student_id"), doc.get("pyq_id"))
            if all(pair_b) and pair_b in seen_bookmarks:
                return True
        return False

    def register_inserted(doc: Dict[str, Any]) -> None:
        if "_id" in doc:
            seen_ids.add(doc["_id"])
        if collection_name == "interview_questions":
            if doc.get("question_id"):
                seen_qids.add(str(doc["question_id"]))
            for fp_key in ("fingerprint", "content_fingerprint"):
                if doc.get(fp_key):
                    seen_fps.add(str(doc[fp_key]))
            if doc.get("question"):
                tfp = compute_question_fingerprint(str(doc["question"]))
                if tfp:
                    seen_fps.add(tfp)
        elif collection_name == "pyq_questions":
            if doc.get("question_id"):
                seen_qids.add(str(doc["question_id"]))
            if doc.get("pyq_fingerprint"):
                seen_fps.add(str(doc["pyq_fingerprint"]))
        elif collection_name == "students" and doc.get("email"):
            seen_emails.add(str(doc["email"]).strip().lower())
        elif collection_name == "user_sessions" and doc.get("session_token"):
            seen_tokens.add(str(doc["session_token"]))
        elif collection_name == "active_mock_tests" and doc.get("attempt_id"):
            seen_attempts.add(str(doc["attempt_id"]))
        elif collection_name == "question_sources" and doc.get("source_id"):
            seen_sources.add(str(doc["source_id"]))
        elif collection_name in ("ingestion_jobs", "pyq_import_jobs") and doc.get("job_id"):
            seen_jobs.add(str(doc["job_id"]))
        elif collection_name == "question_categories":
            pair = (str(doc.get("category_name") or ""), str(doc.get("field_name") or ""))
            if any(pair):
                seen_cat_pairs.add(pair)
        elif collection_name == "pyq_bookmarks":
            pair_b = (doc.get("student_id"), doc.get("pyq_id"))
            if all(pair_b):
                seen_bookmarks.add(pair_b)

    return is_duplicate, register_inserted


def migrate_documents_to_collection(
    target_db: Database,
    collection_name: str,
    docs: Iterable[Dict[str, Any]],
    dry_run: bool = False,
    batch_size: int = 250,
) -> Dict[str, Any]:
    """
    Safely inserts `docs` into `target_db[collection_name]` in batches.
    Skips duplicates without overwriting or deleting existing records.
    """
    col = target_db[collection_name]
    before_count = col.count_documents({})
    is_duplicate, register_inserted = _build_dedup_checker(target_db, collection_name)

    source_count = 0
    inserted = 0
    skipped_duplicates = 0
    failed = 0
    errors: List[str] = []

    pending_batch: List[Dict[str, Any]] = []

    def _flush_batch(batch: List[Dict[str, Any]]) -> None:
        nonlocal inserted, skipped_duplicates, failed
        if not batch:
            return
        if dry_run:
            inserted += len(batch)
            return
        try:
            res = col.insert_many(batch, ordered=False)
            inserted += len(res.inserted_ids)
        except BulkWriteError as bwe:
            write_errors = bwe.details.get("writeErrors", [])
            n_inserted = int(bwe.details.get("nInserted", 0))
            inserted += n_inserted
            for we in write_errors:
                if we.get("code") == 11000:
                    skipped_duplicates += 1
                else:
                    failed += 1
                    if len(errors) < 10:
                        errors.append(str(we.get("errmsg", we)))
        except Exception as exc:
            # Fallback to single-document inserts to isolate any bad record
            for item in batch:
                try:
                    col.insert_one(item)
                    inserted += 1
                except DuplicateKeyError:
                    skipped_duplicates += 1
                except Exception as item_exc:
                    failed += 1
                    if len(errors) < 10:
                        errors.append(f"{collection_name} ({item.get('_id')}): {item_exc}")
            if not batch and len(errors) < 10:
                errors.append(str(exc))

    for raw_doc in docs:
        source_count += 1
        if not isinstance(raw_doc, dict):
            failed += 1
            if len(errors) < 10:
                errors.append(f"Invalid non-dict document in {collection_name}")
            continue
        if is_duplicate(raw_doc):
            skipped_duplicates += 1
            continue
        register_inserted(raw_doc)
        pending_batch.append(raw_doc)
        if len(pending_batch) >= batch_size:
            _flush_batch(pending_batch)
            pending_batch = []

    if pending_batch:
        _flush_batch(pending_batch)

    after_count = col.count_documents({}) if not dry_run else (before_count + inserted)
    return {
        "collection": collection_name,
        "before_count": before_count,
        "source_count": source_count,
        "inserted": inserted,
        "skipped_duplicates": skipped_duplicates,
        "failed": failed,
        "after_count": after_count,
        "errors": errors,
    }


def migrate_json_store_to_db(
    target_db: Database,
    store_dir: str,
    dry_run: bool = False,
) -> Dict[str, Dict[str, Any]]:
    """
    Migrates all supported JSON store files (`students.json`, `user_sessions.json`,
    `assessments.json`, `interview_questions.json`) into `target_db` safely
    without modifying or deleting the source JSON files.
    """
    results: Dict[str, Dict[str, Any]] = {}
    if not store_dir or not os.path.exists(store_dir):
        return results

    json_mapping: List[Tuple[str, str, Optional[Callable[[Dict[str, Any]], Dict[str, Any]]]]] = [
        ("students.json", "students", None),
        ("user_sessions.json", "user_sessions", None),
        ("assessments.json", "assessments", None),
        ("interview_questions.json", "interview_questions", normalize_legacy_question_doc),
    ]

    for filename, col_name, transform in json_mapping:
        fpath = os.path.join(store_dir, filename)
        if not os.path.exists(fpath):
            continue
        try:
            with open(fpath, "r", encoding="utf-8") as f:
                raw_content = f.read().strip()
            if not raw_content:
                continue
            docs = bson.json_util.loads(raw_content)
            if isinstance(docs, dict):
                docs = [docs]
            if not isinstance(docs, list) or not docs:
                continue
            if transform is not None:
                docs = [transform(d) if isinstance(d, dict) else d for d in docs]
            results[filename] = migrate_documents_to_collection(
                target_db=target_db,
                collection_name=col_name,
                docs=docs,
                dry_run=dry_run,
            )
        except Exception as exc:
            logger.warning(f"Failed reading/migrating JSON store file '{filename}': {exc}")
            results[filename] = {
                "collection": col_name,
                "before_count": target_db[col_name].count_documents({}),
                "source_count": 0,
                "inserted": 0,
                "skipped_duplicates": 0,
                "failed": 1,
                "after_count": target_db[col_name].count_documents({}),
                "errors": [str(exc)],
            }

    return results


def migrate_local_mongo_to_target_db(
    source_db: Database,
    target_db: Database,
    collections: Optional[List[str]] = None,
    dry_run: bool = False,
) -> Dict[str, Dict[str, Any]]:
    """
    Migrates all application collections from `source_db` (local MongoDB)
    to `target_db` (MongoDB Atlas) preserving document structure and `_id`s.
    """
    results: Dict[str, Dict[str, Any]] = {}
    existing_source_cols = set(source_db.list_collection_names())
    target_list = collections or list(MIGRATION_COLLECTIONS)
    # Also include any unexpected custom collection present in source_db
    for col in sorted(existing_source_cols):
        if col not in target_list and not col.startswith("system."):
            target_list.append(col)

    for col_name in target_list:
        if col_name not in existing_source_cols:
            continue
        cursor = source_db[col_name].find({})
        results[col_name] = migrate_documents_to_collection(
            target_db=target_db,
            collection_name=col_name,
            docs=cursor,
            dry_run=dry_run,
        )

    return results


def run_full_migration(
    target_db: Optional[Database] = None,
    source_uri: Optional[str] = "mongodb://localhost:27017",
    db_name: str = MONGODB_DATABASE,
    store_dir: Optional[str] = None,
    include_local_mongo: bool = True,
    include_json_store: bool = True,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """
    Executes the full repeatable migration into `target_db` (defaults to the
    currently configured Atlas/Real MongoDB connection from `get_database()`).
    """
    from database.connection import DATA_DIR, get_database

    if target_db is None:
        target_db = get_database(db_name=db_name)
    if target_db is None:
        return {
            "success": False,
            "error": "Target MongoDB database is unavailable / disconnected.",
            "local_mongo": {},
            "json_store": {},
            "final_counts": {},
        }

    if store_dir is None:
        store_dir = os.path.join(DATA_DIR, "db_store")

    local_mongo_results: Dict[str, Dict[str, Any]] = {}
    local_mongo_status = "skipped"
    if include_local_mongo and source_uri:
        local_client: Optional[MongoClient] = None
        try:
            local_client = MongoClient(source_uri, serverSelectionTimeoutMS=2500)
            local_client.admin.command("ping")
            source_db = local_client[db_name]
            # Guard against source and target pointing to the exact same cluster/host/db
            if source_db.client.address == target_db.client.address and source_db.name == target_db.name:
                local_mongo_status = "same_as_target_skipped"
            else:
                local_mongo_results = migrate_local_mongo_to_target_db(
                    source_db=source_db,
                    target_db=target_db,
                    dry_run=dry_run,
                )
                local_mongo_status = "migrated"
        except Exception as exc:
            local_mongo_status = f"unavailable: {exc}"
        finally:
            if local_client is not None:
                try:
                    local_client.close()
                except Exception:
                    pass

    json_results: Dict[str, Dict[str, Any]] = {}
    if include_json_store:
        json_results = migrate_json_store_to_db(
            target_db=target_db,
            store_dir=store_dir,
            dry_run=dry_run,
        )

    final_counts = {
        col: target_db[col].count_documents({})
        for col in sorted(set(MIGRATION_COLLECTIONS) | set(target_db.list_collection_names()))
        if not col.startswith("system.")
    }

    total_inserted = (
        sum(r.get("inserted", 0) for r in local_mongo_results.values())
        + sum(r.get("inserted", 0) for r in json_results.values())
    )
    total_skipped = (
        sum(r.get("skipped_duplicates", 0) for r in local_mongo_results.values())
        + sum(r.get("skipped_duplicates", 0) for r in json_results.values())
    )
    total_failed = (
        sum(r.get("failed", 0) for r in local_mongo_results.values())
        + sum(r.get("failed", 0) for r in json_results.values())
    )

    return {
        "success": total_failed == 0,
        "dry_run": dry_run,
        "target_database": target_db.name,
        "local_mongo_status": local_mongo_status,
        "local_mongo": local_mongo_results,
        "json_store": json_results,
        "totals": {
            "inserted": total_inserted,
            "skipped_duplicates": total_skipped,
            "failed": total_failed,
        },
        "final_counts": final_counts,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Safely migrate local MongoDB and data/db_store JSON records to MongoDB Atlas."
    )
    parser.add_argument("--source-uri", default="mongodb://localhost:27017", help="Local MongoDB URI")
    parser.add_argument("--skip-local-mongo", action="store_true", help="Skip migrating from local MongoDB")
    parser.add_argument("--skip-json", action="store_true", help="Skip migrating from data/db_store/*.json")
    parser.add_argument("--dry-run", action="store_true", help="Compute migration plan without writing to Atlas")
    parser.add_argument("--json-output", action="store_true", help="Print full JSON summary")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

    from database.connection import check_connection
    ok_conn, _, conn_msg = check_connection()
    if not ok_conn:
        print(f"[ERROR] Cannot connect to target MongoDB: {conn_msg}")
        return 1

    print(f"Target connection: {conn_msg}")
    report = run_full_migration(
        source_uri=args.source_uri,
        include_local_mongo=not args.skip_local_mongo,
        include_json_store=not args.skip_json,
        dry_run=args.dry_run,
    )

    if args.json_output:
        print(json.dumps(report, indent=2, default=str))
        return 0 if report.get("success") else 1

    print(f"\nLocal MongoDB status: {report['local_mongo_status']}")
    if report["local_mongo"]:
        print("\n=== Local MongoDB -> Atlas ===")
        print(f"{'Collection':<28} {'Before':>7} {'Source':>7} {'Inserted':>8} {'Skipped':>8} {'Failed':>7} {'After':>7}")
        for col, stats in report["local_mongo"].items():
            print(
                f"{col:<28} {stats['before_count']:>7} {stats['source_count']:>7} "
                f"{stats['inserted']:>8} {stats['skipped_duplicates']:>8} "
                f"{stats['failed']:>7} {stats['after_count']:>7}"
            )

    if report["json_store"]:
        print("\n=== data/db_store/*.json -> Atlas ===")
        print(f"{'File':<28} {'Collection':<20} {'Source':>7} {'Inserted':>8} {'Skipped':>8} {'Failed':>7} {'After':>7}")
        for fname, stats in report["json_store"].items():
            print(
                f"{fname:<28} {stats['collection']:<20} {stats['source_count']:>7} "
                f"{stats['inserted']:>8} {stats['skipped_duplicates']:>8} "
                f"{stats['failed']:>7} {stats['after_count']:>7}"
            )

    print("\n=== Summary ===")
    print(f"Total Inserted:           {report['totals']['inserted']}")
    print(f"Total Duplicates Skipped: {report['totals']['skipped_duplicates']}")
    print(f"Total Failed:             {report['totals']['failed']}")

    print("\n=== Verified Target Collection Counts ===")
    for col, cnt in report["final_counts"].items():
        print(f"  {col}: {cnt}")

    return 0 if report.get("success") else 1


if __name__ == "__main__":
    sys.exit(main())
