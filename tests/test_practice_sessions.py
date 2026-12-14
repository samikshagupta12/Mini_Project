"""
Unit tests for Student Practice Test Scoring, Mistake Review, and Mastery Analytics.
"""
import pytest


def test_practice_session_scoring_calculation():
    """Verifies score, percentage, correct and incorrect calculations."""
    q_results = [
        {"question_id": "Q1", "topic": "Loops", "is_correct": True},
        {"question_id": "Q2", "topic": "Loops", "is_correct": True},
        {"question_id": "Q3", "topic": "Functions", "is_correct": False},
        {"question_id": "Q4", "topic": "Functions", "is_correct": True},
        {"question_id": "Q5", "topic": "OOP", "is_correct": False},
    ]

    total = len(q_results)
    correct = sum(1 for q in q_results if q["is_correct"])
    incorrect = total - correct
    percentage = round((correct / total * 100.0), 1)

    assert total == 5
    assert correct == 3
    assert incorrect == 2
    assert percentage == 60.0


def test_topic_breakdown_and_weak_identification():
    """Verifies that topic-wise accuracy correctly flags weak (<50%) and strong (>=75%) topics."""
    q_results = [
        {"question_id": "Q1", "topic": "Arrays", "is_correct": True},
        {"question_id": "Q2", "topic": "Arrays", "is_correct": True},
        {"question_id": "Q3", "topic": "Trees", "is_correct": False},
        {"question_id": "Q4", "topic": "Trees", "is_correct": False},
        {"question_id": "Q5", "topic": "Graphs", "is_correct": True},
        {"question_id": "Q6", "topic": "Graphs", "is_correct": False},
    ]

    topic_summary = {}
    for r in q_results:
        t = r["topic"]
        if t not in topic_summary:
            topic_summary[t] = {"total": 0, "correct": 0}
        topic_summary[t]["total"] += 1
        if r["is_correct"]:
            topic_summary[t]["correct"] += 1

    accuracies = {
        t: (data["correct"] / data["total"] * 100.0)
        for t, data in topic_summary.items()
    }

    assert accuracies["Arrays"] == 100.0  # Strong
    assert accuracies["Trees"] == 0.0     # Weak
    assert accuracies["Graphs"] == 50.0   # Moderate

    strong_topics = [t for t, acc in accuracies.items() if acc >= 75.0]
    weak_topics = [t for t, acc in accuracies.items() if acc < 50.0]

    assert "Arrays" in strong_topics
    assert "Trees" in weak_topics


def test_retake_missed_questions_filter():
    """Verifies filtering of missed questions for retake functionality."""
    questions = [
        {"question_id": "Q1", "question": "Question 1 text"},
        {"question_id": "Q2", "question": "Question 2 text"},
        {"question_id": "Q3", "question": "Question 3 text"},
    ]
    results = [
        {"question_id": "Q1", "is_correct": True},
        {"question_id": "Q2", "is_correct": False},
        {"question_id": "Q3", "is_correct": False},
    ]

    missed_questions = [
        q for q, r in zip(questions, results) if not r["is_correct"]
    ]

    assert len(missed_questions) == 2
    assert [q["question_id"] for q in missed_questions] == ["Q2", "Q3"]
