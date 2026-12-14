"""
Beautiful, Modern Student Login, Registration, and Demo Portal.
Features salted cryptographic authentication, Remember Me session management, and 1-click evaluation.
"""
import streamlit as st
from config.settings import (
    EXPERIENCE_LEVELS,
    EDUCATION_LEVELS,
)
from utils.auth import (
    authenticate_student,
    authenticate_admin,
    register_student,
    create_user_session,
)
from utils.session_manager import (
    set_current_student,
    set_current_admin,
    set_active_session_token,
    set_evaluator_session,
)
from utils.evaluator_mode import (
    get_evaluator_profiles,
    build_evaluator_session_bundle,
)


def _render_evaluator_cards():
    """Renders the shared Evaluator Testing Mode candidate selection cards."""
    st.markdown("#### 🎓 Evaluator Access / 1-Click Evaluation Mode")
    st.info(
        "**For College Professors, Project Evaluators & Reviewers:** Launch an isolated evaluation session "
        "using predefined sample candidate profiles. Inspect skill assessments, strong/weak topic diagnostics, "
        "personalized learning roadmaps, live Decision Tree ML predictions, Matplotlib visualizations, and real MongoDB "
        "interview questions **without modifying or creating any student records in MongoDB**."
    )

    profiles = get_evaluator_profiles()
    eval_cols = st.columns(len(profiles))

    for col, prof in zip(eval_cols, profiles):
        arch_key = prof["archetype_key"]
        avg_score = round(sum(prof["latest_scores"].values()) / len(prof["latest_scores"]), 1)
        with col:
            with st.container(border=True):
                st.markdown(f"##### {prof['badge']} {prof['label']}")
                st.markdown(f"**Candidate:** {prof['name']}")
                st.markdown(f"**Target Role:** {prof['target_role']}")
                st.metric("Avg Skill Score", f"{avg_score}%")
                st.caption(prof["skill_summary"])

                if st.button(
                    f"🚀 Launch Evaluation: {prof['name'].split()[0]}",
                    key=f"btn_eval_launch_{arch_key}",
                    use_container_width=True,
                    type="primary" if arch_key == "ready" else "secondary",
                ):
                    with st.spinner(f"Initializing isolated evaluator session & executing Decision Tree for {prof['name']}..."):
                        bundle = build_evaluator_session_bundle(arch_key)
                        set_evaluator_session(arch_key, bundle["student_doc"], bundle["eval_store"])
                        from modules.computation_engine import compute_entire_program
                        st.session_state.system_computation = compute_entire_program(bundle["student_doc"]["_id"])
                        st.session_state.current_page = "Home Dashboard"
                    st.success(f"🎓 Evaluator session started for {prof['name']}!")
                    st.rerun()

    st.write("---")
    st.caption(
        "🛡️ **Data Safety Guarantee:** Evaluator Testing Mode keeps all sample assessments, ML predictions, and "
        "roadmaps completely isolated from production MongoDB student accounts (`students` collection is never modified)."
    )


def render_evaluator_selection_page():
    """Dedicated Evaluator Profile Selection view reachable from the banner, sidebar, or login portal."""
    st.title("🎓 Evaluator Access / 1-Click Evaluation Portal")
    _render_evaluator_cards()
    if st.button("⬅️ Return to Normal Student Login / Register"):
        st.session_state.current_page = "Login / Register"
        st.rerun()


