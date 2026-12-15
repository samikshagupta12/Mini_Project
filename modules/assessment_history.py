"""Assessment History and Longitudinal Tracking Module."""
import streamlit as st
import pandas as pd
from database.collections import get_assessments_collection, to_object_id
from utils.session_manager import get_current_student, is_evaluator_mode, get_evaluator_store


def render_assessment_history_page():
    st.title("📜 Assessment History")
    st.write("Review your historical assessment records, track score trajectories, and inspect previous performance snapshots.")

    current_student = get_current_student()
    if not current_student:
        st.warning("⚠️ Please select or create a student profile to view assessment history.")
        return

    eval_mode = is_evaluator_mode()
    eval_store = get_evaluator_store()

    from database.question_service import get_student_practice_history
    from utils.session_manager import get_active_career_field

    _, active_field = get_active_career_field()

    if eval_mode and eval_store:
        practice_hist = eval_store.get("practice_sessions", [])
        history = eval_store.get("assessments", [])
    else:
        student_id = to_object_id(current_student.get("_id"))
        practice_hist = get_student_practice_history(student_id, limit=50)
        assessments_col = get_assessments_collection()
        if assessments_col is None:
            st.error("Database connection unavailable.")
            return
        history = list(assessments_col.find({"student_id": student_id}).sort("created_at", -1))

    if not practice_hist and not history:
        st.info("ℹ️ No test attempts recorded yet. Complete a practice session to track your history.")
        if st.button("Go to Practice Questions"):
            st.session_state.current_page = "Practice Questions"
            st.rerun()
        return

    if practice_hist:
        st.subheader(f"📝 Completed Practice Sessions ({len(practice_hist)})")
        p_rows = []
        for idx, s in enumerate(practice_hist):
            dt = s.get("created_at")
            date_str = dt.strftime("%Y-%m-%d %H:%M UTC") if hasattr(dt, "strftime") else str(dt)[:19]
            p_rows.append({
                "Session #": len(practice_hist) - idx,
                "Date": date_str,
                "Career Field": s.get("specific_field") or active_field or "General",
                "Subject": s.get("subject", "General"),
                "Difficulty": s.get("difficulty", "Mixed"),
                "Attempted": f"{s.get('attempted_count', s.get('total_questions', 0))}/{s.get('total_questions', 0)}",
                "Correct": s.get("correct_count", 0),
                "Accuracy": f"{s.get('percentage', 0)}%",
                "Time Taken": f"{s.get('total_time_seconds', 0)}s",
            })
        st.dataframe(pd.DataFrame(p_rows), use_container_width=True, hide_index=True)

    if not history:
        st.write("")
        if st.button("🎯 Start New Practice Test"):
            st.session_state.current_page = "Practice Questions"
            st.rerun()
        return

    st.divider()
    st.subheader(f"📋 Technical Skill Snapshots ({len(history)})")

    # Summary table
    table_data = []
    for idx, item in enumerate(history):
        created = item.get("created_at")
        date_str = created.strftime("%Y-%m-%d %H:%M UTC") if hasattr(created, "strftime") else str(created)
        table_data.append({
            "Attempt #": len(history) - idx,
            "Date Submitted": date_str,
            "Field / Scope": item.get("specific_field") or "Technical & IT (Core CS)",
            "Average Score (%)": item.get("average_score", 0),
            "Strong Topics (>=80)": len(item.get("strong_topics", [])),
            "Weak Topics (<50)": len(item.get("weak_topics", [])),
            "Assessment ID": str(item.get("_id")),
        })

    df_hist = pd.DataFrame(table_data)
    st.dataframe(df_hist, use_container_width=True, hide_index=True)

    st.divider()

    # Detailed Inspection of a Specific Attempt
    st.subheader("🔍 Inspect Past Assessment Details")
    attempt_options = [f"Attempt #{row['Attempt #']} ({row['Date Submitted']})" for row in table_data]
    selected_attempt = st.selectbox("Select Assessment Attempt to Inspect", attempt_options)

    if selected_attempt:
        selected_idx = attempt_options.index(selected_attempt)
        selected_record = history[selected_idx]
        
        c1, c2, c3 = st.columns(3)
        c1.metric("Average Score", f"{selected_record.get('average_score', 0)}%")
        c2.metric("Strong Topics", len(selected_record.get("strong_topics", [])))
        c3.metric("Weak Topics", len(selected_record.get("weak_topics", [])))

        st.markdown("##### Topic Breakdown")
        scores = selected_record.get("topic_scores", {})
        detail_rows = [
            {
                "Topic": t,
                "Score (%)": s,
                "Status": "🟢 Strong" if s >= 80 else ("🟡 Moderate" if s >= 50 else "🔴 Weak")
            }
            for t, s in scores.items()
        ]
        df_detail = pd.DataFrame(detail_rows).sort_values(by="Score (%)", ascending=False)
        st.dataframe(df_detail, use_container_width=True, hide_index=True)

    st.write("")
    if st.button("🎯 Start New Practice Test"):
        st.session_state.current_page = "Practice Questions"
        st.rerun()

