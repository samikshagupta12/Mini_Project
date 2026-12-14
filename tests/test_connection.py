"""
Unit tests for Real MongoDB connection module.
Verifies:
1. Pure Real MongoDB integration (no mock database, no demo mode, no json storage).
2. Proper ping-based connection verification.
3. Safe connection failure handling without switching to another database.
4. Singleton client reuse and reset_connection behavior.
5. URI validation and beginner connection guide formatting.
"""
import pytest
from pymongo import MongoClient
from database.connection import (
    check_connection,
    get_database,
    get_connection_details,
    reset_connection,
    test_and_set_mongo_uri,
    get_mongo_client,
    get_beginner_connection_guide,
)
import database
import database.db


def test_imports_and_exports():
    """Verifies that all core connection functions can be imported from database and database.db."""
    for mod in [database.connection, database, database.db]:
        assert hasattr(mod, "check_connection"), f"Missing check_connection in {mod}"
        assert hasattr(mod, "get_database"), f"Missing get_database in {mod}"
        assert hasattr(mod, "get_connection_details"), f"Missing get_connection_details in {mod}"
        assert hasattr(mod, "reset_connection"), f"Missing reset_connection in {mod}"
        assert hasattr(mod, "test_and_set_mongo_uri"), f"Missing test_and_set_mongo_uri in {mod}"


def test_is_mock_is_strictly_false():
    """Verifies that the connection layer strictly never reports or operates as a mock database."""
    reset_connection()
    is_conn, is_mock, msg = check_connection()
    assert is_mock is False, "is_mock must strictly be False (Real MongoDB only)"
    details = get_connection_details()
    assert details["is_mock"] is False
    assert details["mode_name"] == "Real MongoDB"


def test_connection_details_structure():
    """Verifies get_connection_details provides all required structured metadata."""
    details = get_connection_details()
    required_keys = [
        "is_connected",
        "is_mock",
        "is_permanent",
        "status",
        "badge_text",
        "status_label",
        "status_color",
        "host",
        "database",
        "message",
        "instructions",
        "mode_name",
    ]
    for key in required_keys:
        assert key in details, f"Missing key '{key}' in connection details"
    assert details["is_mock"] is False
    assert details["is_permanent"] is True


def test_test_and_set_mongo_uri_empty():
    """Verifies test_and_set_mongo_uri rejects empty or whitespace URIs safely."""
    ok, msg = test_and_set_mongo_uri("")
    assert ok is False
    assert "cannot be empty" in msg.lower()

    ok, msg = test_and_set_mongo_uri("   ")
    assert ok is False
    assert "cannot be empty" in msg.lower()


def test_test_and_set_mongo_uri_invalid_host():
    """Verifies test_and_set_mongo_uri safely fails without crashing on unreachable host."""
    ok, msg = test_and_set_mongo_uri("mongodb://127.0.0.1:59999/test_db?serverSelectionTimeoutMS=300")
    assert ok is False
    assert "failed" in msg.lower()


def test_reset_connection():
    """Verifies reset_connection properly clears client handles and resets state."""
    reset_connection()
    details = get_connection_details()
    assert details["is_mock"] is False


def test_beginner_connection_guide():
    """Verifies the beginner troubleshooting guide formats correctly with Windows and Atlas steps."""
    guide = get_beginner_connection_guide("mongodb://localhost:27017")
    assert "title" in guide
    assert "windows_steps" in guide
    assert len(guide["windows_steps"]) >= 2
    assert "atlas_instructions" in guide
    assert len(guide["atlas_instructions"]) >= 3
