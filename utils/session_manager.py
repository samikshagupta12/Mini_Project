"""Session state initialization and role-based authentication/session helpers."""
import streamlit as st
from typing import Optional, Dict, Any


def init_session_state():
    """Initializes all necessary Streamlit session state keys if not already set."""
    defaults = {
        "current_student": None,
        "current_admin": None,
        "is_admin": False,
        "is_evaluator": False,
        "evaluator_archetype": None,
        "evaluator_store": None,
        "user_role": "guest",  # 'guest', 'student', 'evaluator', or 'admin'
        "active_email": "",
        "active_session_token": None,
        "active_assessment": None,
        "latest_prediction": None,
        "practice_questions": [],
        "practice_revealed": {},
        "practice_ratings": {},
        "current_page": "Login / Register",
        "system_computation": None,
        "notification": None,
        "nav_category": "All Modules",
        "demo_mode": False,
        "selected_category": None,
        "selected_field": None,
        "show_field_selector": False,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def is_demo_mode() -> bool:
    """Returns True if the current session is running in Presentation / Demo Mode."""
    return bool(st.session_state.get("demo_mode", False))


def set_demo_mode(enabled: bool):
    """Activates or deactivates Presentation / Demo Mode."""
    st.session_state.demo_mode = enabled


def get_current_student() -> Optional[Dict[str, Any]]:
    """Returns the currently active student document."""
    return st.session_state.get("current_student")


def reset_pyq_session_state(reset_filters: bool = True) -> None:
    """Clears temporary PYQ attempt state and (optionally) PYQ filter selections."""
    attempt_keys = (
        "pyq_active_list",
        "pyq_user_answers",
        "pyq_current_idx",
        "pyq_submitted",
        "pyq_result",
        "pyq_confirm_submit",
        "pyq_timer_mode",
        "pyq_start_time",
        "pyq_end_time",
        "pyq_duration_sec",
        "pyq_jump_select",
    )
    for k in attempt_keys:
        st.session_state.pop(k, None)

    for k in [k for k in list(st.session_state.keys()) if str(k).startswith("pyq_in_")]:
        st.session_state.pop(k, None)

    if reset_filters:
        for fk in (
            "pyq_scope_owner",
            "pyq_last_exam",
            "pyq_f_exam",
            "pyq_f_year",
            "pyq_f_subj",
            "pyq_f_fmt",
            "pyq_f_cnt",
            "pyq_f_mode",
            "pyq_only_bm",
        ):
            st.session_state.pop(fk, None)


def _clear_user_activity_state(clear_pyq_filters: bool = True) -> None:
    """Clears per-user or per-field practice test and PYQ transient state on login, logout, or field change."""
    reset_pyq_session_state(reset_filters=clear_pyq_filters)
    for pk in (
        "active_practice_test",
        "practice_user_answers",
        "practice_marked_review",
        "practice_test_submitted",
        "practice_test_results",
        "practice_start_time",
        "current_question_idx",
        "show_submit_confirm",
        "show_exit_confirm",
        "show_back_home_test_guard",
        "preselected_practice_subject",
        "active_assessment",
        "latest_prediction",
        "system_computation",
    ):
        st.session_state.pop(pk, None)

    for k in [
        k for k in list(st.session_state.keys())
        if str(k).startswith(("tb_opt_", "tb_txt_", "pal_"))
    ]:
        st.session_state.pop(k, None)


def set_current_student(student: Dict[str, Any]):
    """Sets the active student in session state, isolates transient state, and restores last selected interview field."""
    prev_student = st.session_state.get("current_student") or {}
    if str(prev_student.get("_id") or "") != str(student.get("_id") or ""):
        _clear_user_activity_state(clear_pyq_filters=True)
    st.session_state.current_student = student
    st.session_state.active_email = student.get("email", "")
    st.session_state.user_role = "student"
    st.session_state.is_admin = False
    st.session_state.current_admin = None
    st.session_state.is_evaluator = False
    st.session_state.evaluator_archetype = None
    st.session_state.evaluator_store = None
    # Restore last selected interview field saved in MongoDB student profile
    sel_cat = student.get("selected_category")
    sel_field = student.get("selected_field")
    st.session_state.selected_category = sel_cat
    st.session_state.selected_field = sel_field
    st.session_state.show_field_selector = not bool(sel_cat and sel_field)


def get_active_career_field():
    """Returns tuple (selected_category, selected_field) from active session or student profile."""
    cat = st.session_state.get("selected_category")
    fld = st.session_state.get("selected_field")
    if (not cat or not fld) and st.session_state.get("current_student"):
        stu = st.session_state.current_student
        cat = cat or stu.get("selected_category")
        fld = fld or stu.get("selected_field")
    return cat, fld


def set_active_career_field(category: Optional[str], field: Optional[str]):
    """Updates active career field in session state, mirrors on student dict, and resets stale domain filters."""
    prev_cat = st.session_state.get("selected_category")
    prev_field = st.session_state.get("selected_field")
    if prev_cat != category or prev_field != field:
        _clear_user_activity_state(clear_pyq_filters=True)
    st.session_state.selected_category = category
    st.session_state.selected_field = field
    st.session_state.show_field_selector = not bool(category and field)
    if st.session_state.get("current_student") is not None:
        st.session_state.current_student["selected_category"] = category
        st.session_state.current_student["selected_field"] = field


def get_active_session_token() -> Optional[str]:
    """Returns the currently active session token."""
    return st.session_state.get("active_session_token")


def set_active_session_token(token: Optional[str]):
    """Sets the active session token in session state."""
    st.session_state.active_session_token = token


def get_current_admin() -> Optional[Dict[str, Any]]:
    """Returns the currently active administrator document."""
    return st.session_state.get("current_admin")


def is_admin_logged_in() -> bool:
    """Checks whether an administrator session is currently active."""
    return bool(st.session_state.get("is_admin", False) and st.session_state.get("current_admin"))


def set_current_admin(admin_doc: Dict[str, Any]):
    """Sets the active administrator in session state."""
    st.session_state.current_admin = admin_doc
    st.session_state.is_admin = True
    st.session_state.user_role = "admin"
    st.session_state.current_student = None
    st.session_state.active_email = admin_doc.get("email", "")


def is_evaluator_mode() -> bool:
    """Returns True if an isolated Evaluator Testing Mode session is active."""
    return bool(
        st.session_state.get("is_evaluator", False)
        and st.session_state.get("evaluator_store") is not None
    )


def get_evaluator_store() -> Optional[Dict[str, Any]]:
    """Returns the active in-memory evaluator store dict (isolated from MongoDB)."""
    if is_evaluator_mode():
        return st.session_state.get("evaluator_store")
    return None


def set_evaluator_session(archetype_key: str, profile_doc: Dict[str, Any], eval_store: Dict[str, Any]):
    """Starts an isolated evaluator session without writing fake records to MongoDB."""
    _clear_user_activity_state(clear_pyq_filters=True)
    st.session_state.current_student = profile_doc
    st.session_state.active_email = profile_doc.get("email", "")
    st.session_state.is_evaluator = True
    st.session_state.evaluator_archetype = archetype_key
    st.session_state.evaluator_store = eval_store
    st.session_state.user_role = "evaluator"
    st.session_state.is_admin = False
    st.session_state.current_admin = None
    st.session_state.active_session_token = None
    st.session_state.selected_category = profile_doc.get("selected_category")
    st.session_state.selected_field = profile_doc.get("selected_field")
    st.session_state.show_field_selector = False


def clear_evaluator_session():
    """Exits Evaluator Testing Mode cleanly and returns to the normal login portal."""
    _clear_user_activity_state(clear_pyq_filters=True)
    st.session_state.is_evaluator = False
    st.session_state.evaluator_archetype = None
    st.session_state.evaluator_store = None
    st.session_state.current_student = None
    st.session_state.active_email = ""
    st.session_state.active_session_token = None
    st.session_state.practice_questions = []
    st.session_state.practice_revealed = {}
    st.session_state.selected_category = None
    st.session_state.selected_field = None
    st.session_state.show_field_selector = False
    st.session_state.user_role = "guest"
    st.session_state.current_page = "Login / Register"


def get_user_role() -> str:
    """Returns the active user role ('guest', 'student', 'evaluator', or 'admin')."""
    if is_admin_logged_in():
        return "admin"
    if is_evaluator_mode():
        return "evaluator"
    if get_current_student() is not None:
        return "student"
    return "guest"


def clear_current_student():
    """Logs out or clears the current active student session and invalidates session token."""
    token = st.session_state.get("active_session_token")
    student = st.session_state.get("current_student")
    if token or student:
        try:
            from utils.auth import invalidate_user_session
            invalidate_user_session(
                session_token=token,
                student_id=student.get("_id") if student else None
            )
        except Exception:
            pass

    _clear_user_activity_state(clear_pyq_filters=True)
    st.session_state.current_student = None
    st.session_state.active_email = ""
    st.session_state.active_session_token = None
    st.session_state.practice_questions = []
    st.session_state.practice_revealed = {}
    st.session_state.user_role = "guest"
    st.session_state.selected_category = None
    st.session_state.selected_field = None
    st.session_state.show_field_selector = False
    st.session_state.current_page = "Login / Register"


def clear_admin_session():
    """Logs out the administrator session."""
    st.session_state.current_admin = None
    st.session_state.is_admin = False
    st.session_state.user_role = "guest"
    st.session_state.current_page = "Login / Register"


def clear_all_sessions():
    """Clears all session states and resets to default login view."""
    clear_evaluator_session()
    clear_current_student()
    clear_admin_session()
