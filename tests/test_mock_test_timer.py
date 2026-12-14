"""
Comprehensive Unit, Backend Security, Real MongoDB Timer Persistence,
and Streamlit AppTest UI Verification for the Testbook-Style Online Mock Test Interface.
"""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import pytest
from streamlit.testing.v1 import AppTest

from database.collections import (
    get_mock_tests_collection,
    get_practice_sessions_collection,
    get_questions_collection,
    init_db_indexes,
    get_database,
)
from services.mock_test_engine import (
    compute_timer_status,
    finalize_and_grade_mock_test,
    format_countdown,
    get_active_unsubmitted_attempt,
    sanitize_question_for_test,
    start_mock_test_attempt,
    sync_mock_test_progress,
)
from tests.conftest import is_real_mongo_online


TEST_MOCK_EMAIL = "mock.timer.tester@test.edu"
TEST_MOCK_QIDS = ["MOCK-TEST-001", "MOCK-TEST-002", "MOCK-TEST-003"]


@pytest.fixture(autouse=True)
def cleanup_mock_test_records():
    """Removes synthetic mock test attempts, questions, and sessions before/after each run."""
    def _clean():
        for col, flt in [
            (get_mock_tests_collection(), {"student_email": TEST_MOCK_EMAIL}),
            (get_practice_sessions_collection(), {"student_email": TEST_MOCK_EMAIL}),
            (get_questions_collection(), {"question_id": {"$in": TEST_MOCK_QIDS}}),
        ]:
            if col is not None:
                col.delete_many(flt)
    _clean()
    yield
    _clean()


def _seed_sample_mcqs():
    q_col = get_questions_collection()
    if q_col is None:
        return []
    now = datetime.now(timezone.utc)
    docs = [
        {
            "question_id": "MOCK-TEST-001",
            "field_category": "Government and Civil Services",
            "specific_field": "UPSC Civil Services (IAS, IPS, IFS, etc.)",
            "subject": "Indian Constitution and Polity",
            "topic": "Constitutional Bodies",
            "difficulty": "Intermediate",
            "question_type": "Multiple Choice Questions (MCQ)",
            "question": "Which Article of the Indian Constitution establishes the Election Commission of India?",
            "options": ["A) Article 280", "B) Article 324", "C) Article 356", "D) Article 368"],
            "correct_answer": "B) Article 324",
            "expected_answer": "B) Article 324",
            "answer": "B) Article 324",
            "explanation": "Article 324 vests superintendence, direction, and control of elections in the Election Commission.",
            "source_name": "Constitutional Archive",
            "source_type": "Curated",
            "verified": True,
            "verification_status": "Approved",
            "marks": 2,
            "is_active": True,
            "created_at": now,
            "updated_at": now,
        },
        {
            "question_id": "MOCK-TEST-002",
            "field_category": "Government and Civil Services",
            "specific_field": "UPSC Civil Services (IAS, IPS, IFS, etc.)",
            "subject": "Indian Constitution and Polity",
            "topic": "Fundamental Rights",
            "difficulty": "Beginner",
            "question_type": "Multiple Choice Questions (MCQ)",
            "question": "Which writ is issued to command a public official to perform a mandatory public duty?",
            "options": ["A) Habeas Corpus", "B) Mandamus", "C) Quo Warranto", "D) Prohibition"],
            "correct_answer": "B) Mandamus",
            "expected_answer": "B) Mandamus",
            "answer": "B) Mandamus",
            "explanation": "Mandamus literally means 'we command' and directs public authorities to fulfill legal duties.",
            "source_name": "Constitutional Archive",
            "source_type": "Curated",
            "verified": True,
            "verification_status": "Approved",
            "marks": 2,
            "is_active": True,
            "created_at": now,
            "updated_at": now,
        },
        {
            "question_id": "MOCK-TEST-003",
            "field_category": "Government and Civil Services",
            "specific_field": "UPSC Civil Services (IAS, IPS, IFS, etc.)",
            "subject": "Indian Constitution and Polity",
            "topic": "Federalism",
            "difficulty": "Advanced",
            "question_type": "Multiple Choice Questions (MCQ)",
            "question": "Who chairs the GST Council in India under Article 279A?",
            "options": ["A) Prime Minister", "B) RBI Governor", "C) Union Finance Minister", "D) Comptroller and Auditor General"],
            "correct_answer": "C) Union Finance Minister",
            "expected_answer": "C) Union Finance Minister",
            "answer": "C) Union Finance Minister",
            "explanation": "Under Article 279A, the Union Finance Minister serves as the Chairperson of the GST Council.",
            "source_name": "Constitutional Archive",
            "source_type": "Curated",
            "verified": True,
            "verification_status": "Approved",
            "marks": 2,
            "is_active": True,
            "created_at": now,
            "updated_at": now,
        },
    ]
    for d in docs:
        q_col.update_one({"question_id": d["question_id"]}, {"$set": d}, upsert=True)
    return docs


