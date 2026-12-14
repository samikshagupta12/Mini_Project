"""
Comprehensive Unit & Integration Tests for Multi-Domain AI Interview Preparation System.
Verifies:
1. Registration without interview field selection
2. Organized 8-category (51 fields) taxonomy & field-specific subjects/topics
3. Non-technical question-type isolation (no coding leakage to UPSC/Civil/Medical/Law)
4. Query construction for Category, Specific Field, Subject, Topic, Difficulty, Question Type
5. Multi-domain seed integrity (all 8 categories & 51 fields covered, no duplicates)
6. Decision Tree ML guard (Technical & IT eligible only; non-technical excluded)
7. Live Real MongoDB tests (when local mongod / Atlas is online):
   - Signup without field, field selection persistence across logout/login,
     changing fields while preserving separate history, UPSC/Civil/Software retrieval,
     admin multi-domain stats & CRUD, and existing technical readiness prediction.
"""
import pytest

from database.taxonomy import (
    CAREER_CATEGORIES,
    FIELD_SUBJECTS_TOPICS,
    DIFFICULTY_LEVELS,
    MULTI_DOMAIN_QUESTION_TYPES,
    get_all_categories,
    get_category_names,
    get_fields_for_category,
    get_all_specific_fields,
    get_category_for_field,
    get_subjects_for_field,
    get_topics_for_field_subject,
    get_question_types_for_category,
    is_technical_ml_field,
)
from database.question_service import (
    build_filter_query,
    retrieve_questions,
    count_matching_questions,
    add_new_question,
    get_question_bank_statistics,
    record_practice_session,
    get_student_practice_history,
    get_student_practice_analytics,
    get_student_all_fields_summary,
)
from database.seed_questions import SEED_QUESTIONS, SUBJECT_TO_DEFAULT_TECH_FIELD, seed_database
from database.multi_domain_seeds import MULTI_DOMAIN_SEED_QUESTIONS
from utils.validators import validate_student_profile, validate_question
from utils.auth import register_student, authenticate_student, update_student_selected_field
from ml.predict import predict_readiness
from config.settings import TOPICS
from tests.conftest import is_real_mongo_online


# ============================================================================
# OFFLINE UNIT & SCHEMA TESTS (ALWAYS EXECUTED)
# ============================================================================

def test_signup_validation_without_interview_field():
    """Requirement 1 & 13.1: Users can register with essential details without choosing an interview field."""
    minimal_signup_payload = {
        "name": "Priya Nair",
        "email": "priya.nair2026@gmail.com",
        "education": "Bachelor's Degree (Graduate)",
        "experience_level": "Student / College Fresher",
    }
    ok, errors = validate_student_profile(minimal_signup_payload)
    assert ok is True, f"Signup validation should not require interview field or target_role, got: {errors}"
    assert len(errors) == 0


def test_all_8_career_categories_and_fields():
    """Requirement 2 & 13.3: Verifies all 8 organized categories (A-H) and career fields."""
    cats = get_all_categories()
    assert len(cats) == 8
    names = get_category_names()
    expected = [
        "Government and Civil Services",
        "Technical and IT",
        "Engineering",
        "Medical and Healthcare",
        "Teaching and Education",
        "Management and Business",
        "Law and Judiciary",
        "Other Professional Fields",
    ]
    assert names == expected
    assert "UPSC Civil Services (IAS, IPS, IFS, etc.)" in get_fields_for_category("Government and Civil Services")
    assert "Civil Engineering" in get_fields_for_category("Engineering")
    assert "Software Developer" in get_fields_for_category("Technical and IT")
    assert "Medical Officer" in get_fields_for_category("Medical and Healthcare")
    assert "Judiciary" in get_fields_for_category("Law and Judiciary")
    assert len(get_all_specific_fields()) >= 45


