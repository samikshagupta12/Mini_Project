"""
Comprehensive Cross-User & Cross-Field PYQ Isolation Tests.
Covers all 5 scenarios:
1. Cross-user isolation (User A Technical/GATE -> logout -> User B Medical)
2. Career-field switching (Technical/GATE -> Medical resets & hides GATE results)
3. Examination switching (GATE CS -> GATE DA resets stale filters & isolates results)
4. Logout and login (temporary PYQ session & filters not restored after re-login)
5. Concurrent users (two independent AppTest sessions stay isolated; no server-file auto-hijack)
"""
from pathlib import Path
import pytest
from streamlit.testing.v1 import AppTest

import utils.auth as auth_mod
from database.collections import get_sessions_collection, get_students_collection
from services.pyq_service import get_pyq_filter_options, query_pyqs
from tests.conftest import is_real_mongo_online
from utils.session_manager import clear_current_student, set_active_career_field, set_current_student


APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")
USER_A_EMAIL = "pyq.iso.usera@test.edu"
USER_B_EMAIL = "pyq.iso.userb@test.edu"


@pytest.fixture(autouse=True)
def cleanup_iso_users():
    def _clean():
        s_col = get_students_collection()
        u_col = get_sessions_collection()
        if u_col is not None:
            u_col.delete_many({"student_email": {"$in": [USER_A_EMAIL, USER_B_EMAIL]}})
        if s_col is not None:
            s_col.delete_many({"email": {"$in": [USER_A_EMAIL, USER_B_EMAIL]}})
        auth_mod.invalidate_user_session()

    _clean()
    yield
    _clean()


def _ui_text(at: AppTest) -> str:
    chunks = []
    for attr in ("title", "header", "subheader", "markdown", "caption", "info", "success", "warning", "error"):
        for el in getattr(at, attr, []):
            val = getattr(el, "value", None)
            if isinstance(val, str):
                chunks.append(val)
        for el in getattr(at.sidebar, attr, []):
            val = getattr(el, "value", None)
            if isinstance(val, str):
                chunks.append(val)
    for sb in getattr(at, "selectbox", []):
        opts = getattr(sb, "options", []) or []
        chunks.extend(str(o) for o in opts)
    return "\n".join(chunks)


def _create_user(name: str, email: str, category: str, field: str):
    ok, doc, errs = auth_mod.register_student(
        {
            "name": name,
            "email": email,
            "education": "B.Tech / B.E. (Computer Science / IT)",
            "experience_level": "Student / College Fresher",
        },
        "StrongPass123",
    )
    assert ok is True, errs
    ok_upd, updated, msg = auth_mod.update_student_selected_field(doc["_id"], category, field)
    assert ok_upd is True, msg
    return updated


@pytest.mark.skipif(not is_real_mongo_online(), reason="Real MongoDB offline.")
def test_1_cross_user_isolation_technical_to_medical():
    """
    Test 1:
    User A (Technical -> GATE) starts PYQ session -> logs out ->
    User B (Medical) logs in inside same session -> zero GATE questions/options visible.
    """
    user_a = _create_user("User Alpha", USER_A_EMAIL, "Technical and IT", "Software Developer")
    user_b = _create_user("User Beta", USER_B_EMAIL, "Medical and Healthcare", "Nursing")

    at = AppTest.from_file(APP_PATH, default_timeout=15)
    at.session_state["current_student"] = user_a
    at.session_state["selected_category"] = "Technical and IT"
    at.session_state["selected_field"] = "Software Developer"
    at.session_state["current_page"] = "Previous Year Questions"
    at.run()
    assert not at.exception

    # Verify User A sees Technical GATE exams & start a session
    exam_sb = [sb for sb in at.selectbox if sb.label == "Examination"][0]
    assert "GATE CS (Computer Science)" in exam_sb.options
    assert "GATE ME (Mechanical Engineering)" not in exam_sb.options

    exam_sb.select("GATE CS (Computer Science)").run()
    start_btn = [b for b in at.button if "Start PYQ Session" in b.label][0]
    start_btn.click().run()
    assert not at.exception
    assert len(at.session_state["pyq_active_list"]) > 0
    assert "GATE CS" in _ui_text(at)

    # User A logs out via UI Sign Out button
    sign_out_btn = [b for b in at.sidebar.button if "Sign Out" in b.label][0]
    sign_out_btn.click().run()
    assert not at.exception
    assert at.session_state["current_student"] is None
    assert "pyq_active_list" not in at.session_state

    # User B (Medical) logs in in the same session and opens Previous Year Questions
    at.session_state["current_student"] = user_b
    at.session_state["selected_category"] = "Medical and Healthcare"
    at.session_state["selected_field"] = "Nursing"
    at.session_state["current_page"] = "Previous Year Questions"
    at.run()
    assert not at.exception

    user_b_text = _ui_text(at)
    assert "GATE CS" not in user_b_text
    assert "GATE ME" not in user_b_text
    assert "Nursing" in user_b_text
    assert "No Original Previous Year Questions are currently available for **Nursing**" in user_b_text