def test_question_sanitization_strips_answers_and_metadata():
    """Active test display payload exposes ONLY question number, text, options, and marks."""
    raw = {
        "question_id": "Q1",
        "subject": "Indian Polity",
        "topic": "Writs",
        "difficulty": "Intermediate",
        "question_type": "Situational Questions",
        "source_name": "Wikipedia",
        "verification_status": "Approved",
        "question": "What does Mandamus command?",
        "options": ["Option A", "Option B"],
        "correct_answer": "Option B",
        "expected_answer": "Option B",
        "sample_answer": "Ideal answer",
        "explanation": "Detailed secret explanation",
    }
    clean = sanitize_question_for_test(raw, 1)
    assert set(clean.keys()) == {"question_number", "question_id", "question", "options", "marks"}
    assert "correct_answer" not in clean
    assert "explanation" not in clean
    assert "subject" not in clean
    assert "question_type" not in clean
    assert "source_name" not in clean


def test_countdown_timer_formatting_and_warning_thresholds():
    """Timer computes HH:MM:SS/MM:SS and fires 5-min warning, 1-min urgent alert, and expiry."""
    assert format_countdown(3665) == "01:01:05"
    assert format_countdown(299) == "04:59"
    assert format_countdown(0) == "00:00"

    start = datetime(2026, 12, 14, 10, 0, 0, tzinfo=timezone.utc)
    end = start + timedelta(minutes=10)

    t_early = compute_timer_status(start, end, 600, now=start + timedelta(minutes=1))
    assert t_early["formatted"] == "09:00"
    assert t_early["is_warning_5m"] is False
    assert t_early["is_critical_1m"] is False
    assert t_early["is_expired"] is False

    t_5m = compute_timer_status(start, end, 600, now=start + timedelta(minutes=6))
    assert t_5m["formatted"] == "04:00"
    assert t_5m["is_warning_5m"] is True
    assert t_5m["is_critical_1m"] is False

    t_1m = compute_timer_status(start, end, 600, now=start + timedelta(minutes=9, seconds=15))
    assert t_1m["formatted"] == "00:45"
    assert t_1m["is_critical_1m"] is True

    t_exp = compute_timer_status(start, end, 600, now=start + timedelta(minutes=11))
    assert t_exp["remaining_seconds"] == 0
    assert t_exp["formatted"] == "00:00"
    assert t_exp["is_expired"] is True


@pytest.mark.skipif(
    not is_real_mongo_online(),
    reason="Real MongoDB service is not currently running on localhost:27017."
)
def test_mongodb_timer_refresh_restoration_and_idempotent_grading():
    """
    Tests end-to-end backend mock test flow in Real MongoDB:
    1. Start timed attempt -> sanitized questions only
    2. Save partial answers & navigate -> persist in `active_mock_tests`
    3. Refresh restoration -> preserves original `start_time`, `end_time`, and answers
    4. Auto-timeout / manual submit -> grades strictly ONCE, saves `practice_sessions`, reveals answers only post-submit
    """
    db = get_database()
    init_db_indexes(db)
    full_docs = _seed_sample_mcqs()
    student = {"_id": "507f1f77bcf86cd799439099", "name": "Timer Tester", "email": TEST_MOCK_EMAIL}

    attempt = start_mock_test_attempt(
        student_doc=student,
        field_category="Government and Civil Services",
        specific_field="UPSC Civil Services (IAS, IPS, IFS, etc.)",
        query_category="Government and Civil Services",
        query_field="UPSC Civil Services (IAS, IPS, IFS, etc.)",
        subjects=["Indian Constitution and Polity"],
        topics=[],
        difficulties=["Beginner", "Intermediate", "Advanced"],
        question_types=["Multiple Choice Questions (MCQ)"],
        full_questions=full_docs,
        duration_seconds=300,
        is_evaluator=False,
    )
    assert "correct_answer" not in attempt["questions"][0]

    # Answer Q1 correctly, Q2 incorrectly, leave Q3 unattempted
    answers = {
        "MOCK-TEST-001": "B) Article 324",
        "MOCK-TEST-002": "A) Habeas Corpus",
    }
    assert sync_mock_test_progress(attempt["attempt_id"], answers, current_index=2) is True

    # Simulate browser refresh by restoring active attempt from MongoDB
    restored = get_active_unsubmitted_attempt(student["_id"], attempt_id=attempt["attempt_id"])
    assert restored is not None
    assert restored["attempt_id"] == attempt["attempt_id"]
    assert restored["user_answers"] == answers
    assert restored["current_index"] == 2

    # Submit at timeout deadline (auto_timeout)
    expired_time = restored["end_time"]
    res1 = finalize_and_grade_mock_test(
        attempt_doc=restored,
        user_answers=answers,
        submission_mode="auto_timeout",
        current_student=student,
        now_override=expired_time,
    )
    assert res1["submission_mode"] == "auto_timeout"
    assert res1["total"] == 3
    assert res1["attempted"] == 2
    assert res1["unattempted"] == 1
    assert res1["correct"] == 1
    assert res1["incorrect"] == 1
    assert res1["earned_marks"] == 2.0
    assert res1["max_marks"] == 6.0
    assert res1["remaining_seconds"] == 0
    assert res1["results"][0]["explanation"]

    # Calling finalize a second time MUST NOT insert a duplicate practice_session
    res2 = finalize_and_grade_mock_test(
        attempt_doc=restored,
        user_answers=answers,
        submission_mode="manual",
        current_student=student,
    )
    assert res2["attempt_id"] == res1["attempt_id"]
    p_col = get_practice_sessions_collection()
    assert p_col.count_documents({"student_email": TEST_MOCK_EMAIL}) == 1


