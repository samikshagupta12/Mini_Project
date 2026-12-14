"""Unit tests for data validation logic with real-world format constraints."""
import pytest
from utils.validators import (
    validate_email,
    validate_full_name,
    validate_password,
    validate_course_name,
    validate_student_profile,
    validate_scores,
    validate_question,
)
from config.settings import TOPICS


def test_validate_email_valid():
    valid_emails = [
        "student@college.edu",
        "john.doe@company.com",
        "dev_user+test@sub.domain.org",
        "jane.doe2024@gmail.com",
        "samiksha.k@gmail.com",
    ]
    for email in valid_emails:
        ok, msg = validate_email(email)
        assert ok is True, f"Expected {email} to be valid, got error: {msg}"
        assert msg == ""


def test_validate_email_invalid():
    invalid_emails = [
        "",
        "plainaddress",
        "@missingusername.com",
        "missingatsign.com",
        "student@.com",
        "user with space@domain.com",
        "user..double@domain.com",
    ]
    for email in invalid_emails:
        ok, msg = validate_email(email)
        assert ok is False, f"Expected {email} to be invalid"
        assert len(msg) > 0


def test_validate_gmail_format_rules():
    """Verifies Gmail-specific real-world rules: 6-30 chars, alphanumeric and dots only, no consecutive dots."""
    # Valid Gmail addresses
    valid_gmails = [
        "jane.doe2024@gmail.com",
        "student.prep@gmail.com",
        "alexander123@googlemail.com",
        "john12@gmail.com",
    ]
    for g in valid_gmails:
        ok, msg = validate_email(g)
        assert ok is True, f"Expected {g} to be valid, got: {msg}"

    # Invalid Gmail addresses
    invalid_gmails = [
        ("abc@gmail.com", "between 6 and 30 characters"),  # Too short (< 6 chars)
        ("a" * 35 + "@gmail.com", "between 6 and 30 characters"),  # Too long (> 30 chars)
        ("user..name@gmail.com", "consecutive periods"),  # Consecutive dots
        (".username@gmail.com", "cannot start or end with a period"),  # Leading dot
        ("user+tag@gmail.com", "can only contain letters"),  # Special characters not allowed in username
        ("user#test@gmail.com", "valid email"),  # Invalid symbols
    ]
    for g, expected_err in invalid_gmails:
        ok, msg = validate_email(g)
        assert ok is False, f"Expected {g} to be invalid"
        assert expected_err.lower() in msg.lower(), f"Expected '{expected_err}' in '{msg}'"


def test_validate_full_name_valid():
    """Verifies valid real-world human names."""
    valid_names = [
        "Jane Doe",
        "John Smith",
        "Mary-Jane Watson",
        "Dr. John O'Connor",
        "Ali Khan",
        "Jean-Luc Picard",
    ]
    for name in valid_names:
        ok, msg = validate_full_name(name)
        assert ok is True, f"Expected {name} to be valid, got error: {msg}"


def test_validate_full_name_invalid():
    """Verifies rejection of numbers, symbols, single characters, and repeated character spam."""
    invalid_names = [
        ("", "cannot be empty"),
        ("a", "at least 2 characters"),
        ("12345", "contain only letters"),
        ("Jane123 Doe", "contain only letters"),
        ("Jane@Doe!", "contain only letters"),
        ("aaaaaaa", "realistic human name"),
        ("-----", "at least 2 alphabetic letters"),
        ("...", "at least 2 alphabetic letters"),
        ("  ", "at least 2 characters"),
    ]
    for name, expected_err in invalid_names:
        ok, msg = validate_full_name(name)
        assert ok is False, f"Expected {name} to be invalid"
        assert expected_err.lower() in msg.lower(), f"Expected '{expected_err}' in '{msg}'"


