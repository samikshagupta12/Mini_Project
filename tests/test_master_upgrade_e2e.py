"""
Comprehensive Verification Tests for All AI INTERVIEW PREPARATION SYSTEM Upgrades:
1. Multi-subject & multi-difficulty online fallback integration (controlled batches, DB-first short-circuit)
2. Duplicate prevention, insufficient availability, provider failure resilience & Real MongoDB persistence
3. Testbook-style answer hiding, autosave, Mark for Review persistence, timer restoration, auto-timeout & Exit Without Saving
4. Security hardening (no hardcoded default admin password in settings, fail-closed env auth, no URL session_token, logout cleanup)
5. Simplified 6-item navigation & ZERO student-facing 'MongoDB' branding strings across all student UI views
"""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import pytest
from streamlit.testing.v1 import AppTest

import config.settings as settings
import utils.auth as auth_mod
from database.collections import (
    get_mock_tests_collection,
    get_practice_sessions_collection,
    get_questions_collection,
    get_sessions_collection,
    get_students_collection,
)
from services.mock_test_engine import (
    abandon_mock_test_attempt,
    compute_timer_status,
    finalize_and_grade_mock_test,
    get_active_unsubmitted_attempt,
    sanitize_question_for_test,
    start_mock_test_attempt,
    sync_mock_test_progress,
)
from services.question_retrieval_service import retrieve_with_online_fallback
from tests.conftest import is_real_mongo_online


APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")
TEST_E2E_SUBJECT_A = "__MasterUpgrade_SubjA__"
TEST_E2E_SUBJECT_B = "__MasterUpgrade_SubjB__"
TEST_E2E_EMAIL = "master.upgrade.student@test.edu"


@pytest.fixture(autouse=True)
def cleanup_master_upgrade_records():
    def _clean():
        q_col = get_questions_collection()
        m_col = get_mock_tests_collection()
        p_col = get_practice_sessions_collection()
        s_col = get_students_collection()
        u_col = get_sessions_collection()
        if q_col is not None:
            q_col.delete_many({"subject": {"$in": [TEST_E2E_SUBJECT_A, TEST_E2E_SUBJECT_B]}})
        if m_col is not None:
            m_col.delete_many({"student_email": TEST_E2E_EMAIL})
        if p_col is not None:
            p_col.delete_many({"student_email": TEST_E2E_EMAIL})
        if u_col is not None:
            u_col.delete_many({"student_email": TEST_E2E_EMAIL})
        if s_col is not None:
            s_col.delete_many({"email": TEST_E2E_EMAIL})

    _clean()
    yield
    _clean()


def _collect_all_ui_text(at: AppTest) -> str:
    chunks = []
    for attr in ("title", "header", "subheader", "markdown", "caption", "info", "success", "warning", "error"):
        for el in getattr(at, attr, []):
            val = getattr(el, "value", None)
            if isinstance(val, str):
                chunks.append(val)
        for el in getattr(at.sidebar, attr, []):
            val = getattr(el, "value", None)
            if isinstance(val, str):
                chunks.append(val)
    for btn in getattr(at, "button", []):
        lbl = getattr(btn, "label", None)
        if isinstance(lbl, str):
            chunks.append(lbl)
    return "\n".join(chunks)


# ---------------------------------------------------------------------------
# 1. SECURITY TESTS (ADMIN ENV FAIL-CLOSED + SESSION LOGOUT + NO URL TOKENS)
# ---------------------------------------------------------------------------

def test_no_hardcoded_default_admin_password_in_settings_and_fail_closed(monkeypatch):
    settings_src = (Path(__file__).resolve().parent.parent / "config" / "settings.py").read_text(encoding="utf-8")
    assert "admin123" not in settings_src
    assert 'ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@interviewprep.com")' not in settings_src

    monkeypatch.setattr(auth_mod, "ADMIN_EMAIL", "")
    monkeypatch.setattr(auth_mod, "ADMIN_PASSWORD", "")
    ok, admin_doc, msg = auth_mod.authenticate_admin("admin@interviewprep.com", "admin123")
    assert ok is False
    assert admin_doc is None
    assert "not configured" in msg.lower()


