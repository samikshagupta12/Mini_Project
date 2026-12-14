"""
End-to-End Integration Tests for Real MongoDB Question Bank and Readiness System.
Tests:
- Real MongoDB connection & ping
- Centralized Question Bank insertion & retrieval
- Subject-wise, topic-wise, difficulty-wise, and question-type-wise filtering
- Multiple-subject selection filtering
- Duplicate prevention (by question_id and question text)
- Admin question management (CRUD and soft-deletion)
- Practice test execution & practice_sessions result storage in Real MongoDB
- Student-specific practice history & topic mastery calculation
- Connection to ML Decision Tree readiness system
"""
import pytest
from datetime import datetime, timezone

from config.settings import TOPICS, READINESS_CLASSES, MONGODB_DATABASE
from database.taxonomy import SUBJECTS, DIFFICULTY_LEVELS, QUESTION_TYPES
from database.connection import get_mongo_client, get_database, check_connection, reset_connection
from database.collections import (
    get_students_collection,
    get_questions_collection,
    get_assessments_collection,
    get_practice_sessions_collection,
    init_db_indexes,
    to_object_id,
)
from database.question_service import (
    retrieve_questions,
    count_matching_questions,
    add_new_question,
    update_existing_question,
    toggle_question_active_status,
    find_duplicate_questions,
    get_question_bank_statistics,
    record_practice_session,
    get_student_practice_history,
    get_student_practice_analytics,
)
from database.seed_questions import seed_database
from utils.auth import register_student, authenticate_student
from ml.predict import predict_readiness
from utils.helpers import calculate_assessment_metrics
from modules.computation_engine import compute_entire_program


def is_real_mongo_online() -> bool:
    """Helper to detect if live Real MongoDB instance is reachable."""
    try:
        client, is_mock, _ = get_mongo_client(timeout_ms=600)
        return bool(client is not None and not is_mock)
    except Exception:
        return False


# Skip integration tests if real MongoDB is not running on localhost
pytestmark = pytest.mark.skipif(
    not is_real_mongo_online(),
    reason="Real MongoDB service is not currently running on localhost:27017. Start MongoDB to run live integration tests."
)


@pytest.fixture(autouse=True)
def clean_test_collections():
    """Sets up clean test state before each integration test."""
    db = get_database()
    if db is not None:
        init_db_indexes(db)
    yield


def test_real_mongodb_seeding_and_retrieval():
    """Verifies seeding populates Real MongoDB and queries return matching questions."""
    db = get_database()
    assert db is not None
    q_col = get_questions_collection(db)
    assert q_col is not None

    # Run idempotent seeding
    cnt, msg = seed_database(force=False)
    assert q_col.count_documents({}) >= 18

    # Query Python Beginner questions
    py_beg_qs = retrieve_questions(
        subjects="Python",
        difficulties="Beginner",
        count=5,
        shuffle=False
    )
    assert len(py_beg_qs) > 0
    for q in py_beg_qs:
        assert q["subject"] == "Python"
        assert q["difficulty"] == "Beginner"


def test_real_mongodb_multi_subject_filtering():
    """Verifies multiple subject selection filtering in MongoDB."""
    multi_qs = retrieve_questions(
        subjects=["Python", "Java", "C++"],
        count=15,
        shuffle=False
    )
    assert len(multi_qs) > 0
    for q in multi_qs:
        assert q["subject"] in ["Python", "Java", "C++"]


def test_real_mongodb_question_type_filtering():
    """Verifies question type filtering in MongoDB."""
    mcq_qs = retrieve_questions(
        question_types=["Multiple Choice Questions (MCQ)"],
        count=10,
        shuffle=False
    )
    assert len(mcq_qs) > 0
    for q in mcq_qs:
        assert q["question_type"] == "Multiple Choice Questions (MCQ)"
        assert "options" in q
        assert len(q["options"]) >= 2


def test_real_mongodb_duplicate_prevention():
    """Verifies that adding a question with duplicate ID or text is rejected."""
    sample_doc = {
        "question_id": "TEST-DUP-001",
        "subject": "Python",
        "topic": "Variables and Data Types",
        "difficulty": "Beginner",
        "question_type": "Conceptual Questions",
        "question": "What is the memory overhead of Python integer objects?",
        "correct_answer": "In Python, integers are PyObject structs with refcount and ob_type, taking 28 bytes.",
        "explanation": "Standard 64-bit CPython PyLongObject includes ob_refcnt, ob_type, and ob_size.",
        "tags": ["python", "memory"],
        "marks": 2,
        "estimated_time": 3,
        "is_active": True,
    }
    q_col = get_questions_collection()
    if q_col is not None:
        q_col.delete_many({"question_id": "TEST-DUP-001"})
    # First insert succeeds
    ok1, msg1, _ = add_new_question(sample_doc)
    assert ok1 is True

    # Duplicate ID insert fails
    ok2, msg2, _ = add_new_question(sample_doc)
    assert ok2 is False
    assert "already exists" in msg2.lower() or "duplicate" in msg2.lower()
    if q_col is not None:
        q_col.delete_many({"question_id": "TEST-DUP-001"})


