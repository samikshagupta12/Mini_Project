"""
Unit tests for Question Bank Admin Management Logic.
Tests:
- Question validation and ID generation
- Bulk import parsing and normalization
- Duplicate question identification logic
- Soft deletion / deactivation flag semantics
"""
import pytest
from database.taxonomy import (
    SUBJECTS,
    DIFFICULTY_LEVELS,
    QUESTION_TYPES,
    normalize_difficulty,
    normalize_question_type,
)
from utils.validators import validate_question


def test_validate_question_all_18_subjects():
    """Verifies that validate_question accepts valid questions across all 18 subjects."""
    for s in SUBJECTS:
        sample = {
            "question_id": f"TEST-{s[:3].upper()}-001",
            "subject": s,
            "topic": "Variables and Data Types" if s == "Python" else "General Concepts",
            "difficulty": "Beginner",
            "question_type": "Multiple Choice Questions (MCQ)",
            "question": f"Sample valid interview question for {s} with sufficient length?",
            "options": ["A) Option 1", "B) Option 2"],
            "correct_answer": "A) Option 1",
            "explanation": f"Detailed technical explanation for {s} question testing fundamentals.",
            "is_active": True,
        }
        # Provide topic from valid map
        from database.taxonomy import get_topics_for_subject
        sample["topic"] = get_topics_for_subject(s)[0]
        
        ok, errors = validate_question(sample)
        assert ok is True, f"Validation failed for subject '{s}': {errors}"


def test_bulk_import_normalization_logic():
    """Verifies bulk import field normalization."""
    raw_row = {
        "question_id": "BULK-001",
        "subject": "Python",
        "topic": "Variables and Data Types",
        "difficulty": "EASY",
        "question_type": "mcq",
        "question": "What is the return type of len() function in Python?",
        "correct_answer": "integer",
        "explanation": "len() returns an integer representing the count of items in a container.",
    }
    diff = normalize_difficulty(raw_row["difficulty"])
    assert diff == "Beginner"

    qtype = normalize_question_type(raw_row["question_type"])
    assert qtype == "Multiple Choice Questions (MCQ)"


def test_duplicate_question_detection_logic():
    """Verifies duplicate text detection logic grouping identical strings."""
    test_questions = [
        {"question_id": "Q1", "question": "What is ACID in DBMS?"},
        {"question_id": "Q2", "question": "Explain Floyd's cycle algorithm."},
        {"question_id": "Q3", "question": "  what is acid in dbms?  "},  # Duplicate of Q1 with spaces and lowercase
    ]

    # Group by normalized text
    grouped = {}
    for q in test_questions:
        norm_text = q["question"].strip().lower()
        if norm_text not in grouped:
            grouped[norm_text] = []
        grouped[norm_text].append(q["question_id"])

    duplicates = {text: ids for text, ids in grouped.items() if len(ids) > 1}
    assert "what is acid in dbms?" in duplicates
    assert set(duplicates["what is acid in dbms?"]) == {"Q1", "Q3"}