@pytest.mark.skipif(not is_real_mongo_online(), reason="Real MongoDB offline.")
def test_session_creation_logout_invalidation_and_no_url_token_in_login_flow():
    ok, student_doc, errs = auth_mod.register_student(
        {
            "name": "Upgrade Tester",
            "email": TEST_E2E_EMAIL,
            "education": "B.Tech / B.E. (Computer Science / IT)",
            "experience_level": "Student / College Fresher",
        },
        "ValidPass123",
    )
    assert ok is True, errs

    tok = auth_mod.create_user_session(student_doc, remember_me=True)
    assert tok
    assert auth_mod.validate_user_session(tok) is not None
    assert auth_mod.get_persisted_session_token() == tok

    # Sign out invalidates persistent token in DB & file
    assert auth_mod.invalidate_user_session(session_token=tok, student_id=student_doc["_id"]) is True
    assert auth_mod.validate_user_session(tok) is None
    assert auth_mod.get_persisted_session_token() is None

    # Ensure login & app.py source do not write or read session_token in URL query parameters
    app_src = (Path(__file__).resolve().parent.parent / "app.py").read_text(encoding="utf-8")
    login_src = (Path(__file__).resolve().parent.parent / "modules" / "login.py").read_text(encoding="utf-8")
    assert 'query_params["session_token"]' not in app_src
    assert 'query_params.get("session_token")' not in app_src
    assert "query_params" not in login_src


# ---------------------------------------------------------------------------
# 2. MULTI-SUBJECT & MULTI-DIFFICULTY ONLINE FALLBACK + DEDUP + RESILIENCE
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not is_real_mongo_online(), reason="Real MongoDB offline.")
def test_multi_subject_multi_difficulty_online_fallback_dedup_and_short_circuit(monkeypatch):
    import services.question_retrieval_service as qrs

    observed_calls = []

    def fake_fetch(field_category, specific_field, subject, topic, difficulty, question_types, max_results=6):
        observed_calls.append((subject, difficulty))
        return {
            "questions": [
                {
                    "question": f"Explain core principle of {subject} at {difficulty} level in practical interviews?",
                    "question_type": "Multiple Choice Questions (MCQ)",
                    "options": {
                        "A": f"{subject} Option A ({difficulty})",
                        "B": f"{subject} Option B ({difficulty})",
                        "C": f"{subject} Option C ({difficulty})",
                        "D": f"{subject} Option D ({difficulty})",
                    },
                    "correct_answer": "A",
                    "explanation": f"Verified explanation for {subject} ({difficulty}).",
                    "answer_verified": True,
                    "source_name": "Test Provider",
                    "source_url": "https://example.org/edu",
                    "difficulty": difficulty,
                }
            ],
            "provider_statuses": {"TestProvider": "OK"},
            "errors": [],
        }

    monkeypatch.setattr(qrs, "fetch_online_questions", fake_fetch)

    rep = retrieve_with_online_fallback(
        field_category="Technical and IT",
        specific_field="Software Developer",
        subjects=[TEST_E2E_SUBJECT_A, TEST_E2E_SUBJECT_B],
        topics=None,
        difficulties=["Beginner", "Intermediate"],
        question_types=["Multiple Choice Questions (MCQ)"],
        requested_count=4,
        shuffle=False,
    )

    assert rep["online_triggered"] is True
    assert rep["db_count_before"] == 0
    assert rep["newly_stored_count"] == 4
    assert rep["duplicates_skipped_count"] == 0
    assert rep["online_rejected_count"] == 0
    assert rep["total_available_after"] == 4
    assert len(rep["questions"]) == 4

    # Verified loop visited ALL combinations across both subjects AND both difficulties
    assert (TEST_E2E_SUBJECT_A, "Beginner") in observed_calls
    assert (TEST_E2E_SUBJECT_B, "Beginner") in observed_calls
    assert (TEST_E2E_SUBJECT_A, "Intermediate") in observed_calls
    assert (TEST_E2E_SUBJECT_B, "Intermediate") in observed_calls
    assert "MongoDB" not in rep["status_message"]

    # Subsequent call when DB already satisfies requested_count MUST short-circuit (no unnecessary API calls!)
    observed_calls.clear()
    rep2 = retrieve_with_online_fallback(
        field_category="Technical and IT",
        specific_field="Software Developer",
        subjects=[TEST_E2E_SUBJECT_A, TEST_E2E_SUBJECT_B],
        difficulties=["Beginner", "Intermediate"],
        question_types=["Multiple Choice Questions (MCQ)"],
        requested_count=4,
    )
    assert rep2["online_triggered"] is False
    assert len(observed_calls) == 0
    assert len(rep2["questions"]) == 4

    # Force re-fetch of exact same items: duplicate prevention skips all 4 cleanly
    rep3 = retrieve_with_online_fallback(
        field_category="Technical and IT",
        specific_field="Software Developer",
        subjects=[TEST_E2E_SUBJECT_A, TEST_E2E_SUBJECT_B],
        difficulties=["Beginner", "Intermediate"],
        question_types=["Multiple Choice Questions (MCQ)"],
        requested_count=4,
        force_online_fetch=True,
    )
    assert rep3["newly_stored_count"] == 0
    assert rep3["duplicates_skipped_count"] == 4


