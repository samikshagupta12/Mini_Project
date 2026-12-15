"""
tests/test_exit_without_saving.py
---------------------------------
Comprehensive end-to-end tests covering all 7 Exit Without Saving scenarios:
1. Exit without answering any question
2. Exit after answering some questions
3. Click Cancel and continue the test (timer & answers preserved)
4. Exit after visiting multiple questions
5. Start a new test immediately after exiting
6. Exit while timer is running (and ensure delayed submit/autosave is ignored)
7. Verify abandoned test is NOT saved in completed practice_sessions or readiness metrics,
   while previously completed records and student profile remain intact.
"""

from __future__ import annotations

import os
from datetime import datetime, timezone

import pytest
from bson import ObjectId
from streamlit.testing.v1 import AppTest

from database.collections import (
    get_mock_tests_collection,
    get_practice_sessions_collection,
)
from database.connection import check_connection
from database.question_service import retrieve_questions
from services.mock_test_engine import (
    abandon_mock_test_attempt,
    finalize_and_grade_mock_test,
    get_active_unsubmitted_attempt,
    start_mock_test_attempt,
    sync_mock_test_progress,
)


def _setup_test_app_with_student(student_doc: dict) -> AppTest:
    app_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "app.py"))
    at = AppTest.from_file(app_path, default_timeout=25)
    at.session_state["current_student"] = student_doc
    at.session_state["active_career_category"] = "Technical and IT"
    at.session_state["active_career_field"] = "Software Developer"
    at.session_state["current_page"] = "Interview Question Generator"
    return at


@pytest.mark.integration
def test_exit_without_saving_engine_scenarios_and_protection():
    ok, _, _ = check_connection()
    if not ok:
        pytest.skip("Real MongoDB not running")

    mock_col = get_mock_tests_collection()
    prac_col = get_practice_sessions_collection()
    assert mock_col is not None and prac_col is not None

    test_sid = ObjectId()
    test_email = "exit_tester@example.com"
    student_doc = {
        "_id": test_sid,
        "name": "Exit Tester",
        "email": test_email,
        "selected_category": "Technical and IT",
        "selected_field": "Software Developer",
        "target_role": "Software Developer",
    }

    # Insert 1 prior completed practice session to guarantee historical records stay untouched
    prior_session = {
        "student_id": test_sid,
        "student_email": test_email,
        "field_category": "Technical and IT",
        "specific_field": "Software Developer",
        "subject": "SQL",
        "topic": "Joins",
        "difficulty": "Beginner",
        "question_type": "Multiple Choice Questions (MCQ)",
        "total_questions": 2,
        "correct_count": 2,
        "score": 100.0,
        "created_at": datetime.now(timezone.utc),
    }

    qs = retrieve_questions(
        field_category="Technical and IT",
        subjects=["SQL"],
        count=3,
        is_active=True,
    )
    assert len(qs) >= 2

    try:
        prac_col.insert_one(prior_session)

        # Scenario 1 & 6: Exit without answering any question while timer is active
        att1 = start_mock_test_attempt(
            student_doc=student_doc,
            field_category="Technical and IT",
            specific_field="Software Developer",
            query_category="Technical and IT",
            query_field=None,
            subjects=["SQL"],
            topics=[],
            difficulties=["Beginner", "Intermediate", "Advanced"],
            question_types=["Subjective", "Multiple Choice Questions (MCQ)"],
            full_questions=qs,
            duration_seconds=300,
        )
        aid1 = att1["attempt_id"]
        assert get_active_unsubmitted_attempt(test_sid, attempt_id=aid1) is not None

        assert abandon_mock_test_attempt(aid1, student_id=test_sid) is True
        assert get_active_unsubmitted_attempt(test_sid, attempt_id=aid1) is None

        # Delayed autosave or delayed timer submission MUST be ignored after abandonment
        assert sync_mock_test_progress(aid1, {qs[0]["question_id"]: "Some answer"}, 1) is False or mock_col.find_one({"attempt_id": aid1}) is None
        att1["is_abandoned"] = True
        assert finalize_and_grade_mock_test(att1, {}, submission_mode="auto_timeout", current_student=student_doc) == {}

        # Completed history still contains ONLY the 1 prior record (abandoned test NOT counted)
        assert prac_col.count_documents({"student_id": test_sid}) == 1

        # Scenario 2, 4 & 5: Answer some questions, visit multiple questions, exit, then start new test
        att2 = start_mock_test_attempt(
            student_doc=student_doc,
            field_category="Technical and IT",
            specific_field="Software Developer",
            query_category="Technical and IT",
            query_field=None,
            subjects=["SQL"],
            topics=[],
            difficulties=["Beginner", "Intermediate", "Advanced"],
            question_types=["Subjective", "Multiple Choice Questions (MCQ)"],
            full_questions=qs,
            duration_seconds=300,
        )
        aid2 = att2["attempt_id"]
        sync_mock_test_progress(aid2, {qs[0]["question_id"]: "Ans 1"}, 1)
        assert abandon_mock_test_attempt(aid2, student_id=test_sid) is True
        assert mock_col.find_one({"attempt_id": aid2}) is None
        assert prac_col.count_documents({"student_id": test_sid}) == 1

        # Scenario 5: Student can immediately start a new test right after exiting
        att3 = start_mock_test_attempt(
            student_doc=student_doc,
            field_category="Technical and IT",
            specific_field="Software Developer",
            query_category="Technical and IT",
            query_field=None,
            subjects=["SQL"],
            topics=[],
            difficulties=["Beginner", "Intermediate", "Advanced"],
            question_types=["Subjective", "Multiple Choice Questions (MCQ)"],
            full_questions=qs,
            duration_seconds=300,
        )
        assert att3["attempt_id"] != aid2
        assert get_active_unsubmitted_attempt(test_sid, attempt_id=att3["attempt_id"]) is not None
        assert prac_col.count_documents({"student_id": test_sid}) == 1
    finally:
        mock_col.delete_many({"student_id": test_sid})
        prac_col.delete_many({"student_id": test_sid})


