"""
UI & Security Verification Tests for the Secure Student Portal Sidebar,
Login/Registration Privacy, Student Persistence, and Admin-Only Database Management.
"""
from pathlib import Path
import pytest
from streamlit.testing.v1 import AppTest

APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")

from config.settings import ADMIN_EMAIL, ADMIN_PASSWORD
from utils.auth import register_student, authenticate_student, authenticate_admin
from database.collections import get_students_collection
from database.connection import get_connection_details, test_and_set_mongo_uri
from tests.conftest import is_real_mongo_online


TEST_UI_STUDENT_EMAIL = "ui.privacy.student@test.edu"


@pytest.fixture(autouse=True)
def cleanup_ui_test_student():
    """Ensures temporary student accounts for UI tests are cleaned up cleanly."""
    col = get_students_collection()
    if col is not None:
        col.delete_many({"email": TEST_UI_STUDENT_EMAIL})
    yield
    col = get_students_collection()
    if col is not None:
        col.delete_many({"email": TEST_UI_STUDENT_EMAIL})


def _collect_all_rendered_text(elements) -> str:
    """Flattens visible text values from Streamlit AppTest element lists."""
    chunks = []
    for elem in elements:
        val = getattr(elem, "value", None)
        if isinstance(val, str):
            chunks.append(val)
        label = getattr(elem, "label", None)
        if isinstance(label, str):
            chunks.append(label)
    return "\n".join(chunks)


@pytest.mark.skipif(
    not is_real_mongo_online(),
    reason="Real MongoDB service is not currently running on localhost:27017."
)
def test_public_login_sidebar_hides_db_details_and_shows_secure_portal():
    """Public login page shows Secure Student Portal + Not Logged In and hides MongoDB host/DB/switch controls."""
    at = AppTest.from_file(APP_PATH, default_timeout=15)
    at.run()

    assert not at.exception

    sidebar_text = "\n".join([
        _collect_all_rendered_text(at.sidebar.markdown),
        _collect_all_rendered_text(at.sidebar.info),
        _collect_all_rendered_text(at.sidebar.caption),
        _collect_all_rendered_text(at.sidebar.success),
        _collect_all_rendered_text(at.sidebar.expander),
        _collect_all_rendered_text(at.sidebar.button),
    ])

    assert "Secure Student Portal" in sidebar_text
    assert "Not Logged In" in sidebar_text
    assert "securely managed" in sidebar_text.lower()

    # Technical database details must NOT appear on public login/registration sidebar or main area
    main_text = "\n".join([
        _collect_all_rendered_text(at.markdown),
        _collect_all_rendered_text(at.caption),
        _collect_all_rendered_text(at.success),
        _collect_all_rendered_text(at.info),
    ])
    combined_public = sidebar_text + "\n" + main_text

    assert "localhost:27017" not in combined_public
    assert "ai_interview_system" not in combined_public
    assert "Switch Database / MongoDB Atlas" not in combined_public
    assert "Real MongoDB (Permanent Storage Active)" not in combined_public


@pytest.mark.skipif(
    not is_real_mongo_online(),
    reason="Real MongoDB service is not currently running on localhost:27017."
)
def test_student_registration_login_and_dashboard_hide_db_details():
    """Student registers & signs in using Real MongoDB while UI hides technical DB configuration."""
    ok, _, _ = register_student(
        {
            "name": "Privacy Tester",
            "email": TEST_UI_STUDENT_EMAIL,
            "education": "B.Tech / B.E. (Computer Science / IT)",
            "experience_level": "Student / College Fresher",
        },
        "SecurePass99",
    )
    assert ok is True

    auth_ok, student_doc, _ = authenticate_student(TEST_UI_STUDENT_EMAIL, "SecurePass99")
    assert auth_ok is True
    assert student_doc["name"] == "Privacy Tester"

    # Simulate authenticated student rendering app.py
    at = AppTest.from_file(APP_PATH, default_timeout=15)
    at.session_state["current_student"] = student_doc
    at.session_state["current_page"] = "Home Dashboard"
    at.run()

    assert not at.exception

    student_ui_text = "\n".join([
        _collect_all_rendered_text(at.sidebar.markdown),
        _collect_all_rendered_text(at.sidebar.success),
        _collect_all_rendered_text(at.sidebar.caption),
        _collect_all_rendered_text(at.sidebar.expander),
        _collect_all_rendered_text(at.caption),
        _collect_all_rendered_text(at.markdown),
    ])

    assert "Secure Student Portal" in student_ui_text
    assert "Privacy Tester" in student_ui_text
    assert "localhost:27017" not in student_ui_text
    assert "ai_interview_system" not in student_ui_text
    assert "Switch Database / MongoDB Atlas" not in student_ui_text


@pytest.mark.skipif(
    not is_real_mongo_online(),
    reason="Real MongoDB service is not currently running on localhost:27017."
)
def test_admin_panel_retains_db_status_and_switching_exclusively():
    """Authenticated Administrator still sees DB host, database name, and Switch Database controls."""
    ok, admin_doc, msg = authenticate_admin(ADMIN_EMAIL, ADMIN_PASSWORD)
    assert ok is True, msg

    at = AppTest.from_file(APP_PATH, default_timeout=15)
    at.session_state["is_admin"] = True
    at.session_state["current_admin"] = admin_doc
    at.session_state["current_page"] = "Admin and Question Management"
    at.run()

    assert not at.exception

    admin_ui_text = "\n".join([
        _collect_all_rendered_text(at.sidebar.success),
        _collect_all_rendered_text(at.sidebar.expander),
        _collect_all_rendered_text(at.expander),
        _collect_all_rendered_text(at.caption),
    ])

    assert "localhost:27017" in admin_ui_text
    assert "ai_interview_system" in admin_ui_text
    assert "Switch Database / MongoDB Atlas" in admin_ui_text
    assert "Database Connection & Storage Management (Admin Only)" in admin_ui_text

    # Backend connection switching helper remains functional
    details = get_connection_details()
    assert details["is_connected"] is True
    switch_ok, switch_msg = test_and_set_mongo_uri(details["uri"])
    assert switch_ok is True, switch_msg