@pytest.mark.skipif(not is_real_mongo_online(), reason="Real MongoDB offline.")
def test_provider_failure_and_insufficient_availability_graceful(monkeypatch):
    import services.question_retrieval_service as qrs

    def failing_fetch(**kwargs):
        raise RuntimeError("Upstream provider offline")

    monkeypatch.setattr(qrs, "fetch_online_questions", failing_fetch)

    rep = retrieve_with_online_fallback(
        field_category="Technical and IT",
        specific_field="Software Developer",
        subjects=[TEST_E2E_SUBJECT_A],
        difficulties=["Advanced"],
        question_types=["Multiple Choice Questions (MCQ)"],
        requested_count=10,
    )
    assert rep["online_triggered"] is True
    assert rep["questions"] == []
    assert rep["total_available_after"] == 0
    assert rep["error_message"] is not None


# ---------------------------------------------------------------------------
# 3. TESTBOOK ANSWER HIDING, AUTOSAVE, MARK FOR REVIEW, RESTORE, AUTO-TIMEOUT & EXIT
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not is_real_mongo_online(), reason="Real MongoDB offline.")
def test_mock_test_mark_for_review_autosave_restore_auto_timeout_and_exit():
    ok, student_doc, _ = auth_mod.register_student(
        {
            "name": "Mock Timer Tester",
            "email": TEST_E2E_EMAIL,
            "education": "B.Tech / B.E. (Computer Science / IT)",
            "experience_level": "Student / College Fresher",
        },
        "ValidPass123",
    )
    assert ok is True

    q_col = get_questions_collection()
    now = datetime.now(timezone.utc)
    q1_id = "UPG-MOCK-Q1"
    q2_id = "UPG-MOCK-Q2"
    q_col.insert_many([
        {
            "question_id": q1_id,
            "field_category": "Technical and IT",
            "specific_field": "Software Developer",
            "subject": TEST_E2E_SUBJECT_A,
            "topic": "Locking",
            "difficulty": "Beginner",
            "question_type": "Multiple Choice Questions (MCQ)",
            "question": "Which lock prevents multiple writers simultaneously?",
            "options": {"A": "Mutex", "B": "Read Lock", "C": "Cache", "D": "Pipe"},
            "correct_answer": "A",
            "explanation": "A mutex allows mutually exclusive access.",
            "verified": True,
            "is_active": True,
            "created_at": now,
            "updated_at": now,
        },
        {
            "question_id": q2_id,
            "field_category": "Technical and IT",
            "specific_field": "Software Developer",
            "subject": TEST_E2E_SUBJECT_A,
            "topic": "Paging",
            "difficulty": "Beginner",
            "question_type": "Multiple Choice Questions (MCQ)",
            "question": "What triggers a page fault?",
            "options": {"A": "Hit in TLB", "B": "Page not in physical RAM", "C": "Fast clock", "D": "CPU halt"},
            "correct_answer": "B",
            "explanation": "Page fault occurs when mapped page is absent from main memory.",
            "verified": True,
            "is_active": True,
            "created_at": now,
            "updated_at": now,
        },
    ])
    full_qs = list(q_col.find({"question_id": {"$in": [q1_id, q2_id]}}))

    # Answer hiding check
    san = sanitize_question_for_test(full_qs[0], 1)
    assert "correct_answer" not in san
    assert "explanation" not in san
    assert "difficulty" not in san
    assert "subject" not in san

    # Start attempt 1: autosave answers, current index, and marked_for_review -> refresh restore preserves all + timer
    att1 = start_mock_test_attempt(
        student_doc=student_doc,
        field_category="Technical and IT",
        specific_field="Software Developer",
        query_category="Technical and IT",
        query_field="Software Developer",
        subjects=[TEST_E2E_SUBJECT_A],
        topics=[],
        difficulties=["Beginner"],
        question_types=["Multiple Choice Questions (MCQ)"],
        full_questions=full_qs,
        duration_seconds=600,
        is_evaluator=False,
    )
    orig_end = att1["end_time"]
    assert sync_mock_test_progress(
        att1["attempt_id"],
        {q1_id: "A. Mutex"},
        current_index=1,
        marked_for_review=[q2_id],
    ) is True

    restored = get_active_unsubmitted_attempt(student_doc["_id"], attempt_id=att1["attempt_id"])
    assert restored is not None
    assert restored["user_answers"] == {q1_id: "A. Mutex"}
    assert restored["current_index"] == 1
    assert restored["marked_for_review"] == [q2_id]
    assert compute_timer_status(restored["start_time"], restored["end_time"], restored["duration_seconds"])["remaining_seconds"] > 0

    # Auto-timeout grading completes once idempotently and unlocks review answers
    res1 = finalize_and_grade_mock_test(
        attempt_doc=restored,
        user_answers=restored["user_answers"],
        submission_mode="auto_timeout",
        current_student=student_doc,
    )
    assert res1["submission_mode"] == "auto_timeout"
    assert res1["correct"] == 1
    assert res1["unattempted"] == 1
    assert len(res1["results"]) == 2
    assert res1["results"][0]["explanation"]

    # Calling finalize a second time must return identical result without creating duplicate practice session
    res2 = finalize_and_grade_mock_test(
        attempt_doc=restored,
        user_answers={},
        submission_mode="manual",
        current_student=student_doc,
    )
    assert res2["correct"] == 1
    p_col = get_practice_sessions_collection()
    assert p_col.count_documents({"student_email": TEST_E2E_EMAIL}) == 1

    # Start attempt 2 then Exit Without Saving -> discards attempt 2 while attempt 1 practice session remains intact
    att2 = start_mock_test_attempt(
        student_doc=student_doc,
        field_category="Technical and IT",
        specific_field="Software Developer",
        query_category="Technical and IT",
        query_field="Software Developer",
        subjects=[TEST_E2E_SUBJECT_A],
        topics=[],
        difficulties=["Beginner"],
        question_types=["Multiple Choice Questions (MCQ)"],
        full_questions=full_qs,
        duration_seconds=300,
        is_evaluator=False,
    )
    assert abandon_mock_test_attempt(att2["attempt_id"], student_id=student_doc["_id"]) is True
    assert get_active_unsubmitted_attempt(student_doc["_id"]) is None
    assert p_col.count_documents({"student_email": TEST_E2E_EMAIL}) == 1