@pytest.mark.skipif(not is_real_mongo_online(), reason="Real MongoDB offline.")
def test_2_career_field_switching_clears_old_gate_results():
    """
    Test 2:
    User logs in as Technical -> opens GATE PYQs -> changes field to Medical ->
    old GATE session & results immediately vanish.
    """
    user_a = _create_user("Field Switcher", USER_A_EMAIL, "Technical and IT", "Software Developer")

    at = AppTest.from_file(APP_PATH, default_timeout=15)
    at.session_state["current_student"] = user_a
    at.session_state["selected_category"] = "Technical and IT"
    at.session_state["selected_field"] = "Software Developer"
    at.session_state["current_page"] = "Previous Year Questions"
    at.run()
    assert not at.exception

    start_btn = [b for b in at.button if "Start PYQ Session" in b.label][0]
    start_btn.click().run()
    assert len(at.session_state["pyq_active_list"]) > 0
    assert "GATE CS" in _ui_text(at)

    # Change career field cleanly to Medical
    at.session_state["selected_category"] = "Medical and Healthcare"
    at.session_state["selected_field"] = "Medical Officer"
    at.run()
    assert not at.exception

    switched_txt = _ui_text(at)
    assert "pyq_active_list" not in at.session_state
    assert "GATE CS" not in switched_txt
    assert "GATE CE" not in switched_txt
    assert "Medical Officer" in switched_txt


@pytest.mark.skipif(not is_real_mongo_online(), reason="Real MongoDB offline.")
def test_3_examination_switching_isolates_newly_selected_exam():
    """
    Test 3:
    User switches Examination from GATE CS -> GATE DA ->
    displayed/retrieved PYQs match ONLY newly selected exam.
    """
    user_a = _create_user("Exam Switcher", USER_A_EMAIL, "Technical and IT", "Software Developer")

    at = AppTest.from_file(APP_PATH, default_timeout=15)
    at.session_state["current_student"] = user_a
    at.session_state["selected_category"] = "Technical and IT"
    at.session_state["selected_field"] = "Software Developer"
    at.session_state["current_page"] = "Previous Year Questions"
    at.run()

    exam_sb = [sb for sb in at.selectbox if sb.label == "Examination"][0]
    assert "GATE CS (Computer Science)" in exam_sb.options
    assert "GATE DA (Data Science & AI)" in exam_sb.options

    # Pick GATE CS -> Start -> Verify all active PYQs are GATE CS
    exam_sb.select("GATE CS (Computer Science)").run()
    start_btn = [b for b in at.button if "Start PYQ Session" in b.label][0]
    start_btn.click().run()
    cs_list = list(at.session_state["pyq_active_list"])
    assert len(cs_list) > 0
    assert all(q["exam_name"] == "GATE CS (Computer Science)" for q in cs_list)

    # Exit session -> switch exam to GATE DA -> verify ONLY GATE DA items appear
    exit_btn = [b for b in at.button if "Exit Session" in b.label][0]
    exit_btn.click().run()
    exam_sb2 = [sb for sb in at.selectbox if sb.label == "Examination"][0]
    exam_sb2.select("GATE DA (Data Science & AI)").run()
    start_btn2 = [b for b in at.button if "Start PYQ Session" in b.label][0]
    start_btn2.click().run()
    da_list = list(at.session_state["pyq_active_list"])
    assert len(da_list) > 0
    assert all(q["exam_name"] == "GATE DA (Data Science & AI)" for q in da_list)


