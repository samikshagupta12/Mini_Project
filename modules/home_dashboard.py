"""
Home Dashboard Module: Multi-Domain Interview Field Selection & Personalized Preparation Dashboard.
Allows authenticated users to choose or switch between 8 organized career categories (A-H),
persists their selected interview field to Real MongoDB, and displays field-specific subjects,
practice progress, recommended questions, and domain-appropriate analytics.
"""
import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt

from database.collections import (
    get_assessments_collection,
    get_readiness_collection,
    get_students_collection,
    to_object_id,
)
from database.connection import get_connection_details
from database.taxonomy import (
    get_all_categories,
    get_category_info,
    get_fields_for_category,
    get_subjects_for_field,
    get_topics_for_field_subject,
    is_technical_ml_field,
)
from database.question_service import (
    count_matching_questions,
    get_student_practice_analytics,
    get_student_all_fields_summary,
    get_recommended_questions_for_field,
)
from services.pyq_service import query_pyqs
from services.question_retrieval_service import resolve_query_scope
from utils.auth import update_student_selected_field
from utils.session_manager import (
    get_current_student,
    set_current_student,
    get_active_career_field,
    set_active_career_field,
    is_evaluator_mode,
    get_evaluator_store,
)
from modules.computation_engine import compute_entire_program


def _render_field_selection_screen(current_student: dict, active_cat: str, active_field: str):
    """Renders the organized, expandable 8-category interview field selection view."""
    student_id = current_student.get("_id")
    student_name = current_student.get("name", "Candidate")

    st.markdown(f"## WELCOME, {student_name.upper()}")
    st.markdown("### Which interview are you preparing for?")
    st.caption("Choose your interview preparation field — your practice history, learning roadmap, and progress are preserved separately per field.")

    if active_field:
        c_ret1, c_ret2 = st.columns([3, 1])
        with c_ret1:
            st.info(f"📌 Currently active field: **{active_cat} → {active_field}**")
        with c_ret2:
            if st.button(f"↩️ Back to {active_field[:18]}", use_container_width=True):
                st.session_state.show_field_selector = False
                st.rerun()

    # Show multi-field preparation summary if the user has practiced fields before
    field_history = get_student_all_fields_summary(student_id)
    if field_history:
        with st.expander(f"📊 Your Preserved Preparation Progress ({len(field_history)} Field(s) Practiced)", expanded=False):
            hist_rows = []
            for fh in field_history:
                dt = fh.get("last_practiced")
                dt_str = dt.strftime("%Y-%m-%d %H:%M") if hasattr(dt, "strftime") else str(dt)[:16]
                hist_rows.append({
                    "Category": fh["field_category"],
                    "Career Field": fh["specific_field"],
                    "Sessions": fh["sessions"],
                    "Questions": fh["total_questions"],
                    "Accuracy": f"{fh['accuracy']}%",
                    "Last Practiced": dt_str,
                })
            st.dataframe(pd.DataFrame(hist_rows), use_container_width=True, hide_index=True)

    st.divider()

    categories = get_all_categories()
    # Render categories in a clean, responsive 2-column card layout
    for row_start in range(0, len(categories), 2):
        cols = st.columns(2)
        for offset in range(2):
            idx = row_start + offset
            if idx >= len(categories):
                break
            cat = categories[idx]
            cat_name = cat["name"]
            cat_icon = cat["icon"]
            cat_code = cat["code"]
            cat_desc = cat["description"]
            cat_fields = get_fields_for_category(cat_name, include_expanded=True)

            with cols[offset]:
                with st.container(border=True):
                    st.markdown(f"### {cat_icon} {cat_code}. {cat_name}")
                    st.caption(cat_desc)

                    preview_fields = " • ".join(cat_fields[:5]) + (" ..." if len(cat_fields) > 5 else "")
                    st.markdown(f"**Available Fields ({len(cat_fields)}):** {preview_fields}")

                    is_this_cat_active = (active_cat == cat_name)
                    with st.expander(f"Explore & Select from {cat_name}", expanded=is_this_cat_active):
                        default_idx = 0
                        if active_field in cat_fields:
                            default_idx = cat_fields.index(active_field)

                        chosen_field = st.selectbox(
                            "Choose Career Field",
                            cat_fields,
                            index=default_idx,
                            key=f"field_select_{cat_code}",
                        )

                        q_available = count_matching_questions(
                            field_category=cat_name,
                            specific_field=chosen_field,
                            is_active=True,
                        )
                        st.caption(f"📚 `{q_available}` questions available in Question Bank for **{chosen_field}**")

                        if st.button(
                            f"🚀 Select & Start: {chosen_field}",
                            key=f"btn_select_field_{cat_code}",
                            use_container_width=True,
                            type="primary" if is_this_cat_active else "secondary",
                        ):
                            if not is_evaluator_mode():
                                with st.spinner(f"Saving '{chosen_field}' to your student profile..."):
                                    ok, updated_doc, msg = update_student_selected_field(
                                        student_id, cat_name, chosen_field
                                    )
                                if ok and updated_doc:
                                    set_current_student(updated_doc)
                            set_active_career_field(cat_name, chosen_field)
                            st.session_state.show_field_selector = False
                            st.session_state.active_practice_test = None
                            st.session_state.practice_test_submitted = False
                            st.session_state.practice_test_results = None
                            st.session_state.preselected_practice_subject = None
                            st.rerun()


