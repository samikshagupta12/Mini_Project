"""
Secure Authentication, User Credential Management, & Session Tracking Utility.
Supports cryptographically secure salted PBKDF2-HMAC-SHA256 and bcrypt password hashing.
Provides robust Remember Me session persistence across application reruns and browser reloads.
"""
import os
import json
import logging
import hashlib
import hmac
import secrets
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, Any, Tuple, List
try:
    import bcrypt
    HAS_BCRYPT = True
except ImportError:
    bcrypt = None
    HAS_BCRYPT = False
from config.settings import ADMIN_EMAIL, ADMIN_PASSWORD
from database.collections import (
    get_students_collection,
    get_sessions_collection,
    serialize_doc,
    to_object_id,
)
from utils.validators import (
    validate_student_profile,
    validate_email,
    validate_password,
    validate_full_name,
    validate_course_name,
)

logger = logging.getLogger(__name__)

# PBKDF2 Cryptographic Constants
HASH_ALGORITHM = "sha256"
ITERATIONS = 100000

# Remember Me session expiry (30 days for Remember Me, 1 day for standard session)
SESSION_EXPIRY_DAYS = 30
DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
ACTIVE_SESSION_FILE = os.path.join(DATA_DIR, "active_session.json")


def hash_password(password: str, algorithm: str = "pbkdf2") -> str:
    """
    Hashes a password using PBKDF2-HMAC-SHA256 (default) or bcrypt.
    Both produce salted, cryptographically hardened hashes resistant to rainbow tables.
    """
    if algorithm == "bcrypt":
        salt = bcrypt.gensalt(rounds=12)
        return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")

    # Default: PBKDF2-HMAC-SHA256 with 100,000 rounds
    salt = secrets.token_hex(16)
    key = hashlib.pbkdf2_hmac(
        HASH_ALGORITHM,
        password.encode("utf-8"),
        salt.encode("utf-8"),
        ITERATIONS,
    )
    return f"{salt}${key.hex()}"


def verify_password(password: str, hashed_value: str) -> bool:
    """
    Verifies a plain-text password against a stored hash string.
    Supports both bcrypt ($2a$, $2b$, $2y$) and PBKDF2 (salt$hex_digest) formats.
    Uses constant-time comparison to prevent timing attacks.
    """
    if not password or not hashed_value or not isinstance(hashed_value, str):
        return False

    # 1. Bcrypt hash format
    if hashed_value.startswith(("$2a$", "$2b$", "$2y$")):
        try:
            return bcrypt.checkpw(password.encode("utf-8"), hashed_value.encode("utf-8"))
        except Exception:
            return False

    # 2. Salted PBKDF2 format
    if "$" in hashed_value:
        try:
            salt, expected_hex = hashed_value.split("$", 1)
            key = hashlib.pbkdf2_hmac(
                HASH_ALGORITHM,
                password.encode("utf-8"),
                salt.encode("utf-8"),
                ITERATIONS,
            )
            return hmac.compare_digest(key.hex(), expected_hex)
        except Exception:
            return False

    return False


# =====================================================================
# REMEMBER ME & PERSISTENT SESSION MANAGEMENT
# Maintains login state across browser refreshes and application restarts.
# Uses unguessable 256-bit cryptographic tokens. Passwords are NEVER stored.
# =====================================================================

def create_user_session(student_doc: Dict[str, Any], remember_me: bool = True) -> str:
    """
    Creates a secure, random 32-byte cryptographic session token for the student.
    Persists the session into the MongoDB user_sessions collection.
    If remember_me is True, also saves the active token locally to maintain sessions across app reruns.
    """
    token = secrets.token_urlsafe(32)
    sessions_col = get_sessions_collection()
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(days=SESSION_EXPIRY_DAYS if remember_me else 1)

    student_id = to_object_id(student_doc.get("_id")) or student_doc.get("_id")
    email = student_doc.get("email", "").strip().lower()

    session_data = {
        "session_token": token,
        "student_id": student_id,
        "student_email": email,
        "remember_me": bool(remember_me),
        "is_active": True,
        "created_at": now,
        "expires_at": expires_at,
        "last_activity": now,
    }

    if sessions_col is not None:
        sessions_col.insert_one(session_data)

    if remember_me:
        try:
            os.makedirs(DATA_DIR, exist_ok=True)
            with open(ACTIVE_SESSION_FILE, "w", encoding="utf-8") as f:
                json.dump({
                    "session_token": token,
                    "student_email": email,
                    "student_name": student_doc.get("name", ""),
                    "created_at": now.isoformat(),
                    "expires_at": expires_at.isoformat(),
                }, f, indent=2)
        except Exception as e:
            logger.warning(f"Could not persist active session file: {e}")

    return token


