"""
Focused tests for safe, repeatable data migration (`scripts/migrate_to_atlas.py`
and `database.connection.migrate_existing_records_if_needed`).

Uses isolated test databases on local MongoDB when available so production
Atlas and local `ai_interview_system` databases are never modified by tests.
"""
import hashlib
import shutil
from pathlib import Path

import bson.json_util
from bson import ObjectId
import pytest
from pymongo import MongoClient

from scripts.migrate_to_atlas import (
    migrate_json_store_to_db,
    migrate_local_mongo_to_target_db,
    normalize_legacy_question_doc,
    run_full_migration,
)


def _file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _get_local_client_or_skip() -> MongoClient:
    try:
        client = MongoClient("mongodb://localhost:27017", serverSelectionTimeoutMS=1500)
        client.admin.command("ping")
        return client
    except Exception as exc:
        pytest.skip(f"Local MongoDB unavailable for isolated migration tests: {exc}")


def test_normalize_legacy_question_doc_preserves_id_and_enriches_schema():
    oid = ObjectId()
    raw = {
        "_id": oid,
        "question_id": "PY-001",
        "topic": "Python Programming",
        "question": "Explain mutable vs immutable objects in Python.",
        "difficulty": "Beginner",
        "question_type": "Conceptual",
        "job_role": "Software Engineer",
        "answer": "Lists are mutable; tuples and strings are immutable.",
        "explanation": "Mutation happens in place for mutable objects.",
        "tags": ["python"],
    }
    norm = normalize_legacy_question_doc(raw)
    assert norm["_id"] == oid
    assert norm["question_id"] == "PY-001"
    assert norm["subject"] == "Python"
    assert norm["field_category"] == "Technical and IT"
    assert norm["specific_field"] == "Python Developer"
    assert norm["difficulty"] == "Beginner"
    assert norm["question_type"] == "Conceptual Questions"
    assert norm["options"] == []
    assert norm["correct_answer"] == raw["answer"]
    assert norm["expected_answer"] == raw["answer"]
    assert norm["is_active"] is True
    assert isinstance(norm["fingerprint"], str) and len(norm["fingerprint"]) == 64
    # Input dict must not be mutated
    assert "subject" not in raw


def test_json_store_migration_preserves_files_and_is_idempotent(tmp_path: Path):
    client = _get_local_client_or_skip()
    test_db_name = "test_ai_interview_migration_json"
    client.drop_database(test_db_name)
    try:
        target_db = client[test_db_name]
        store_dir = tmp_path / "db_store"
        store_dir.mkdir(parents=True, exist_ok=True)

        repo_store = Path(__file__).resolve().parent.parent / "data" / "db_store"
        hashes_before = {}
        for fname in ("interview_questions.json", "students.json", "user_sessions.json"):
            src = repo_store / fname
            if src.exists():
                dst = store_dir / fname
                shutil.copy2(src, dst)
                hashes_before[fname] = _file_sha256(dst)

        # Also add a synthetic assessments.json in the isolated tmp store
        assmt_doc = {
            "_id": ObjectId(),
            "student_id": ObjectId("6affcd1ce32bc94abd429050"),
            "student_email": "alice6364@gmail.com",
            "average_score": 82.5,
        }
        (store_dir / "assessments.json").write_text(
            bson.json_util.dumps([assmt_doc], indent=2), encoding="utf-8"
        )

        # First migration pass
        res1 = migrate_json_store_to_db(target_db=target_db, store_dir=str(store_dir))
        assert res1["students.json"]["inserted"] == 2
        assert res1["user_sessions.json"]["inserted"] == 3
        assert res1["assessments.json"]["inserted"] == 1
        assert res1["interview_questions.json"]["inserted"] == 69
        assert all(v["failed"] == 0 for v in res1.values())

        # Verify source JSON files were NOT modified or deleted
        for fname, digest in hashes_before.items():
            assert _file_sha256(store_dir / fname) == digest

        # Second migration pass must skip everything without error or duplication
        res2 = migrate_json_store_to_db(target_db=target_db, store_dir=str(store_dir))
        assert all(v["inserted"] == 0 and v["failed"] == 0 for v in res2.values())
        assert target_db["interview_questions"].count_documents({}) == 69
        assert target_db["students"].count_documents({}) == 2
        assert target_db["user_sessions"].count_documents({}) == 3
        assert target_db["assessments"].count_documents({}) == 1
    finally:
        client.drop_database(test_db_name)
        client.close()