@pytest.mark.skipif(not is_real_mongo_online(), reason="Real MongoDB offline.")
def test_4_logout_and_relogin_clears_temporary_pyq_state():
    """
    Test 4:
    Logout clears active PYQ session, selected answers, and temporary filter selections;
    re-logging in starts fresh without restoring abandoned selections.
    """
    user_a = _create_user("Relogin User", USER_A_EMAIL, "Technical and IT", "Software Developer")

    at = AppTest.from_file(APP_PATH, default_timeout=15)
    at.session_state["current_student"] = user_a
    at.session_state["selected_category"] = "Technical and IT"
    at.session_state["selected_field"] = "Software Developer"
    at.session_state["current_page"] = "Previous Year Questions"
    at.run()

    exam_sb = [sb for sb in at.selectbox if sb.label == "Examination"][0]
    exam_sb.select("GATE DA (Data Science & AI)").run()
    start_btn = [b for b in at.button if "Start PYQ Session" in b.label][0]
    start_btn.click().run()
    assert len(at.session_state["pyq_active_list"]) > 0

    # Logout via sidebar Sign Out button
    sign_out_btn = [b for b in at.sidebar.button if "Sign Out" in b.label][0]
    sign_out_btn.click().run()
    assert at.session_state["current_student"] is None
    assert "pyq_active_list" not in at.session_state
    assert "pyq_f_exam" not in at.session_state

    # Log User A back in cleanly -> opens Previous Year Questions on clean Config screen (NOT active GATE DA test)
    at.session_state["current_student"] = user_a
    at.session_state["selected_category"] = "Technical and IT"
    at.session_state["selected_field"] = "Software Developer"
    at.session_state["current_page"] = "Previous Year Questions"
    at.run()
    assert "pyq_active_list" not in at.session_state
    exam_sb_after = [sb for sb in at.selectbox if sb.label == "Examination"][0]
    assert exam_sb_after.value == "All"


@pytest.mark.skipif(not is_real_mongo_online(), reason="Real MongoDB offline.")
def test_5_concurrent_browser_sessions_remain_independent():
    """
    Test 5:
    Two independent concurrent AppTest browser sessions:
    - Logging in on Browser 1 with remember_me=True must NOT auto-log Browser 2 into Browser 1's user.
    - Browser 1 (User A: Technical -> GATE CS) & Browser 2 (User B: Engineering -> Civil / GATE CE)
      maintain independent selections, active lists, and logout boundaries.
    """
    user_a = _create_user("Concurrent A", USER_A_EMAIL, "Technical and IT", "Software Developer")
    user_b = _create_user("Concurrent B", USER_B_EMAIL, "Engineering", "Civil Engineering")

    tok_a = auth_mod.create_user_session(user_a, remember_me=True)
    tok_b = auth_mod.create_user_session(user_b, remember_me=True)

    # A brand-new anonymous Browser 2 MUST remain Not Logged In even when User A created a Remember Me token
    at_anon = AppTest.from_file(APP_PATH, default_timeout=15)
    at_anon.run()
    assert not at_anon.exception
    assert at_anon.session_state["current_student"] is None
    assert "Not Logged In" in _ui_text(at_anon)

    # Browser 1: User A (Technical -> GATE CS)
    at_1 = AppTest.from_file(APP_PATH, default_timeout=15)
    at_1.session_state["current_student"] = user_a
    at_1.session_state["active_session_token"] = tok_a
    at_1.session_state["selected_category"] = "Technical and IT"
    at_1.session_state["selected_field"] = "Software Developer"
    at_1.session_state["current_page"] = "Previous Year Questions"
    at_1.run()

    # Browser 2: User B (Engineering -> Civil Engineering -> GATE CE)
    at_2 = AppTest.from_file(APP_PATH, default_timeout=15)
    at_2.session_state["current_student"] = user_b
    at_2.session_state["active_session_token"] = tok_b
    at_2.session_state["selected_category"] = "Engineering"
    at_2.session_state["selected_field"] = "Civil Engineering"
    at_2.session_state["current_page"] = "Previous Year Questions"
    at_2.run()

    assert not at_1.exception
    assert not at_2.exception

    opts_1 = [sb for sb in at_1.selectbox if sb.label == "Examination"][0].options
    opts_2 = [sb for sb in at_2.selectbox if sb.label == "Examination"][0].options

    assert "GATE CS (Computer Science)" in opts_1
    assert "GATE CE (Civil Engineering)" not in opts_1

    assert "GATE CE (Civil Engineering)" in opts_2
    assert "GATE CS (Computer Science)" not in opts_2

    # Signing out User B in Browser 2 MUST NOT invalidate User A's session in Browser 1
    sign_out_2 = [b for b in at_2.sidebar.button if "Sign Out" in b.label][0]
    sign_out_2.click().run()
    assert auth_mod.validate_user_session(tok_b) is None
    assert auth_mod.validate_user_session(tok_a) is not None

    # Browser 1 continues operating independently
    [b for b in at_1.button if "Start PYQ Session" in b.label][0].click().run()
    assert len(at_1.session_state["pyq_active_list"]) > 0
    assert all(q["field_category"] == "Technical and IT" for q in at_1.session_state["pyq_active_list"])