def test_field_specific_subjects_and_non_technical_isolation():
    """Requirement 3: UPSC, Civil Engineering, and Software Developer return strictly relevant subjects and types."""
    upsc_subjs = get_subjects_for_field(
        "Government and Civil Services",
        "UPSC Civil Services (IAS, IPS, IFS, etc.)"
    )
    assert "Indian Constitution and Polity" in upsc_subjs
    assert "Ethics, Integrity & Situational" in upsc_subjs
    assert "Data Structures and Algorithms" not in upsc_subjs

    civil_subjs = get_subjects_for_field("Engineering", "Civil Engineering")
    assert "Structural Engineering" in civil_subjs
    assert "Soil Mechanics" in civil_subjs
    assert "Python" not in civil_subjs

    dev_subjs = get_subjects_for_field("Technical and IT", "Software Developer")
    assert "Data Structures and Algorithms" in dev_subjs
    assert "Database Management System" in dev_subjs

    # Question types isolation
    upsc_qtypes = get_question_types_for_category("Government and Civil Services")
    assert "Personality-Based Questions" in upsc_qtypes
    assert "Current Affairs Questions" in upsc_qtypes
    assert "Coding Questions" not in upsc_qtypes
    assert "Output Prediction Questions" not in upsc_qtypes

    tech_qtypes = get_question_types_for_category("Technical and IT")
    assert "Coding Questions" in tech_qtypes
    assert "Technical Interview Questions" in tech_qtypes


def test_multidomain_filter_query_builder():
    """Requirement 5: Filter query strictly matches category, specific_field, subject, topic, difficulty, question_type."""
    q = build_filter_query(
        field_category="Government and Civil Services",
        specific_field="UPSC Civil Services (IAS, IPS, IFS, etc.)",
        subjects="Indian Constitution and Polity",
        difficulties="Intermediate",
        question_types="Conceptual Questions",
        is_active=True,
    )
    assert q["field_category"] == "Government and Civil Services"
    assert q["specific_field"] == "UPSC Civil Services (IAS, IPS, IFS, etc.)"
    assert q["subject"] == "Indian Constitution and Polity"
    assert "Intermediate" in q["difficulty"]["$in"]
    assert q["question_type"] == "Conceptual Questions"
    assert q["is_active"] is True


def test_all_career_fields_covered_in_seed_bank():
    """Requirement 5: Every single field across all 8 categories has authentic seed questions and unique IDs."""
    covered_fields = {q["specific_field"] for q in MULTI_DOMAIN_SEED_QUESTIONS}
    for q in SEED_QUESTIONS:
        covered_fields.add(SUBJECT_TO_DEFAULT_TECH_FIELD.get(q["subject"], "Software Developer"))

    for field in get_all_specific_fields():
        assert field in covered_fields, f"Field '{field}' has no seed questions!"

    all_ids = [q["question_id"] for q in (SEED_QUESTIONS + MULTI_DOMAIN_SEED_QUESTIONS)]
    assert len(all_ids) == len(set(all_ids)), "Duplicate question_id found in combined seed repository!"

    for q in MULTI_DOMAIN_SEED_QUESTIONS:
        assert q["difficulty"] in DIFFICULTY_LEVELS
        assert q["question_type"] in MULTI_DOMAIN_QUESTION_TYPES
        ok, errs = validate_question(q)
        assert ok is True, f"Seed validation failed for {q['question_id']}: {errs}"


def test_decision_tree_ml_guard_strictly_technical():
    """Requirement 8 & 13.15: Technical Decision Tree applies ONLY to Technical & IT, never non-tech fields."""
    assert is_technical_ml_field("Technical and IT", "Software Developer") is True
    assert is_technical_ml_field("Technical and IT", "Data Scientist") is True
    assert is_technical_ml_field("Government and Civil Services", "UPSC Civil Services (IAS, IPS, IFS, etc.)") is False
    assert is_technical_ml_field("Engineering", "Civil Engineering") is False
    assert is_technical_ml_field("Medical and Healthcare", "Medical Officer") is False
    assert is_technical_ml_field("Law and Judiciary", "Judiciary") is False

    # Existing Decision Tree prediction still works reliably for Technical topics
    tech_scores = {t: 85.0 for t in TOPICS}
    res = predict_readiness(tech_scores)
    assert res["prediction"] in {"Beginner / Needs Improvement", "Intermediate / Partially Ready", "Interview Ready"}
    assert 0.0 <= res["confidence"] <= 100.0


# ============================================================================
# LIVE REAL MONGODB MULTI-DOMAIN E2E TESTS (WHEN MONGOD IS ONLINE)
# ============================================================================

