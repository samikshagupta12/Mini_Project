"""
Real MongoDB Connection Manager.
Establishes and maintains a singleton connection to Real MongoDB (local mongod or MongoDB Atlas).
Verifies connectivity via ping, initializes indexes, and handles connection failures
strictly without falling back to mock databases, demo mode, or flat JSON files.
Preserves existing student accounts and assessment records permanently.
"""
import os
import json
import logging
from typing import Optional, Tuple, Dict, Any
from pymongo import MongoClient
from pymongo.database import Database
from pymongo.errors import ConnectionFailure, ServerSelectionTimeoutError, ConfigurationError
from config.settings import (
    MONGODB_URI,
    MONGODB_DATABASE,
    get_mongodb_uri,
    get_mongodb_database,
)

logger = logging.getLogger(__name__)

__all__ = [
    "get_mongo_client",
    "get_database",
    "check_connection",
    "get_connection_details",
    "reset_connection",
    "test_and_set_mongo_uri",
    "get_beginner_connection_guide",
    "migrate_existing_records_if_needed",
]

# Path to persist custom runtime URI config
DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
RUNTIME_CONFIG_PATH = os.path.join(DATA_DIR, "runtime_config.json")

# Global client and database singletons
_mongo_client: Optional[MongoClient] = None
_mongo_database: Optional[Database] = None
_active_uri: Optional[str] = None
_last_error_message: str = ""
_real_mongo_connected: bool = False
_migrated_existing_data: bool = False


def _load_runtime_config():
    """Restores custom MongoDB URI configured by user across application restarts."""
    global _active_uri
    if os.path.exists(RUNTIME_CONFIG_PATH):
        try:
            with open(RUNTIME_CONFIG_PATH, "r", encoding="utf-8") as f:
                cfg = json.load(f)
                saved_uri = cfg.get("custom_mongo_uri")
                if saved_uri and isinstance(saved_uri, str) and saved_uri.strip():
                    _active_uri = saved_uri.strip()
                    logger.info("Loaded custom MongoDB URI configuration from runtime config.")
        except Exception as e:
            logger.warning(f"Could not read runtime config: {e}")


