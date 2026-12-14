"""Data validation functions with real-world format checking and explicit error messages."""
import re
from typing import Dict, Any, Tuple, List
from config.settings import (
    TOPICS,
    DIFFICULTY_LEVELS,
    QUESTION_TYPES,
    JOB_ROLES,
    EXPERIENCE_LEVELS,
    EDUCATION_LEVELS,
    PROGRAMMING_LANGUAGES,
)

# Standard RFC email pattern
EMAIL_GENERAL_REGEX = re.compile(
    r"^[a-zA-Z0-9](?:[a-zA-Z0-9._%+-]*[a-zA-Z0-9])?@[a-zA-Z0-9](?:[a-zA-Z0-9.-]*[a-zA-Z0-9])?\.[a-zA-Z]{2,}$"
)

# Allowed characters for human names: letters, spaces, hyphens, periods, apostrophes
NAME_ALLOWED_CHARS = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ -.'")

# Allowed characters for course / degree majors
COURSE_ALLOWED_CHARS = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 -.'&/(),")


def validate_full_name(name: str) -> Tuple[bool, str]:
    """
    Validates that a string represents a realistic human name.
    Rejects numbers, symbols, single characters, and repeated character spam.
    """
    if not name or not isinstance(name, str):
        return False, "Full Name cannot be empty."

    clean = name.strip()
    if len(clean) < 2:
        return False, "Full Name must be at least 2 characters long."
    if len(clean) > 60:
        return False, "Full Name cannot exceed 60 characters."

    # Reject numbers, special symbols, emojis, etc.
    if not set(clean).issubset(NAME_ALLOWED_CHARS):
        return False, "Full Name must contain only letters, spaces, hyphens, and apostrophes (e.g., 'Jane Doe'). Numbers and symbols are not allowed."

    # Must contain at least 2 alphabetic letters
    alpha_chars = [c for c in clean if c.isalpha()]
    if len(alpha_chars) < 2:
        return False, "Full Name must contain at least 2 alphabetic letters."

    # Cannot start or end with punctuation
    if clean[0] in "-.'" or clean[-1] in "-'":
        return False, "Full Name cannot start or end with a hyphen, period, or apostrophe."

    # Reject consecutive punctuation or spaces
    if any(sym * 2 in clean for sym in ("-", "'", "..", "  ")):
        return False, "Full Name cannot contain consecutive hyphens, apostrophes, or multiple spaces."

    # Reject repeating character spam (e.g. 'aaaaaa', 'zzzzzz')
    lower_alphas = [c.lower() for c in alpha_chars]
    if len(clean) >= 4 and len(set(lower_alphas)) < 2:
        return False, "Please enter a realistic human name (repeated characters are not allowed)."

    return True, ""


def validate_email(email: str) -> Tuple[bool, str]:
    """
    Validates email format with real-world RFC standards and Gmail-specific constraints.
    - For Gmail: enforces 6-30 character username length, letters/numbers/dots only, no consecutive dots.
    - For all emails: enforces standard RFC domain, TLD structure, and disallows spaces or illegal characters.
    """
    if not email or not isinstance(email, str):
        return False, "Email address cannot be empty."

    clean = email.strip()

    # Must not contain whitespace
    if any(c.isspace() for c in clean):
        return False, "Email address cannot contain spaces."

    # Must contain exactly one '@'
    if clean.count("@") != 1:
        return False, "Please enter a valid email address with a single '@' symbol (e.g., 'student@university.edu' or 'jane.doe2024@gmail.com')."

    # GMAIL-SPECIFIC CONSTRAINTS (check leading/trailing/consecutive dots clearly before regex)
    username_pre, domain_pre = clean.split("@", 1)
    if domain_pre.lower() in ("gmail.com", "googlemail.com") and username_pre:
        if ".." in username_pre:
            return False, "Email username cannot contain consecutive periods ('..')."
        if username_pre.startswith(".") or username_pre.endswith("."):
            return False, "Invalid Gmail address: Gmail usernames cannot start or end with a period."

    # Match RFC general format
    if not EMAIL_GENERAL_REGEX.match(clean):
        return False, "Please enter a valid email address format (e.g., 'student@university.edu' or 'candidate@gmail.com')."

    username, domain = clean.split("@", 1)
    domain_lower = domain.lower()

    # Username constraints
    if ".." in username:
        return False, "Email username cannot contain consecutive periods ('..')."

    # Domain constraints
    if ".." in domain or domain.startswith(".") or domain.endswith("."):
        return False, "Email domain cannot have consecutive or trailing periods."

    parts = domain.split(".")
    if any(len(p) == 0 for p in parts):
        return False, "Email domain is invalid."

    tld = parts[-1]
    if len(tld) < 2 or not tld.isalpha():
        return False, "Email domain must end with a valid extension (e.g., .com, .edu, .org, .in)."

    # GMAIL-SPECIFIC CONSTRAINTS
    # Google requires 6-30 characters, only letters, numbers, and periods for @gmail.com / @googlemail.com
    if domain_lower in ("gmail.com", "googlemail.com"):
        # Gmail usernames: allowed characters are only alphanumeric and dot
        gmail_allowed = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.")
        if not set(username).issubset(gmail_allowed):
            return False, "Invalid Gmail address: Gmail usernames can only contain letters (a-z), numbers (0-9), and periods (e.g., 'jane.doe2024@gmail.com')."

        if len(username) < 6 or len(username) > 30:
            return False, f"Invalid Gmail address: Gmail usernames must be between 6 and 30 characters long (got {len(username)} characters)."

        if username.startswith(".") or username.endswith("."):
            return False, "Invalid Gmail address: Gmail usernames cannot start or end with a period."

    return True, ""


