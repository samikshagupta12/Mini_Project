"""
Student-Friendly Interview Preparation Progress & Readiness Module.
Displays clear progress metrics, practice accuracy, topics covered, and simple
actionable next steps grounded in real MongoDB practice history across all career fields.
Preserves Decision Tree compatibility quietly for Technical & IT profiles without
exposing confusing ML jargon or misapplying technical models to non-technical fields.
"""
from datetime import datetime, timezone
from typing import Dict, Any, List, Tuple
import streamlit as st

from database.collections import (
    get_assessments_collection,
    get_readiness_collection,
    to_object_id,
)
from utils.session_manager import (
    get_current_student,
    get_active_career_field,
    is_evaluator_mode,
    get_evaluator_store,
)
from database.taxonomy import is_technical_ml_field, get_subjects_for_field
from database.question_service import (
    get_student_practice_analytics,
    get_student_practice_history,
)
from ml.predict import predict_readiness


def compute_simple_readiness_stage(
    sessions: int,
    total_questions: int,
    accuracy: float,
    covered_topics: int,
    total_target_areas: int,
) -> Tuple[str, float, bool]:
    """
    Computes a transparent student-friendly preparation progress percentage and stage label
    strictly from actual practice sessions, accuracy, and topic coverage.
    Returns: (stage_label, progress_pct, has_sufficient_data)
    """
    if sessions <= 0 or total_questions < 3:
        return "Just Started", 0.0, False

    coverage_pct = round(min(100.0, (covered_topics / max(total_target_areas, 1)) * 100.0), 1)
    consistency_pct = round(min(100.0, sessions * 20.0), 1)
    progress_pct = round(0.50 * float(accuracy) + 0.30 * coverage_pct + 0.20 * consistency_pct, 1)

    if progress_pct >= 85.0 and sessions >= 3:
        stage = "Well Prepared"
    elif progress_pct >= 70.0:
        stage = "Almost Ready"
    elif progress_pct >= 50.0:
        stage = "Making Progress"
    elif progress_pct >= 30.0:
        stage = "Learning"
    else:
        stage = "Just Started"

    return stage, progress_pct, True


def _build_recommended_next_steps(
    active_field: str,
    field_subjects: List[str],
    analytics: Dict[str, Any],
    history: List[Dict[str, Any]],
) -> List[str]:
    """Generates simple, actionable next steps grounded in real practice data."""
    steps: List[str] = []
    practiced_subjects = set((analytics.get("subject_performance") or {}).keys())
    uncovered = [s for s in field_subjects if s not in practiced_subjects]

    if uncovered:
        steps.append(f"Practise more questions from uncovered subjects such as **{uncovered[0]}**.")

    weak_topics = analytics.get("weak_practice_topics") or []
    if weak_topics:
        steps.append(f"Revise questions you answered incorrectly in **{', '.join(weak_topics[:2])}**.")

    # Check if student has recent incorrect questions or mostly Beginner level
    has_incorrect = any(int(h.get("incorrect_count", 0) or 0) > 0 for h in history[:5])
    if has_incorrect and not weak_topics:
        steps.append("Revise questions you answered incorrectly in your recent practice sessions.")

    acc = float(analytics.get("overall_accuracy", 0.0) or 0.0)
    diffs_used = {str(h.get("difficulty", "")).strip() for h in history[:5]}
    if acc >= 75.0 and "Intermediate" not in diffs_used and "Advanced" not in diffs_used:
        steps.append(f"Try **Intermediate** or **Advanced** level questions to test deeper {active_field} skills.")
    else:
        steps.append("Complete another practice session to steadily build accuracy and confidence.")

    return steps[:4]