def render_home_dashboard():
    st.title("🎓 AI INTERVIEW PREPARATION SYSTEM")
    st.markdown("##### Personalized Interview Preparation, Adaptive Question Bank & Domain-Specific Readiness Analytics")

    db_info = get_connection_details()
    if not db_info.get("is_connected"):
        st.warning("⚠️ Storage service is currently unavailable. Please contact an administrator if this persists.")
    else:
        st.caption("🔒 **Secure Student Portal:** Your interview field, practice progress, and analytics are saved automatically to your account.")

    assessments_col = get_assessments_collection()
    current_student = get_current_student()

    # Authentication Guard
    st.divider()
    if not current_student:
        st.error("🔒 **Sign-In Required to Access Your Preparation Dashboard**")
        st.write(
            "Your selected career field, practice test history, personalized learning roadmaps, and readiness "
            "analytics are securely saved per account. Please sign in or register to begin."
        )

        c1, c2 = st.columns(2)
        with c1:
            if st.button("🔐 Go to Sign In / Register Portal", use_container_width=True):
                st.session_state.current_page = "Login / Register"
                st.rerun()
        with c2:
            if st.button("🎓 Evaluator Access / 1-Click Evaluation", use_container_width=True):
                st.session_state.current_page = "Evaluator Profile Selection"
                st.rerun()

        st.divider()
        st.subheader("🎯 Supported Career Domains")
        g1, g2, g3, g4 = st.columns(4)
        g1.info("🏛️ **Govt & Civil Services**\n\nUPSC, State PCS, SSC, Banking, Defence, PSU")
        g2.info("💻 **Technical & IT**\n\nSoftware Dev, Python, Java, Web, Data Science, AI/ML")
        g3.info("⚙️ **Core Engineering**\n\nCivil, Mechanical, Electrical, Electronics, Chemical")
        g4.info("🩺 **Medical, Law, Edu & Biz**\n\nMedical, Nursing, Teaching, MBA, HR, Law & more")
        return

    active_cat, active_field = get_active_career_field()
    show_selector = st.session_state.get("show_field_selector", False)

    # Check if student needs to select a field or requested to change it
    if not active_field or not active_cat or show_selector:
        _render_field_selection_screen(current_student, active_cat, active_field)
        return

    # =========================================================================
    # PERSONALIZED INTERVIEW PREPARATION DASHBOARD FOR SELECTED FIELD
    # =========================================================================
    cat_info = get_category_info(active_cat) or {"icon": "🎯", "name": active_cat}
    is_tech_ml = is_technical_ml_field(active_cat, active_field)

    h_c1, h_c2 = st.columns([4, 1])
    with h_c1:
        st.success(
            f"👋 Welcome, **{current_student.get('name')}**! | "
            f"{cat_info.get('icon', '🎯')} Category: **{active_cat}** | "
            f"Active Field: **{active_field}**"
        )
    with h_c2:
        if st.button("🔄 Change Interview Field", use_container_width=True):
            st.session_state.show_field_selector = True
            st.rerun()

    eval_mode = is_evaluator_mode()
    eval_store = get_evaluator_store()
    student_id = current_student.get("_id") if eval_mode else to_object_id(current_student.get("_id"))

    # Field-scoped analytics (isolated in-memory for Evaluator Mode, Real MongoDB for students)
    if eval_mode and eval_store:
        field_analytics = eval_store.get("practice_analytics", {"total_sessions": 0, "overall_accuracy": 0.0, "topic_performance": {}})
    else:
        field_analytics = get_student_practice_analytics(student_id, specific_field=active_field)
    field_subjects = get_subjects_for_field(active_cat, active_field)
    _, _, field_q_count = resolve_query_scope(
        active_cat,
        active_field,
        field_subjects,
        None,
        None,
        None,
    )
    field_pyq_cnt = len(query_pyqs(field_category=active_cat, limit=500))

    # Field KPI Strip
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Available Questions", f"{field_q_count}", help=f"Includes {field_pyq_cnt} Original PYQ(s) under Previous Year Questions.")
    k2.metric("Practice Sessions", field_analytics["total_sessions"])
    k3.metric("Overall Accuracy", f"{field_analytics['overall_accuracy']}%")
    covered_topics = len(field_analytics.get("topic_performance", {}))
    k4.metric("Topics Practiced", f"{covered_topics}")

    st.divider()

    # Quick Action Buttons for the Active Field
    qa1, qa2, qa3, qa4 = st.columns(4)
    with qa1:
        if st.button("🚀 Start Practice", use_container_width=True, type="primary"):
            st.session_state.current_page = "Practice Questions"
            st.rerun()
    with qa2:
        if st.button("📜 Previous Year Questions", use_container_width=True):
            st.session_state.current_page = "Previous Year Questions"
            st.rerun()
    with qa3:
        if st.button("📊 View Progress", use_container_width=True):
            st.session_state.current_page = "Progress and History"
            st.rerun()
    with qa4:
        if st.button("🛣️ Learning Roadmap", use_container_width=True):
            st.session_state.current_page = "Learning Roadmap"
            st.rerun()

    st.divider()

    # Field-Specific Preparation Areas
    st.subheader(f"📚 Interview Preparation Areas for {active_field}")
    st.caption("Select any interview area below to practice targeted questions strictly tailored to this field:")

    for r_start in range(0, len(field_subjects), 2):
        area_cols = st.columns(2)
        for offset in range(2):
            a_idx = r_start + offset
            if a_idx >= len(field_subjects):
                break
            subj_name = field_subjects[a_idx]
            subj_topics = get_topics_for_field_subject(active_field, subj_name)
            _, _, subj_q_cnt = resolve_query_scope(
                active_cat,
                active_field,
                [subj_name],
                None,
                None,
                None,
            )
            with area_cols[offset]:
                with st.container(border=True):
                    c_a1, c_a2 = st.columns([3, 1])
                    with c_a1:
                        st.markdown(f"**{subj_name}** — {subj_q_cnt} Questions")
                        topics_preview = ", ".join(subj_topics[:3]) + ("..." if len(subj_topics) > 3 else "")
                        st.caption(f"Topics: {topics_preview}")
                    with c_a2:
                        if st.button("Practice →", key=f"dash_prac_{a_idx}_{subj_name}", use_container_width=True):
                            st.session_state.preselected_practice_subject = subj_name
                            st.session_state.current_page = "Practice Questions"
                            st.rerun()

    # Recent Practice Activity (clean summary without clutter)
    from database.question_service import get_student_practice_history
    st.divider()
    st.subheader(f"🕒 Recent Practice Activity ({active_field})")
    recent_practice = (
        (eval_store.get("practice_sessions", []) if eval_store else [])
        if eval_mode
        else get_student_practice_history(student_id, limit=5, specific_field=active_field)
    )
    if recent_practice:
        recent_rows = []
        for s in recent_practice:
            dt = s.get("created_at")
            dt_str = dt.strftime("%Y-%m-%d %H:%M") if hasattr(dt, "strftime") else str(dt)[:16]
            recent_rows.append({
                "Date": dt_str,
                "Subject": s.get("subject", "General"),
                "Difficulty": s.get("difficulty", "Mixed"),
                "Score": f"{s.get('correct_count', 0)}/{s.get('total_questions', 0)}",
                "Accuracy": f"{s.get('percentage', 0)}%",
            })
        st.dataframe(pd.DataFrame(recent_rows), use_container_width=True, hide_index=True)
    else:
        st.info(f"No practice sessions recorded yet for **{active_field}**. Click **Start Practice** above to begin!")
