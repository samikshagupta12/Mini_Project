"""
modules/pyq_practice.py
-----------------------
Student-facing Original Previous Year Questions (PYQs) practice interface.
Strictly separates ORIGINAL PYQ items (`pyq_questions`) and official
VERIFIED ANSWER keys from practice/AI questions, preserves MCQ / MSQ / NAT /
Descriptive / Essay / Case Study formats, supports Real MongoDB bookmarks,
and enforces Testbook-style answer hiding until submission.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

import streamlit as st

from services.mock_test_engine import compute_timer_status, format_countdown
from services.pyq_service import (
    get_pyq_filter_options,
    get_student_pyq_bookmarks,
    grade_pyq_attempt,
    query_pyqs,
    toggle_pyq_bookmark,
)
from utils.session_manager import (
    get_active_career_field,
    get_current_student,
    is_evaluator_mode,
    reset_pyq_session_state,
)


def _reset_pyq_session_state(reset_filters: bool = False) -> None:
    reset_pyq_session_state(reset_filters=reset_filters)


def render_pyq_practice_page() -> None:
    st.title("📜 Previous Year Questions (Original Exam Papers)")
    st.caption(
        "Attempt authentic, unedited Original Previous Year Questions paired with "
        "official examination answer keys where available."
    )

    student = get_current_student()
    if not student:
        _reset_pyq_session_state(reset_filters=True)
        st.session_state.pop("pyq_scope_owner", None)
        st.warning("⚠️ Please sign in to practice Previous Year Questions.")
        return

    active_cat, active_field = get_active_career_field()
    if not active_cat or not active_field:
        _reset_pyq_session_state(reset_filters=True)
        st.session_state.pop("pyq_scope_owner", None)
        st.info("📌 Please select your target career field on the Home screen before accessing field-specific PYQs.")
        if st.button("🧭 Choose Interview Field", type="primary"):
            st.session_state.show_field_selector = True
            st.session_state.current_page = "Home"
            st.rerun()
        return

    eval_mode = is_evaluator_mode()
    student_id = str(student.get("_id") or "evaluator")
    current_scope = (student_id, active_cat, active_field)

    # Strict cross-user & cross-field isolation guard
    if st.session_state.get("pyq_scope_owner") != current_scope:
        _reset_pyq_session_state(reset_filters=True)
        st.session_state["pyq_scope_owner"] = current_scope

    hdr_l, hdr_r = st.columns([4, 1])
    with hdr_l:
        st.markdown(f"**Active Career Field:** `{active_field}` &nbsp;|&nbsp; **Category:** `{active_cat}`")
    with hdr_r:
        if st.button("🔄 Change Field", key="pyq_change_field_btn", use_container_width=True):
            _reset_pyq_session_state(reset_filters=True)
            st.session_state.show_field_selector = True
            st.session_state.current_page = "Home"
            st.rerun()

    # =========================================================================
    # ACTIVE PYQ TEST / PRACTICE SESSION
    # =========================================================================
    active_pyqs: List[Dict[str, Any]] = st.session_state.get("pyq_active_list") or []
    submitted = bool(st.session_state.get("pyq_submitted", False))

    if active_pyqs and not submitted:
        answers: Dict[str, Any] = st.session_state.setdefault("pyq_user_answers", {})
        cur_idx = int(st.session_state.get("pyq_current_idx", 0))
        if cur_idx < 0 or cur_idx >= len(active_pyqs):
            cur_idx = 0
            st.session_state["pyq_current_idx"] = 0

        timer_mode = bool(st.session_state.get("pyq_timer_mode", False))

        # Top header bar + countdown timer in Timed Mode
        top_l, top_r = st.columns([3, 2])
        with top_l:
            attempted_cnt = sum(
                1
                for q in active_pyqs
                if (
                    bool(answers.get(str(q["question_id"])))
                    if not isinstance(answers.get(str(q["question_id"])), list)
                    else len(answers.get(str(q["question_id"]))) > 0
                )
            )
            st.markdown(
                f"### 📝 PYQ Session ({cur_idx + 1} / {len(active_pyqs)}) &nbsp;|&nbsp; "
                f"Attempted: **{attempted_cnt}/{len(active_pyqs)}**"
            )
        with top_r:
            if timer_mode:
                @st.fragment(run_every=1)
                def _render_pyq_timer():
                    t_stat = compute_timer_status(
                        st.session_state["pyq_start_time"],
                        st.session_state["pyq_end_time"],
                        st.session_state["pyq_duration_sec"],
                    )
                    rem = int(t_stat["remaining_seconds"])
                    clock = format_countdown(rem)
                    if t_stat["is_expired"]:
                        st.error("⏰ Time Expired — Submitting automatically...")
                        st.session_state["pyq_result"] = grade_pyq_attempt(active_pyqs, answers)
                        st.session_state["pyq_submitted"] = True
                        st.rerun()
                    elif rem <= 60:
                        st.error(f"🚨 Time Left: **{clock}** (< 1 min)")
                    elif rem <= 300:
                        st.warning(f"⚠️ Time Left: **{clock}** (< 5 min)")
                    else:
                        st.info(f"⏱️ Time Left: **{clock}**")

                _render_pyq_timer()

        # Question palette navigator
        nav_cols = st.columns(min(10, len(active_pyqs)))
        for idx, q_item in enumerate(active_pyqs[:10]):
            qid_n = str(q_item["question_id"])
            val_n = answers.get(qid_n)
            has_ans = bool(val_n) if not isinstance(val_n, list) else len(val_n) > 0
            label_n = f"{'✓' if has_ans else ''} Q{idx + 1}"
            if nav_cols[idx].button(
                label_n,
                key=f"pyq_nav_{idx}",
                type="primary" if idx == cur_idx else "secondary",
                use_container_width=True,
            ):
                st.session_state["pyq_current_idx"] = idx
                st.rerun()

        if len(active_pyqs) > 10:
            sel_idx = st.selectbox(
                "Jump to Question",
                list(range(len(active_pyqs))),
                index=cur_idx,
                format_func=lambda i: f"Question {i + 1} ({active_pyqs[i].get('question_number')})",
                key="pyq_jump_select",
            )
            if sel_idx != cur_idx:
                st.session_state["pyq_current_idx"] = sel_idx
                st.rerun()

        q = active_pyqs[cur_idx]
        qid = str(q["question_id"])
        fmt = str(q.get("question_format") or "MCQ").upper()
        bookmarks = [] if eval_mode else get_student_pyq_bookmarks(student_id)
        is_bm = qid in bookmarks

        with st.container(border=True):
            b1, b2 = st.columns([4, 1])
            with b1:
                is_verified_pyq = bool(q.get("verified")) or bool(q.get("exam_name") and q.get("exam_year") and q.get("source_pdf_url"))
                pyq_badge = "🏷️ ORIGINAL PYQ (Verified Source)" if is_verified_pyq else "📄 Practice Paper Item"
                st.markdown(
                    f"**{pyq_badge}** &nbsp;|&nbsp; **{q.get('exam_name')} ({q.get('exam_year')})** "
                    f"&nbsp;|&nbsp; {q.get('question_number')} &nbsp;|&nbsp; Format: `{fmt}` "
                    f"&nbsp;|&nbsp; Marks: `{q.get('marks', 1)}`"
                )
            with b2:
                if not eval_mode:
                    bm_lbl = "★ Bookmarked" if is_bm else "☆ Bookmark"
                    if st.button(bm_lbl, key=f"bm_btn_{qid}", use_container_width=True):
                        toggle_pyq_bookmark(student_id, qid)
                        st.rerun()

            if q.get("passage_or_case"):
                st.info(q["passage_or_case"])

            st.markdown(f"#### Q{cur_idx + 1}. {q.get('question_text')}")

            # Strict format preservation (never force MSQ/NAT/Descriptive into 4-option MCQs)
            if fmt == "MCQ" and isinstance(q.get("options"), dict):
                opt_keys = list(q["options"].keys())
                prev_val = answers.get(qid)
                idx_opt = opt_keys.index(prev_val) if prev_val in opt_keys else None
                chosen = st.radio(
                    "Select Option",
                    opt_keys,
                    index=idx_opt,
                    format_func=lambda k: f"({k}) {q['options'][k]}",
                    key=f"pyq_in_mcq_{qid}",
                )
                if chosen is not None:
                    answers[qid] = chosen
            elif fmt == "MSQ" and isinstance(q.get("options"), dict):
                st.caption("Multiple Select Question (MSQ): select all applicable options.")
                opt_keys = list(q["options"].keys())
                prev_list = answers.get(qid) if isinstance(answers.get(qid), list) else []
                chosen_list = st.multiselect(
                    "Select Options",
                    opt_keys,
                    default=[x for x in prev_list if x in opt_keys],
                    format_func=lambda k: f"({k}) {q['options'][k]}",
                    key=f"pyq_in_msq_{qid}",
                )
                answers[qid] = chosen_list
            elif fmt == "NAT":
                st.caption("Numerical Answer Type (NAT): enter exact numerical value.")
                nat_val = st.text_input(
                    "Numerical Answer",
                    value=str(answers.get(qid) or ""),
                    key=f"pyq_in_nat_{qid}",
                    placeholder="Enter number (e.g. 21 or 3.14)",
                )
                answers[qid] = nat_val.strip()
            else:
                st.caption("Descriptive / Subjective Original Question — write your structured response below.")
                desc_val = st.text_area(
                    "Your Written Response",
                    value=str(answers.get(qid) or ""),
                    height=180,
                    key=f"pyq_in_desc_{qid}",
                    placeholder="Write your full structured answer here...",
                )
                answers[qid] = desc_val

        # Controls row
        c_prev, c_next, c_sub, c_exit = st.columns(4)
        with c_prev:
            if st.button("⬅️ Previous", disabled=(cur_idx == 0), use_container_width=True):
                st.session_state["pyq_current_idx"] = cur_idx - 1
                st.rerun()
        with c_next:
            if st.button("Next ➡️", disabled=(cur_idx >= len(active_pyqs) - 1), use_container_width=True):
                st.session_state["pyq_current_idx"] = cur_idx + 1
                st.rerun()
        with c_sub:
            if st.button("✅ Submit PYQ Paper", type="primary", use_container_width=True):
                st.session_state["pyq_confirm_submit"] = True
        with c_exit:
            if st.button("❌ Exit Session", use_container_width=True):
                _reset_pyq_session_state()
                st.rerun()

        if st.session_state.get("pyq_confirm_submit"):
            st.warning("Are you sure you want to submit this PYQ paper and view official keys?")
            cf1, cf2 = st.columns(2)
            if cf1.button("Confirm Submission", type="primary", use_container_width=True):
                st.session_state["pyq_result"] = grade_pyq_attempt(active_pyqs, answers)
                st.session_state["pyq_submitted"] = True
                st.session_state.pop("pyq_confirm_submit", None)
                st.rerun()
            if cf2.button("Continue Practicing", use_container_width=True):
                st.session_state.pop("pyq_confirm_submit", None)
                st.rerun()
        return

    # =========================================================================
    # POST-SUBMISSION RESULT & OFFICIAL KEY REVIEW
    # =========================================================================
    if active_pyqs and submitted:
        res = st.session_state.get("pyq_result") or {}
        st.success("✅ **PYQ Session Submitted — Official Answer Key Review Unlocked**")

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Total PYQs", res.get("total_questions", 0))
        m2.metric("Objective Score", f"{res.get('earned_objective_marks', 0):.1f} / {res.get('total_objective_marks', 0):.1f}")
        m3.metric("Objective Accuracy", f"{res.get('percentage', 0)}%")
        m4.metric("Descriptive Written", res.get("subjective_written", 0))

        detail_map = {d["question_id"]: d for d in res.get("details", [])}
        st.divider()
        st.subheader("📋 Question-by-Question Official Key Review")

        for idx, q in enumerate(active_pyqs, start=1):
            qid = str(q["question_id"])
            row = detail_map.get(qid, {})
            status_badge = (
                "📝 Self-Review" if row.get("requires_self_review")
                else ("✅ Correct" if row.get("is_correct") else "❌ Incorrect / Unattempted")
            )
            with st.expander(
                f"Q{idx}. [{q.get('exam_name')} {q.get('exam_year')} • {q.get('question_number')}] — {status_badge}",
                expanded=(idx <= 3),
            ):
                st.markdown(f"**🏷️ {'ORIGINAL PYQ' if (q.get('verified') or q.get('source_pdf_url')) else 'EXAM ITEM'}:** {q.get('question_text')}")
                if isinstance(q.get("options"), dict):
                    for k, v in q["options"].items():
                        st.write(f"({k}) {v}")
                st.write(f"**Your Answer:** `{row.get('user_answer', 'Not Attempted')}`")
                if q.get("official_answer"):
                    st.success(f"**VERIFIED ANSWER (Official Key):** `{q.get('official_answer')}`")
                else:
                    st.info("Official key not attached for this paper — self-evaluate using standard reference.")
                if q.get("ai_explanation"):
                    st.info(f"**AI EXPLANATION (Generated Study Reference):** {q['ai_explanation']}")
                if q.get("source_pdf_url"):
                    st.caption(f"Source: {q.get('source_name')} | Paper URL: {q.get('source_pdf_url')}")

        if st.button("🔄 Configure New PYQ Paper", type="primary", use_container_width=True):
            _reset_pyq_session_state()
            st.rerun()
        return

    # =========================================================================
    # PYQ CONFIGURATION SCREEN (STRICTLY SCOPED TO ACTIVE CAREER CATEGORY / FIELD)
    # =========================================================================
    scope_specific_field = active_field if active_cat == "Engineering" else None
    exam_opts = get_pyq_filter_options(
        field_category=active_cat,
        specific_field=scope_specific_field,
    )
    if not exam_opts.get("exams"):
        st.info(
            f"No Original Previous Year Questions are currently available for **{active_field}** ({active_cat}) in the Question Bank. "
            "Questions from unrelated domains are intentionally hidden to keep your preparation strictly aligned with your chosen field.\n\n"
            "You can still practice curated domain questions for your selected field in **Practice Questions**."
        )
        if st.button(f"🎯 Practice {active_field} Questions", key="pyq_empty_go_practice", type="primary"):
            st.session_state.current_page = "Practice Questions"
            st.rerun()
        return

    valid_exams = ["All"] + exam_opts["exams"]
    if st.session_state.get("pyq_f_exam") not in valid_exams:
        st.session_state["pyq_f_exam"] = "All"

    with st.container(border=True):
        st.subheader(f"🎯 Filter {active_field} Previous Year Questions")
        c1, c2 = st.columns(2)
        with c1:
            sel_exam = st.selectbox("Examination", valid_exams, key="pyq_f_exam")
            if st.session_state.get("pyq_last_exam") != sel_exam:
                st.session_state["pyq_f_year"] = "All"
                st.session_state["pyq_f_subj"] = "All"
                st.session_state["pyq_f_fmt"] = "All"
                st.session_state["pyq_last_exam"] = sel_exam

            opts = get_pyq_filter_options(
                field_category=active_cat,
                specific_field=scope_specific_field,
                exam_name=sel_exam,
            )
            valid_subjs = ["All"] + opts["subjects"]
            if st.session_state.get("pyq_f_subj") not in valid_subjs:
                st.session_state["pyq_f_subj"] = "All"
            sel_subj = st.selectbox("Subject", valid_subjs, key="pyq_f_subj")
        with c2:
            valid_years = ["All"] + [str(y) for y in opts["years"]]
            if st.session_state.get("pyq_f_year") not in valid_years:
                st.session_state["pyq_f_year"] = "All"
            sel_year_lbl = st.selectbox("Year", valid_years, key="pyq_f_year")

            valid_fmts = ["All"] + opts["formats"]
            if st.session_state.get("pyq_f_fmt") not in valid_fmts:
                st.session_state["pyq_f_fmt"] = "All"
            sel_fmt = st.selectbox("Question Format", valid_fmts, key="pyq_f_fmt")

        with st.expander("⚙️ Session Options (Question Count, Timer & Bookmarks)", expanded=False):
            o1, o2 = st.columns(2)
            with o1:
                q_count = st.number_input("Number of Questions", min_value=1, max_value=30, value=10, step=1, key="pyq_f_cnt")
            with o2:
                practice_mode = st.selectbox(
                    "Practice Mode",
                    ["Standard PYQ Practice", "Timed Mock Exam Mode", "Random Shuffle"],
                    key="pyq_f_mode",
                )
            only_bm = False
            if not eval_mode:
                only_bm = st.checkbox("⭐ Only Show My Bookmarked PYQs", value=False, key="pyq_only_bm")

        parsed_year = int(sel_year_lbl) if sel_year_lbl != "All" else None
        preview_list = query_pyqs(
            field_category=active_cat,
            specific_field=scope_specific_field,
            exam_name=sel_exam,
            exam_year=parsed_year,
            subject=sel_subj,
            question_format=sel_fmt,
            limit=500 if only_bm else int(q_count),
            shuffle=(practice_mode == "Random Shuffle"),
        )
        if only_bm:
            bm_ids = set(get_student_pyq_bookmarks(student_id))
            preview_list = [q for q in preview_list if str(q.get("question_id")) in bm_ids][: int(q_count)]

        st.info(f"📚 **Available Matching Original PYQs ({active_field}):** `{len(preview_list)}` ready")

        if st.button("🚀 Start PYQ Session", type="primary", use_container_width=True, disabled=(len(preview_list) == 0)):
            now = datetime.now(timezone.utc)
            dur_secs = max(300, len(preview_list) * 120)
            st.session_state["pyq_scope_owner"] = current_scope
            st.session_state["pyq_active_list"] = preview_list
            st.session_state["pyq_user_answers"] = {}
            st.session_state["pyq_current_idx"] = 0
            st.session_state["pyq_submitted"] = False
            st.session_state["pyq_timer_mode"] = (practice_mode == "Timed Mock Exam Mode")
            st.session_state["pyq_start_time"] = now
            st.session_state["pyq_duration_sec"] = dur_secs
            st.session_state["pyq_end_time"] = now + timedelta(seconds=dur_secs)
            st.rerun()