def test_real_mongodb_admin_crud_and_soft_delete():
    """Verifies question editing, soft-deletion, and reactivation in Real MongoDB."""
    q_col = get_questions_collection()
    sample_id = "CRUD-TEST-001"
    if q_col is not None:
        q_col.delete_many({"question_id": sample_id})
    doc = {
        "question_id": sample_id,
        "subject": "SQL",
        "topic": "SQL Joins",
        "difficulty": "Intermediate",
        "question_type": "Technical Interview Questions",
        "question": "Explain the performance impact of missing indexes on foreign key join columns.",
        "correct_answer": "Missing indexes cause full table scans on every join lookup.",
        "explanation": "Foreign keys should have B-Tree indexes to prevent nested loop table scans.",
        "is_active": True,
    }
    add_new_question(doc)

    # 1. Update question
    up_ok, up_msg = update_existing_question(sample_id, {"marks": 5})
    assert up_ok is True
    updated = q_col.find_one({"question_id": sample_id})
    assert updated["marks"] == 5

    # 2. Soft-delete (deactivate)
    d_ok, _ = toggle_question_active_status(sample_id, False)
    assert d_ok is True
    deactivated = q_col.find_one({"question_id": sample_id})
    assert deactivated["is_active"] is False

    # 3. Verify deactivated question is omitted from student retrieval
    active_qs = retrieve_questions(subjects="SQL", count=50, shuffle=False)
    assert sample_id not in [q["question_id"] for q in active_qs]

    # 4. Reactivate question
    r_ok, _ = toggle_question_active_status(sample_id, True)
    assert r_ok is True
    reactivated = q_col.find_one({"question_id": sample_id})
    assert reactivated["is_active"] is True
    q_col.delete_many({"question_id": sample_id})


def test_real_mongodb_practice_session_persistence():
    """Verifies practice session results are saved in Real MongoDB and history is calculated."""
    email = "practice.student@university.edu"
    stu_col = get_students_collection()
    sess_col = get_practice_sessions_collection()
    if stu_col is not None:
        stu_col.delete_many({"email": email})
    if sess_col is not None:
        sess_col.delete_many({"student_email": email})
    profile = {
        "name": "Practice Student",
        "email": email,
        "education": "B.Tech / B.E. (Computer Science / IT)",
        "course": "Computer Science",
        "target_role": "Software Engineer",
        "experience_level": "Student / College Fresher",
        "preferred_language": "Python",
    }
    ok, student_doc, _ = register_student(profile, "securepass123")
    student_id = student_doc["_id"]

    # Record practice session
    q_results = [
        {"question_id": "P-1", "topic": "Variables and Data Types", "is_correct": True},
        {"question_id": "P-2", "topic": "Variables and Data Types", "is_correct": True},
        {"question_id": "P-3", "topic": "Generators and Iterators", "is_correct": False},
        {"question_id": "P-4", "topic": "Generators and Iterators", "is_correct": True},
    ]
    p_ok, p_msg, sess_id = record_practice_session(
        student_id=student_id,
        student_email=email,
        subject="Python",
        topics=["Variables and Data Types", "Generators and Iterators"],
        difficulty="Intermediate",
        question_types=["Multiple Choice Questions (MCQ)"],
        question_results=q_results,
        total_time_seconds=120,
    )
    assert p_ok is True
    assert sess_id is not None

    # Retrieve practice history
    history = get_student_practice_history(student_id)
    assert len(history) >= 1
    assert history[0]["correct_count"] == 3
    assert history[0]["total_questions"] == 4
    assert history[0]["percentage"] == 75.0

    # Retrieve practice analytics
    analytics = get_student_practice_analytics(student_id)
    assert analytics["total_sessions"] >= 1
    assert analytics["total_questions"] >= 4
    assert analytics["overall_accuracy"] == 75.0
    assert "Variables and Data Types" in analytics["topic_performance"]
    assert analytics["topic_performance"]["Variables and Data Types"]["accuracy"] == 100.0


def test_real_mongodb_computation_and_readiness_connection():
    """Verifies that practice results integrate into computation engine and composite readiness index."""
    email = "comp.readiness@test.edu"
    stu_col = get_students_collection()
    assmt_col = get_assessments_collection()
    sess_col = get_practice_sessions_collection()
    if stu_col is not None:
        stu_col.delete_many({"email": email})
    if assmt_col is not None:
        assmt_col.delete_many({"student_email": email})
    if sess_col is not None:
        sess_col.delete_many({"student_email": email})

    profile = {
        "name": "Comp Student",
        "email": email,
        "education": "B.Tech / B.E. (Computer Science / IT)",
        "course": "IT",
        "target_role": "Software Engineer",
        "experience_level": "Student / College Fresher",
        "preferred_language": "Python",
    }
    ok, student_doc, errs = register_student(profile, "password123")
    assert ok is True, f"Student registration failed: {errs}"
    student_id = student_doc["_id"]

    # Submit assessment
    scores = {topic: 70.0 for topic in TOPICS}
    scores["Data Structures and Algorithms"] = 85.0
    assmt_col = get_assessments_collection()
    assmt_col.insert_one({
        "student_id": to_object_id(student_id),
        "student_email": email,
        "topic_scores": scores,
        "average_score": 71.5,
        "created_at": datetime.now(timezone.utc),
    })

    # Record practice session
    record_practice_session(
        student_id=student_id,
        student_email=email,
        subject="Data Structures and Algorithms",
        topics=["Arrays and Strings"],
        difficulty="Intermediate",
        question_types=["Coding Questions"],
        question_results=[
            {"question_id": "DSA-1", "topic": "Arrays and Strings", "is_correct": True},
            {"question_id": "DSA-2", "topic": "Arrays and Strings", "is_correct": True},
        ],
        total_time_seconds=90,
    )

    # Compute entire program
    comp = compute_entire_program(student_id)
    assert comp["has_data"] is True
    assert comp["practice_total"] >= 1
    assert comp["practice_mastery_pct"] == 100.0
    assert comp["composite_index"] > 50.0
    assert comp["ml_prediction"] in READINESS_CLASSES