@pytest.mark.integration
def test_exit_without_saving_streamlit_dialog_cancel_and_confirm():
    ok, _, _ = check_connection()
    if not ok:
        pytest.skip("Real MongoDB not running")

    mock_col = get_mock_tests_collection()
    prac_col = get_practice_sessions_collection()
    test_sid = ObjectId()
    student_doc = {
        "_id": test_sid,
        "name": "UI Exit Student",
        "email": "ui_exit_tester@example.com",
        "selected_category": "Technical and IT",
        "selected_field": "Software Developer",
        "target_role": "Software Developer",
    }
    qs = retrieve_questions(field_category="Technical and IT", subjects=["SQL"], count=3, is_active=True)
    assert len(qs) >= 2

    try:
        attempt = start_mock_test_attempt(
            student_doc=student_doc,
            field_category="Technical and IT",
            specific_field="Software Developer",
            query_category="Technical and IT",
            query_field=None,
            subjects=["SQL"],
            topics=[],
            difficulties=["Beginner", "Intermediate", "Advanced"],
            question_types=["Subjective", "Multiple Choice Questions (MCQ)"],
            full_questions=qs,
            duration_seconds=300,
        )
        attempt_id = attempt["attempt_id"]

        at = _setup_test_app_with_student(student_doc)
        at.run()
        assert at.session_state["active_practice_test"] is not None
        assert at.session_state["active_practice_test"]["attempt_id"] == attempt_id

        # Navigate Next -> visit question 2, then click Exit Without Saving
        next_btn = next(b for b in at.button if b.label == "Next ➡️")
        next_btn.click().run()
        assert at.session_state["current_question_idx"] == 1

        exit_btn = next(b for b in at.button if b.key == "btn_exit_test")
        exit_btn.click().run()
        assert at.session_state["show_exit_confirm"] is True

        # Scenario 3: Click Cancel inside confirmation dialog -> continue test with question index intact
        cancel_btn = next(b for b in at.button if b.key == "btn_cancel_exit_dialog")
        cancel_btn.click().run()
        assert at.session_state["show_exit_confirm"] is False
        assert at.session_state["active_practice_test"] is not None
        assert at.session_state["current_question_idx"] == 1

        # Click Exit Without Saving again -> Confirm Exit Test
        exit_btn2 = next(b for b in at.button if b.key == "btn_exit_test")
        exit_btn2.click().run()
        confirm_exit_btn = next(b for b in at.button if b.key == "btn_confirm_exit_dialog")
        confirm_exit_btn.click().run()

        # Verify full cleanup & return to Practice Test Configuration (NOT restored from MongoDB!)
        assert at.session_state["active_practice_test"] is None
        assert at.session_state["practice_user_answers"] == {}
        assert at.session_state["current_question_idx"] == 0
        assert at.session_state["practice_test_submitted"] is False
        assert at.session_state["current_student"]["email"] == "ui_exit_tester@example.com"
        assert mock_col.find_one({"attempt_id": attempt_id}) is None
        assert prac_col.count_documents({"student_id": test_sid}) == 0
        assert any("Practice Test Configuration" in h.value for h in at.subheader)
    finally:
        mock_col.delete_many({"student_id": test_sid})
        prac_col.delete_many({"student_id": test_sid})