# ---------------------------------------------------------------------------
# 4. STUDENT UI DATABASE BRANDING ("MongoDB" MUST NOT APPEAR) & 6-ITEM NAV
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not is_real_mongo_online(), reason="Real MongoDB offline.")
def test_student_ui_pages_hide_mongodb_branding_and_use_simplified_nav():
    student = {
        "_id": "eval_ready",
        "name": "Branding Checker",
        "email": TEST_E2E_EMAIL,
        "selected_category": "Government and Civil Services",
        "selected_field": "UPSC Civil Services (IAS, IPS, IFS, etc.)",
        "experience_level": "Student / College Fresher",
    }

    # Public login page
    at_guest = AppTest.from_file(APP_PATH, default_timeout=15)
    at_guest.run()
    assert not at_guest.exception
    assert "mongodb" not in _collect_all_ui_text(at_guest).lower()

    # Check all 6 simplified student views
    for page_name in (
        "Home",
        "Practice Questions",
        "Previous Year Questions",
        "Learning Roadmap",
        "Progress and History",
        "Profile",
    ):
        at = AppTest.from_file(APP_PATH, default_timeout=15)
        at.session_state["current_student"] = student
        at.session_state["selected_category"] = "Government and Civil Services"
        at.session_state["selected_field"] = "UPSC Civil Services (IAS, IPS, IFS, etc.)"
        at.session_state["current_page"] = page_name
        at.run()
        assert not at.exception, f"Exception rendering {page_name}: {at.exception}"
        page_text = _collect_all_ui_text(at)
        assert "mongodb" not in page_text.lower(), f"Found student-facing 'MongoDB' on page '{page_name}'"


