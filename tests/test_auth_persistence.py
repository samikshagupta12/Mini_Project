"""
Integration and Unit Tests for Student Authentication, Registration,
and Remember Me Session Management in Real MongoDB.
"""
import pytest
import os
from datetime import datetime, timezone
from utils.auth import (
    register_student,
    authenticate_student,
    create_user_session,
    validate_user_session,
    invalidate_user_session,
    get_persisted_session_token,
    hash_password,
    verify_password,
)
from database.connection import get_database, reset_connection
from database.collections import (
    get_students_collection,
    get_assessments_collection,
    get_sessions_collection,
    to_object_id,
)
from tests.conftest import is_real_mongo_online

pytestmark = pytest.mark.skipif(
    not is_real_mongo_online(),
    reason="Real MongoDB service is not currently running on localhost:27017."
)

TEST_EMAILS = [
    "jane.unique@test.edu",
    "duplicate.check@test.edu",
    "login.tester@test.edu",
    "session.user@test.edu",
]


@pytest.fixture(autouse=True)
def cleanup_auth_test_users():
    """Ensures synthetic test accounts do not collide across repeated live DB runs."""
    col = get_students_collection()
    if col is not None:
        col.delete_many({"email": {"$in": TEST_EMAILS}})
    yield
    col = get_students_collection()
    if col is not None:
        col.delete_many({"email": {"$in": TEST_EMAILS}})


def test_student_registration_success():
    """Verifies that a new student profile is permanently saved with hashed password and unique email."""
    profile_data = {
        "name": "Jane Test",
        "email": "jane.unique@test.edu",
        "education": "B.Tech / B.E. (Computer Science / IT)",
        "course": "Computer Science and Engineering",
        "target_role": "Software Engineer",
        "experience_level": "Student / College Fresher",
        "preferred_language": "Python",
    }
    password = "SuperPassword123"

    ok, student_doc, errors = register_student(profile_data, password)
    assert ok is True
    assert errors == []
    assert student_doc is not None
    assert student_doc["name"] == "Jane Test"
    assert student_doc["email"] == "jane.unique@test.edu"
    assert "_id" in student_doc

    # Verify password was hashed (not plain text)
    students_col = get_students_collection()
    db_student = students_col.find_one({"email": "jane.unique@test.edu"})
    assert db_student is not None
    assert db_student["password_hash"] != password
    assert verify_password(password, db_student["password_hash"]) is True


def test_prevent_duplicate_email_registration():
    """Verifies that duplicate student accounts with the same email are rejected."""
    profile_data = {
        "name": "First User",
        "email": "duplicate.check@test.edu",
        "education": "B.Tech / B.E. (Computer Science / IT)",
        "course": "CSE",
        "target_role": "Software Engineer",
        "experience_level": "Student / College Fresher",
        "preferred_language": "Python",
    }
    ok1, _, _ = register_student(profile_data, "ValidPass123")
    assert ok1 is True

    # Attempt duplicate registration with case variation
    dup_profile = dict(profile_data)
    dup_profile["email"] = "DUPLICATE.CHECK@TEST.EDU"
    ok2, doc2, errors2 = register_student(dup_profile, "AnotherPass456")
    assert ok2 is False
    assert doc2 is None
    assert any("already registered" in err.lower() for err in errors2)


def test_student_login_success_and_failure():
    """Verifies authentication with existing credentials, wrong password, and unregistered email."""
    email = "login.tester@test.edu"
    pw = "CorrectPassword2026"
    profile = {
        "name": "Login Tester",
        "email": email,
        "education": "BCA / MCA",
        "course": "Computer Applications",
        "target_role": "Backend Developer",
        "experience_level": "Junior Developer (1-2 years)",
        "preferred_language": "Java",
    }
    register_student(profile, pw)

    # 1. Successful authentication
    ok, student, msg = authenticate_student(email, pw)
    assert ok is True
    assert student is not None
    assert student["email"] == email
    assert "successful" in msg.lower()

    # 2. Incorrect password failure
    ok_wrong, student_wrong, msg_wrong = authenticate_student(email, "WrongPassword")
    assert ok_wrong is False
    assert student_wrong is None
    assert "incorrect password" in msg_wrong.lower()

    # 3. Unregistered email failure
    ok_ghost, _, msg_ghost = authenticate_student("nonexistent@university.edu", "SomePassword")
    assert ok_ghost is False
    assert "no registered student found" in msg_ghost.lower()


def test_remember_me_session_creation_and_validation():
    """Verifies Remember Me creates secure session tokens and restores student identity."""
    email = "session.user@test.edu"
    pw = "SessionPass2026"
    profile = {
        "name": "Session User",
        "email": email,
        "education": "B.Tech / B.E. (Computer Science / IT)",
        "course": "IT",
        "target_role": "Data Scientist",
        "experience_level": "Student / College Fresher",
        "preferred_language": "Python",
    }
    ok, student, _ = register_student(profile, pw)
    assert ok is True

    # Create session with Remember Me
    token = create_user_session(student, remember_me=True)
    assert token is not None
    assert len(token) >= 32

    # Validate session token
    restored = validate_user_session(token)
    assert restored is not None
    assert restored["email"] == email
    assert restored["name"] == "Session User"

    # Persisted token file exists
    persisted_token = get_persisted_session_token()
    assert persisted_token == token

    # Logout / Invalidate session
    invalidate_user_session(token, student["_id"])
    assert validate_user_session(token) is None
    assert get_persisted_session_token() is None
