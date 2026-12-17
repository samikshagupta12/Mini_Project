"""
Tests for Streamlit Community Cloud configuration (`st.secrets` + env fallback),
credential-masking in connection logs, local defaults, and Git ignore safety.
"""
from pathlib import Path
import subprocess

import pytest
import streamlit as st

import config.settings as settings
import database.connection as conn


def test_get_config_value_prefers_st_secrets_over_env(monkeypatch):
    monkeypatch.setenv("MONGODB_URI", "mongodb://env-host:27017")
    monkeypatch.setenv("MONGODB_DATABASE", "env_db")
    monkeypatch.setattr(
        st,
        "secrets",
        {
            "MONGODB_URI": "mongodb+srv://u:p@cloud.example.mongodb.net/?retryWrites=true&w=majority",
            "MONGODB_DATABASE": "cloud_db",
        },
        raising=False,
    )
    assert settings.get_mongodb_uri() == "mongodb+srv://u:p@cloud.example.mongodb.net/?retryWrites=true&w=majority"
    assert settings.get_mongodb_database() == "cloud_db"


def test_get_config_value_supports_nested_mongodb_section(monkeypatch):
    monkeypatch.delenv("MONGODB_URI", raising=False)
    monkeypatch.delenv("MONGODB_DATABASE", raising=False)
    monkeypatch.setattr(
        st,
        "secrets",
        {
            "mongodb": {
                "uri": "mongodb+srv://nested:secret@cluster.mongodb.net/",
                "database": "nested_db",
            }
        },
        raising=False,
    )
    assert settings.get_mongodb_uri() == "mongodb+srv://nested:secret@cluster.mongodb.net/"
    assert settings.get_mongodb_database() == "nested_db"


def test_get_config_value_falls_back_to_env_and_local_defaults(monkeypatch):
    class BrokenSecrets:
        def __contains__(self, _key):
            raise FileNotFoundError("No secrets.toml")

    monkeypatch.setattr(st, "secrets", BrokenSecrets(), raising=False)

    monkeypatch.setenv("MONGODB_URI", "mongodb://localhost:27018")
    monkeypatch.setenv("MONGODB_DATABASE", "custom_local_db")
    assert settings.get_mongodb_uri() == "mongodb://localhost:27018"
    assert settings.get_mongodb_database() == "custom_local_db"

    monkeypatch.delenv("MONGODB_URI", raising=False)
    monkeypatch.delenv("MONGODB_DATABASE", raising=False)
    assert settings.get_mongodb_uri() == "mongodb://localhost:27017"
    assert settings.get_mongodb_database() == "ai_interview_system"


def test_mask_mongo_uri_hides_credentials():
    raw = "mongodb+srv://alice:SuperSecret99@cluster0.mongodb.net/?retryWrites=true"
    masked = conn._mask_mongo_uri(raw)
    assert "SuperSecret99" not in masked
    assert "alice" not in masked
    assert masked == "mongodb+srv://***:***@cluster0.mongodb.net/?retryWrites=true"
    assert conn._mask_mongo_uri("mongodb://localhost:27017") == "mongodb://localhost:27017"


def test_target_uri_uses_st_secrets_when_no_runtime_override(monkeypatch):
    monkeypatch.setattr(conn, "_active_uri", None)
    monkeypatch.setattr(
        st,
        "secrets",
        {"MONGODB_URI": "mongodb+srv://u:p@atlas.example.net/", "MONGODB_DATABASE": "atlas_prod"},
        raising=False,
    )
    # Ensure session_state does not override
    monkeypatch.delitem(st.session_state, "custom_mongo_uri", raising=False)
    assert conn._get_target_uri() == "mongodb+srv://u:p@atlas.example.net/"
    assert conn._get_target_database() == "atlas_prod"


def test_sensitive_files_not_tracked_and_gitignored():
    repo_root = Path(__file__).resolve().parent.parent
    sensitive = [".env", "data/runtime_config.json", "data/active_session.json", ".streamlit/secrets.toml"]
    ls_res = subprocess.run(
        ["git", "ls-files", *sensitive],
        cwd=repo_root,
        capture_output=True,
        text=True,
        check=False,
    )
    assert ls_res.stdout.strip() == ""
    ign_res = subprocess.run(
        ["git", "check-ignore", *sensitive],
        cwd=repo_root,
        capture_output=True,
        text=True,
        check=False,
    )
    ignored = {line.strip() for line in ign_res.stdout.splitlines() if line.strip()}
    assert set(sensitive).issubset(ignored)