def render_login_page():
    """Renders a modern, visually stunning authentication & registration portal."""
    
    # Modern Custom CSS for the Authentication Portal
    st.markdown(
        """
        <style>
        .login-hero-container {
            text-align: center;
            padding: 1.5rem 1rem 1rem 1rem;
            margin-bottom: 1rem;
        }
        .login-title {
            font-size: 2.3rem;
            font-weight: 800;
            background: linear-gradient(120deg, #3498DB, #9B59B6, #2ECC71);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            margin-bottom: 0.3rem;
        }
        .login-subtitle {
            font-size: 1.05rem;
            color: #8892b0;
            margin-bottom: 1.2rem;
        }
        .pill-badge {
            display: inline-block;
            padding: 0.25rem 0.75rem;
            margin: 0.2rem 0.3rem;
            font-size: 0.8rem;
            font-weight: 600;
            border-radius: 9999px;
            background: rgba(52, 152, 219, 0.12);
            color: #3498db;
            border: 1px solid rgba(52, 152, 219, 0.25);
        }
        .auth-card {
            background: rgba(255, 255, 255, 0.03);
            border: 1px solid rgba(255, 255, 255, 0.08);
            border-radius: 16px;
            padding: 1.5rem;
            box-shadow: 0 10px 30px rgba(0, 0, 0, 0.2);
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    # Hero Branding Header
    st.markdown(
        """
        <div class="login-hero-container">
            <div class="login-title">🎓 AI INTERVIEW PREPARATION SYSTEM</div>
            <div class="login-subtitle">
                Prepare for UPSC &amp; Civil Services, Technical &amp; IT, Engineering, Medical, Teaching, Management, Law, and Professional interviews with personalized analytics and adaptive practice.
            </div>
            <div>
                <span class="pill-badge">🏛️ Civil Services &amp; Govt</span>
                <span class="pill-badge">💻 Technical &amp; AI/ML</span>
                <span class="pill-badge">⚙️ Engineering &amp; Medical</span>
                <span class="pill-badge">💼 Management, Law &amp; Education</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col_center = st.columns([1, 6, 1])[1]

    with col_center:
        auth_tabs = st.tabs([
            "🔐 Student Sign In",
            "✨ Create Student Account",
            "🎓 Evaluator Access / 1-Click Evaluation",
            "🛡️ Administrator Access"
        ])

        # ----------------- TAB 1: STUDENT LOGIN -----------------
        with auth_tabs[0]:
            st.markdown("#### Student Sign In")
            st.caption("Sign in with your student email and password to access your personalized dashboard.")

            with st.form("login_form", clear_on_submit=False):
                login_email = st.text_input(
                    "Email Address",
                    placeholder="student@university.edu or yourname@gmail.com",
                    key="login_email_input"
                )
                login_password = st.text_input(
                    "Password",
                    type="password",
                    placeholder="Enter your password",
                    key="login_password_input"
                )
                
                remember_me = st.checkbox(
                    "Remember this session",
                    value=True,
                    help="Keep me logged in across browser refreshes and application restarts."
                )
                login_submitted = st.form_submit_button("🚀 Sign In to Dashboard", use_container_width=True)

                if login_submitted:
                    if not login_email.strip() or not login_password:
                        st.error("Please enter both email address and password.")
                    else:
                        from utils.validators import validate_email
                        ok_email, email_err = validate_email(login_email)
                        if not ok_email:
                            st.error(f"⚠️ {email_err}")
                        else:
                            with st.spinner("Verifying credentials securely..."):
                                success, student_doc, msg = authenticate_student(login_email, login_password)
                            
                            if success and student_doc:
                                # Create secure session token and manage Remember Me persistence
                                session_token = create_user_session(student_doc, remember_me=remember_me)
                                set_active_session_token(session_token)
                                if remember_me:
                                    try:
                                        st.query_params["session_token"] = session_token
                                    except Exception:
                                        pass

                                set_current_student(student_doc)
                                st.session_state.current_page = "Home Dashboard"
                                
                                # Run system-wide computation for the authenticated student
                                try:
                                    from modules.computation_engine import compute_entire_program
                                    compute_entire_program(student_doc["_id"])
                                except Exception:
                                    pass

                                st.success(f"🎉 {msg} Welcome back, {student_doc.get('name')}!")
                                st.rerun()
                            else:
                                st.error(f"Authentication failed: {msg}")

        # ----------------- TAB 2: REGISTER -----------------
        with auth_tabs[1]:
            st.markdown("#### Create Student Account")
            st.caption(
                "Create your account with essential details below. You will choose your target interview field "
                "on the Home Dashboard immediately after signing in. Your account and preparation history are saved securely."
            )

            with st.form("register_form", clear_on_submit=False):
                r_c1, r_c2 = st.columns(2)
                with r_c1:
                    reg_name = st.text_input(
                        "Full Name *",
                        placeholder="Jane Doe",
                        help="Enter your full name (letters, spaces, hyphens, and apostrophes)."
                    )
                    reg_email = st.text_input(
                        "Email Address *",
                        placeholder="candidate@university.edu or yourname@gmail.com",
                        help="Enter a valid institutional or personal email address."
                    )
                    reg_education = st.selectbox("Education Level *", EDUCATION_LEVELS)

                with r_c2:
                    reg_password = st.text_input(
                        "Password *",
                        type="password",
                        placeholder="Min. 6 characters with letters & numbers",
                        help="Must be at least 6 characters long and contain both letters and numbers."
                    )
                    reg_confirm_password = st.text_input(
                        "Confirm Password *",
                        type="password",
                        placeholder="Re-enter your password",
                        help="Must match your password exactly."
                    )
                    reg_exp = st.selectbox("Experience Level *", EXPERIENCE_LEVELS)

                register_submitted = st.form_submit_button("✨ Create Account & Continue", use_container_width=True)

                if register_submitted:
                    from utils.validators import validate_student_profile, validate_password
                    profile_dict = {
                        "name": reg_name.strip(),
                        "email": reg_email.strip(),
                        "education": reg_education,
                        "experience_level": reg_exp,
                    }

                    # Validate essential profile fields & password
                    is_valid_profile, profile_errors = validate_student_profile(profile_dict)
                    ok_pw, pw_error = validate_password(reg_password)
                    if not ok_pw:
                        profile_errors.append(pw_error)
                    if reg_password != reg_confirm_password:
                        profile_errors.append("Passwords do not match. Please re-enter your password.")

                    if not is_valid_profile or not ok_pw or reg_password != reg_confirm_password:
                        for err in profile_errors:
                            st.error(f"⚠️ {err}")
                    else:
                        with st.spinner("Creating your secure student account..."):
                            success, student_doc, errors = register_student(profile_dict, reg_password)

                        if success and student_doc:
                            # Automatically log user in and redirect to Home Dashboard for field selection
                            session_token = create_user_session(student_doc, remember_me=True)
                            set_active_session_token(session_token)
                            try:
                                st.query_params["session_token"] = session_token
                            except Exception:
                                pass

                            set_current_student(student_doc)
                            st.session_state.show_field_selector = True
                            st.session_state.current_page = "Home Dashboard"

                            st.success(f"🎉 Account created! Welcome, {student_doc.get('name')}. Choose your interview field next...")
                            st.rerun()
                        else:
                            for err in errors:
                                st.error(f"⚠️ {err}")

        # ----------------- TAB 3: EVALUATOR ACCESS / 1-CLICK EVALUATION -----------------
        with auth_tabs[2]:
            _render_evaluator_cards()

        # ----------------- TAB 4: ADMINISTRATOR ACCESS -----------------
        with auth_tabs[3]:
            st.markdown("#### 🛡️ Administrator Portal")
            st.caption("Restricted access for system administrators to manage question banks, perform database maintenance, and configure ML models.")

            with st.form("admin_login_form", clear_on_submit=False):
                admin_email = st.text_input(
                    "Administrator Email",
                    value="admin@interviewprep.com",
                    placeholder="admin@interviewprep.com",
                    key="admin_email_input"
                )
                admin_password = st.text_input(
                    "Administrator Password",
                    type="password",
                    placeholder="Enter administrator password",
                    key="admin_password_input"
                )

                admin_submitted = st.form_submit_button("🛡️ Sign In as Administrator", use_container_width=True)

                if admin_submitted:
                    with st.spinner("Verifying administrator credentials..."):
                        success, admin_doc, msg = authenticate_admin(admin_email, admin_password)

                    if success and admin_doc:
                        set_current_admin(admin_doc)
                        st.session_state.current_page = "Admin and Question Management"
                        st.success(f"🎉 {msg}")
                        st.rerun()
                    else:
                        st.error(f"Administrator access denied: {msg}")
