"""
Unit and Integration Tests for Isolated 1-Click Evaluator Testing Mode.
Verifies:
1. Predefined sample candidate profiles represent distinct preparation levels.
2. Actual Decision Tree Classifier executes dynamically on candidate scores (never hardcoded).
3. Personalized learning roadmaps & analytics are generated dynamically for evaluator sessions.
4. Evaluator sessions are isolated in Streamlit session_state and NEVER create fake student
   accounts or write to production MongoDB student collections.
5. Normal student registration & login remain completely unaffected.
"""
import pytest
import streamlit as st

from utils.evaluator_mode import (
    EVALUATOR_PROFILES,
    get_evaluator_profiles,
    build_evaluator_session_bundle,
)
from utils import session_manager
from modules.computation_engine import compute_entire_program
from modules import skill_assessment
from utils.helpers import calculate_assessment_metrics
from utils.auth import register_student, authenticate_student
from database.collections import (
    get_students_collection,
    get_assessments_collection,
    get_readiness_collection,
    get_roadmaps_collection,
    get_practice_sessions_collection,
    get_sessions_collection,
    get_research_data_collection,
)
from tests.conftest import is_real_mongo_online


TEST_ISOLATION_EMAIL = "eval.isolation.student@test.edu"


class _SessionStateMock(dict):
    """Mimics Streamlit's attribute-and-dict SessionState proxy for unit tests."""

    def __getattr__(self, key):
        try:
            return self[key]
        except KeyError as exc:
            raise AttributeError(key) from exc

    def __setattr__(self, key, value):
        self[key] = value

    def __delattr__(self, key):
        try:
            del self[key]
        except KeyError as exc:
            raise AttributeError(key) from exc


@pytest.fixture
def clean_session(monkeypatch):
    """Provides an isolated in-memory st.session_state dict for non-Streamlit test runs."""
    mock_state = _SessionStateMock()
    monkeypatch.setattr(st, "session_state", mock_state)
    monkeypatch.setattr(session_manager.st, "session_state", mock_state)
    session_manager.init_session_state()
    return mock_state


@pytest.fixture
def cleanup_test_student():
    """Ensures temporary student auth isolation test record is removed before/after."""
    col = get_students_collection()
    if col is not None:
        col.delete_many({"email": TEST_ISOLATION_EMAIL})
    yield
    col = get_students_collection()
    if col is not None:
        col.delete_many({"email": TEST_ISOLATION_EMAIL})


def test_evaluator_profiles_structure():
    """All three evaluator sample profiles exist with complete metadata and 10 skill scores."""
    profiles = get_evaluator_profiles()
    assert len(profiles) == 3

    keys = [p["archetype_key"] for p in profiles]
    assert keys == ["ready", "intermediate", "developing"]

    for p in profiles:
        assert p["name"]
        assert p["target_role"]
        assert p["specific_field"]
        assert len(p["previous_scores"]) == 10
        assert len(p["latest_scores"]) == 10


def test_evaluator_profiles_produce_distinct_dynamic_ml_predictions():
    """Decision Tree executes live on each candidate profile and outputs distinct readiness labels."""
    ready_bundle = build_evaluator_session_bundle("ready")
    inter_bundle = build_evaluator_session_bundle("intermediate")
    dev_bundle = build_evaluator_session_bundle("developing")

    assert ready_bundle["eval_store"]["ml_result"]["prediction"] == "Interview Ready"
    assert inter_bundle["eval_store"]["ml_result"]["prediction"] == "Intermediate / Partially Ready"
    assert dev_bundle["eval_store"]["ml_result"]["prediction"] == "Beginner / Needs Improvement"

    # Verify ML outputs include dynamic classifier diagnostics rather than stubbed dicts
    for bundle in (ready_bundle, inter_bundle, dev_bundle):
        ml_res = bundle["eval_store"]["ml_result"]
        assert isinstance(ml_res["confidence"], float)
        assert isinstance(ml_res["probabilities"], dict)
        assert len(ml_res["probabilities"]) == 3
        assert len(ml_res["top_influencing_features"]) > 0

    # Developing candidate should have weak topics and personalized roadmap tasks generated
    dev_latest = dev_bundle["eval_store"]["assessments"][0]
    assert len(dev_latest["weak_topics"]) > 0
    assert len(dev_bundle["eval_store"]["roadmap"]["tasks"]) > 0


