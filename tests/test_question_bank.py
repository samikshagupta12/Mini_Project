"""
Unit tests for Question Bank Query Building, Filtering, and Seeding Data Integrity.
Verifies:
1. Dynamic MongoDB query construction for single and multiple subjects.
2. Difficulty filtering with case insensitivity.
3. Multiple question-type filtering.
4. Completeness of initial SEED_QUESTIONS across all 18 subjects.
5. All three difficulty levels present in SEED_QUESTIONS.
6. Absence of duplicate question_ids in initial seed repository.
"""
import pytest
from database.taxonomy import SUBJECTS, DIFFICULTY_LEVELS, QUESTION_TYPES
from database.question_service import build_filter_query
from database.seed_questions import SEED_QUESTIONS


def test_build_filter_query_single_subject():
    """Verifies MongoDB query for single subject."""
    q = build_filter_query(subjects="Python", is_active=True)
    assert q["is_active"] is True
    assert q["subject"] == "Python"


def test_build_filter_query_multiple_subjects():
    """Verifies MongoDB query using $in for multiple subjects."""
    q = build_filter_query(subjects=["Python", "Java", "C++"], is_active=True)
    assert q["is_active"] is True
    assert "$in" in q["subject"]
    assert set(q["subject"]["$in"]) == {"Python", "Java", "C++"}


def test_build_filter_query_difficulty_normalization():
    """Verifies difficulty filter matches canonical and uppercase/lowercase variants."""
    q = build_filter_query(difficulties="Beginner")
    assert "$in" in q["difficulty"]
    assert "Beginner" in q["difficulty"]["$in"]
    assert "BEGINNER" in q["difficulty"]["$in"]

    q_multi = build_filter_query(difficulties=["Beginner", "Advanced"])
    assert "$in" in q_multi["difficulty"]
    assert "Beginner" in q_multi["difficulty"]["$in"]
    assert "Advanced" in q_multi["difficulty"]["$in"]


def test_build_filter_query_question_types():
    """Verifies question type filtering."""
    q = build_filter_query(question_types="Multiple Choice Questions (MCQ)")
    assert q["question_type"] == "Multiple Choice Questions (MCQ)"

    q_multi = build_filter_query(question_types=["MCQ", "Coding"])
    assert "$in" in q_multi["question_type"]
    assert "Multiple Choice Questions (MCQ)" in q_multi["question_type"]["$in"]
    assert "Coding Questions" in q_multi["question_type"]["$in"]


def test_build_filter_query_text_search():
    """Verifies keyword search creates regex $or clauses across question, tags, topic."""
    q = build_filter_query(search_query="recursion")
    assert "$or" in q
    or_clauses = q["$or"]
    assert len(or_clauses) >= 4


def test_seed_questions_cover_all_18_subjects():
    """Verifies that the initial SEED_QUESTIONS covers all 18 subjects."""
    seed_subjects = {q["subject"] for q in SEED_QUESTIONS}
    for s in SUBJECTS:
        assert s in seed_subjects, f"Subject '{s}' not represented in SEED_QUESTIONS"


def test_seed_questions_cover_all_3_difficulties():
    """Verifies that Beginner, Intermediate, and Advanced questions exist."""
    seed_diffs = {q["difficulty"] for q in SEED_QUESTIONS}
    assert "Beginner" in seed_diffs
    assert "Intermediate" in seed_diffs
    assert "Advanced" in seed_diffs


def test_seed_questions_have_unique_ids():
    """Verifies that every question in SEED_QUESTIONS has a strictly unique question_id."""
    ids = [q["question_id"] for q in SEED_QUESTIONS]
    assert len(ids) == len(set(ids)), f"Duplicate question_ids detected: {len(ids)} total vs {len(set(ids))} unique"


def test_seed_questions_schema_integrity():
    """Verifies that every question document meets all schema requirements."""
    for q in SEED_QUESTIONS:
        assert "question_id" in q and len(q["question_id"]) > 2
        assert "subject" in q and q["subject"] in SUBJECTS
        assert "topic" in q and len(q["topic"]) > 2
        assert "difficulty" in q and q["difficulty"] in DIFFICULTY_LEVELS
        assert "question_type" in q and q["question_type"] in QUESTION_TYPES
        assert "question" in q and len(q["question"]) >= 10
        assert "correct_answer" in q and len(q["correct_answer"]) >= 2
        assert "explanation" in q and len(q["explanation"]) >= 10
        assert "tags" in q and isinstance(q["tags"], list)
        assert "marks" in q and q["marks"] >= 1
        assert "estimated_time" in q and q["estimated_time"] >= 1
        # If MCQ, must have at least 2 options
        if "MCQ" in q["question_type"]:
            assert "options" in q and isinstance(q["options"], list)
            assert len(q["options"]) >= 2
