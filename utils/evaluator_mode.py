"""
Isolated 1-Click Evaluator Testing Mode Engine.
Provides predefined sample candidate profiles representing distinct preparation levels
for professors, project evaluators, and reviewers WITHOUT creating fake accounts or
writing evaluation data into production MongoDB collections.
All ML readiness predictions are computed dynamically by the trained Decision Tree Classifier.
"""
from datetime import datetime, timedelta, timezone
from typing import Dict, Any, List
import copy

from utils.helpers import calculate_assessment_metrics
from ml.predict import predict_readiness


EVALUATOR_PROFILES: Dict[str, Dict[str, Any]] = {
    "ready": {
        "archetype_key": "ready",
        "label": "Candidate 1: Interview Ready",
        "badge": "🟢",
        "name": "Alice Johnson",
        "email": "evaluator.sample.alice@preview.local",
        "target_role": "Software Engineer",
        "field_category": "Technical and IT",
        "specific_field": "Software Developer",
        "education": "B.Tech / B.E. (Computer Science / IT)",
        "course": "Computer Science and Engineering",
        "experience_level": "Student / College Fresher",
        "preferred_language": "Python",
        "skill_summary": "High DSA (88%), OOP (90%), Problem-Solving (92%), Python (89%), Systems & Databases (80–85%).",
        "previous_scores": {
            "Python Programming": 80.0,
            "Data Structures and Algorithms": 76.0,
            "Object-Oriented Programming": 82.0,
            "Database Management Systems": 74.0,
            "SQL and MongoDB": 75.0,
            "Operating Systems": 72.0,
            "Computer Networks": 70.0,
            "Machine Learning": 76.0,
            "Data Analysis": 78.0,
            "Problem-Solving Skills": 81.0,
        },
        "latest_scores": {
            "Python Programming": 89.0,
            "Data Structures and Algorithms": 88.0,
            "Object-Oriented Programming": 90.0,
            "Database Management Systems": 84.0,
            "SQL and MongoDB": 85.0,
            "Operating Systems": 82.0,
            "Computer Networks": 80.0,
            "Machine Learning": 84.0,
            "Data Analysis": 86.0,
            "Problem-Solving Skills": 92.0,
        },
        "sample_practice": {
            "total_sessions": 3,
            "total_questions": 15,
            "total_correct": 13,
            "overall_accuracy": 86.7,
            "subject_performance": {
                "Data Structures and Algorithms": {"total": 5, "correct": 5, "accuracy": 100.0},
                "Object-Oriented Programming": {"total": 5, "correct": 4, "accuracy": 80.0},
                "Database Management System": {"total": 5, "correct": 4, "accuracy": 80.0},
            },
            "topic_performance": {
                "Trees and Binary Search Trees": {"total": 5, "correct": 5, "accuracy": 100.0},
                "SOLID Design Principles": {"total": 5, "correct": 4, "accuracy": 80.0},
                "Transactions and ACID Properties": {"total": 5, "correct": 4, "accuracy": 80.0},
            },
            "weak_practice_topics": [],
            "strong_practice_topics": ["Trees and Binary Search Trees", "SOLID Design Principles", "Transactions and ACID Properties"],
        },
    },
    "intermediate": {
        "archetype_key": "intermediate",
        "label": "Candidate 2: Partially Ready (Intermediate)",
        "badge": "🟡",
        "name": "Rahul Verma",
        "email": "evaluator.sample.rahul@preview.local",
        "target_role": "Backend Developer",
        "field_category": "Technical and IT",
        "specific_field": "Software Developer",
        "education": "B.Tech / B.E. (Computer Science / IT)",
        "course": "Computer Science and Engineering",
        "experience_level": "Entry-Level (0-1 years)",
        "preferred_language": "Java",
        "skill_summary": "Solid SQL (76%), DBMS (74%), OOP (72%), moderate DSA (62%), weak Computer Networks (48%).",
        "previous_scores": {
            "Python Programming": 62.0,
            "Data Structures and Algorithms": 54.0,
            "Object-Oriented Programming": 66.0,
            "Database Management Systems": 65.0,
            "SQL and MongoDB": 68.0,
            "Operating Systems": 50.0,
            "Computer Networks": 44.0,
            "Machine Learning": 52.0,
            "Data Analysis": 58.0,
            "Problem-Solving Skills": 56.0,
        },
        "latest_scores": {
            "Python Programming": 68.0,
            "Data Structures and Algorithms": 62.0,
            "Object-Oriented Programming": 72.0,
            "Database Management Systems": 74.0,
            "SQL and MongoDB": 76.0,
            "Operating Systems": 54.0,
            "Computer Networks": 48.0,
            "Machine Learning": 58.0,
            "Data Analysis": 64.0,
            "Problem-Solving Skills": 63.0,
        },
        "sample_practice": {
            "total_sessions": 2,
            "total_questions": 10,
            "total_correct": 6,
            "overall_accuracy": 60.0,
            "subject_performance": {
                "SQL": {"total": 5, "correct": 4, "accuracy": 80.0},
                "Computer Networks": {"total": 5, "correct": 2, "accuracy": 40.0},
            },
            "topic_performance": {
                "SQL Joins (INNER, LEFT, RIGHT, FULL, CROSS, SELF)": {"total": 5, "correct": 4, "accuracy": 80.0},
                "Transport Layer Protocols (TCP Handshake, UDP, Flow & Congestion Control)": {"total": 5, "correct": 2, "accuracy": 40.0},
            },
            "weak_practice_topics": ["Transport Layer Protocols (TCP Handshake, UDP, Flow & Congestion Control)"],
            "strong_practice_topics": ["SQL Joins (INNER, LEFT, RIGHT, FULL, CROSS, SELF)"],
        },
    },
    "developing": {
        "archetype_key": "developing",
        "label": "Candidate 3: Developing Candidate (Needs Improvement)",
        "badge": "🔴",
        "name": "Bob Smith",
        "email": "evaluator.sample.bob@preview.local",
        "target_role": "Data Scientist",
        "field_category": "Technical and IT",
        "specific_field": "Data Scientist",
        "education": "B.Sc / M.Sc (Computer Science / Data Science)",
        "course": "Data Science and Analytics",
        "experience_level": "Student / College Fresher",
        "preferred_language": "Python",
        "skill_summary": "Strong Python (82%), Machine Learning (84%), Data Analysis (80%); weak Core CS (DSA 34%, OS 30%, Networks 28%, Problem-Solving 36%).",
        "previous_scores": {
            "Python Programming": 74.0,
            "Data Structures and Algorithms": 28.0,
            "Object-Oriented Programming": 36.0,
            "Database Management Systems": 35.0,
            "SQL and MongoDB": 48.0,
            "Operating Systems": 26.0,
            "Computer Networks": 25.0,
            "Machine Learning": 76.0,
            "Data Analysis": 72.0,
            "Problem-Solving Skills": 30.0,
        },
        "latest_scores": {
            "Python Programming": 82.0,
            "Data Structures and Algorithms": 34.0,
            "Object-Oriented Programming": 40.0,
            "Database Management Systems": 38.0,
            "SQL and MongoDB": 55.0,
            "Operating Systems": 30.0,
            "Computer Networks": 28.0,
            "Machine Learning": 84.0,
            "Data Analysis": 80.0,
            "Problem-Solving Skills": 36.0,
        },
        "sample_practice": {
            "total_sessions": 2,
            "total_questions": 10,
            "total_correct": 5,
            "overall_accuracy": 50.0,
            "subject_performance": {
                "Machine Learning": {"total": 5, "correct": 4, "accuracy": 80.0},
                "Data Structures and Algorithms": {"total": 5, "correct": 1, "accuracy": 20.0},
            },
            "topic_performance": {
                "Model Evaluation Metrics (Accuracy, Precision, Recall, F1, ROC-AUC)": {"total": 5, "correct": 4, "accuracy": 80.0},
                "Dynamic Programming (0/1 Knapsack, LCS, LIS)": {"total": 5, "correct": 1, "accuracy": 20.0},
            },
            "weak_practice_topics": ["Dynamic Programming (0/1 Knapsack, LCS, LIS)"],
            "strong_practice_topics": ["Model Evaluation Metrics (Accuracy, Precision, Recall, F1, ROC-AUC)"],
        },
    },
}