def validate_password(password: str) -> Tuple[bool, str]:
    """
    Validates real-world password security.
    Requires at least 6 characters, at least one letter, and at least one number.
    Rejects pure whitespace, all-numeric, and all-alphabetic trivial passwords.
    """
    if not password or not isinstance(password, str):
        return False, "Password cannot be empty."

    if len(password) < 6:
        return False, "Password must be at least 6 characters long."

    if len(password) > 128:
        return False, "Password cannot exceed 128 characters."

    if password.strip() != password or not password.strip():
        return False, "Password cannot contain leading or trailing spaces."

    has_alpha = any(c.isalpha() for c in password)
    has_digit = any(c.isdigit() for c in password)

    if not (has_alpha and has_digit):
        return False, "Password must contain both letters and numbers (e.g., 'Pass123')."

    # Disallow trivial passwords
    trivial = {"password", "123456", "12345678", "qwerty", "abcdef"}
    if password.lower() in trivial:
        return False, "Password is too common. Please choose a stronger password."

    return True, ""


def validate_course_name(course: str) -> Tuple[bool, str]:
    """
    Validates realistic degree / course / major title.
    Rejects pure numbers, pure symbols, or empty input.
    """
    if not course or not isinstance(course, str):
        return False, "Course / Degree Major cannot be empty."

    clean = course.strip()
    if len(clean) < 2:
        return False, "Course / Degree Major must be at least 2 characters long."
    if len(clean) > 80:
        return False, "Course / Degree Major cannot exceed 80 characters."

    # Must contain at least 2 alphabetic characters
    alpha_chars = [c for c in clean if c.isalpha()]
    if len(alpha_chars) < 2:
        return False, "Course / Degree Major must contain at least 2 alphabetic letters (e.g., 'Computer Science')."

    # Reject invalid characters
    if not set(clean).issubset(COURSE_ALLOWED_CHARS):
        return False, "Course / Degree Major contains invalid characters. Use letters, spaces, and standard academic terms (e.g., 'Computer Science and Engineering')."

    return True, ""


def validate_dropdown_field(value: Any, allowed_options: List[str], field_label: str) -> Tuple[bool, str]:
    """Validates that a selected option belongs to the allowed system choices."""
    if not value or str(value).strip() not in allowed_options:
        return False, f"Please select a valid {field_label} from the available options."
    return True, ""