def _save_runtime_config(custom_uri: Optional[str]):
    """Persists custom MongoDB URI to disk so restarts preserve connection settings."""
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(RUNTIME_CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump({"custom_mongo_uri": custom_uri or ""}, f, indent=2)
    except Exception as e:
        logger.warning(f"Could not save runtime config: {e}")


# Initialize saved runtime config on module load
_load_runtime_config()


def _mask_mongo_uri(uri: str) -> str:
    """Masks userinfo credentials in a MongoDB URI before logging."""
    if not uri or "@" not in uri or "://" not in uri:
        return uri
    scheme, rest = uri.split("://", 1)
    _, host_part = rest.rsplit("@", 1)
    return f"{scheme}://***:***@{host_part}"


def _get_target_uri() -> str:
    """
    Resolves the active MongoDB URI:
    1. Session override (`st.session_state['custom_mongo_uri']`)
    2. Persisted runtime override (`data/runtime_config.json`)
    3. Streamlit secrets (`st.secrets['MONGODB_URI']`) -> env/.env -> local default
    """
    global _active_uri
    try:
        import streamlit as st
        session_uri = st.session_state.get("custom_mongo_uri")
        if session_uri and isinstance(session_uri, str) and session_uri.strip():
            return session_uri.strip()
    except Exception:
        pass
    return _active_uri or get_mongodb_uri()


def _get_target_database(db_name: Optional[str] = None) -> str:
    """Resolves the target MongoDB database name from arg, st.secrets, env/.env, or default."""
    if db_name and isinstance(db_name, str) and db_name.strip():
        return db_name.strip()
    return get_mongodb_database()


def migrate_existing_records_if_needed(db: Database) -> Dict[str, Any]:
    """
    Safely migrates existing local JSON store records (`students.json`,
    `user_sessions.json`, `assessments.json`, and `interview_questions.json`)
    into Real MongoDB without overwriting existing records or modifying local files.
    """
    global _migrated_existing_data
    if _migrated_existing_data:
        return {}

    store_dir = os.path.join(DATA_DIR, "db_store")
    if not os.path.exists(store_dir):
        _migrated_existing_data = True
        return {}

    try:
        from scripts.migrate_to_atlas import migrate_json_store_to_db

        results = migrate_json_store_to_db(target_db=db, store_dir=store_dir, dry_run=False)
        for fname, stats in results.items():
            if stats.get("inserted", 0) > 0:
                logger.info(
                    f"Migrated {stats['inserted']} record(s) from '{fname}' into '{stats['collection']}' "
                    f"(skipped {stats.get('skipped_duplicates', 0)} duplicates, failed {stats.get('failed', 0)})."
                )
        _migrated_existing_data = True
        return results
    except Exception as e:
        logger.warning(f"Note during data preservation check: {e}")
        _migrated_existing_data = True
        return {}


def get_mongo_client(
    uri: Optional[str] = None,
    force_new: bool = False,
    timeout_ms: int = 2000,
    **kwargs
) -> Tuple[Optional[MongoClient], bool, str]:
    """
    Establishes and returns the singleton Real MongoDB client.
    Verifies connectivity using a real ping command.
    Strictly avoids mock databases or silent fallbacks.
    Returns: (client, is_mock=False, status_message)
    """
    global _mongo_client, _mongo_database, _last_error_message, _real_mongo_connected

    target_uri = (uri or _get_target_uri()).strip()
    target_db_name = _get_target_database()
    effective_timeout = max(timeout_ms, 5000) if target_uri.startswith("mongodb+srv://") and timeout_ms == 2000 else timeout_ms

    # Reuse existing active client if already connected and not forcing new
    if _mongo_client is not None and not force_new and _real_mongo_connected:
        return _mongo_client, False, f"Connected to Real MongoDB ({target_db_name})"

    try:
        logger.info(f"Establishing Real MongoDB connection to {_mask_mongo_uri(target_uri)}...")
        client = MongoClient(
            target_uri,
            serverSelectionTimeoutMS=effective_timeout,
            connectTimeoutMS=effective_timeout,
            socketTimeoutMS=10000 if target_uri.startswith("mongodb+srv://") else 5000,
        )

        # Real verification using ping command
        client.admin.command("ping")

        _mongo_client = client
        _mongo_database = client[target_db_name]
        _real_mongo_connected = True
        _last_error_message = ""

        # Initialize indexes on first connect
        try:
            from database.collections import init_db_indexes
            init_db_indexes(_mongo_database)
        except Exception as idx_err:
            logger.warning(f"Index initialization warning: {idx_err}")

        # Ensure existing student data is preserved
        migrate_existing_records_if_needed(_mongo_database)

        host_part = target_uri.split("@")[-1].split("/")[0] if "@" in target_uri else target_uri.replace("mongodb://", "").replace("mongodb+srv://", "")
        msg = f"Connected to Real MongoDB at '{host_part}' (Database: '{target_db_name}'). Permanent storage active."
        logger.info(msg)
        return _mongo_client, False, msg

    except (ConnectionFailure, ServerSelectionTimeoutError) as e:
        _mongo_client = None
        _mongo_database = None
        _real_mongo_connected = False
        host_clean = target_uri.split("@")[-1].split("/")[0] if "@" in target_uri else target_uri.replace("mongodb://", "").replace("mongodb+srv://", "")
        err_msg = f"Cannot connect to Real MongoDB at '{host_clean}'. Service is offline or unreachable."
        _last_error_message = f"{err_msg} (Details: {str(e)})"
        logger.error(_last_error_message)
        # Handle connection failure WITHOUT switching to another database
        return None, False, err_msg

    except ConfigurationError as e:
        _mongo_client = None
        _mongo_database = None
        _real_mongo_connected = False
        err_msg = f"Invalid MongoDB connection configuration or URI: {str(e)}"
        _last_error_message = err_msg
        logger.error(err_msg)
        return None, False, err_msg

    except Exception as e:
        _mongo_client = None
        _mongo_database = None
        _real_mongo_connected = False
        err_msg = f"Unexpected error connecting to Real MongoDB: {str(e)}"
        _last_error_message = err_msg
        logger.error(err_msg)
        return None, False, err_msg


def get_database(db_name: Optional[str] = None, **kwargs) -> Optional[Database]:
    """
    Returns the active Real MongoDB Database instance.
    Returns None if MongoDB is disconnected.
    """
    global _mongo_database
    client, _, _ = get_mongo_client()
    if client is None:
        return None
    target_db_name = _get_target_database(db_name)
    _mongo_database = client[target_db_name]
    return _mongo_database


def check_connection(**kwargs) -> Tuple[bool, bool, str]:
    """
    Verifies real MongoDB connectivity using ping.
    Returns: (is_connected: bool, is_mock: bool = False, message: str)
    """
    client, is_mock, msg = get_mongo_client()
    if client is None:
        return False, False, msg
    return True, False, msg


def get_connection_details(**kwargs) -> Dict[str, Any]:
    """
    Returns structured connection metadata for the UI and diagnostics.
    Reflects genuine Real MongoDB connectivity status.
    """
    global _last_error_message, _real_mongo_connected
    client, is_mock, msg = get_mongo_client()
    target_uri = _get_target_uri()
    target_db_name = _get_target_database()
    host_clean = target_uri.split("@")[-1].split("/")[0] if "@" in target_uri else target_uri.replace("mongodb://", "").replace("mongodb+srv://", "")

    if client is not None and _real_mongo_connected:
        return {
            "is_connected": True,
            "is_mock": False,
            "is_permanent": True,
            "status": "connected",
            "badge_text": "🟢 Real MongoDB (Permanent Storage Active)",
            "status_label": "Connected to Real MongoDB",
            "status_color": "green",
            "host": host_clean,
            "database": target_db_name,
            "uri": target_uri,
            "message": msg,
            "storage_warning": None,
            "instructions": f"Connected to active MongoDB database '{target_db_name}' at {host_clean}. All questions, student accounts, practice sessions, and assessments are permanently persisted.",
            "mode_name": "Real MongoDB",
            "error": None,
            "beginner_guide": None,
        }

    # Disconnected state: Handle failure cleanly without mock fallback
    guide = get_beginner_connection_guide(target_uri)
    return {
        "is_connected": False,
        "is_mock": False,
        "is_permanent": True,
        "status": "disconnected",
        "badge_text": "🔴 Real MongoDB Disconnected",
        "status_label": "MongoDB Server Offline or Unreachable",
        "status_color": "red",
        "host": host_clean,
        "database": target_db_name,
        "uri": target_uri,
        "message": msg,
        "storage_warning": "⚠️ Real MongoDB is offline. Please start your local MongoDB daemon or provide a valid MongoDB Atlas connection string.",
        "instructions": "Real MongoDB integration is required. The system does not use mock databases, demo mode, or flat JSON files.",
        "mode_name": "Real MongoDB",
        "error": _last_error_message or msg,
        "beginner_guide": guide,
    }


 

def test_and_set_mongo_uri(custom_uri: str) -> Tuple[bool, str]:
    """
    Tests connection to a specified MongoDB URI using ping, switches to it if successful,
    and persists the configuration across application restarts.
    """
    global _active_uri, _mongo_client, _mongo_database, _real_mongo_connected, _last_error_message
    if not custom_uri or not isinstance(custom_uri, str):
        return False, "URI cannot be empty or invalid."
    clean_uri = custom_uri.strip()
    if not clean_uri:
        return False, "URI cannot be empty."

    try:
        target_db_name = _get_target_database()
        connect_timeout = 5000 if clean_uri.startswith("mongodb+srv://") else 2500
        test_client = MongoClient(clean_uri, serverSelectionTimeoutMS=connect_timeout)
        test_client.admin.command("ping")

        # Connection verified successfully
        _active_uri = clean_uri
        _mongo_client = test_client
        _mongo_database = test_client[target_db_name]
        _real_mongo_connected = True
        _last_error_message = ""

        # Persist to disk so restarts preserve URI
        _save_runtime_config(clean_uri)

        # Store in Streamlit session state if available
        try:
            import streamlit as st
            st.session_state["custom_mongo_uri"] = clean_uri
        except Exception:
            pass

        # Initialize indexes on new database
        try:
            from database.collections import init_db_indexes
            init_db_indexes(_mongo_database)
        except Exception as e:
            logger.warning(f"Index initialization on custom database: {e}")

        # Preserve student records if needed
        migrate_existing_records_if_needed(_mongo_database)
        return True, "MongoDB connection successful."

        host_part = clean_uri.split("@")[-1].split("/")[0] if "@" in clean_uri else clean_uri.replace("mongodb://", "").replace("mongodb+srv://", "")
        return True, f"Successfully connected to Real MongoDB at '{host_part}' (Database: '{MONGODB_DATABASE}')!"

    except Exception as e:
        return False, f"Connection failed: {str(e)}"


# Tell pytest not to collect test_and_set_mongo_uri as a test case
test_and_set_mongo_uri.__test__ = False


def reset_connection(reset_custom_uri: bool = False):
    """Closes and resets the cached MongoDB client singleton."""
    global _mongo_client, _mongo_database, _real_mongo_connected, _last_error_message, _active_uri
    if _mongo_client is not None:
        try:
            _mongo_client.close()
        except Exception:
            pass
    _mongo_client = None
    _mongo_database = None
    _real_mongo_connected = False
    _last_error_message = ""
    if reset_custom_uri:
        _active_uri = None
        _save_runtime_config(None)


def get_beginner_connection_guide(target_uri: Optional[str] = None) -> Dict[str, Any]:
    """Provides straightforward troubleshooting instructions for connecting to Real MongoDB."""
    uri = target_uri or _get_target_uri()
    host_clean = uri.split("@")[-1].split("/")[0] if "@" in uri else uri.replace("mongodb://", "").replace("mongodb+srv://", "")
    return {
        "title": "Real MongoDB Connection Guide",
        "what_happened": f"The application attempted to establish a real connection to '{host_clean}', but the MongoDB service did not respond.",
        "why_it_happened": (
            "The MongoDB database daemon (mongod) is not running on your local machine, "
            "or the network connection to your MongoDB Atlas cluster was refused or timed out."
        ),
        "windows_steps": [
            "1. Press Win + R, type 'services.msc', find 'MongoDB Server', and click 'Start'.",
            "2. Or open PowerShell / CMD as Administrator and run: net start MongoDB",
            "3. Or run the daemon directly: mongod --dbpath C:\\data\\db",
        ],
        "mac_steps": [
            "1. Open Terminal and start MongoDB Community: brew services start mongodb-community",
            "2. Or run directly: mongod --config /usr/local/etc/mongod.conf",
        ],
        "linux_steps": [
            "1. Open Terminal and start the daemon: sudo systemctl start mongod",
            "2. Check service status: sudo systemctl status mongod",
        ],
        "atlas_instructions": [
            "1. Create a free M0 cluster at https://www.mongodb.com/cloud/atlas",
            "2. Under 'Network Access', add your current IP address (or 0.0.0.0/0 for testing).",
            "3. Under 'Database Access', create a database user with password.",
            "4. Copy your connection string (mongodb+srv://<username>:<password>@cluster0.mongodb.net/?retryWrites=true&w=majority).",
            "5. Paste it in your .env file as MONGODB_URI or enter it in the connection box in the sidebar.",
        ],
    }
