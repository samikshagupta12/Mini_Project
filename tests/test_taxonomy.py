"""
Unit tests for Question Bank Taxonomy and Classification Hierarchy.
Verifies all 18 standard subjects, topics, subtopics, difficulty tiers, and question types.
"""
import pytest
from database.taxonomy import (
    SUBJECTS,
    SUBJECT_TOPICS_MAP,
    TOPIC_SUBTOPICS_MAP,
    DIFFICULTY_LEVELS,
    QUESTION_TYPES,
    TARGET_ROLES,
    normalize_difficulty,
    normalize_question_type,
    get_topics_for_subject,
    get_subtopics_for_topic,
)


def test_18_subjects_presence():
    """Verifies that all 18 standard subjects are defined."""
    expected_18 = [
        "Python",
        "Java",
        "C Programming",
        "C++",
        "Data Structures and Algorithms",
        "Database Management System",
        "SQL",
        "Operating System",
        "Computer Networks",
        "Object-Oriented Programming",
        "Machine Learning",
        "Artificial Intelligence",
        "Data Science",
        "HTML",
        "CSS",
        "JavaScript",
        "Computer Fundamentals",
        "Software Engineering",
    ]
    assert len(SUBJECTS) == 18
    for s in expected_18:
        assert s in SUBJECTS, f"Subject '{s}' missing from SUBJECTS list"


def test_subject_topics_map_completeness():
    """Verifies that every one of the 18 subjects has multiple topics."""
    for s in SUBJECTS:
        assert s in SUBJECT_TOPICS_MAP, f"Missing topic mapping for subject '{s}'"
        topics = SUBJECT_TOPICS_MAP[s]
        assert isinstance(topics, list)
        assert len(topics) >= 5, f"Subject '{s}' should have at least 5 topics, got {len(topics)}"


def test_difficulty_levels():
    """Verifies the 3 standard difficulty levels and normalization."""
    assert len(DIFFICULTY_LEVELS) == 3
    assert set(DIFFICULTY_LEVELS) == {"Beginner", "Intermediate", "Advanced"}

    assert normalize_difficulty("BEGINNER") == "Beginner"
    assert normalize_difficulty("beginner") == "Beginner"
    assert normalize_difficulty("Intermediate") == "Intermediate"
    assert normalize_difficulty("ADVANCED") == "Advanced"
    assert normalize_difficulty("hard") == "Advanced"
    assert normalize_difficulty(None) == "Intermediate"


def test_7_question_types():
    """Verifies the 7 standard question types required by specification."""
    expected_types = [
        "Multiple Choice Questions (MCQ)",
        "Technical Interview Questions",
        "Coding Questions",
        "Conceptual Questions",
        "Scenario-Based Questions",
        "Output Prediction Questions",
        "Problem-Solving Questions",
    ]
    assert len(QUESTION_TYPES) == 7
    for qt in expected_types:
        assert qt in QUESTION_TYPES, f"Missing question type '{qt}'"

    # Test normalization
    assert normalize_question_type("MCQ") == "Multiple Choice Questions (MCQ)"
    assert normalize_question_type("Coding") == "Coding Questions"
    assert normalize_question_type("Scenario") == "Scenario-Based Questions"
    assert normalize_question_type("Output") == "Output Prediction Questions"
    assert normalize_question_type("Problem-Solving") == "Problem-Solving Questions"


def test_taxonomy_helper_functions():
    """Verifies get_topics_for_subject and get_subtopics_for_topic helpers."""
    py_topics = get_topics_for_subject("Python")
    assert "Variables and Data Types" in py_topics
    assert len(py_topics) > 5

    subtopics = get_subtopics_for_topic("Python", "Variables and Data Types")
    assert len(subtopics) >= 2
    assert "Mutability vs Immutability" in subtopics
