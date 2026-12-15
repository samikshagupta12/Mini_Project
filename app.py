"""
AI INTERVIEW PREPARATION SYSTEM
Main Streamlit Application Entrypoint with Real MongoDB Integration.
Features:
- Pure Real MongoDB connection architecture (Local mongod or MongoDB Atlas)
- Permanent question bank storage with subject/topic/difficulty/type filtering
- Secure student and administrator authentication
- Remember Me persistent session state
- 10 comprehensive assessment, practice, and ML readiness modules
"""
import streamlit as st
from config.settings import MONGODB_DATABASE, MONGODB_URI
from database.connection import (
    check_connection,
    get_database,
    get_connection_details,
    reset_connection,
    test_and_set_mongo_uri,
)
from database.collections import init_db_indexes
from utils.auth import (
    validate_user_session,
    invalidate_user_session,
    get_persisted_session_token,
)
from utils.session_manager import (
    init_session_state,
    get_current_student,
    set_current_student,
    get_current_admin,
    is_admin_logged_in,
    is_evaluator_mode,
    set_evaluator_session,
    clear_evaluator_session,
    get_active_session_token,
    set_active_session_token,
    clear_current_student,
    clear_admin_session,
    get_active_career_field,
)
from ml.predict import ensure_model_initialized

# Page configuration
st.set_page_config(
    page_title="AI INTERVIEW PREPARATION SYSTEM",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

# 1. Initialize Session State
init_session_state()

# 2. Database Connection Initialization & Automatic Indexing
is_db_connected, _, db_status_msg = check_connection()
if is_db_connected:
    db = get_database()
    if db is not None:
        init_db_indexes(db)

# 3. Model Initialization (Automatically trains if artifacts are missing)
model_ready, model_meta, model_msg = ensure_model_initialized()

# 4. Per-Session Verification & Concurrent User Isolation
# Security: Never auto-log an unauthenticated browser session into another user's server-side cache
# or read/write session tokens in URL query parameters.
if get_current_student() and not is_admin_logged_in() and not is_evaluator_mode():
    active_tok = get_active_session_token()
    if active_tok:
        verified_student = validate_user_session(active_tok)
        if not verified_student:
            clear_current_student()

# ----------------- SIDEBAR HEADER & PORTAL STATUS -----------------
st.sidebar.title("🎓 AI INTERVIEW PREPARATION SYSTEM")

db_details = get_connection_details()
current_student = get_current_student()
admin_active = is_admin_logged_in()
current_admin = get_current_admin()

# ----------------- AUTHENTICATION STATE & ROLE BADGE -----------------
if admin_active and current_admin:
    st.sidebar.markdown("**🛡️ Role:** `Administrator`")
    st.sidebar.markdown(f"**👤 Admin:** `{current_admin.get('name', 'Admin')}`")
    st.sidebar.caption(f"Email: {current_admin.get('email')}")

    # Technical database status & switching restricted exclusively to Administrator sessions
    if db_details["is_connected"]:
        st.sidebar.success(
            f"**{db_details['badge_text']}**\n\n"
            f"Host: `{db_details['host']}`\n\n"
            f"Database: `{db_details['database']}`"
        )
    else:
        st.sidebar.error(f"**{db_details['badge_text']}**")
        st.sidebar.caption(db_details["message"])

    with st.sidebar.expander("⚙️ Switch Database / MongoDB Atlas", expanded=not db_details["is_connected"]):
        st.caption("Connect to a different MongoDB instance or cloud Atlas cluster:")
        uri_input = st.text_input(
            "MongoDB Connection URI",
            value=st.session_state.get("custom_mongo_uri", db_details.get("uri", MONGODB_URI)),
            key="side_admin_uri_input",
            help="e.g. mongodb://localhost:27017 or mongodb+srv://user:pass@cluster0.mongodb.net/?retryWrites=true&w=majority"
        )
        col_c1, col_c2 = st.columns(2)
        with col_c1:
            if st.button("Apply URI", key="btn_apply_uri", use_container_width=True):
                with st.spinner("Testing connection..."):
                    ok, conn_msg = test_and_set_mongo_uri(uri_input)
                if ok:
                    st.success(conn_msg)
                    st.rerun()
                else:
                    st.error(conn_msg)
        with col_c2:
            if st.button("Retry Local", key="side_retry_btn", use_container_width=True):
                reset_connection()
                st.rerun()

    if st.sidebar.button("🚪 Sign Out (Admin)", use_container_width=True):
        clear_admin_session()
        st.session_state.current_page = "Login / Register"
        st.rerun()

elif is_evaluator_mode() and current_student:
    st.sidebar.warning(
        f"**🎓 Mode:** `Evaluator Testing`\n\n"
        f"**Sample Profile:** `{current_student.get('name')}`\n\n"
        f"**Role:** {current_student.get('target_role')}"
    )
    comp = st.session_state.get("system_computation")
    if comp and comp.get("ml_prediction"):
        st.sidebar.markdown(f"**ML Prediction:** `{comp.get('ml_prediction')}`")

    from utils.evaluator_mode import get_evaluator_profiles, build_evaluator_session_bundle
    eval_profiles = get_evaluator_profiles()
    profile_keys = [p["archetype_key"] for p in eval_profiles]
    profile_labels = [f"{p['badge']} {p['name']} ({p['target_role']})" for p in eval_profiles]
    curr_arch = st.session_state.get("evaluator_archetype", "ready")
    curr_arch_idx = profile_keys.index(curr_arch) if curr_arch in profile_keys else 0
    picked_label = st.sidebar.selectbox(
        "Switch Sample Candidate",
        profile_labels,
        index=curr_arch_idx,
        key="side_eval_candidate_switch",
    )
    picked_key = profile_keys[profile_labels.index(picked_label)]
    if picked_key != curr_arch:
        bundle = build_evaluator_session_bundle(picked_key)
        set_evaluator_session(picked_key, bundle["student_doc"], bundle["eval_store"])
        from modules.computation_engine import compute_entire_program
        st.session_state.system_computation = compute_entire_program(bundle["student_doc"]["_id"])
        st.rerun()

    if st.sidebar.button("📋 Return to Profile Selection", use_container_width=True):
        clear_evaluator_session()
        st.session_state.current_page = "Evaluator Profile Selection"
        st.rerun()

    if st.sidebar.button("🚪 Exit Evaluation Mode", use_container_width=True):
        clear_evaluator_session()
        st.rerun()

elif current_student:
    st.sidebar.markdown("### 🛡️ Secure Student Portal")
    active_cat, active_field = get_active_career_field()
    st.sidebar.success(f"🟢 **Status:** Signed In as `{current_student.get('name')}`")
    if active_field:
        st.sidebar.caption(f"🎯 **Field:** {active_field}")
        st.sidebar.caption(f"📂 **Category:** {active_cat}")
        if st.sidebar.button("🔄 Change Interview Field", use_container_width=True):
            st.session_state.show_field_selector = True
            st.session_state.current_page = "Home"
            st.rerun()
    else:
        st.sidebar.caption("🎯 **Field:** Not Selected Yet")

    comp = st.session_state.get("system_computation")
    if comp and comp.get("composite_grade") and active_cat == "Technical and IT":
        st.sidebar.markdown(f"**Tech Readiness:** `{comp.get('composite_grade')} ({comp.get('composite_index')}%)`")

    st.sidebar.caption("Your account and interview preparation progress are securely saved.")

    if st.sidebar.button("🚪 Sign Out", use_container_width=True):
        active_tok = get_active_session_token()
        if active_tok:
            invalidate_user_session(session_token=active_tok, student_id=current_student.get("_id"))
        clear_current_student()
        try:
            st.query_params.clear()
        except Exception:
            pass
        st.session_state.current_page = "Login / Register"
        st.rerun()
else:
    st.sidebar.markdown("### 🛡️ Secure Student Portal")
    st.sidebar.info("🔒 **Status:** Not Logged In")
    st.sidebar.caption(
        "Student accounts, assessments, and preparation progress are securely managed and saved automatically."
    )

st.sidebar.divider()

# ----------------- STREAMLINED NAVIGATION -----------------

# Case 1: Unauthenticated Guest -> Direct access to Login/Register or Admin Access
if not current_student and not admin_active:
    st.sidebar.markdown("### 🧭 Navigation")
    guest_pages = ["Login / Register", "Evaluator Access (1-Click)", "Admin Access Portal"]
    if st.session_state.current_page in ("Admin and Question Management", "Admin Access Portal"):
        current_idx = 2
    elif st.session_state.current_page == "Evaluator Profile Selection":
        current_idx = 1
    else:
        current_idx = 0
    guest_choice = st.sidebar.radio("Select Portal", guest_pages, index=current_idx)
    if guest_choice == "Login / Register":
        st.session_state.current_page = "Login / Register"
    elif guest_choice == "Evaluator Access (1-Click)":
        st.session_state.current_page = "Evaluator Profile Selection"
    else:
        st.session_state.current_page = "Admin and Question Management"

# Case 2: Administrator Session -> Administrator Controls
elif admin_active:
    st.sidebar.markdown("### 🛡️ Administrator Hub")
    admin_pages = [
        "Admin and Question Management",
        "Home (Preview)",
    ]
    current_idx = 1 if st.session_state.current_page in ("Home", "Home Dashboard", "Home (Preview)") else 0
    admin_choice = st.sidebar.radio("Admin Options", admin_pages, index=current_idx)
    if admin_choice == "Admin and Question Management":
        st.session_state.current_page = "Admin and Question Management"
    else:
        st.session_state.current_page = "Home"

# Case 3: Authenticated Student -> Simplified 6-Item Student Navigation
else:
    st.sidebar.markdown("### 🧭 Student Workspace")

    STUDENT_NAV_ITEMS = [
        "Home",
        "Practice Questions",
        "Previous Year Questions",
        "Learning Roadmap",
        "Progress and History",
        "Profile",
    ]
    PAGE_ALIASES = {
        "Home Dashboard": "Home",
        "Home Dashboard (Preview)": "Home",
        "Home (Preview)": "Home",
        "Interview Question Generator": "Practice Questions",
        "Previous Year Questions (PYQs)": "Previous Year Questions",
        "Personalized Learning Roadmap": "Learning Roadmap",
        "Interview Readiness Prediction": "Progress and History",
        "Performance Analytics": "Progress and History",
        "Assessment History": "Progress and History",
        "Student Profile": "Profile",
    }

    canonical_page = PAGE_ALIASES.get(st.session_state.current_page, st.session_state.current_page)
    if canonical_page not in STUDENT_NAV_ITEMS:
        canonical_page = STUDENT_NAV_ITEMS[0]

    current_page_idx = STUDENT_NAV_ITEMS.index(canonical_page)
    selected_page = st.sidebar.radio(
        "Navigation",
        STUDENT_NAV_ITEMS,
        index=current_page_idx,
    )
    if selected_page != canonical_page or st.session_state.current_page not in PAGE_ALIASES:
        st.session_state.current_page = selected_page

st.sidebar.divider()

# Display Model Status in Sidebar (technical storage labels restricted to admin view)
if model_ready and model_meta:
    acc = model_meta.get("evaluation_metrics", {}).get("accuracy", 0.0)
    st.sidebar.caption(f"🤖 **Decision Tree ML:** Active (`{acc:.1%}` Accuracy)")
else:
    st.sidebar.caption("🤖 **Decision Tree ML:** Offline")

if admin_active:
    st.sidebar.caption("Storage: Real MongoDB (Permanent)")
else:
    st.sidebar.caption("🔒 Protected Account & Progress Sync")


# ----------------- CONNECTION STATUS BANNER -----------------
if not db_details["is_connected"]:
    if admin_active or st.session_state.current_page in ("Admin and Question Management", "Admin Access Portal"):
        st.error(
            f"🚨 **Real MongoDB Connection Required:** The system could not connect to MongoDB at `{db_details['host']}`. "
            "All interview questions, student profiles, and practice test results are stored permanently in Real MongoDB."
        )
        with st.expander("🛠️ Real MongoDB Connection Guide (Local & Cloud Atlas)", expanded=True):
            guide = db_details.get("beginner_guide", {})
            st.write(guide.get("why_it_happened", "MongoDB daemon is offline or unreachable."))
            st.markdown("**Option 1: Start Local MongoDB (Windows PowerShell / CMD as Administrator):**")
            st.code("net start MongoDB", language="powershell")
            st.markdown("**Option 2: Start MongoDB Daemon Manually:**")
            st.code("mongod --dbpath C:\\data\\db", language="powershell")
            st.markdown("**Option 3: Use MongoDB Atlas Cloud (Free):**")
            st.caption("Paste your Atlas connection URI in the sidebar or Administrator Panel, or update `MONGODB_URI` in `.env`:")
            st.code("mongodb+srv://<username>:<password>@cluster0.mongodb.net/?retryWrites=true&w=majority", language="text")
    else:
        st.warning(
            "⚠️ **Service Temporarily Unavailable:** Account storage could not be reached right now. "
            "Please wait a moment and try again, or contact an administrator."
        )

# ----------------- PAGE ROUTING & ACCESS PROTECTION -----------------
target_page = st.session_state.current_page

STUDENT_ONLY_PAGES = (
    "Home",
    "Home Dashboard",
    "Practice Questions",
    "Interview Question Generator",
    "Previous Year Questions",
    "Previous Year Questions (PYQs)",
    "Learning Roadmap",
    "Personalized Learning Roadmap",
    "Progress and History",
    "Interview Readiness Prediction",
    "Performance Analytics",
    "Assessment History",
    "Profile",
    "Student Profile",
)

HOME_PAGE_NAMES = (
    "Home",
    "Home Dashboard",
    "Home Dashboard (Preview)",
    "Home (Preview)",
)


def _navigate_home_safely():
    """Navigates to the Home Dashboard while preserving login, active career field, and saved progress."""
    st.session_state.show_back_home_test_guard = False
    st.session_state.show_field_selector = False
    st.session_state.current_page = "Home"
    st.rerun()


@st.dialog("Active Test in Progress")
def _confirm_back_home_during_active_test(test_label: str):
    """Confirms safe navigation to Home without submitting or discarding an active test."""
    st.info(
        f"You have an unsubmitted **{test_label}** in progress. Returning to Home will **not** submit or "
        "discard your selected answers—your attempt remains safely paused so you can resume anytime."
    )
    c1, c2 = st.columns(2)
    with c1:
        if st.button("Continue Test", key="btn_back_home_continue_test", type="primary", use_container_width=True):
            st.session_state.show_back_home_test_guard = False
            st.rerun(scope="app")
    with c2:
        if st.button("Go to Home (Keep Active)", key="btn_back_home_keep_active", use_container_width=True):
            _navigate_home_safely()


def _render_back_to_home_header(current_target_page: str):
    """Renders a consistent top-left Back to Home button above the page heading on all student inner pages."""
    if not current_student or admin_active or current_target_page not in STUDENT_ONLY_PAGES:
        return
    if current_target_page in HOME_PAGE_NAMES:
        return

    on_active_mock = (
        current_target_page in ("Practice Questions", "Interview Question Generator")
        and st.session_state.get("active_practice_test") is not None
        and not st.session_state.get("practice_test_submitted", False)
    )
    on_active_pyq = (
        current_target_page in ("Previous Year Questions", "Previous Year Questions (PYQs)")
        and bool(st.session_state.get("pyq_active_list"))
        and not st.session_state.get("pyq_submitted", False)
    )

    col_btn, _ = st.columns([2, 8])
    with col_btn:
        if st.button("← Back to Home", key=f"btn_back_home_{current_target_page}", use_container_width=True):
            if on_active_mock or on_active_pyq:
                st.session_state.show_back_home_test_guard = True
            else:
                _navigate_home_safely()

    if st.session_state.get("show_back_home_test_guard"):
        if on_active_mock:
            _confirm_back_home_during_active_test("Online Mock Test")
        elif on_active_pyq:
            _confirm_back_home_during_active_test("Previous Year Questions (PYQ) Session")
        else:
            st.session_state.show_back_home_test_guard = False


if is_evaluator_mode() and target_page in STUDENT_ONLY_PAGES and current_student:
    with st.container(border=True):
        eb1, eb2, eb3 = st.columns([5, 2, 2])
        with eb1:
            st.markdown(
                f"🎓 **Evaluator Testing Mode** &nbsp;|&nbsp; Sample Candidate: **{current_student.get('name')}** "
                f"(`{current_student.get('target_role')}`) &nbsp;|&nbsp; *Isolated session — production student records are untouched.*"
            )
        with eb2:
            if st.button("🔄 Switch Candidate Profiles", key="top_eval_profiles", use_container_width=True):
                clear_evaluator_session()
                st.session_state.current_page = "Evaluator Profile Selection"
                st.rerun()
        with eb3:
            if st.button("🚪 Exit Evaluation", key="top_eval_exit", use_container_width=True):
                clear_evaluator_session()
                st.rerun()

_render_back_to_home_header(target_page)

if target_page == "Evaluator Profile Selection":
    from modules.login import render_evaluator_selection_page
    render_evaluator_selection_page()

elif target_page in STUDENT_ONLY_PAGES and not current_student and not admin_active:
    from modules.login import render_login_page
    render_login_page()

elif target_page == "Login / Register":
    from modules.login import render_login_page
    render_login_page()

elif target_page in ("Home", "Home Dashboard", "Home Dashboard (Preview)", "Home (Preview)"):
    from modules.home_dashboard import render_home_dashboard
    render_home_dashboard()

elif target_page in ("Profile", "Student Profile"):
    from modules.student_profile import render_student_profile_page
    render_student_profile_page()

elif target_page in ("Practice Questions", "Interview Question Generator"):
    from modules.question_generator import render_question_generator_page
    render_question_generator_page()

elif target_page in ("Previous Year Questions", "Previous Year Questions (PYQs)"):
    from modules.pyq_practice import render_pyq_practice_page
    render_pyq_practice_page()

elif target_page in ("Learning Roadmap", "Personalized Learning Roadmap"):
    from modules.learning_roadmap import render_learning_roadmap_page
    render_learning_roadmap_page()

elif target_page in ("Progress and History", "Interview Readiness Prediction", "Performance Analytics", "Assessment History"):
    tab_prog, tab_ana, tab_hist = st.tabs([
        "📊 Preparation Progress",
        "📈 Performance Analytics",
        "📜 Assessment History",
    ])
    with tab_prog:
        from modules.readiness_prediction import render_readiness_prediction_page
        render_readiness_prediction_page()
    with tab_ana:
        from modules.analytics import render_performance_analytics_page
        render_performance_analytics_page()
    with tab_hist:
        from modules.assessment_history import render_assessment_history_page
        render_assessment_history_page()

elif target_page in ("Admin and Question Management", "Admin Access Portal"):
    from modules.admin_questions import render_admin_questions_page
    render_admin_questions_page()