def test_validate_password_real_world():
    """Verifies real-world password rules (min 6 chars, mix of letters and numbers)."""
    # Valid passwords
    assert validate_password("SuperSecret123")[0] is True
    assert validate_password("Pass2026")[0] is True
    assert validate_password("mypassword123")[0] is True

    # Invalid passwords
    assert validate_password("")[0] is False
    assert validate_password("short")[0] is False  # < 6 chars
    assert validate_password("12345")[0] is False  # < 6 chars
    assert validate_password("123456")[0] is False  # numbers only / trivial
    assert validate_password("abcdef")[0] is False  # letters only
    assert validate_password("password")[0] is False  # trivial common password


def test_validate_course_name_real_world():
    """Verifies valid academic disciplines and rejects pure numbers/symbols."""
    valid_courses = [
        "Computer Science and Engineering",
        "Information Technology",
        "Electrical & Electronics Engineering",
        "BCA",
        "MCA",
        "Data Science & AI",
    ]
    for c in valid_courses:
        ok, msg = validate_course_name(c)
        assert ok is True, f"Expected {c} to be valid, got: {msg}"

    invalid_courses = [
        "",
        "a",
        "12345",
        "!@#$%^",
        "111111",
    ]
    for c in invalid_courses:
        ok, msg = validate_course_name(c)
        assert ok is False, f"Expected {c} to be invalid"


def test_validate_student_profile_success():
    data = {
        "name": "Jane Doe",
        "email": "jane.doe2024@gmail.com",
        "education": "B.Tech / B.E. (Computer Science / IT)",
        "course": "Computer Science and Engineering",
        "target_role": "Software Engineer",
        "experience_level": "Student / College Fresher",
        "preferred_language": "Python",
    }
    ok, errors = validate_student_profile(data)
    assert ok is True, f"Validation failed with: {errors}"
    assert len(errors) == 0


def test_validate_student_profile_missing_and_invalid_fields():
    data = {
        "name": "12345",  # Invalid name
        "email": "abc@gmail.com",  # Too short for Gmail
        "course": "9999",  # Invalid course
        "education": "Invalid Edu Option",
    }
    ok, errors = validate_student_profile(data)
    assert ok is False
    assert len(errors) >= 3


def test_validate_scores_valid():
    scores = {topic: 75.0 for topic in TOPICS}
    ok, errors = validate_scores(scores)
    assert ok is True
    assert len(errors) == 0


def test_validate_scores_out_of_bounds():
    scores = {topic: 70.0 for topic in TOPICS}
    scores["Python Programming"] = 105.0  # > 100
    scores["Operating Systems"] = -5.0   # < 0
    ok, errors = validate_scores(scores)
    assert ok is False
    assert any("105" in e for e in errors)
    assert any("-5" in e for e in errors)


def test_validate_scores_missing_topic():
    scores = {topic: 60.0 for topic in TOPICS}
    del scores["Python Programming"]
    ok, errors = validate_scores(scores)
    assert ok is False
    assert any("Python Programming" in e for e in errors)


def test_validate_question_valid():
    q_data = {
        "question": "What is the difference between a process and a thread in OS?",
        "topic": "Operating Systems",
        "difficulty": "Beginner",
        "question_type": "Conceptual",
        "answer": "A process has isolated memory; threads share memory.",
        "explanation": "Threads share process address space, making context switching cheaper.",
    }
    ok, errors = validate_question(q_data)
    assert ok is True
    assert len(errors) == 0


def test_validate_question_invalid():
    q_data = {
        "question": "Short",
        "topic": "Nonexistent Topic",
        "difficulty": "SuperHard",
        "question_type": "InvalidType",
        "answer": "",
        "explanation": "",
    }
    ok, errors = validate_question(q_data)
    assert ok is False
    assert len(errors) >= 4


def test_database_connection_details():
    from database.connection import get_connection_details
    details = get_connection_details()
    assert isinstance(details, dict)
    assert "is_connected" in details
    assert "badge_text" in details
    assert "status_label" in details
    assert "database" in details
    assert "instructions" in details