@pytest.mark.skipif(
    not is_real_mongo_online(),
    reason="Real MongoDB service is not currently running on localhost:27017."
)
def test_testbook_ui_hides_answers_and_metadata_during_active_test():
    """AppTest renders active Testbook UI without leaking answers, explanations, or subject/type tags."""
    full_docs = _seed_sample_mcqs()
    student = {
        "_id": "eval_ready",
        "name": "UI Mock Student",
        "email": "ui.mock@preview.local",
        "selected_category": "Government and Civil Services",
        "selected_field": "UPSC Civil Services (IAS, IPS, IFS, etc.)",
    }
    attempt = start_mock_test_attempt(
        student_doc=student,
        field_category="Government and Civil Services",
        specific_field="UPSC Civil Services (IAS, IPS, IFS, etc.)",
        query_category="Government and Civil Services",
        query_field="UPSC Civil Services (IAS, IPS, IFS, etc.)",
        subjects=["Indian Constitution and Polity"],
        topics=[],
        difficulties=["Intermediate"],
        question_types=["Multiple Choice Questions (MCQ)"],
        full_questions=full_docs,
        duration_seconds=600,
        is_evaluator=True,
    )

    app_path = str(Path(__file__).resolve().parent.parent / "app.py")
    at = AppTest.from_file(app_path, default_timeout=15)
    at.session_state["current_student"] = student
    at.session_state["selected_category"] = "Government and Civil Services"
    at.session_state["selected_field"] = "UPSC Civil Services (IAS, IPS, IFS, etc.)"
    at.session_state["current_page"] = "Interview Question Generator"
    at.session_state["active_practice_test"] = attempt
    at.session_state["practice_user_answers"] = {}
    at.session_state["practice_test_submitted"] = False
    at.session_state["current_question_idx"] = 0
    at.run()

    assert not at.exception
    rendered = "\n".join(
        [getattr(e, "value", "") for e in at.markdown]
        + [getattr(e, "value", "") for e in at.caption]
        + [getattr(e, "label", "") for e in at.button]
    )

    assert "Question 1 of 3" in rendered
    assert "Election Commission of India" in rendered
    assert "Time Left:" in rendered
    assert "Question Palette" in rendered
    assert "Submit Test" in rendered

    # Forbidden metadata & answers must NEVER appear before submission
    assert "Subject:" not in rendered
    assert "Topic:" not in rendered
    assert "Level:" not in rendered
    assert "Type:" not in rendered
    assert "Constitutional Archive" not in rendered
    assert "Article 324 vests superintendence" not in rendered
    assert "Pending Verification" not in rendered

    # Submit test and verify Result Dashboard displays time metrics, score summary, and explanations
    res = finalize_and_grade_mock_test(
        attempt_doc=attempt,
        user_answers={"MOCK-TEST-001": "B) Article 324"},
        submission_mode="manual",
        current_student=student,
        is_evaluator=True,
    )
    at_res = AppTest.from_file(app_path, default_timeout=15)
    at_res.session_state["current_student"] = student
    at_res.session_state["selected_category"] = "Government and Civil Services"
    at_res.session_state["selected_field"] = "UPSC Civil Services (IAS, IPS, IFS, etc.)"
    at_res.session_state["current_page"] = "Interview Question Generator"
    at_res.session_state["active_practice_test"] = attempt
    at_res.session_state["practice_test_submitted"] = True
    at_res.session_state["practice_test_results"] = res
    at_res.run()

    assert not at_res.exception
    metric_labels = [getattr(m, "label", "") for m in at_res.metric]
    for expected_label in (
        "Time Allotted",
        "Time Taken",
        "Remaining Time",
        "Overall Performance",
        "Total Questions",
        "Attempted",
        "Unattempted",
        "Correct",
        "Incorrect",
    ):
        assert expected_label in metric_labels
    rev_text = "\n".join(getattr(e, "value", "") for e in at_res.markdown)
    assert "Article 324" in rev_text