def validate_student_profile(data: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """
    Validates all required student profile fields using strict real-world rules.
    Returns: (is_valid, list_of_error_messages)
    """
    errors = []

    # 1. Full Name validation
    name_val = data.get("name")
    ok_name, name_msg = validate_full_name(name_val)
    if not ok_name:
        errors.append(name_msg)

    # 2. Email validation (RFC & Gmail constraints)
    email_val = data.get("email")
    ok_email, email_msg = validate_email(email_val)
    if not ok_email:
        errors.append(email_msg)

    # 3. Course / Degree Major validation (Optional for general multi-domain signup if omitted)
    course_val = data.get("course")
    if course_val is not None and str(course_val).strip() != "":
        ok_course, course_msg = validate_course_name(course_val)
        if not ok_course:
            errors.append(course_msg)
    elif "course" in data:
        # Explicitly passed empty course string
        ok_course, course_msg = validate_course_name(course_val)
        if not ok_course:
            errors.append(course_msg)

    # 4. Education Level dropdown validation (supports legacy & multi-domain general education options)
    edu_val = data.get("education")
    if edu_val is not None or "education" in data:
        ok_edu, edu_msg = validate_dropdown_field(edu_val, EDUCATION_LEVELS, "Education Level")
        if not ok_edu:
            errors.append(edu_msg)

    # 5. Target Job Role (Optional — field selection moved to Home Dashboard)
    role_val = data.get("target_role")
    if role_val is not None and str(role_val).strip() != "":
        # Accept either legacy JOB_ROLES or any specific career field
        from database.taxonomy import get_all_specific_fields
        allowed_roles = list(JOB_ROLES) + get_all_specific_fields() + ["Not Selected Yet"]
        ok_role, role_msg = validate_dropdown_field(role_val, allowed_roles, "Target Job Role")
        if not ok_role:
            errors.append(role_msg)

    # 6. Experience Level dropdown validation
    exp_val = data.get("experience_level")
    if exp_val is not None or "experience_level" in data:
        ok_exp, exp_msg = validate_dropdown_field(exp_val, EXPERIENCE_LEVELS, "Experience Level")
        if not ok_exp:
            errors.append(exp_msg)

    # 7. Preferred Programming Language (Optional — only relevant for Technical & IT)
    lang_val = data.get("preferred_language")
    if lang_val is not None and str(lang_val).strip() != "" and lang_val != "Not Applicable":
        ok_lang, lang_msg = validate_dropdown_field(lang_val, PROGRAMMING_LANGUAGES, "Preferred Programming Language")
        if not ok_lang:
            errors.append(lang_msg)

    return len(errors) == 0, errors


def validate_scores(scores: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """
    Validates that all 10 topics are present and their scores are between 0 and 100.
    """
    errors = []
    if not isinstance(scores, dict):
        return False, ["Scores must be provided as a dictionary."]

    for topic in TOPICS:
        if topic not in scores:
            errors.append(f"Missing score for topic: '{topic}'.")
            continue
        val = scores[topic]
        try:
            num = float(val)
            if num < 0.0 or num > 100.0:
                errors.append(f"Score for '{topic}' must be between 0 and 100 (got {val}).")
        except (ValueError, TypeError):
            errors.append(f"Score for '{topic}' must be a valid number.")

    return len(errors) == 0, errors


def validate_question(data: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """Validates question schema before database insertion across all career domains and subjects."""
    from database.taxonomy import (
        SUBJECTS,
        SUBJECT_TOPICS_MAP,
        FIELD_SUBJECTS_TOPICS,
        DIFFICULTY_LEVELS,
        QUESTION_TYPES,
        MULTI_DOMAIN_QUESTION_TYPES,
        normalize_difficulty,
        normalize_question_type,
    )
    errors = []
    if not data.get("question") or len(str(data["question"]).strip()) < 10:
        errors.append("Question text must be at least 10 characters long.")

    # Validate Topic (supports 10 core TOPICS, 18 CS subjects, and all multi-domain field topics)
    topic_val = data.get("topic")
    all_valid_topics = set(TOPICS)
    for t_list in SUBJECT_TOPICS_MAP.values():
        all_valid_topics.update(t_list)
    for field_map in FIELD_SUBJECTS_TOPICS.values():
        for t_list in field_map.values():
            all_valid_topics.update(t_list)

    # Allow explicit multi-domain topics or non-empty custom topics when field_category is provided
    has_domain_context = bool(data.get("field_category") or data.get("specific_field"))
    if not topic_val or (topic_val not in all_valid_topics and not (has_domain_context and len(str(topic_val).strip()) >= 2)):
        errors.append(f"Topic '{topic_val}' is not recognized.")

    # Validate Difficulty
    diff_val = data.get("difficulty")
    valid_diffs = set(DIFFICULTY_LEVELS) | {"BEGINNER", "INTERMEDIATE", "ADVANCED", "easy", "hard"}
    if not diff_val or (diff_val not in valid_diffs and normalize_difficulty(diff_val) not in DIFFICULTY_LEVELS):
        errors.append(f"Difficulty must be one of: {', '.join(DIFFICULTY_LEVELS)}.")

    # Validate Question Type (supports legacy 7 technical types + multi-domain interview types)
    qtype_val = data.get("question_type")
    valid_qtypes = (
        set(QUESTION_TYPES)
        | set(MULTI_DOMAIN_QUESTION_TYPES)
        | {"Conceptual", "Programming", "Scenario-Based", "MCQ", "Coding", "Problem-Solving", "HR", "Situational", "Current Affairs"}
    )
    if not qtype_val or (
        qtype_val not in valid_qtypes
        and normalize_question_type(qtype_val) not in MULTI_DOMAIN_QUESTION_TYPES
    ):
        errors.append(f"Question Type must be one of: {', '.join(MULTI_DOMAIN_QUESTION_TYPES)}.")

    ans_val = data.get("correct_answer") or data.get("expected_answer") or data.get("answer") or data.get("sample_answer")
    if not ans_val or len(str(ans_val).strip()) < 5:
        errors.append("Suggested answer must be at least 5 characters long.")

    if not data.get("explanation") or len(str(data["explanation"]).strip()) < 10:
        errors.append("Explanation must be at least 10 characters long.")

    return len(errors) == 0, errors