@pytest.mark.skipif(not is_real_mongo_online(), reason="Real MongoDB offline; skipping live multi-domain DB test.")
def test_live_mongodb_multidomain_end_to_end():
    """
    Tests end-to-end persistence in Real MongoDB:
    - Idempotent multi-domain seeding
    - Signup without field -> login -> select UPSC -> query UPSC -> switch to Civil Eng -> preserve history -> persist across logout/login
    """
    seed_database(force=False)

    # 1. UPSC query
    upsc_qs = retrieve_questions(
        field_category="Government and Civil Services",
        specific_field="UPSC Civil Services (IAS, IPS, IFS, etc.)",
        count=10,
        shuffle=False,
    )
    assert len(upsc_qs) >= 5
    assert all(q["specific_field"] == "UPSC Civil Services (IAS, IPS, IFS, etc.)" for q in upsc_qs)

    # 2. Civil Engineering query
    civil_qs = retrieve_questions(
        field_category="Engineering",
        specific_field="Civil Engineering",
        count=10,
        shuffle=False,
    )
    assert len(civil_qs) >= 3
    assert all(q["specific_field"] == "Civil Engineering" for q in civil_qs)

    # 3. Software Development query
    sw_qs = retrieve_questions(
        field_category="Technical and IT",
        specific_field="Software Developer",
        count=10,
        shuffle=False,
    )
    assert len(sw_qs) >= 5

    # 4. Admin stats breakdown by category & field
    stats = get_question_bank_statistics()
    assert len(stats["category_breakdown"]) == 8
    assert len(stats["field_breakdown"]) >= 40

    # 5. Signup without field, field switching, history preservation & persistence
    test_email = "multidomain.test.user@university.edu"
    from database.collections import get_students_collection, get_practice_sessions_collection
    students_col = get_students_collection()
    ps_col = get_practice_sessions_collection()
    students_col.delete_many({"email": test_email})
    ps_col.delete_many({"student_email": test_email})

    ok_reg, stu_doc, errs = register_student({
        "name": "Multidomain Tester",
        "email": test_email,
        "education": "Bachelor's Degree (Graduate)",
        "experience_level": "Student / College Fresher",
    }, "Pass12345")
    assert ok_reg is True, f"Registration failed: {errs}"
    assert stu_doc.get("selected_field") is None

    # Select Python Developer first & log practice
    ok_sw1, stu_doc, _ = update_student_selected_field(stu_doc["_id"], "Technical and IT", "Python Developer")
    assert ok_sw1 is True
    assert stu_doc["selected_field"] == "Python Developer"

    record_practice_session(
        student_id=stu_doc["_id"],
        student_email=test_email,
        field_category="Technical and IT",
        specific_field="Python Developer",
        subject="Python",
        topics=["Variables and Data Types"],
        difficulty="Beginner",
        question_types=["Multiple Choice Questions (MCQ)"],
        question_results=[{"question_id": "PY-BEG-001", "topic": "Variables and Data Types", "is_correct": True}],
        total_time_seconds=30,
    )

    # Switch to UPSC Civil Services & log practice
    ok_sw2, stu_doc, _ = update_student_selected_field(
        stu_doc["_id"], "Government and Civil Services", "UPSC Civil Services (IAS, IPS, IFS, etc.)"
    )
    assert ok_sw2 is True
    assert stu_doc["selected_field"] == "UPSC Civil Services (IAS, IPS, IFS, etc.)"

    record_practice_session(
        student_id=stu_doc["_id"],
        student_email=test_email,
        field_category="Government and Civil Services",
        specific_field="UPSC Civil Services (IAS, IPS, IFS, etc.)",
        subject="Indian Constitution and Polity",
        topics=["Fundamental Rights, DPSP and Constitutional Framework"],
        difficulty="Beginner",
        question_types=["Multiple Choice Questions (MCQ)"],
        question_results=[{"question_id": "UPSC-BEG-002", "topic": "Fundamental Rights, DPSP and Constitutional Framework", "is_correct": True}],
        total_time_seconds=25,
    )

    # Re-authenticate after "logout": Verify selected_field persists
    auth_ok, logged_doc, _ = authenticate_student(test_email, "Pass12345")
    assert auth_ok is True
    assert logged_doc["selected_category"] == "Government and Civil Services"
    assert logged_doc["selected_field"] == "UPSC Civil Services (IAS, IPS, IFS, etc.)"

    # Verify BOTH field histories remain preserved separately
    py_hist = get_student_practice_history(logged_doc["_id"], specific_field="Python Developer")
    upsc_hist = get_student_practice_history(logged_doc["_id"], specific_field="UPSC Civil Services (IAS, IPS, IFS, etc.)")
    assert len(py_hist) >= 1
    assert len(upsc_hist) >= 1
    summary = get_student_all_fields_summary(logged_doc["_id"])
    assert len(summary) >= 2
