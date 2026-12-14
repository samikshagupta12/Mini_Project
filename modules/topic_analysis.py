"""Strong and Weak Topic Analysis Module."""
import streamlit as st
import pandas as pd
from database.collections import get_assessments_collection, to_object_id
from database.taxonomy import is_technical_ml_field
from database.question_service import get_student_practice_analytics
from utils.helpers import calculate_assessment_metrics
from utils.session_manager import (
    get_current_student,
    get_active_career_field,
    is_evaluator_mode,
    get_evaluator_store,
)


def render_topic_analysis_page():
    st.title("🔍 Strong and Weak Topic Analysis")

    current_student = get_current_student()
    if not current_student:
        st.warning("⚠️ Please select or create a student profile to view topic analysis.")
        return

    eval_mode = is_evaluator_mode()
    eval_store = get_evaluator_store()
    assessments_col = None if eval_mode else get_assessments_collection()
    if not eval_mode and assessments_col is None:
        st.error("Database unavailable.")
        return

    student_id = to_object_id(current_student.get("_id"))
    active_cat, active_field = get_active_career_field()
    is_tech = (not active_cat) or is_technical_ml_field(active_cat, active_field)

    # Non-Technical Field Topic Analysis (Driven cleanly by Real MongoDB field practice + domain self-ratings)
    if not is_tech:
        st.write(f"Diagnostic breakdown of strong and weak areas for **{active_field}** ({active_cat}).")
        p_analytics = (
            eval_store.get("practice_analytics", {})
            if eval_mode and eval_store
            else get_student_practice_analytics(student_id, specific_field=active_field)
        )
        domain_history = (
            []
            if eval_mode
            else list(
                assessments_col.find(
                    {"student_id": student_id, "assessment_type": "domain", "specific_field": active_field}
                ).sort("created_at", -1).limit(5)
            )
        )

        if p_analytics.get("total_sessions", 0) == 0 and not domain_history:
            st.info(f"ℹ️ No practice sessions or domain ratings recorded for **{active_field}** yet.")
            c1, c2 = st.columns(2)
            with c1:
                if st.button(f"🎯 Practice {active_field} Questions", use_container_width=True, type="primary"):
                    st.session_state.current_page = "Interview Question Generator"
                    st.rerun()
            with c2:
                if st.button("📝 Rate Domain Topics", use_container_width=True):
                    st.session_state.current_page = "Skill Assessment"
                    st.rerun()
            return

        if p_analytics.get("total_sessions", 0) > 0:
            st.subheader(f"🎯 Practice Topic Analysis — {active_field}")
            cp1, cp2, cp3 = st.columns(3)
            cp1.metric("Practice Sessions", p_analytics["total_sessions"])
            cp2.metric("Questions Attempted", p_analytics["total_questions"])
            cp3.metric("Field Accuracy", f"{p_analytics['overall_accuracy']}%")

            topic_perf = p_analytics.get("topic_performance", {})
            if topic_perf:
                df_tp = pd.DataFrame([
                    {
                        "Topic": t,
                        "Attempted": d["total"],
                        "Correct / Complete": d["correct"],
                        "Accuracy (%)": d["accuracy"],
                        "Status": "🟢 Strong" if d["accuracy"] >= 75 else ("🟡 Moderate" if d["accuracy"] >= 50 else "🔴 Weak (Priority)"),
                    }
                    for t, d in topic_perf.items()
                ]).sort_values(by="Accuracy (%)", ascending=False)
                st.dataframe(df_tp, use_container_width=True, hide_index=True)

            if p_analytics.get("weak_practice_topics"):
                st.error(f"⚠️ **Weak {active_field} Topics (<50%):** {', '.join(p_analytics['weak_practice_topics'])}")
            if p_analytics.get("strong_practice_topics"):
                st.success(f"🟢 **Strong {active_field} Topics (>=75%):** {', '.join(p_analytics['strong_practice_topics'])}")

        if domain_history:
            st.divider()
            st.subheader(f"📋 Domain Self-Assessment Rankings — {active_field}")
            d_scores = domain_history[0].get("topic_scores", {})
            d_rows = [
                {
                    "Interview Area": area,
                    "Self Rating (%)": val,
                    "Status": "🟢 Strong" if val >= 80 else ("🟡 Moderate" if val >= 50 else "🔴 Weak"),
                }
                for area, val in d_scores.items()
            ]
            st.dataframe(pd.DataFrame(d_rows).sort_values(by="Self Rating (%)", ascending=False), use_container_width=True, hide_index=True)
        return

    st.write("Detailed diagnostic breakdown of your Technical & IT competencies, performance rankings, and learning priorities.")
    # Fetch recent technical assessments ordered by date desc
    if eval_mode and eval_store:
        history = eval_store.get("assessments", [])
    else:
        history = list(assessments_col.find({"student_id": student_id, "assessment_type": {"$ne": "domain"}}).sort("created_at", -1).limit(5))

    if not history:
        st.info("ℹ️ No assessments found for this student. Please complete a Skill Assessment first.")
        if st.button("Take Skill Assessment"):
            st.session_state.current_page = "Skill Assessment"
            st.rerun()
        return

    latest = history[0]
    scores = latest.get("topic_scores", {})
    metrics = calculate_assessment_metrics(scores)

    # Top highlight cards
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Top Subject", f"{metrics['highest_topic']}", f"{metrics['highest_score']}%")
    c2.metric("Critical Area", f"{metrics['lowest_topic']}", f"{metrics['lowest_score']}%", delta_color="inverse")
    c3.metric("Strong Topics", len(metrics["strong_topics"]))
    c4.metric("Weak Topics", len(metrics["weak_topics"]), delta_color="inverse")

    st.divider()

    # Topic Rankings Table
    st.subheader("🏆 Technical Competency Rankings")
    df_ranks = pd.DataFrame(metrics["rankings"])
    df_ranks.columns = ["Rank", "Topic", "Score (%)", "Classification"]
    
    # Styled badges
    def format_cat(val):
        if val == "Strong":
            return "🟢 Strong"
        elif val == "Moderate":
            return "🟡 Moderate"
        return "🔴 Weak (Priority)"
    
    df_ranks["Classification"] = df_ranks["Classification"].apply(format_cat)
    st.dataframe(df_ranks, use_container_width=True, hide_index=True)

    st.divider()

    # Immediate Improvement Needed
    st.subheader("⚠️ Topics Requiring Immediate Improvement")
    weak = metrics["weak_topics"]
    if weak:
        st.error(f"The following {len(weak)} topics scored below 50% and are primary blockers for technical interviews:")
        for w in weak:
            score_val = scores.get(w, 0)
            col_a, col_b = st.columns([3, 1])
            col_a.markdown(f"- **{w}** (Score: `{score_val}%`)")
            col_b.caption("Priority: High")
    else:
        st.success("🎉 Excellent! None of your evaluated technical topics scored below the 50% threshold.")

    # Historical Comparison (if more than 1 assessment exists)
    st.divider()
    st.subheader("📈 Assessment Comparison (Current vs. Previous)")
    if len(history) > 1:
        prev = history[1]
        prev_scores = prev.get("topic_scores", {})
        
        comp_data = []
        for t in scores.keys():
            curr_s = scores.get(t, 0)
            prev_s = prev_scores.get(t, 0)
            diff = curr_s - prev_s
            comp_data.append({
                "Topic": t,
                "Previous Score": f"{prev_s}%",
                "Latest Score": f"{curr_s}%",
                "Change": f"{'+' if diff > 0 else ''}{diff}%",
                "Progress": "🟢 Improved" if diff > 0 else ("🔴 Dropped" if diff < 0 else "⚪ Unchanged")
            })
        df_comp = pd.DataFrame(comp_data)
        st.dataframe(df_comp, use_container_width=True, hide_index=True)
    else:
        st.info("Complete another assessment in the future to view topic-by-topic progress and delta comparisons over time.")

    # Actionable Recommendations
    st.divider()
    st.subheader("💡 Strategic Recommendations")
    target_role = current_student.get("target_role", "Software Engineer")
    st.write(f"Tailored specifically for your target role as **{target_role}**:")

    recs = []
    if scores.get("Data Structures and Algorithms", 0) < 70:
        recs.append("🧠 **DSA Reinforcement:** Allocate 45 minutes daily to LeetCode Easy/Medium problems (Two Pointers, Sliding Window, Trees).")
    if scores.get("SQL and MongoDB", 0) < 70 or scores.get("Database Management Systems", 0) < 70:
        recs.append("🗄️ **Database Practice:** Practice complex SQL joins, aggregation pipelines in MongoDB, and indexing strategies.")
    if scores.get("Operating Systems", 0) < 60 or scores.get("Computer Networks", 0) < 60:
        recs.append("💻 **Core CS Fundamentals:** Review OS concurrency (deadlocks, threads) and Network protocols (TCP vs UDP, TLS handshake).")
    if scores.get("Machine Learning", 0) < 70 and target_role in ("Data Scientist", "Machine Learning Engineer"):
        recs.append("🤖 **ML Foundations:** Study bias-variance tradeoff, decision tree pruning, and loss functions.")
    if not recs:
        recs.append("🚀 **Mock Interviews:** Your baseline scores are strong across all evaluated categories! Focus on full-length timed mock technical interviews.")

    for r in recs:
        st.markdown(r)

    # ----------------- REAL MONGODB QUESTION PRACTICE PERFORMANCE -----------------
    from database.question_service import get_student_practice_analytics
    p_analytics = (
        eval_store.get("practice_analytics", {})
        if eval_mode and eval_store
        else get_student_practice_analytics(student_id)
    )
    if p_analytics.get("total_sessions", 0) > 0:
        st.divider()
        st.subheader("🎯 Real MongoDB Question Practice Performance")
        st.caption("Cross-referencing your hands-on practice session results with your skill assessment:")

        cp1, cp2, cp3 = st.columns(3)
        cp1.metric("Practice Sessions Completed", p_analytics["total_sessions"])
        cp2.metric("Questions Attempted", p_analytics["total_questions"])
        cp3.metric("Practice Accuracy", f"{p_analytics['overall_accuracy']}%")

        if p_analytics.get("weak_practice_topics"):
            st.error(f"⚠️ **Topics Flagged as Weak in Practice Tests (<50%):** {', '.join(p_analytics['weak_practice_topics'])}")
        if p_analytics.get("strong_practice_topics"):
            st.success(f"🟢 **Topics Demonstrated as Strong in Practice (>=75%):** {', '.join(p_analytics['strong_practice_topics'])}")