def test_migration_never_overwrites_existing_records(tmp_path: Path):
    client = _get_local_client_or_skip()
    test_db_name = "test_ai_interview_migration_no_overwrite"
    client.drop_database(test_db_name)
    try:
        target_db = client[test_db_name]
        existing_student_id = ObjectId()
        target_db["students"].insert_one({
            "_id": existing_student_id,
            "name": "Existing Atlas Name",
            "email": "alice6364@gmail.com",
        })
        target_db["question_sources"].insert_one({
            "_id": ObjectId(),
            "source_id": "src_existing",
            "name": "Existing Atlas Source",
        })

        store_dir = tmp_path / "db_store"
        store_dir.mkdir(parents=True, exist_ok=True)
        (store_dir / "students.json").write_text(
            bson.json_util.dumps([
                {"_id": ObjectId(), "name": "Overwrite Attempt", "email": "alice6364@gmail.com"},
                {"_id": ObjectId(), "name": "New Student", "email": "new.student@test.edu"},
            ]),
            encoding="utf-8",
        )

        res = migrate_json_store_to_db(target_db=target_db, store_dir=str(store_dir))
        assert res["students.json"]["inserted"] == 1
        assert res["students.json"]["skipped_duplicates"] == 1
        preserved = target_db["students"].find_one({"email": "alice6364@gmail.com"})
        assert preserved["_id"] == existing_student_id
        assert preserved["name"] == "Existing Atlas Name"
    finally:
        client.drop_database(test_db_name)
        client.close()


def test_local_mongo_migration_preserves_structure_and_skips_dups():
    client = _get_local_client_or_skip()
    src_name = "test_ai_interview_mig_src"
    dst_name = "test_ai_interview_mig_dst"
    client.drop_database(src_name)
    client.drop_database(dst_name)
    try:
        src_db = client[src_name]
        dst_db = client[dst_name]

        qid_obj = ObjectId()
        src_db["interview_questions"].insert_one({
            "_id": qid_obj,
            "question_id": "MCQ-TEST-001",
            "field_category": "Technical and IT",
            "specific_field": "Web Developer",
            "subject": "HTML",
            "topic": "Semantic Tags",
            "difficulty": "Beginner",
            "question_type": "Multiple Choice Questions (MCQ)",
            "question": "Which HTML tag represents self-contained content?",
            "options": {"A": "<article>", "B": "<div>", "C": "<span>", "D": "<br>"},
            "correct_answer": "A",
            "is_active": True,
        })
        src_db["pyq_questions"].insert_one({
            "_id": ObjectId(),
            "question_id": "GATE-TEST-001",
            "pyq_fingerprint": "fp-gate-test-001",
            "exam_name": "GATE CS",
            "exam_year": 2024,
            "question_text": "Sample GATE question",
            "is_original_pyq": True,
            "is_active": True,
        })
        # Pre-seed a conflicting source_id with different _id in dst_db (mimics Atlas default init)
        dst_src_oid = ObjectId()
        dst_db["question_sources"].insert_one({"_id": dst_src_oid, "source_id": "src_1", "name": "Atlas Copy"})
        src_db["question_sources"].insert_one({"_id": ObjectId(), "source_id": "src_1", "name": "Local Copy"})

        res1 = migrate_local_mongo_to_target_db(source_db=src_db, target_db=dst_db)
        assert res1["interview_questions"]["inserted"] == 1
        assert res1["pyq_questions"]["inserted"] == 1
        assert res1["question_sources"]["inserted"] == 0
        assert res1["question_sources"]["skipped_duplicates"] == 1

        # Preserved exact _id, options, and Atlas non-overwrite
        migrated_q = dst_db["interview_questions"].find_one({"question_id": "MCQ-TEST-001"})
        assert migrated_q["_id"] == qid_obj
        assert migrated_q["options"]["A"] == "<article>"
        assert migrated_q["correct_answer"] == "A"
        assert dst_db["question_sources"].find_one({"source_id": "src_1"})["_id"] == dst_src_oid

        # Second pass must be idempotent
        res2 = migrate_local_mongo_to_target_db(source_db=src_db, target_db=dst_db)
        assert all(v["inserted"] == 0 and v["failed"] == 0 for v in res2.values())
    finally:
        client.drop_database(src_name)
        client.drop_database(dst_name)
        client.close()


def test_missing_local_mongo_and_empty_store_handled_gracefully(tmp_path: Path):
    client = _get_local_client_or_skip()
    dst_name = "test_ai_interview_mig_graceful"
    client.drop_database(dst_name)
    try:
        dst_db = client[dst_name]
        report = run_full_migration(
            target_db=dst_db,
            source_uri="mongodb://127.0.0.1:27999",
            store_dir=str(tmp_path / "nonexistent"),
            include_local_mongo=True,
            include_json_store=True,
        )
        assert report["success"] is True
        assert "unavailable" in report["local_mongo_status"]
        assert report["totals"] == {"inserted": 0, "skipped_duplicates": 0, "failed": 0}
    finally:
        client.drop_database(dst_name)
        client.close()
