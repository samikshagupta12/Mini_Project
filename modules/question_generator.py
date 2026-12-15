"""
Interactive Multi-Domain Interview Question Bank & Practice Dashboard.
Powered directly by Real MongoDB (interview_questions and practice_sessions collections).
Features:
- Career-category, specific-field, subject, topic, difficulty, and question-type filtering
- Only displays subjects and question types relevant to the student's selected career field
- Interactive practice test runner (MCQs, technical, coding, situational, HR, personality, current affairs)
- Expected answers, sample responses, explanations, and mistake review
- Retake all or missed questions
- Field-scoped practice history & topic mastery persisted in Real MongoDB
"""
import time
import streamlit as st
import pandas as pd

from database.taxonomy import (
    DIFFICULTY_LEVELS,
    get_all_categories,
    get_fields_for_category,
    get_subjects_for_field,
    get_topics_for_field_subject,
    get_question_types_for_category,
)
from database.collections import get_questions_collection
from database.question_service import (
    retrieve_questions,
    count_matching_questions,
    record_practice_session,
    get_student_practice_history,
    get_student_practice_analytics,
    get_student_all_fields_summary,
)
from services.question_retrieval_service import (
    resolve_query_scope,
    retrieve_with_online_fallback,
)
from services.mock_test_engine import (
    abandon_mock_test_attempt,
    compute_timer_status,
    finalize_and_grade_mock_test,
    format_countdown,
    get_active_unsubmitted_attempt,
    is_question_attempted,
    start_mock_test_attempt,
    sync_mock_test_progress,
)
from utils.session_manager import (
    get_current_student,
    get_active_career_field,
    is_evaluator_mode,
    get_evaluator_store,
)


def _set_mock_attempt_query_param(attempt_id: str):
    """Stores active attempt_id in URL query params so browser refreshes restore the same timed test."""
    try:
        st.query_params["mock_attempt_id"] = attempt_id
    except Exception:
        pass


def _clear_mock_attempt_query_param():
    """Removes mock_attempt_id from URL query params after submission or test exit."""
    try:
        if "mock_attempt_id" in st.query_params:
            del st.query_params["mock_attempt_id"]
    except Exception:
        pass


def _submit_mock_test_once(submission_mode: str, current_student: dict):
    """Grades the active test idempotently via server-side MongoDB clock and reveals the result dashboard."""
    test_data = st.session_state.get("active_practice_test")
    if not test_data:
        return
    eval_mode = is_evaluator_mode()
    eval_store = get_evaluator_store() if eval_mode else None
    result_summary = finalize_and_grade_mock_test(
        attempt_doc=test_data,
        user_answers=st.session_state.get("practice_user_answers", {}),
        submission_mode=submission_mode,
        current_student=current_student,
        is_evaluator=eval_mode,
        eval_store=eval_store,
    )
    st.session_state.practice_test_submitted = True
    st.session_state.practice_test_results = result_summary
    st.session_state.show_submit_confirm = False
    _clear_mock_attempt_query_param()


def _abandon_active_test_cleanly(test_data: dict, current_student: dict):
    """Stops timer, discards incomplete attempt in MongoDB, and clears temporary test session state."""
    attempt_id = (test_data or {}).get("attempt_id", "")
    if isinstance(test_data, dict):
        test_data["is_abandoned"] = True
    abandon_mock_test_attempt(
        attempt_id,
        student_id=(current_student or {}).get("_id"),
        is_evaluator=is_evaluator_mode(),
    )
    if attempt_id:
        prefix_opt = f"tb_opt_{attempt_id}_"
        prefix_txt = f"tb_txt_{attempt_id}_"
        for k in [k for k in list(st.session_state.keys()) if k.startswith(prefix_opt) or k.startswith(prefix_txt)]:
            del st.session_state[k]

    st.session_state.active_practice_test = None
    st.session_state.practice_user_answers = {}
    st.session_state.practice_marked_review = []
    st.session_state.practice_test_submitted = False
    st.session_state.practice_test_results = None
    st.session_state.current_question_idx = 0
    st.session_state.practice_start_time = None
    st.session_state.show_submit_confirm = False
    st.session_state.show_exit_confirm = False
    _clear_mock_attempt_query_param()


@st.dialog("Are you sure you want to exit without saving?")
def _confirm_exit_dialog(current_student: dict, test_data: dict):
    """Confirmation dialog before discarding an active mock test attempt."""
    st.warning(
        "Your current test progress and selected answers will be permanently discarded. "
        "This incomplete attempt will NOT be submitted or saved to your test history. This action cannot be undone."
    )
    c_cancel, c_exit = st.columns(2)
    with c_cancel:
        if st.button("Cancel", key="btn_cancel_exit_dialog", use_container_width=True):
            st.session_state.show_exit_confirm = False
            st.rerun(scope="app")
    with c_exit:
        if st.button("Exit Test", key="btn_confirm_exit_dialog", type="primary", use_container_width=True):
            _abandon_active_test_cleanly(test_data, current_student)
            st.rerun(scope="app")