def render_readiness_prediction_page():
    st.title("🎯 Your Interview Preparation Progress")
    st.write("Track your preparation progress and see how ready you are for your selected interview.")

    current_student = get_current_student()
    if not current_student:
        st.warning("⚠️ Please sign in to view your preparation progress.")
        return

    active_cat, active_field = get_active_career_field()
    if not active_cat or not active_field:
        st.info("📌 Please select your interview field on the Home Dashboard first.")
        if st.button("🧭 Select Interview Field", type="primary"):
            st.session_state.show_field_selector = True
            st.session_state.current_page = "Home Dashboard"
            st.rerun()
        return

    st.caption(f"Preparing for: **{active_field}** ({active_cat})")
    st.divider()

    eval_mode = is_evaluator_mode()
    eval_store = get_evaluator_store()

    if eval_mode and eval_store:
        analytics = eval_store.get(
            "practice_analytics",
            {"total_sessions": 0, "total_questions": 0, "total_correct": 0, "overall_accuracy": 0.0, "subject_performance": {}, "topic_performance": {}},
        )
        history = eval_store.get("practice_sessions", [])
        student_id = current_student.get("_id")
    else:
        student_id = to_object_id(current_student.get("_id")) or current_student.get("_id")
        analytics = get_student_practice_analytics(student_id, specific_field=active_field)
        history = get_student_practice_history(student_id, limit=20, specific_field=active_field)

    field_subjects = get_subjects_for_field(active_cat, active_field)
    sessions = int(analytics.get("total_sessions", 0) or 0)
    total_q = int(analytics.get("total_questions", 0) or 0)
    accuracy = float(analytics.get("overall_accuracy", 0.0) or 0.0)
    covered_topics = len(analytics.get("topic_performance", {}) or {})
    covered_subjects = len(analytics.get("subject_performance", {}) or {})

    stage, progress_pct, has_sufficient = compute_simple_readiness_stage(
        sessions=sessions,
        total_questions=total_q,
        accuracy=accuracy,
        covered_topics=covered_subjects or covered_topics,
        total_target_areas=max(len(field_subjects), 1),
    )

    # Preserve silent Decision Tree prediction check ONLY for Technical & IT if historical assessment exists
    tech_label = None
    if is_technical_ml_field(active_cat, active_field):
        latest_assessment = None
        if eval_mode and eval_store:
            latest_assessment = (eval_store.get("assessments") or [None])[0]
        else:
            assessments_col = get_assessments_collection()
            if assessments_col is not None:
                latest_assessment = assessments_col.find_one(
                    {"student_id": student_id, "assessment_type": {"$ne": "domain"}},
                    sort=[("created_at", -1)],
                )
        if latest_assessment and latest_assessment.get("topic_scores"):
            try:
                ml_res = predict_readiness(latest_assessment["topic_scores"])
                tech_label = ml_res.get("prediction")
                if not eval_mode:
                    readiness_col = get_readiness_collection()
                    if readiness_col is not None:
                        readiness_col.update_one(
                            {"student_id": student_id, "assessment_id": latest_assessment["_id"]},
                            {
                                "$set": {
                                    "predicted_readiness": ml_res["prediction"],
                                    "confidence": ml_res["confidence"],
                                    "overall_average": ml_res["overall_average"],
                                    "updated_at": datetime.now(timezone.utc),
                                }
                            },
                            upsert=True,
                        )
            except Exception:
                pass

    # Display the 4 Simple Progress Metrics
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Overall Preparation Progress", f"{progress_pct}%" if has_sufficient else "0%")
    m2.metric("Practice Accuracy", f"{accuracy}%")
    m3.metric("Topics Covered", f"{covered_topics}")
    m4.metric("Practice Sessions Completed", f"{sessions}")

    st.write("")

    if not has_sufficient:
        st.info("📌 Complete more practice sessions to evaluate your preparation progress.")
        if tech_label and eval_mode:
            st.caption(f"Technical Readiness Level: **{tech_label}**")
        if st.button("🎯 Start a Practice Test", type="primary"):
            st.session_state.current_page = "Interview Question Generator"
            st.rerun()
        return

    # Simple 5-Level Readiness Result Banner
    st.progress(min(1.0, max(0.0, progress_pct / 100.0)))
    if stage == "Well Prepared":
        st.success(f"### 🌟 Current Readiness: **{stage}**")
    elif stage in ("Almost Ready", "Making Progress"):
        st.info(f"### 📈 Current Readiness: **{stage}**")
    else:
        st.warning(f"### 🌱 Current Readiness: **{stage}**")

    if tech_label:
        st.caption(f"Technical Check Status: **{tech_label}**")

    st.divider()

    # Simple Recommendations ("Recommended Next Steps")
    st.subheader("🧭 Recommended Next Steps")
    steps = _build_recommended_next_steps(active_field, field_subjects, analytics, history)
    for step in steps:
        st.markdown(f"- {step}")

    st.write("")
    c1, c2 = st.columns(2)
    with c1:
        if st.button("🎯 Continue Practising", type="primary", use_container_width=True):
            st.session_state.current_page = "Interview Question Generator"
            st.rerun()
    with c2:
        if st.button("🛣️ View Personalized Learning Roadmap", use_container_width=True):
            st.session_state.current_page = "Personalized Learning Roadmap"
            st.rerun()