# ---------------------------------------------------------------------------
# 5. AUDIT REGRESSION TESTS (ISOLATION, TECH PRACTICE FLOW, ALIASES, ML SANITIZATION)
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not is_real_mongo_online(), reason="Real MongoDB offline.")
def test_student_profile_prevents_cross_user_switching_and_isolation():
    """Student Profile MUST NOT expose other students' accounts or passwordless switching tabs."""
    student_a = {
        "_id": "eval_ready",
        "name": "Isolated Student A",
        "email": TEST_E2E_EMAIL,
        "selected_category": "Technical and IT",
        "selected_field": "Software Developer",
        "experience_level": "Student / College Fresher",
    }
    at = AppTest.from_file(APP_PATH, default_timeout=15)
    at.session_state["current_student"] = student_a
    at.session_state["selected_category"] = "Technical and IT"
    at.session_state["selected_field"] = "Software Developer"
    at.session_state["current_page"] = "Profile"
    at.run()
    assert not at.exception

    ui_txt = _collect_all_ui_text(at)
    assert "Switch Profile (Evaluator Mode)" not in ui_txt
    assert "Switch to Selected Account" not in ui_txt


@pytest.mark.skipif(not is_real_mongo_online(), reason="Real MongoDB offline.")
def test_technical_student_roadmap_analytics_and_history_use_practice_sessions():
    """Technical & IT students without legacy assessments still see roadmap, analytics, and history from practice tests."""
    ok, student_doc, errs = auth_mod.register_student(
        {
            "name": "Tech Flow Student",
            "email": TEST_E2E_EMAIL,
            "education": "B.Tech / B.E. (Computer Science / IT)",
            "experience_level": "Student / College Fresher",
        },
        "ValidPass123",
    )
    assert ok is True, errs

    from database.question_service import record_practice_session
    record_practice_session(
        student_id=student_doc["_id"],
        student_email=TEST_E2E_EMAIL,
        field_category="Technical and IT",
        specific_field="Software Developer",
        subject="Computer Networks",
        topics=["OSI Model"],
        difficulty="Beginner",
        question_types=["Multiple Choice Questions (MCQ)"],
        question_results=[
            {"question_id": "T-1", "topic": "OSI Model", "subject": "Computer Networks", "is_correct": True, "attempted": True},
        ],
        total_time_seconds=45,
    )

    for page_name in ("Learning Roadmap", "Progress and History"):
        at = AppTest.from_file(APP_PATH, default_timeout=15)
        at.session_state["current_student"] = student_doc
        at.session_state["selected_category"] = "Technical and IT"
        at.session_state["selected_field"] = "Software Developer"
        at.session_state["current_page"] = page_name
        at.run()
        assert not at.exception, f"Error on {page_name}: {at.exception}"
        page_txt = _collect_all_ui_text(at)
        assert "No assessment records found yet" not in page_txt
        assert "No performance history available yet" not in page_txt


@pytest.mark.skipif(not is_real_mongo_online(), reason="Real MongoDB offline.")
def test_taxonomy_aliases_expose_real_questions_across_domains():
    from database.taxonomy import get_subjects_for_field
    from services.question_retrieval_service import resolve_query_scope

    for cat, fld, min_expected in (
        ("Government and Civil Services", "UPSC Civil Services (IAS, IPS, IFS, etc.)", 300),
        ("Government and Civil Services", "Banking (IBPS, SBI, RBI)", 250),
        ("Government and Civil Services", "SSC", 180),
        ("Government and Civil Services", "Defence Services", 100),
        ("Engineering", "Mechanical Engineering", 50),
        ("Medical and Healthcare", "Nursing", 50),
        ("Technical and IT", "Frontend Development", 200),
        ("Law and Judiciary", "Judiciary", 100),
    ):
        _, _, cnt = resolve_query_scope(cat, fld, get_subjects_for_field(cat, fld), None, None, None)
        assert cnt >= min_expected, f"Expected >= {min_expected} for {fld}, got {cnt}"


def test_ml_predict_readiness_validates_and_sanitizes_inputs():
    from ml.predict import predict_readiness

    with pytest.raises(ValueError):
        predict_readiness(None)

    res = predict_readiness({
        "Python Programming": 140.0,
        "Data Structures and Algorithms": -20.0,
        "Object-Oriented Programming": "bad_value",
        "Operating Systems": None,
        "Computer Networks": True,
    })
    assert res["prediction"] in ("Interview Ready", "Intermediate / Partially Ready", "Beginner / Needs Improvement")
    assert 0.0 <= res["overall_average"] <= 100.0
