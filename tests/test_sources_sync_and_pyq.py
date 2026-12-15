"""
tests/test_sources_sync_and_pyq.py
----------------------------------
Automated verification for:
- Modular `question_sources/` registry & all required discovery URLs
- Real MongoDB telemetry in `question_sources`
- Duplicate detection & deterministic PYQ fingerprinting
- Original PYQ format preservation (MCQ / MSQ / NAT / Descriptive) & grading
- Official GATE Answer Key & Question block parser logic
- PYQ bookmarking & Real MongoDB duplicate prevention
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from database.collections import (
    get_pyq_bookmarks_collection,
    get_pyq_questions_collection,
    get_sources_collection,
)
from database.connection import check_connection
from question_sources.registry import get_all_connectors, get_connector, sync_registry_to_mongodb
from services.duplicate_detector import compute_pyq_fingerprint, is_duplicate_text
from services.pyq_service import (
    PYQ_PAPER_CATALOG,
    grade_pyq_attempt,
    query_pyqs,
    save_verified_pyq_manual,
    toggle_pyq_bookmark,
)
from services.sync_scheduler import _acquire_sync_lock, _finalize_sync_lock


def test_required_discovery_urls_registered():
    connectors = get_all_connectors()
    urls = set()
    for c in connectors:
        urls.add(c.metadata.base_url)
        urls.update(c.metadata.discovery_urls)

    expected = [
        "https://upsc.gov.in/examinations/previous-question-papers",
        "https://upsc.gov.in/archived-exam-documents/question-papers/",
        "https://ssc.gov.in/",
        "https://nta.ac.in/",
        "https://sbi.bank.in/",
        "https://sbi.bank.in/documents/77530/40748920/General%2C%2BEconomy%2Band%2BBanking%2BAwareness%2BSet-4.pdf/a97bd688-cecb-faf9-a1ab-4552d4bcab26?download=true",
        "https://www.geeksforgeeks.org/interview-prep/",
        "https://www.geeksforgeeks.org/",
        "https://www.examsmitra.in/question-bank",
        "https://www.bharatboard.com/govt-jobs/practice",
        "https://gate2026.iitg.ac.in/download.html",
        "https://gate2025.iitr.ac.in/question-papers.html",
        "https://jeemain.nta.nic.in/",
        "https://ctet.nic.in/archive/",
        "https://www.ibps.in/",
    ]
    for u in expected:
        assert u in urls, f"Expected URL missing from registry: {u}"
    assert get_connector("sbi_banking_pdf") is not None
    assert get_connector("bharatboard_practice") is not None
    assert get_connector("gate_iit_official") is not None


def test_pyq_fingerprint_and_duplicate_detector():
    fp1 = compute_pyq_fingerprint("GATE CS", 2025, "CS1", "Q.1", "Which data structure uses LIFO?")
    fp2 = compute_pyq_fingerprint("gate cs", 2025, "CS1", "Q.1", "Which data structure uses LIFO? ")
    fp3 = compute_pyq_fingerprint("GATE CS", 2024, "CS1", "Q.1", "Which data structure uses LIFO?")
    assert fp1 == fp2
    assert fp1 != fp3
    assert is_duplicate_text("Explain ACID properties in DBMS?", [], ["Explain ACID properties in DBMS"]) is True


def test_pyq_grading_preserves_mcq_msq_nat_and_descriptive():
    sample_pyqs = [
        {
            "question_id": "T-MCQ-1",
            "question_format": "MCQ",
            "marks": 1,
            "official_answer": "C",
        },
        {
            "question_id": "T-MSQ-2",
            "question_format": "MSQ",
            "marks": 2,
            "official_answer": "B;D",
        },
        {
            "question_id": "T-NAT-3",
            "question_format": "NAT",
            "marks": 2,
            "official_answer": "21 to 21",
        },
        {
            "question_id": "T-DESC-4",
            "question_format": "Descriptive",
            "marks": 15,
            "official_answer": None,
        },
    ]
    res = grade_pyq_attempt(
        sample_pyqs,
        {
            "T-MCQ-1": "C",
            "T-MSQ-2": ["D", "B"],
            "T-NAT-3": "21",
            "T-DESC-4": "Constitutional morality upholds democratic governance.",
        },
    )
    assert res["total_questions"] == 4
    assert res["attempted"] == 4
    assert res["correct"] == 3
    assert res["incorrect"] == 0
    assert res["subjective_written"] == 1
    assert res["total_objective_marks"] == 5.0
    assert res["earned_objective_marks"] == 5.0
    assert res["percentage"] == 100.0

    # Ensure Descriptive requires self-review rather than forced MCQ grading
    desc_row = [r for r in res["details"] if r["question_id"] == "T-DESC-4"][0]
    assert desc_row["requires_self_review"] is True
    assert desc_row["is_correct"] is None


@pytest.mark.integration
def test_mongodb_pyq_persistence_dedup_and_bookmarks():
    ok, _, _ = check_connection()
    if not ok:
        pytest.skip("Real MongoDB not running")

    pyq_col = get_pyq_questions_collection()
    bm_col = get_pyq_bookmarks_collection()
    src_col = get_sources_collection()
    assert pyq_col is not None and bm_col is not None and src_col is not None

    # Sync registry metadata without wiping existing telemetry
    docs = sync_registry_to_mongodb(probe=False)
    assert len(docs) >= 15

    # Verify authentic GATE 2025 PYQs already persisted from Real PDF import
    existing_pyqs = query_pyqs(exam_year=2025, limit=10)
    assert len(existing_pyqs) >= 5
    assert all(q.get("is_original_pyq") is True for q in existing_pyqs)
    assert all(q.get("content_label") == "ORIGINAL PYQ" for q in existing_pyqs)

    # Duplicate-safe insertion + cleanup for manual UPSC Descriptive PYQ
    test_qid = "PYQ-TEST-UPSC-DESC-999"
    pyq_col.delete_many({"question_id": test_qid})
    bm_col.delete_many({"pyq_id": test_qid})
    try:
        ok1, msg1 = save_verified_pyq_manual({
            "question_id": test_qid,
            "field_category": "Government and Civil Services",
            "specific_field": "UPSC Civil Services",
            "exam_name": "UPSC Civil Services Mains (Test)",
            "exam_year": 2024,
            "paper_name": "GS Paper II",
            "question_number": "Q.99",
            "question_format": "Descriptive",
            "subject": "Indian Polity",
            "question_text": "Discuss the role of cooperative federalism in strengtheningcentre-state fiscal relations.",
            "source_name": "UPSC Archive Test",
        })
        assert ok1 is True, msg1

        # Second identical insert must be blocked by unique pyq_fingerprint index
        ok2, msg2 = save_verified_pyq_manual({
            "question_id": test_qid + "-DUP",
            "field_category": "Government and Civil Services",
            "specific_field": "UPSC Civil Services",
            "exam_name": "UPSC Civil Services Mains (Test)",
            "exam_year": 2024,
            "paper_name": "GS Paper II",
            "question_number": "Q.99",
            "question_format": "Descriptive",
            "subject": "Indian Polity",
            "question_text": "Discuss the role of cooperative federalism in strengtheningcentre-state fiscal relations.",
            "source_name": "UPSC Archive Test",
        })
        assert ok2 is False
        assert "Duplicate" in msg2

        # Verify Descriptive PYQ has options=None (never forced MCQ)
        saved = pyq_col.find_one({"question_id": test_qid})
        assert saved is not None
        assert saved["options"] is None
        assert saved["question_format"] == "Descriptive"

        # Verify bookmark toggle
        st_id = "test_student_pyq_bm_01"
        bm1 = toggle_pyq_bookmark(st_id, test_qid)
        assert bm1 is True
        bm2 = toggle_pyq_bookmark(st_id, test_qid)
        assert bm2 is False
    finally:
        pyq_col.delete_many({"question_id": test_qid})
        bm_col.delete_many({"pyq_id": test_qid})


@pytest.mark.integration
def test_sync_job_duplicate_lock_prevention():
    ok, _, _ = check_connection()
    if not ok:
        pytest.skip("Real MongoDB not running")

    from database.collections import get_ingestion_jobs_collection
    jobs_col = get_ingestion_jobs_collection()
    lock_id = "sync_test_lock_001"
    if jobs_col is not None:
        jobs_col.delete_many({"job_id": {"$in": [lock_id, "sync_test_lock_002"]}})
        jobs_col.update_many({"status": "running", "job_type": "source_sync"}, {"$set": {"status": "completed"}})

    conflict_before = _acquire_sync_lock(lock_id, "test", "pytest")
    try:
        assert conflict_before is None
        conflict_second = _acquire_sync_lock("sync_test_lock_002", "test", "pytest")
        assert conflict_second == lock_id
    finally:
        _finalize_sync_lock(lock_id, status="completed")
        if jobs_col is not None:
            jobs_col.delete_many({"job_id": {"$in": [lock_id, "sync_test_lock_002"]}})


@pytest.mark.integration
def test_shared_technical_subject_scope_and_domain_isolation():
    ok, _, _ = check_connection()
    if not ok:
        pytest.skip("Real MongoDB not running")

    from services.question_retrieval_service import resolve_query_scope
    from database.question_service import retrieve_questions

    # Web Developer must see real SQL & Computer Networks & HTML & CSS & JS counts (> 0)
    for subj in ("HTML", "CSS", "JavaScript", "Computer Networks", "SQL", "Software Engineering"):
        qcat, qfld, cnt = resolve_query_scope("Technical and IT", "Web Developer", [subj], None, None, None)
        assert cnt > 0, f"Expected non-zero count for Web Developer -> {subj}"
        rows = retrieve_questions(field_category=qcat, specific_field=qfld, subjects=[subj], count=3)
        assert len(rows) > 0
        assert all(not r.get("is_original_pyq", False) for r in rows)

    # Non-technical field stays strictly isolated (UPSC never pulls Python/CSS)
    qcat_u, qfld_u, cnt_u = resolve_query_scope("Government and Civil Services", "UPSC Civil Services", ["HTML"], None, None, None)
    assert cnt_u == 0
    assert qfld_u == "UPSC Civil Services"


def test_canonical_subject_mapping_preserves_distinct_subjects():
    from database.taxonomy import expand_subject_aliases, normalize_subject_name

    assert normalize_subject_name("Computer Networking") == "Computer Networks"
    assert normalize_subject_name("Networking") == "Computer Networks"
    assert normalize_subject_name("CN") == "Computer Networks"
    assert normalize_subject_name("Structured Query Language") == "SQL"
    assert normalize_subject_name("Database Queries") == "SQL"
    assert normalize_subject_name("Software Development") == "Software Engineering"
    assert normalize_subject_name("SDLC") == "Software Engineering"
    assert normalize_subject_name("Software Design") == "Software Engineering"

    # Distinct subjects remain distinct
    assert normalize_subject_name("HTML") == "HTML"
    assert normalize_subject_name("CSS") == "CSS"
    assert normalize_subject_name("Python") == "Python"
    assert "SQL" not in expand_subject_aliases("Computer Networks")
    assert "Computer Networks" not in expand_subject_aliases("Software Engineering")


@pytest.mark.integration
def test_home_dashboard_and_subject_filters_no_zero_bugs():
    ok, _, _ = check_connection()
    if not ok:
        pytest.skip("Real MongoDB not running")

    from streamlit.testing.v1 import AppTest
    from database.question_service import retrieve_questions
    from services.question_retrieval_service import resolve_query_scope

    # 1. Verify Home Dashboard shows non-zero real MongoDB counts for Web Developer
    import os
    app_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "app.py"))
    at = AppTest.from_file(app_path, default_timeout=20)
    at.session_state["current_student"] = {
        "_id": "test_web_dev_001",
        "name": "Test Web Student",
        "email": "webtest@example.com",
        "selected_category": "Technical and IT",
        "selected_field": "Web Developer",
        "target_role": "Web Developer",
    }
    at.session_state["active_career_category"] = "Technical and IT"
    at.session_state["active_career_field"] = "Web Developer"
    at.session_state["current_page"] = "Home Dashboard"
    at.run()
    md_text = "\n".join(m.value for m in at.markdown)
    for expected_subj in ("HTML", "CSS", "JavaScript", "Computer Networks", "SQL", "Software Engineering"):
        assert f"**{expected_subj}**" in md_text
        assert f"**{expected_subj}** — 0 Questions" not in md_text

    # 2. Verify difficulty, Objective & Subjective retrieval and strict subject isolation
    for subj in ("HTML", "CSS", "JavaScript", "Computer Networks", "SQL", "Software Engineering"):
        qcat, qfld, cnt = resolve_query_scope("Technical and IT", "Web Developer", [subj], None, None, None)
        assert cnt > 0
        for diff in ("Beginner", "Intermediate", "Advanced"):
            d_rows = retrieve_questions(field_category=qcat, specific_field=qfld, subjects=[subj], difficulties=diff, count=3)
            assert len(d_rows) > 0, f"{subj} missing {diff} items"
            assert all(r.get("subject") == subj or r.get("subject") == "Web Development" for r in d_rows)
        if subj in ("Computer Networks", "SQL", "Software Engineering"):
            mcqs = retrieve_questions(field_category=qcat, specific_field=qfld, subjects=[subj], question_types="Multiple Choice Questions (MCQ)", count=5)
            subjs = retrieve_questions(field_category=qcat, specific_field=qfld, subjects=[subj], question_types=["Subjective", "Technical Interview Questions", "Conceptual Questions", "Scenario-Based Questions"], count=5)
            assert len(mcqs) >= 5, f"{subj} should have >=5 MCQs"
            assert len(subjs) >= 5, f"{subj} should have >=5 Subjective questions"