def validate_user_session(session_token: Optional[str]) -> Optional[Dict[str, Any]]:
    """
    Validates a session token against MongoDB user_sessions collection.
    If valid and unexpired, returns the authenticated student profile.
    """
    if not session_token or not isinstance(session_token, str):
        return None

    clean_token = session_token.strip()
    if not clean_token:
        return None

    sessions_col = get_sessions_collection()
    if sessions_col is None:
        return None

    now = datetime.now(timezone.utc)
    session_record = sessions_col.find_one({"session_token": clean_token, "is_active": True})
    if not session_record:
        return None

    # Check expiration
    exp = session_record.get("expires_at")
    if exp:
        if isinstance(exp, str):
            try:
                exp = datetime.fromisoformat(exp)
            except Exception:
                exp = None
        if exp and exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if exp and exp < now:
            sessions_col.update_one({"_id": session_record["_id"]}, {"$set": {"is_active": False}})
            return None

    # Update last activity
    try:
        sessions_col.update_one({"_id": session_record["_id"]}, {"$set": {"last_activity": now}})
    except Exception:
        pass

    # Retrieve student
    students_col = get_students_collection()
    if students_col is None:
        return None

    student_id = session_record.get("student_id")
    student = None
    if student_id:
        student = students_col.find_one({"_id": to_object_id(student_id)})
    if not student and session_record.get("student_email"):
        student = students_col.find_one({"email": session_record["student_email"]})

    if student:
        return serialize_doc(student)
    return None


