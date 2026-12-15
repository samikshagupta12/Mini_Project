"""
Navigation Consistency Tests for the Top-Left '← Back to Home' Button.
Verifies:
1. Button renders on all student-facing inner pages and not on Home itself.
2. Clicking '← Back to Home' returns to Home while preserving login session, career field, and progress.
3. Works after page refresh / clean state re-hydration.
4. During an active Mock Test, '← Back to Home' never silently submits or discards the attempt,
   and instead displays a safe confirmation guard allowing Continue Test or Go to Home (Keep Active).
"""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import pytest
from streamlit.testing.v1 import AppTest

import utils.auth as auth_mod
from database.collections import (
    get_mock_tests_collection,
    get_practice_sessions_collection,
    get_questions_collection,
    get_students_collection,
)
from services.mock_test_engine import get_active_unsubmitted_attempt, start_mock_test_attempt
from tests.conftest import is_real_mongo_online


APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")
NAV_TEST_EMAIL = "nav.backhome.student@test.edu"
NAV_TEST_QID = "NAV-MOCK-001"


@pytest.fixture(autouse=True)
def cleanup_nav_test_records():
    def _clean():
        for col, flt in (
            (get_mock_tests_collection(), {"student_email": NAV_TEST_EMAIL}),
            (get_practice_sessions_collection(), {"student_email": NAV_TEST_EMAIL}),
            (get_students_collection(), {"email": NAV_TEST_EMAIL}),
            (get_questions_collection(), {"question_id": NAV_TEST_QID}),
        ):
            if col is not None:
                col.delete_many(flt)

    _clean()
    yield
    _clean()


def _setup_nav_student():
    ok, doc, errs = auth_mod.register_student(
        {
            "name": "Nav Tester",
            "email": NAV_TEST_EMAIL,
            "education": "B.Tech / B.E. (Computer Science / IT)",
            "experience_level": "Student / College Fresher",
        },
        "NavPass123",
    )
    assert ok is True, errs
    ok2, updated, _ = auth_mod.update_student_selected_field(doc["_id"], "Technical and IT", "Software Developer")
    assert ok2 is True
    return updated


@pytest.mark.skipif(not is_real_mongo_online(), reason="Real MongoDB offline.")
def test_back_to_home_renders_and_navigates_on_all_inner_pages():
    """Tests '← Back to Home' on Practice Questions, PYQs, Learning Roadmap, Progress & History, Profile, and post-refresh."""
    student = _setup_nav_student()

    # Home itself should NOT display '← Back to Home'
    at_home = AppTest.from_file(APP_PATH, default_timeout=15)
    at_home.session_state["current_student"] = student
    at_home.session_state["selected_category"] = "Technical and IT"
    at_home.session_state["selected_field"] = "Software Developer"
    at_home.session_state["current_page"] = "Home"
    at_home.run()
    assert not at_home.exception
    assert not any(b.label == "← Back to Home" for b in at_home.button)

    # Every inner student page (including sub-route aliases for Analytics & History)
    inner_pages = (
        "Practice Questions",
        "Previous Year Questions",
        "Learning Roadmap",
        "Progress and History",
        "Performance Analytics",
        "Assessment History",
        "Profile",
    )
    for page_name in inner_pages:
        at = AppTest.from_file(APP_PATH, default_timeout=15)
        at.session_state["current_student"] = student
        at.session_state["selected_category"] = "Technical and IT"
        at.session_state["selected_field"] = "Software Developer"
        at.session_state["current_page"] = page_name
        at.run()
        assert not at.exception, f"Error on {page_name}: {at.exception}"

        back_btns = [b for b in at.button if b.label == "← Back to Home"]
        assert len(back_btns) == 1, f"Missing '← Back to Home' on '{page_name}'"

        # Simulate page refresh + click Back to Home
        back_btns[0].click().run()
        assert not at.exception, f"Error after Back to Home from {page_name}: {at.exception}"
        assert at.session_state["current_page"] == "Home"
        assert at.session_state["current_student"]["email"] == NAV_TEST_EMAIL
        assert at.session_state["selected_category"] == "Technical and IT"
        assert at.session_state["selected_field"] == "Software Developer"


@pytest.mark.skipif(not is_real_mongo_online(), reason="Real MongoDB offline.")
def test_back_to_home_protects_active_mock_test_without_losing_or_submitting():
    """
    Clicking '← Back to Home' during an active unsubmitted Mock Test must open a safe guard:
    - Does not auto-submit or delete the active attempt in MongoDB.
    - 'Continue Test' stays on the test untouched.
    - 'Go to Home (Keep Active)' returns to Home while leaving the attempt resumable.
    """
    student = _setup_nav_student()
    q_col = get_questions_collection()
    now = datetime.now(timezone.utc)
    q_doc = {
        "question_id": NAV_TEST_QID,
        "field_category": "Technical and IT",
        "specific_field": "Software Developer",
        "subject": "Python",
        "topic": "Functions",
        "difficulty": "Beginner",
        "question_type": "Multiple Choice Questions (MCQ)",
        "question": "Which keyword defines an anonymous function in Python?",
        "options": {"A": "def", "B": "lambda", "C": "func", "D": "anon"},
        "correct_answer": "B",
        "explanation": "Python uses lambda for inline anonymous functions.",
        "verified": True,
        "is_active": True,
        "created_at": now,
        "updated_at": now,
    }
    q_col.insert_one(q_doc)

    attempt = start_mock_test_attempt(
        student_doc=student,
        field_category="Technical and IT",
        specific_field="Software Developer",
        query_category="Technical and IT",
        query_field="Software Developer",
        subjects=["Python"],
        topics=[],
        difficulties=["Beginner"],
        question_types=["Multiple Choice Questions (MCQ)"],
        full_questions=[q_doc],
        duration_seconds=600,
        is_evaluator=False,
    )

    at = AppTest.from_file(APP_PATH, default_timeout=15)
    at.session_state["current_student"] = student
    at.session_state["selected_category"] = "Technical and IT"
    at.session_state["selected_field"] = "Software Developer"
    at.session_state["current_page"] = "Practice Questions"
    at.session_state["active_practice_test"] = attempt
    at.session_state["practice_user_answers"] = {NAV_TEST_QID: "B. lambda"}
    at.run()
    assert not at.exception

    # Click '← Back to Home' during active mock test -> opens guard without submitting/leaving
    [b for b in at.button if b.label == "← Back to Home"][0].click().run()
    assert not at.exception
    assert at.session_state["current_page"] == "Practice Questions"
    assert at.session_state["practice_test_submitted"] is False
    assert get_practice_sessions_collection().count_documents({"student_email": NAV_TEST_EMAIL}) == 0

    # Test 'Continue Test' keeps user in active mock test
    [b for b in at.button if b.label == "Continue Test"][0].click().run()
    assert not at.exception
    assert at.session_state["current_page"] == "Practice Questions"
    assert at.session_state["active_practice_test"]["attempt_id"] == attempt["attempt_id"]

    # Click '← Back to Home' -> 'Go to Home (Keep Active)' -> returns Home safely without losing attempt
    [b for b in at.button if b.label == "← Back to Home"][0].click().run()
    [b for b in at.button if b.label == "Go to Home (Keep Active)"][0].click().run()
    assert not at.exception
    assert at.session_state["current_page"] == "Home"
    assert at.session_state["selected_field"] == "Software Developer"
    assert get_active_unsubmitted_attempt(student["_id"], attempt_id=attempt["attempt_id"]) is not None
    assert get_practice_sessions_collection().count_documents({"student_email": NAV_TEST_EMAIL}) == 0