@st.dialog("Confirm Test Submission")
def _confirm_submit_dialog(current_student: dict, test_data: dict, user_answers: dict):
    """Testbook-style confirmation modal before manual final submission."""
    questions = test_data.get("questions", [])
    total_q = len(questions)
    attempted_cnt = sum(1 for q in questions if is_question_attempted(user_answers.get(q["question_id"])))
    unattempted_cnt = total_q - attempted_cnt
    t_info = compute_timer_status(
        test_data["start_time"],
        test_data["end_time"],
        test_data["duration_seconds"],
    )

    st.markdown("Review your test status before final submission. **You cannot modify answers after submitting.**")
    m1, m2, m3 = st.columns(3)
    m1.metric("Attempted", f"{attempted_cnt} / {total_q}")
    m2.metric("Unattempted", unattempted_cnt)
    m3.metric("Remaining Time", t_info["formatted"])

    if unattempted_cnt > 0:
        st.warning(f"⚠️ You have **{unattempted_cnt}** unattempted question(s).")

    c_yes, c_no = st.columns(2)
    with c_yes:
        if st.button("✅ Confirm & Submit Test", type="primary", use_container_width=True):
            _submit_mock_test_once("manual", current_student)
            st.rerun(scope="app")
    with c_no:
        if st.button("↩️ Return to Test", use_container_width=True):
            st.session_state.show_submit_confirm = False
            st.rerun(scope="app")


def _resolve_field_query_scope(active_cat: str, active_field: str, sel_subjects, sel_topics, sel_difficulties, sel_types):
    """Delegates scope resolution to the intelligent retrieval service."""
    return resolve_query_scope(
        active_cat,
        active_field,
        sel_subjects,
        sel_topics if sel_topics else None,
        sel_difficulties,
        sel_types,
    )