def invalidate_user_session(session_token: Optional[str] = None, student_id: Any = None) -> bool:
    """
    Invalidates active session upon logout without disrupting separate concurrent sessions
    when a specific session_token is provided.
    Removes matching local active session cache.
    """
    sessions_col = get_sessions_collection()
    if sessions_col is not None:
        if session_token:
            sessions_col.update_many({"session_token": session_token}, {"$set": {"is_active": False}})
        elif student_id:
            sid = to_object_id(student_id) or student_id
            sessions_col.update_many({"student_id": sid}, {"$set": {"is_active": False}})

    # Remove active session file only if it matches the logged-out token (or no specific token was provided)
    if os.path.exists(ACTIVE_SESSION_FILE):
        try:
            should_remove = True
            if session_token:
                with open(ACTIVE_SESSION_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                should_remove = (data.get("session_token") == session_token)
            if should_remove:
                os.remove(ACTIVE_SESSION_FILE)
        except Exception:
            try:
                os.remove(ACTIVE_SESSION_FILE)
            except Exception:
                pass

    return True


def get_persisted_session_token() -> Optional[str]:
    """Retrieves active session token from disk if it exists and is unexpired."""
    if not os.path.exists(ACTIVE_SESSION_FILE):
        return None
    try:
        with open(ACTIVE_SESSION_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        token = data.get("session_token")
        exp_str = data.get("expires_at")
        if exp_str:
            exp = datetime.fromisoformat(exp_str)
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            if exp < datetime.now(timezone.utc):
                os.remove(ACTIVE_SESSION_FILE)
                return None
        return token
    except Exception:
        return None


# =====================================================================
# STUDENT REGISTRATION & AUTHENTICATION
# =====================================================================

def register_student(profile_data: Dict[str, Any], password: str) -> Tuple[bool, Optional[Dict[str, Any]], List[str]]:
    """
    Validates profile data and password, hashes password, and persists new student permanently into MongoDB.
    Enforces unique email addresses and returns the serialized student document.
    Returns: (is_success, student_doc, list_of_errors)
    """
    errors = []

    # Validate profile fields
    is_valid, val_errors = validate_student_profile(profile_data)
    if not is_valid:
        errors.extend(val_errors)

    # Validate password using real-world complexity rules (min 6 chars, letters & numbers)
    ok_pw, pw_err = validate_password(password)
    if not ok_pw:
        errors.append(pw_err)

    if errors:
        return False, None, errors

    students_col = get_students_collection()
    if students_col is None:
        return False, None, ["Database connection unavailable. Cannot register student."]

    email = profile_data["email"].strip().lower()

    # Prevent duplicate accounts with the same email
    if students_col.find_one({"email": email}):
        return False, None, [f"A student with email '{email}' is already registered. Please log in."]

    now = datetime.now(timezone.utc)
    new_student = {
        "name": profile_data["name"].strip(),
        "email": email,
        "password_hash": hash_password(password),
        "education": profile_data.get("education") or "Bachelor's Degree (Graduate)",
        "course": (profile_data.get("course") or "").strip(),
        "target_role": profile_data.get("target_role"),
        "experience_level": profile_data.get("experience_level") or "Student / College Fresher",
        "preferred_language": profile_data.get("preferred_language"),
        "selected_category": profile_data.get("selected_category"),
        "selected_field": profile_data.get("selected_field"),
        "prepared_fields": [],
        "created_at": now,
        "updated_at": now,
    }

    res = students_col.insert_one(new_student)
    new_student["_id"] = res.inserted_id
    logger.info(f"Successfully registered student '{email}' with ID: {res.inserted_id}")
    return True, serialize_doc(new_student), []


def update_student_selected_field(
    student_id: Any,
    field_category: Optional[str],
    specific_field: Optional[str],
) -> Tuple[bool, Optional[Dict[str, Any]], str]:
    """
    Persists the student's selected career category and interview field into MongoDB students collection.
    Preserves all previous practice history, assessments, and roadmaps.
    """
    students_col = get_students_collection()
    if students_col is None:
        return False, None, "Database connection unavailable."

    s_id = to_object_id(student_id)
    if not s_id:
        return False, None, "Invalid student ID."

    now = datetime.now(timezone.utc)
    update_ops: Dict[str, Any] = {
        "$set": {
            "selected_category": field_category,
            "selected_field": specific_field,
            "updated_at": now,
        }
    }
    if specific_field:
        update_ops["$addToSet"] = {"prepared_fields": specific_field}

    try:
        students_col.update_one({"_id": s_id}, update_ops)
        updated_doc = students_col.find_one({"_id": s_id})
        if updated_doc:
            return True, serialize_doc(updated_doc), f"Interview field switched to '{specific_field}'."
        return False, None, "Student record not found."
    except Exception as ex:
        logger.error(f"Error updating student selected field: {ex}")
        return False, None, f"Database error: {ex}"


def authenticate_student(email: str, password: str) -> Tuple[bool, Optional[Dict[str, Any]], str]:
    """
    Authenticates an existing student by email and password using MongoDB records.
    Does NOT create duplicate profiles during login.
    Returns: (is_authenticated, student_doc, status_message)
    """
    clean_email = email.strip().lower()
    if not clean_email or not password:
        return False, None, "Please enter both email and password."

    students_col = get_students_collection()
    if students_col is None:
        return False, None, "Database connection unavailable."

    student = students_col.find_one({"email": clean_email})
    if not student:
        return False, None, "No registered student found with this email."

    stored_hash = student.get("password_hash")

    # Handle legacy accounts created prior to authentication
    if not stored_hash:
        new_hash = hash_password(password)
        students_col.update_one({"_id": student["_id"]}, {"$set": {"password_hash": new_hash}})
        return True, serialize_doc(student), "Password set successfully. Welcome back!"

    if verify_password(password, stored_hash):
        return True, serialize_doc(student), "Login successful!"
    else:
        return False, None, "Incorrect password. Please verify and try again."


def authenticate_admin(email: str, password: str) -> Tuple[bool, Optional[Dict[str, Any]], str]:
    """
    Authenticates an administrator with a dedicated administrative role.
    Supports system admin credentials configured via environment variables
    as well as MongoDB accounts designated with role='admin'.
    Returns: (is_authenticated, admin_doc, status_message)
    """
    clean_email = email.strip().lower()
    if not clean_email or not password:
        return False, None, "Please enter both administrator email and password."

    # 1. Verify against configured System Administrator environment credentials (fail closed if unconfigured)
    configured_email = (ADMIN_EMAIL or "").strip().lower()
    configured_pw = ADMIN_PASSWORD or ""
    if configured_email and configured_pw and clean_email == configured_email:
        if hmac.compare_digest(password, configured_pw):
            admin_doc = {
                "name": "System Administrator",
                "email": ADMIN_EMAIL.strip(),
                "role": "admin",
                "is_admin": True,
                "authenticated_at": datetime.now(timezone.utc).isoformat(),
            }
            return True, admin_doc, "Administrator authentication successful!"
        else:
            return False, None, "Invalid administrator password."

    # 2. Check database for registered user accounts carrying role='admin'
    students_col = get_students_collection()
    if students_col is not None:
        user = students_col.find_one({"email": clean_email, "role": "admin"})
        if user:
            stored_hash = user.get("password_hash")
            if stored_hash and verify_password(password, stored_hash):
                admin_doc = serialize_doc(user)
                admin_doc["is_admin"] = True
                return True, admin_doc, "Administrator authentication successful!"
            else:
                return False, None, "Invalid administrator password."

    if not configured_email or not configured_pw:
        return False, None, "Administrator credentials are not configured on the server."

    return False, None, "No administrator account found with this email."


def get_or_create_demo_student(archetype: str = "ready") -> Dict[str, Any]:
    """
    Creates or retrieves a pre-configured demo student profile for 1-click evaluation.
    Archetypes:
      - 'ready': High-performing candidate (Alice Johnson)
      - 'improving': Moderate / Beginner candidate (Bob Smith)
    """
    students_col = get_students_collection()
    if students_col is None:
        raise RuntimeError("Database unavailable.")

    if archetype == "ready":
        demo_email = "alice.demo@university.edu"
        demo_name = "Alice Johnson"
        demo_role = "Software Engineer"
        demo_course = "Computer Science and Engineering"
    else:
        demo_email = "bob.demo@university.edu"
        demo_name = "Bob Smith"
        demo_role = "Data Scientist"
        demo_course = "Information Technology"

    existing = students_col.find_one({"email": demo_email})
    if existing:
        return serialize_doc(existing)

    now = datetime.now(timezone.utc)
    demo_doc = {
        "name": demo_name,
        "email": demo_email,
        "password_hash": hash_password("demo123"),
        "education": "B.Tech / B.E. (Computer Science / IT)",
        "course": demo_course,
        "target_role": demo_role,
        "experience_level": "Student / College Fresher",
        "preferred_language": "Python",
        "is_demo_account": True,
        "created_at": now,
        "updated_at": now,
    }

    res = students_col.insert_one(demo_doc)
    demo_doc["_id"] = res.inserted_id

    # Seed an initial assessment for the demo candidate
    from database.collections import get_assessments_collection
    assessments_col = get_assessments_collection()
    if assessments_col is not None:
        if archetype == "ready":
            scores = {
                "Python Programming": 90.0,
                "Data Structures and Algorithms": 86.0,
                "Object-Oriented Programming": 88.0,
                "Database Management Systems": 82.0,
                "SQL and MongoDB": 84.0,
                "Operating Systems": 80.0,
                "Computer Networks": 78.0,
                "Machine Learning": 85.0,
                "Data Analysis": 86.0,
                "Problem-Solving Skills": 90.0,
            }
        else:
            scores = {
                "Python Programming": 55.0,
                "Data Structures and Algorithms": 40.0,
                "Object-Oriented Programming": 45.0,
                "Database Management Systems": 42.0,
                "SQL and MongoDB": 48.0,
                "Operating Systems": 35.0,
                "Computer Networks": 32.0,
                "Machine Learning": 60.0,
                "Data Analysis": 58.0,
                "Problem-Solving Skills": 38.0,
            }
        from utils.helpers import calculate_assessment_metrics
        m = calculate_assessment_metrics(scores)
        assmt = {
            "student_id": demo_doc["_id"],
            "student_email": demo_email,
            "topic_scores": scores,
            "average_score": m["overall_average"],
            "strong_topics": m["strong_topics"],
            "moderate_topics": m["moderate_topics"],
            "weak_topics": m["weak_topics"],
            "created_at": now,
        }
        assessments_col.insert_one(assmt)

        # Trigger initial system computation
        try:
            from modules.computation_engine import compute_entire_program
            compute_entire_program(demo_doc["_id"])
        except Exception:
            pass

    return serialize_doc(demo_doc)
