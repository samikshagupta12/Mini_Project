"""Pytest configuration for Real MongoDB test isolation and suite fixtures."""
import os
import pytest
from database.connection import reset_connection, get_mongo_client


def is_real_mongo_online() -> bool:
    """Helper to detect if live Real MongoDB daemon is reachable."""
    try:
        client, is_mock, _ = get_mongo_client(timeout_ms=500)
        return bool(client is not None and not is_mock)
    except Exception:
        return False


@pytest.fixture(autouse=True)
def setup_test_environment():
    """Resets cached client connections before and after each test."""
    reset_connection()
    yield
    reset_connection()