def render_question_generator_page():
    st.title("🎯 Interview Question Bank & Practice Sandbox")

    current_student = get_current_student()
    if not current_student:
        st.warning("⚠️ Please sign in to record your practice test results and track your field-wise performance history.")
        if st.button("Go to Sign In / Register"):
            st.session_state.current_page = "Login / Register"
            st.rerun()
        return

    questions_col = get_questions_collection()
    if questions_col is None:
        st.error("Question Bank database is temporarily unavailable. Please try again later.")
        return

    active_cat, active_field = get_active_career_field()

    if not active_cat or not active_field:
        st.info("📌 Please select the interview field you are preparing for on the Home screen first.")
        if st.button("🧭 Choose Interview Preparation Field", type="primary"):
            st.session_state.show_field_selector = True
            st.session_state.current_page = "Home"
            st.rerun()
        return

    # Header showing selected field + Change Field button
    h1, h2 = st.columns([4, 1])
    with h1:
        st.markdown(
            f"Preparing for: **{active_field}** &nbsp;|&nbsp; Category: **{active_cat}** &nbsp;|&nbsp; "
            "Questions served dynamically from the **Question Bank**."
        )
    with h2:
        if st.button("🔄 Change Field", use_container_width=True):
            st.session_state.show_field_selector = True
            st.session_state.current_page = "Home"
            st.rerun()

    # Initialize session states
    for k, default in [
        ("active_practice_test", None),
        ("practice_user_answers", {}),
        ("practice_marked_review", []),
        ("practice_test_submitted", False),
        ("practice_test_results", None),
        ("practice_start_time", None),
        ("current_question_idx", 0),
        ("show_submit_confirm", False),
        ("show_exit_confirm", False),
    ]:
        if k not in st.session_state:
            st.session_state[k] = default

    # Restore ongoing unsubmitted mock test from database on browser refresh (prevents timer reset)
    if (
        st.session_state.active_practice_test is None
        and not st.session_state.practice_test_submitted
        and not is_evaluator_mode()
    ):
        try:
            q_attempt_id = st.query_params.get("mock_attempt_id")
        except Exception:
            q_attempt_id = None
        restored = get_active_unsubmitted_attempt(current_student.get("_id"), attempt_id=q_attempt_id)
        if restored:
            st.session_state.active_practice_test = restored
            st.session_state.practice_user_answers = dict(restored.get("user_answers") or {})
            st.session_state.practice_marked_review = list(restored.get("marked_for_review") or [])
            st.session_state.current_question_idx = int(restored.get("current_index", 0))
            _set_mock_attempt_query_param(restored["attempt_id"])

    view_mode = st.radio(
        "Workspace View",
        [f"📝 Practice {active_field} Questions", "📈 Practice History & Topic Mastery"],
        horizontal=True,
        key="practice_view_toggle"
    )

    # =========================================================================
    # VIEW 1: START OR RUN FIELD-SPECIFIC PRACTICE TEST
    # =========================================================================
    if view_mode.startswith("📝"):
        active_test = st.session_state.active_practice_test

        if active_test is None:
            st.subheader("⚙️ Practice Test Configuration")
            field_subjects = get_subjects_for_field(active_cat, active_field)
            relevant_qtypes = get_question_types_for_category(active_cat)

            # Check if navigated from Home Dashboard / Roadmap with a preselected subject
            pre_subj = st.session_state.get("preselected_practice_subject")
            default_subjs = [pre_subj] if (pre_subj and pre_subj in field_subjects) else ([field_subjects[0]] if field_subjects else [])

            c1, c2 = st.columns(2)
            with c1:
                sel_subjects = st.multiselect(
                    "Select Subject / Interview Area *",
                    field_subjects,
                    default=default_subjs,
                    help=f"Interview areas tailored specifically to {active_field}."
                )

                sel_difficulties = st.multiselect(
                    "Select Difficulty Level(s) *",
                    DIFFICULTY_LEVELS,
                    default=DIFFICULTY_LEVELS,
                    help="Select Beginner, Intermediate, Advanced, or multiple levels."
                )

            with c2:
                format_mode = st.radio(
                    "Question Format *",
                    ["Objective (MCQ)", "Subjective (Descriptive)", "All Formats"],
                    index=2,
                    horizontal=True,
                    help="Objective questions have 4 options (A-D); Subjective questions remain descriptive.",
                )

                q_count = st.select_slider(
                    "Number of Questions",
                    options=[1, 3, 5, 8, 10, 15],
                    value=5
                )

                dur_mode = st.selectbox(
                    "Test Time Duration",
                    [
                        "Auto (2 min per question)",
                        "Fast Pace (1 min per question)",
                        "10 Minutes",
                        "15 Minutes",
                        "30 Minutes",
                        "60 Minutes",
                    ],
                    index=0,
                    help="Countdown timer starts automatically when you launch the test.",
                )
                if dur_mode.startswith("Auto"):
                    duration_minutes = max(1, int(q_count) * 2)
                elif dur_mode.startswith("Fast"):
                    duration_minutes = max(1, int(q_count))
                else:
                    duration_minutes = int(dur_mode.split()[0])
                st.caption(f"⏱️ Allotted Mock Test Time: **{duration_minutes} min**")

            # Keep optional topic & fine-grained type filters cleanly collapsed for beginners
            available_topics = []
            for s in sel_subjects:
                available_topics.extend(get_topics_for_field_subject(active_field, s))
            available_topics = list(dict.fromkeys(available_topics))

            if format_mode == "Objective (MCQ)":
                default_types = ["Multiple Choice Questions (MCQ)"]
                type_pool = ["Multiple Choice Questions (MCQ)"]
            elif format_mode == "Subjective (Descriptive)":
                type_pool = ["Subjective"] + [qt for qt in relevant_qtypes if "mcq" not in qt.lower()]
                default_types = list(type_pool)
            else:
                type_pool = list(dict.fromkeys(["Subjective"] + relevant_qtypes))
                default_types = list(type_pool)

            with st.expander("🔧 Optional Topic & Advanced Filters", expanded=False):
                sel_topics = st.multiselect(
                    "Filter by Specific Topic(s) (Optional — leave empty for all topics)",
                    available_topics,
                    default=[],
                )
                if format_mode == "Objective (MCQ)":
                    sel_types = default_types
                    st.caption("Format locked to Objective 4-option MCQs.")
                else:
                    sel_types = st.multiselect(
                        "Refine Question Type(s) (Optional)",
                        type_pool,
                        default=default_types,
                        help=f"Question formats relevant to {active_cat}.",
                    )

            # Real-time count directly from the Question Bank
            matching_count = 0
            query_cat, query_field = active_cat, active_field
            if sel_subjects and sel_difficulties and sel_types:
                query_cat, query_field, matching_count = _resolve_field_query_scope(
                    active_cat, active_field, sel_subjects, sel_topics, sel_difficulties, sel_types
                )

            with st.container(border=True):
                rs1, rs2 = st.columns([3, 2])
                with rs1:
                    st.markdown("##### 📚 Question Bank Availability")
                    st.write(f"**Matching Available Questions for {active_field}:** `{matching_count}`")
                    if matching_count == 0 and sel_subjects and sel_difficulties and sel_types:
                        st.caption("No saved questions matched those exact filters yet — starting the test will search configured online sources automatically.")
                with rs2:
                    start_btn = st.button("🚀 Start Mock Test", use_container_width=True, type="primary")

            if start_btn:
                if not sel_subjects:
                    st.error("Please select at least one Subject / Interview Area.")
                elif not sel_difficulties:
                    st.error("Please select at least one Difficulty tier.")
                elif not sel_types:
                    st.error("Please select at least one Question Type.")
                else:
                    with st.spinner("Preparing mock test from Question Bank (fetching online only if needed)..."):
                        rep = retrieve_with_online_fallback(
                            field_category=active_cat,
                            specific_field=active_field,
                            subjects=sel_subjects,
                            topics=sel_topics if sel_topics else None,
                            difficulties=sel_difficulties,
                            question_types=sel_types,
                            requested_count=int(q_count),
                            shuffle=True,
                        )
                    fetched_qs = rep.get("questions", [])
                    query_cat = rep.get("query_category", query_cat)
                    query_field = rep.get("query_field", query_field)

                    if rep.get("online_triggered"):
                        st.info(
                            f"📥 **Question Sync Summary:** Existing: `{rep.get('db_count_before', 0)}` | "
                            f"Fetched: `{rep.get('online_fetched_raw', 0)}` | "
                            f"Newly Saved: `{rep.get('newly_stored_count', 0)}` | "
                            f"Duplicates Skipped: `{rep.get('duplicates_skipped_count', 0)}` | "
                            f"Rejected: `{rep.get('online_rejected_count', 0)}` | "
                            f"Total Available: `{rep.get('total_available_after', 0)}`"
                        )

                    if fetched_qs:
                        if len(fetched_qs) < q_count:
                            st.info(
                                f"ℹ️ Showing **{len(fetched_qs)}** available question(s) out of {q_count} requested "
                                f"({rep.get('status_message', 'limited matching questions available')})."
                            )
                        st.session_state.preselected_practice_subject = None
                        attempt_doc = start_mock_test_attempt(
                            student_doc=current_student,
                            field_category=active_cat,
                            specific_field=active_field,
                            query_category=query_cat,
                            query_field=query_field,
                            subjects=sel_subjects,
                            topics=sel_topics,
                            difficulties=sel_difficulties,
                            question_types=sel_types,
                            full_questions=fetched_qs,
                            duration_seconds=int(duration_minutes) * 60,
                            is_evaluator=is_evaluator_mode(),
                        )
                        st.session_state.active_practice_test = attempt_doc
                        st.session_state.practice_user_answers = {}
                        st.session_state.practice_marked_review = []
                        st.session_state.practice_test_submitted = False
                        st.session_state.practice_test_results = None
                        st.session_state.current_question_idx = 0
                        st.session_state.show_submit_confirm = False
                        st.session_state.practice_start_time = time.time()
                        if not is_evaluator_mode():
                            _set_mock_attempt_query_param(attempt_doc["attempt_id"])
                        st.rerun()
                    else:
                        st.warning(
                            f"No valid questions could be retrieved for **{active_field}** with those exact filters right now "
                            f"({rep.get('status_message', 'try broadening topics/difficulties')})."
                        )

        # ----------------- ACTIVE TESTBOOK-STYLE MOCK TEST & RESULT RUNNER -----------------
        else:
            test_data = st.session_state.active_practice_test
            questions = test_data.get("questions", [])
            is_submitted = st.session_state.practice_test_submitted
            attempt_id = test_data.get("attempt_id", "MOCK")

            # Enforce server-side timer expiration BEFORE rendering questions or answers
            if not is_submitted and test_data.get("start_time") and test_data.get("end_time"):
                t_check = compute_timer_status(
                    test_data["start_time"],
                    test_data["end_time"],
                    test_data["duration_seconds"],
                )
                if t_check["is_expired"]:
                    _submit_mock_test_once("auto_timeout", current_student)
                    st.rerun()

            if not is_submitted:
                total_q = len(questions)
                curr_idx = max(0, min(int(st.session_state.get("current_question_idx", 0)), max(0, total_q - 1)))
                st.session_state.current_question_idx = curr_idx
                user_answers = st.session_state.practice_user_answers

                marked_list = list(st.session_state.get("practice_marked_review") or [])
                marked_set = set(marked_list)
                attempted_cnt = sum(1 for q in questions if is_question_attempted(user_answers.get(q["question_id"])))
                unattempted_cnt = total_q - attempted_cnt
                marked_cnt = sum(1 for q in questions if q["question_id"] in marked_set)

                # TOP BAR: Mock Test Header (left) + Live Server-Synced Countdown Timer (right)
                top_left, top_right = st.columns([3, 2])
                with top_left:
                    st.subheader(f"📝 {test_data['specific_field']} — Online Mock Test")
                    st.caption(
                        f"Total Questions: **{total_q}** &nbsp;|&nbsp; Attempted: **{attempted_cnt}** "
                        f"&nbsp;|&nbsp; Unattempted: **{unattempted_cnt}** &nbsp;|&nbsp; Marked for Review: **{marked_cnt}**"
                    )

                with top_right:
                    @st.fragment(run_every=1)
                    def _live_countdown_timer():
                        live_test = st.session_state.get("active_practice_test")
                        if not live_test or live_test.get("is_abandoned"):
                            return
                        t_now = compute_timer_status(
                            test_data["start_time"],
                            test_data["end_time"],
                            test_data["duration_seconds"],
                        )
                        if t_now["is_expired"]:
                            _submit_mock_test_once("auto_timeout", current_student)
                            st.rerun(scope="app")
                            return

                        rem_fmt = t_now["formatted"]
                        if t_now["is_critical_1m"]:
                            st.markdown(
                                f"<div style='background:#7f1d1d;color:#fecaca;border:2px solid #ef4444;"
                                f"border-radius:10px;padding:10px 14px;text-align:right;font-weight:700;'>"
                                f"🔴 URGENT &nbsp;|&nbsp; Time Left: <span style='font-size:1.25rem;'>{rem_fmt}</span>"
                                f"</div>",
                                unsafe_allow_html=True,
                            )
                        elif t_now["is_warning_5m"]:
                            st.markdown(
                                f"<div style='background:#78350f;color:#fde68a;border:2px solid #f59e0b;"
                                f"border-radius:10px;padding:10px 14px;text-align:right;font-weight:700;'>"
                                f"⚠️ &lt;5 Min Left &nbsp;|&nbsp; Time Left: <span style='font-size:1.25rem;'>{rem_fmt}</span>"
                                f"</div>",
                                unsafe_allow_html=True,
                            )
                        else:
                            st.markdown(
                                f"<div style='background:rgba(30,41,59,0.85);color:#e2e8f0;border:1px solid #38bdf8;"
                                f"border-radius:10px;padding:10px 14px;text-align:right;font-weight:700;'>"
                                f"⏱️ Time Left: <span style='font-size:1.25rem;'>{rem_fmt}</span>"
                                f"</div>",
                                unsafe_allow_html=True,
                            )

                    _live_countdown_timer()

                st.divider()

                # MAIN EXAM DESK: Clean Question Card (Left) + Navigation Palette (Right)
                col_q, col_nav = st.columns([7, 3])

                with col_q:
                    q = questions[curr_idx]
                    qid = q["question_id"]
                    options = q.get("options") or []
                    is_ans_curr = is_question_attempted(user_answers.get(qid))

                    with st.container(border=True):
                        q_hdr1, q_hdr2 = st.columns([3, 1])
                        is_marked_curr = qid in marked_set
                        with q_hdr1:
                            st.markdown(f"**Question {curr_idx + 1} of {total_q}**")
                        with q_hdr2:
                            if is_marked_curr:
                                st.markdown(
                                    "<div style='text-align:right;font-weight:600;color:#a855f7;'>🟣 Marked for Review</div>",
                                    unsafe_allow_html=True,
                                )
                            else:
                                st.markdown(
                                    "<div style='text-align:right;font-weight:600;color:#2ecc71;'>🟢 Answered</div>"
                                    if is_ans_curr
                                    else "<div style='text-align:right;font-weight:600;color:#94a3b8;'>⚪ Unattempted</div>",
                                    unsafe_allow_html=True,
                                )

                        st.markdown(f"#### {q.get('question', '')}")

                        # Display ONLY options or response box — NEVER answers, explanations, or metadata
                        if options and len(options) > 0:
                            opt_key = f"tb_opt_{attempt_id}_{qid}"
                            saved_ans = user_answers.get(qid)
                            sel_idx = options.index(saved_ans) if saved_ans in options else None

                            def _on_opt_change(q_key=qid, w_key=opt_key):
                                val = st.session_state.get(w_key)
                                st.session_state.practice_user_answers[q_key] = val
                                sync_mock_test_progress(
                                    attempt_id,
                                    st.session_state.practice_user_answers,
                                    st.session_state.current_question_idx,
                                    is_evaluator=is_evaluator_mode(),
                                )

                            st.radio(
                                "Select an option:",
                                options,
                                index=sel_idx,
                                key=opt_key,
                                on_change=_on_opt_change,
                            )
                        else:
                            txt_key = f"tb_txt_{attempt_id}_{qid}"
                            saved_txt = user_answers.get(qid, "") or ""

                            def _on_txt_change(q_key=qid, w_key=txt_key):
                                val = st.session_state.get(w_key, "")
                                st.session_state.practice_user_answers[q_key] = val
                                sync_mock_test_progress(
                                    attempt_id,
                                    st.session_state.practice_user_answers,
                                    st.session_state.current_question_idx,
                                    is_evaluator=is_evaluator_mode(),
                                )

                            st.text_area(
                                "Your Response:",
                                value=saved_txt,
                                placeholder="Write your structured answer here...",
                                key=txt_key,
                                height=150,
                                on_change=_on_txt_change,
                            )

                    # Bottom Test Navigation Bar (with Mark for Review)
                    nb1, nb2, nb3, nb4, nb5 = st.columns(5)
                    with nb1:
                        if st.button("⬅️ Previous", use_container_width=True, disabled=(curr_idx == 0)):
                            st.session_state.current_question_idx = curr_idx - 1
                            sync_mock_test_progress(
                                attempt_id, user_answers, curr_idx - 1, is_evaluator=is_evaluator_mode(), marked_for_review=marked_list
                            )
                            st.rerun()
                    with nb2:
                        review_btn_lbl = "🔖 Unmark Review" if qid in marked_set else "🔖 Mark for Review"
                        if st.button(review_btn_lbl, key=f"btn_mark_rev_{curr_idx}", use_container_width=True):
                            updated_rev = list(st.session_state.get("practice_marked_review") or [])
                            if qid in updated_rev:
                                updated_rev.remove(qid)
                            else:
                                updated_rev.append(qid)
                            st.session_state.practice_marked_review = updated_rev
                            sync_mock_test_progress(
                                attempt_id, user_answers, curr_idx, is_evaluator=is_evaluator_mode(), marked_for_review=updated_rev
                            )
                            st.rerun()
                    with nb3:
                        if st.button("🧹 Clear", use_container_width=True):
                            user_answers.pop(qid, None)
                            for wk in (f"tb_opt_{attempt_id}_{qid}", f"tb_txt_{attempt_id}_{qid}"):
                                if wk in st.session_state:
                                    del st.session_state[wk]
                            sync_mock_test_progress(
                                attempt_id, user_answers, curr_idx, is_evaluator=is_evaluator_mode(), marked_for_review=marked_list
                            )
                            st.rerun()
                    with nb4:
                        if st.button("Next ➡️", use_container_width=True, disabled=(curr_idx >= total_q - 1)):
                            st.session_state.current_question_idx = curr_idx + 1
                            sync_mock_test_progress(
                                attempt_id, user_answers, curr_idx + 1, is_evaluator=is_evaluator_mode(), marked_for_review=marked_list
                            )
                            st.rerun()
                    with nb5:
                        if st.button("📤 Submit Test", key="btn_submit_bottom", type="primary", use_container_width=True):
                            st.session_state.show_exit_confirm = False
                            st.session_state.show_submit_confirm = True

                with col_nav:
                    with st.container(border=True):
                        st.markdown("##### 🧭 Question Palette")
                        pm1, pm2, pm3 = st.columns(3)
                        pm1.metric("Answered", attempted_cnt)
                        pm2.metric("Review", marked_cnt)
                        pm3.metric("Left", unattempted_cnt)
                        st.caption("🟢 Answered &nbsp;|&nbsp; 🟣 Review &nbsp;|&nbsp; ⚪ Unattempted")

                        # Responsive numbered question grid (4 per row)
                        per_row = 4
                        for row_start in range(0, total_q, per_row):
                            row_cols = st.columns(per_row)
                            for offset in range(per_row):
                                q_i = row_start + offset
                                if q_i >= total_q:
                                    break
                                q_obj = questions[q_i]
                                q_obj_id = q_obj["question_id"]
                                answered_flag = is_question_attempted(user_answers.get(q_obj_id))
                                marked_flag = q_obj_id in marked_set
                                icon = "🟣" if marked_flag else ("🟢" if answered_flag else "⚪")
                                with row_cols[offset]:
                                    if st.button(
                                        f"{icon} {q_i + 1}",
                                        key=f"pal_{attempt_id}_{q_i}",
                                        use_container_width=True,
                                        type="primary" if q_i == curr_idx else "secondary",
                                    ):
                                        st.session_state.current_question_idx = q_i
                                        sync_mock_test_progress(
                                            attempt_id, user_answers, q_i, is_evaluator=is_evaluator_mode(), marked_for_review=marked_list
                                        )
                                        st.rerun()

                        st.write("")
                        if st.button("📤 Submit Test", key="btn_submit_palette", type="primary", use_container_width=True):
                            st.session_state.show_exit_confirm = False
                            st.session_state.show_submit_confirm = True

                        if st.button("❌ Exit Without Saving", key="btn_exit_test", use_container_width=True):
                            st.session_state.show_submit_confirm = False
                            st.session_state.show_exit_confirm = True

                if st.session_state.get("show_exit_confirm", False):
                    _confirm_exit_dialog(current_student, test_data)
                elif st.session_state.get("show_submit_confirm", False):
                    _confirm_submit_dialog(current_student, test_data, user_answers)

            # ----------------- POST-SUBMISSION RESULT DASHBOARD & COMPLETE REVIEW -----------------
            else:
                res = st.session_state.practice_test_results
                st.subheader(f"📊 {test_data['specific_field']} Mock Test Result")

                if res.get("submission_mode") == "auto_timeout":
                    st.warning("⏰ **Time Expired:** Your mock test was automatically submitted when the countdown reached `00:00`.")
                else:
                    st.success("✅ **Test Submitted Successfully!** Review your performance summary and detailed solutions below.")

                # Time Metrics Row
                tm1, tm2, tm3, tm4 = st.columns(4)
                tm1.metric("Time Allotted", res.get("time_allotted_formatted", "00:00"))
                tm2.metric("Time Taken", res.get("time_taken_formatted", "00:00"))
                tm3.metric("Remaining Time", res.get("remaining_time_formatted", "00:00"))
                tm4.metric("Overall Performance", res.get("overall_performance", "N/A"))

                # Score Metrics Row
                sc1, sc2, sc3, sc4, sc5, sc6 = st.columns(6)
                sc1.metric("Total Questions", res.get("total", 0))
                sc2.metric("Attempted", res.get("attempted", 0))
                sc3.metric("Unattempted", res.get("unattempted", 0))
                sc4.metric("Correct", res.get("correct", 0))
                sc5.metric("Incorrect", res.get("incorrect", 0))
                sc6.metric("Marks / %", f"{res.get('earned_marks', 0)}/{res.get('max_marks', 0)} ({res.get('percentage', 0)}%)")

                st.divider()
                st.subheader("📖 Detailed Question-by-Question Review & Solutions")

                for item in res.get("results", []):
                    q_num = item.get("question_number", "")
                    status = item.get("status", "unattempted")
                    u_ans = item.get("user_answer")
                    c_ans = item.get("correct_answer", "")
                    s_ans = item.get("sample_answer", "")
                    exp = item.get("explanation", "")
                    is_ver = item.get("is_verified", True)

                    if status == "correct":
                        badge = "✅ Correct"
                    elif status == "incorrect":
                        badge = "❌ Incorrect"
                    elif status == "pending_review":
                        badge = "⏳ Answer Pending Verification"
                    else:
                        badge = "⚪ Unattempted"

                    with st.container(border=True):
                        st.markdown(f"**Question {q_num}** &nbsp;|&nbsp; `{badge}` &nbsp;|&nbsp; Marks: `{item.get('marks', 1)}`")
                        st.markdown(f"**{item.get('question', '')}**")

                        st.markdown(f"**Your Answer:** `{u_ans}`" if item.get("attempted") else "**Your Answer:** _Unattempted_")
                        if not is_ver or not c_ans:
                            st.info("⏳ Official answer for this question is currently pending verification.")
                        else:
                            if item.get("options"):
                                st.success(f"**Correct Answer:** `{c_ans}`")
                            else:
                                st.info(f"**Expected Answer / Key Points:**\n{c_ans}")
                                if s_ans and s_ans.strip() != c_ans.strip():
                                    st.success(f"**Sample Response:**\n{s_ans}")

                        with st.expander("💡 View Explanation & Solution", expanded=False):
                            if exp:
                                st.write(exp)
                            if item.get("sample_code"):
                                st.code(item.get("sample_code"))
                            if item.get("expected_output"):
                                st.caption(f"Expected Output: `{item.get('expected_output')}`")
                            if item.get("time_complexity") or item.get("space_complexity"):
                                st.caption(f"Time Complexity: {item.get('time_complexity', 'N/A')} | Space Complexity: {item.get('space_complexity', 'N/A')}")

                missed_qids = [r["question_id"] for r in res.get("results", []) if not r.get("is_correct")]
                all_qids = [r["question_id"] for r in res.get("results", [])]

                def _launch_retake(target_qids: list):
                    eval_mode = is_evaluator_mode()
                    if eval_mode and isinstance(test_data.get("_eval_full_questions"), dict):
                        retake_docs = [test_data["_eval_full_questions"][qid] for qid in target_qids if qid in test_data["_eval_full_questions"]]
                    else:
                        retake_docs = list(questions_col.find({"question_id": {"$in": target_qids}})) if target_qids else []
                    if not retake_docs:
                        return
                    new_attempt = start_mock_test_attempt(
                        student_doc=current_student,
                        field_category=test_data["field_category"],
                        specific_field=test_data["specific_field"],
                        query_category=test_data.get("query_category"),
                        query_field=test_data.get("query_field"),
                        subjects=test_data["subjects"],
                        topics=test_data["topics"],
                        difficulties=test_data["difficulties"],
                        question_types=test_data["question_types"],
                        full_questions=retake_docs,
                        duration_seconds=max(60, len(retake_docs) * 120),
                        is_evaluator=eval_mode,
                    )
                    st.session_state.active_practice_test = new_attempt
                    st.session_state.practice_user_answers = {}
                    st.session_state.practice_test_submitted = False
                    st.session_state.practice_test_results = None
                    st.session_state.current_question_idx = 0
                    st.session_state.show_submit_confirm = False
                    if not eval_mode:
                        _set_mock_attempt_query_param(new_attempt["attempt_id"])
                    st.rerun()

                st.divider()
                r_c1, r_c2, r_c3 = st.columns(3)
                with r_c1:
                    if st.button("🔄 Retake All Questions", use_container_width=True):
                        _launch_retake(all_qids)
                with r_c2:
                    if missed_qids and st.button("🎯 Retake Incorrect / Unattempted", use_container_width=True):
                        _launch_retake(missed_qids)
                with r_c3:
                    if st.button("✨ Configure New Mock Test", use_container_width=True):
                        st.session_state.active_practice_test = None
                        st.session_state.practice_user_answers = {}
                        st.session_state.practice_test_submitted = False
                        st.session_state.practice_test_results = None
                        st.session_state.current_question_idx = 0
                        st.session_state.show_submit_confirm = False
                        _clear_mock_attempt_query_param()
                        st.rerun()

    # =========================================================================
    # VIEW 2: STUDENT PRACTICE HISTORY & TOPIC MASTERY
    # =========================================================================
    else:
        st.subheader("📈 Practice History & Topic Mastery")

        scope = st.radio(
            "History Scope",
            [f"Active Field: {active_field}", "All Practiced Career Fields"],
            horizontal=True,
            key="history_scope_toggle"
        )
        filter_field = active_field if scope.startswith("Active") else None

        if is_evaluator_mode():
            eval_store = get_evaluator_store() or {}
            analytics = eval_store.get("practice_analytics", {"total_sessions": 0, "total_questions": 0, "total_correct": 0, "overall_accuracy": 0.0, "topic_performance": {}})
        else:
            analytics = get_student_practice_analytics(current_student.get("_id"), specific_field=filter_field)

        ph1, ph2, ph3, ph4 = st.columns(4)
        ph1.metric("Practice Sessions", analytics["total_sessions"])
        ph2.metric("Questions Attempted", analytics["total_questions"])
        ph3.metric("Strong / Correct", analytics["total_correct"])
        ph4.metric("Overall Accuracy", f"{analytics['overall_accuracy']}%")

        # Multi-field progress breakdown when viewing all fields
        if not filter_field:
            all_fields_summary = get_student_all_fields_summary(current_student.get("_id"))
            if all_fields_summary:
                st.divider()
                st.subheader("🧭 Progress Across All Switched Interview Fields")
                st.dataframe(pd.DataFrame([
                    {
                        "Category": row["field_category"],
                        "Career Field": row["specific_field"],
                        "Sessions": row["sessions"],
                        "Questions": row["total_questions"],
                        "Accuracy": f"{row['accuracy']}%",
                    }
                    for row in all_fields_summary
                ]), use_container_width=True, hide_index=True)

        st.divider()

        st.subheader("🧠 Topic-Wise Mastery Breakdown")
        topic_perf = analytics.get("topic_performance", {})
        if topic_perf:
            df_topics = pd.DataFrame([
                {
                    "Topic": k,
                    "Questions": v["total"],
                    "Correct / Complete": v["correct"],
                    "Accuracy (%)": f"{v['accuracy']}%",
                    "Status": "🟢 Strong" if v["accuracy"] >= 75 else ("🟡 Moderate" if v["accuracy"] >= 50 else "🔴 Weak (Priority)")
                }
                for k, v in topic_perf.items()
            ])
            st.dataframe(df_topics, use_container_width=True, hide_index=True)
        else:
            st.info(f"No practice attempts recorded yet for {filter_field or 'any field'}. Start a practice session to track topic mastery!")

        st.divider()

        st.subheader("📜 Recent Practice Sessions")
        if is_evaluator_mode():
            history = (get_evaluator_store() or {}).get("practice_sessions", [])
        else:
            history = get_student_practice_history(current_student.get("_id"), limit=20, specific_field=filter_field)
        if history:
            h_rows = []
            for s in history:
                created_dt = s.get("created_at")
                date_str = created_dt.strftime("%Y-%m-%d %H:%M") if hasattr(created_dt, "strftime") else str(created_dt)
                h_rows.append({
                    "Date": date_str,
                    "Field": s.get("specific_field") or "Technical / General",
                    "Area / Subject": s.get("subject", "General"),
                    "Difficulty": s.get("difficulty", "Beginner"),
                    "Score": f"{s.get('correct_count', 0)}/{s.get('total_questions', 0)}",
                    "Accuracy": f"{s.get('percentage', 0)}%",
                    "Time": f"{s.get('total_time_seconds', 0)}s",
                })
            st.dataframe(pd.DataFrame(h_rows), use_container_width=True, hide_index=True)
        else:
            st.info("No past practice sessions found for this selection.")