def get_evaluator_profiles() -> List[Dict[str, Any]]:
    """Returns ordered list of evaluator sample candidate configurations."""
    return [
        EVALUATOR_PROFILES["ready"],
        EVALUATOR_PROFILES["intermediate"],
        EVALUATOR_PROFILES["developing"],
    ]


def build_evaluator_session_bundle(archetype_key: str) -> Dict[str, Any]:
    """
    Constructs a complete, isolated in-memory evaluator session bundle for the chosen candidate.
    Executes the REAL Decision Tree Classifier on the candidate's predefined scores without
    writing any documents to production MongoDB student collections.
    """
    if archetype_key not in EVALUATOR_PROFILES:
        archetype_key = "ready"

    cfg = EVALUATOR_PROFILES[archetype_key]
    now = datetime.now(timezone.utc)
    prev_time = now - timedelta(days=10)
    eval_id = f"eval_{archetype_key}"

    student_doc = {
        "_id": eval_id,
        "name": cfg["name"],
        "email": cfg["email"],
        "education": cfg["education"],
        "course": cfg["course"],
        "target_role": cfg["target_role"],
        "selected_category": cfg["field_category"],
        "selected_field": cfg["specific_field"],
        "experience_level": cfg["experience_level"],
        "preferred_language": cfg["preferred_language"],
        "is_evaluator_profile": True,
        "archetype_key": archetype_key,
    }

    # Build authentic assessment documents dynamically via helper metrics
    prev_scores = copy.deepcopy(cfg["previous_scores"])
    latest_scores = copy.deepcopy(cfg["latest_scores"])
    prev_metrics = calculate_assessment_metrics(prev_scores)
    latest_metrics = calculate_assessment_metrics(latest_scores)

    prev_assmt = {
        "_id": f"{eval_id}_assmt_1",
        "student_id": eval_id,
        "student_email": cfg["email"],
        "assessment_type": "technical",
        "topic_scores": prev_scores,
        "average_score": prev_metrics["overall_average"],
        "strong_topics": prev_metrics["strong_topics"],
        "moderate_topics": prev_metrics["moderate_topics"],
        "weak_topics": prev_metrics["weak_topics"],
        "created_at": prev_time,
    }

    latest_assmt = {
        "_id": f"{eval_id}_assmt_2",
        "student_id": eval_id,
        "student_email": cfg["email"],
        "assessment_type": "technical",
        "topic_scores": latest_scores,
        "average_score": latest_metrics["overall_average"],
        "strong_topics": latest_metrics["strong_topics"],
        "moderate_topics": latest_metrics["moderate_topics"],
        "weak_topics": latest_metrics["weak_topics"],
        "created_at": now,
    }

    # Execute actual Decision Tree Classifier (never hardcoded!)
    ml_result = predict_readiness(latest_scores)

    # Generate personalized learning roadmap dynamically
    from modules.learning_roadmap import build_roadmap_for_assessment
    roadmap_tasks = build_roadmap_for_assessment(latest_assmt, cfg["target_role"])

    roadmap_doc = {
        "_id": f"{eval_id}_roadmap",
        "student_id": eval_id,
        "assessment_id": latest_assmt["_id"],
        "target_role": cfg["target_role"],
        "tasks": roadmap_tasks,
        "completion_percentage": 0.0,
        "created_at": now,
        "updated_at": now,
    }

    eval_store = {
        "archetype_key": archetype_key,
        "profile_label": cfg["label"],
        "assessments": [latest_assmt, prev_assmt],  # Descending order by date
        "ml_result": ml_result,
        "roadmap": roadmap_doc,
        "practice_analytics": copy.deepcopy(cfg["sample_practice"]),
        "practice_sessions": [],
    }

    return {
        "student_doc": student_doc,
        "eval_store": eval_store,
    }