def test_evaluator_session_state_lifecycle_and_profile_switching(clean_session):
    """Activating, switching, and exiting Evaluator Mode updates session state cleanly."""
    assert session_manager.is_evaluator_mode() is False
    assert session_manager.get_user_role() == "guest"

    # Launch Candidate 1 (Alice Johnson)
    bundle_ready = build_evaluator_session_bundle("ready")
    session_manager.set_evaluator_session("ready", bundle_ready["student_doc"], bundle_ready["eval_store"])

    assert session_manager.is_evaluator_mode() is True
    assert session_manager.get_user_role() == "evaluator"
    assert session_manager.get_current_student()["name"] == "Alice Johnson"
    assert session_manager.get_evaluator_store()["archetype_key"] == "ready"

    # Switch to Candidate 3 (Bob Smith)
    bundle_dev = build_evaluator_session_bundle("developing")
    session_manager.set_evaluator_session("developing", bundle_dev["student_doc"], bundle_dev["eval_store"])

    assert session_manager.is_evaluator_mode() is True
    assert session_manager.get_current_student()["name"] == "Bob Smith"
    assert session_manager.get_evaluator_store()["archetype_key"] == "developing"

    # Exit Evaluation cleanly restores guest state
    session_manager.clear_evaluator_session()
    assert session_manager.is_evaluator_mode() is False
    assert session_manager.get_user_role() == "guest"
    assert session_manager.get_current_student() is None
    assert session_manager.get_evaluator_store() is None


def test_computation_engine_executes_evaluator_pipeline_in_memory(clean_session):
    """compute_entire_program handles evaluator sessions in memory with live ML prediction."""
    bundle = build_evaluator_session_bundle("developing")
    session_manager.set_evaluator_session("developing", bundle["student_doc"], bundle["eval_store"])

    results = compute_entire_program(bundle["student_doc"]["_id"], force_roadmap_refresh=True)
    assert "error" not in results
    assert results["ml_prediction"] == "Beginner / Needs Improvement"
    assert len(results["weak_topics"]) > 0
    assert results["roadmap_tasks_count"] > 0


@pytest.mark.skipif(
    not is_real_mongo_online(),
    reason="Real MongoDB service is not currently running on localhost:27017."
)
def test_evaluator_mode_does_not_mutate_real_mongodb(clean_session, monkeypatch):
    """
    Running through all 3 evaluator profiles, computing the full pipeline, and submitting
    simulated assessment scores must leave every production MongoDB collection untouched.
    """
    collections = {
        "students": get_students_collection(),
        "assessments": get_assessments_collection(),
        "readiness_predictions": get_readiness_collection(),
        "learning_roadmaps": get_roadmaps_collection(),
        "practice_sessions": get_practice_sessions_collection(),
        "user_sessions": get_sessions_collection(),
        "anonymized_research_data": get_research_data_collection(),
    }
    counts_before = {name: col.count_documents({}) for name, col in collections.items()}

    # Prevent st.rerun / st.success from aborting test
    monkeypatch.setattr(skill_assessment.st, "rerun", lambda: None)
    monkeypatch.setattr(skill_assessment.st, "success", lambda msg: None)

    for key in ("ready", "intermediate", "developing"):
        bundle = build_evaluator_session_bundle(key)
        session_manager.set_evaluator_session(key, bundle["student_doc"], bundle["eval_store"])
        comp = compute_entire_program(bundle["student_doc"]["_id"], force_roadmap_refresh=True)
        assert "error" not in comp

    # Simulate evaluator score adjustment inside skill assessment module
    custom_scores = dict(EVALUATOR_PROFILES["developing"]["latest_scores"])
    custom_scores["Python Programming"] = 95.0
    custom_metrics = calculate_assessment_metrics(custom_scores)
    skill_assessment.submit_assessment_record(
        session_manager.get_current_student(),
        custom_scores,
        custom_metrics,
        consent=True,
    )
    assert len(session_manager.get_evaluator_store()["assessments"]) == 3

    session_manager.clear_evaluator_session()

    counts_after = {name: col.count_documents({}) for name, col in collections.items()}
    assert counts_before == counts_after

    # Ensure zero evaluator emails exist in real students collection
    students_col = collections["students"]
    assert students_col.count_documents({"email": {"$regex": r"^evaluator\.sample\."}}) == 0


@pytest.mark.skipif(
    not is_real_mongo_online(),
    reason="Real MongoDB service is not currently running on localhost:27017."
)
def test_normal_student_auth_isolated_from_evaluator_mode(clean_session, cleanup_test_student):
    """Normal student registration & login remain intact and separate from evaluator sessions."""
    ok, msg, sid = register_student(
        {
            "name": "Real Student",
            "email": TEST_ISOLATION_EMAIL,
            "education": "B.Tech / B.E. (Computer Science / IT)",
            "course": "Computer Science and Engineering",
            "target_role": "Software Engineer",
            "experience_level": "Student / College Fresher",
            "preferred_language": "Python",
        },
        "StrongPass!99",
    )
    assert ok is True, msg
    assert sid is not None

    # Enter & exit evaluator mode
    bundle = build_evaluator_session_bundle("ready")
    session_manager.set_evaluator_session("ready", bundle["student_doc"], bundle["eval_store"])
    assert session_manager.is_evaluator_mode() is True
    session_manager.clear_evaluator_session()
    assert session_manager.is_evaluator_mode() is False

    # Normal student logs in normally using real MongoDB credentials
    auth_ok, student_doc, auth_msg = authenticate_student(TEST_ISOLATION_EMAIL, "StrongPass!99")
    assert auth_ok is True, auth_msg
    assert student_doc["name"] == "Real Student"
    session_manager.set_current_student(student_doc)
    assert session_manager.is_evaluator_mode() is False
    assert session_manager.get_user_role() == "student"
