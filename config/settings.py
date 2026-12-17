"""Application configuration settings for AI INTERVIEW PREPARATION SYSTEM."""
import os
from pathlib import Path
from typing import Tuple
from dotenv import load_dotenv

APP_NAME = "AI INTERVIEW PREPARATION SYSTEM"

# Base directory of the project
BASE_DIR = Path(__file__).resolve().parent.parent

# Load .env file for local development (does not override OS environment variables)
load_dotenv(dotenv_path=BASE_DIR / ".env")

DEFAULT_MONGODB_URI = "mongodb://localhost:27017"
DEFAULT_MONGODB_DATABASE = "ai_interview_system"

_NESTED_SECRET_ALIASES = {
    "MONGODB_URI": (("mongodb", "uri"), ("mongodb", "MONGODB_URI"), ("mongo", "uri"), ("database", "uri")),
    "MONGODB_DATABASE": (("mongodb", "database"), ("mongodb", "MONGODB_DATABASE"), ("mongo", "database"), ("database", "name")),
    "ADMIN_EMAIL": (("admin", "email"), ("admin", "ADMIN_EMAIL")),
    "ADMIN_PASSWORD": (("admin", "password"), ("admin", "ADMIN_PASSWORD")),
}


def get_config_value(key: str, default: str = "") -> str:
    """
    Retrieves a configuration setting securely:
    1. Streamlit Community Cloud / local `st.secrets` (top-level key or nested section)
    2. Environment variable (including local `.env`)
    3. Provided fallback default
    """
    try:
        import streamlit as st
        secrets = getattr(st, "secrets", None)
        if secrets is not None:
            if key in secrets and secrets[key] is not None:
                val = str(secrets[key]).strip()
                if val:
                    return val
            for section, subkey in _NESTED_SECRET_ALIASES.get(key, ()):
                if section in secrets:
                    sec_obj = secrets[section]
                    if hasattr(sec_obj, "__contains__") and subkey in sec_obj and sec_obj[subkey] is not None:
                        val = str(sec_obj[subkey]).strip()
                        if val:
                            return val
    except Exception:
        pass

    env_val = os.getenv(key)
    if env_val is not None and env_val.strip():
        return env_val.strip()
    return default


def get_mongodb_uri() -> str:
    """Returns MONGODB_URI from st.secrets, environment/.env, or local default."""
    return get_config_value("MONGODB_URI", DEFAULT_MONGODB_URI)


def get_mongodb_database() -> str:
    """Returns MONGODB_DATABASE from st.secrets, environment/.env, or default."""
    return get_config_value("MONGODB_DATABASE", DEFAULT_MONGODB_DATABASE)


# Real MongoDB Database Configuration
# Primary local default: mongodb://localhost:27017
# Cloud deployment: configured via Streamlit secrets (st.secrets) or MONGODB_URI env var
MONGODB_URI = get_mongodb_uri()
MONGODB_DATABASE = get_mongodb_database()

# Administrator Credentials (Configured via st.secrets or environment variables; fail closed when unset)
ADMIN_EMAIL = get_config_value("ADMIN_EMAIL", "").strip()
ADMIN_PASSWORD = get_config_value("ADMIN_PASSWORD", "")

from database.taxonomy import (
    SUBJECTS,
    SUBJECT_TOPICS_MAP,
    TOPIC_SUBTOPICS_MAP,
    DIFFICULTY_LEVELS,
    QUESTION_TYPES,
    MULTI_DOMAIN_QUESTION_TYPES,
    CAREER_CATEGORIES,
    TARGET_ROLES,
    normalize_difficulty,
    normalize_question_type,
    get_topics_for_subject,
    get_subtopics_for_topic,
)

# Technical Assessment Topics for ML Model & Diagnostics (10 Core Disciplines)
# Preserved strictly for compatibility with Decision Tree Classifier & Evaluation
TOPICS = [
    "Python Programming",
    "Data Structures and Algorithms",
    "Object-Oriented Programming",
    "Database Management Systems",
    "SQL and MongoDB",
    "Operating Systems",
    "Computer Networks",
    "Machine Learning",
    "Data Analysis",
    "Problem-Solving Skills",
]

# Classification Thresholds
STRONG_THRESHOLD = 80.0
MODERATE_THRESHOLD = 50.0

# Supported Job Roles
JOB_ROLES = [
    "Software Engineer",
    "Backend Developer",
    "Full Stack Developer",
    "Frontend Developer",
    "Data Scientist",
    "Machine Learning Engineer",
    "Data Analyst",
    "DevOps / Infrastructure Engineer",
]

EXPERIENCE_LEVELS = [
    "Student / College Fresher",
    "Entry-Level (0-1 years)",
    "Junior Professional (1-2 years)",
    "Junior Developer (1-2 years)",
    "Mid-Level Professional (2+ years)",
    "Mid-Level Developer (2+ years)",
    "Experienced / Career Switcher",
]

EDUCATION_LEVELS = [
    "Bachelor's Degree (Graduate)",
    "Master's / Postgraduate Degree",
    "B.Tech / B.E. (Computer Science / IT)",
    "B.Tech / B.E. (Other Engineering)",
    "BCA / MCA",
    "B.Sc / M.Sc (Computer Science / Data Science)",
    "Medical / Pharmacy / Nursing Degree",
    "Law Degree (LLB / LLM)",
    "MBA / Management Degree",
    "B.Ed / M.Ed / Education",
    "Doctoral / Ph.D.",
    "Other Technical Degree",
    "Diploma / Other Qualification",
]

PROGRAMMING_LANGUAGES = [
    "Python",
    "Java",
    "C",
    "C++",
    "JavaScript",
    "SQL",
    "HTML/CSS",
]

# Readiness Target Classes (Decision Tree Model Target)
READINESS_CLASSES = [
    "Beginner / Needs Improvement",
    "Intermediate / Partially Ready",
    "Interview Ready",
]

# Grouped Technical Subject Categories for Assessment
TOPIC_CATEGORIES = {
    "💻 Software Development & Core Fundamentals": [
        "Python Programming",
        "Data Structures and Algorithms",
        "Object-Oriented Programming",
        "Problem-Solving Skills",
    ],
    "⚙️ Systems & Infrastructure Engineering": [
        "Operating Systems",
        "Computer Networks",
        "Database Management Systems",
        "SQL and MongoDB",
    ],
    "🧠 Data Science & Applied Intelligence": [
        "Machine Learning",
        "Data Analysis",
    ],
}

# Detailed Descriptions for each Technical Subject
TOPIC_DESCRIPTIONS = {
    "Python Programming": "Syntax, built-in data types, functions, OOP, decorators, generators, and standard library best practices.",
    "Data Structures and Algorithms": "Linear/non-linear structures (arrays, trees, graphs, heaps), algorithm paradigms, and Big-O computational complexity.",
    "Object-Oriented Programming": "Core principles (encapsulation, abstraction, inheritance, polymorphism), design patterns, and SOLID architecture.",
    "Database Management Systems": "Relational theory, schema normalization (1NF-BCNF), ACID properties, indexing, and transaction management.",
    "SQL and MongoDB": "Structured relational querying (JOINs, aggregations) paired with NoSQL document schemas, indexing, and CRUD pipelines.",
    "Operating Systems": "Process scheduling, thread concurrency, memory management, virtual memory/paging, deadlocks, and system calls.",
    "Computer Networks": "Network models (OSI / TCP-IP), protocol mechanics (TCP, UDP, HTTP/S, DNS), socket communication, and routing.",
    "Machine Learning": "Supervised/unsupervised techniques, model evaluation (precision, recall, ROC-AUC), decision trees, and regularized learning.",
    "Data Analysis": "Data wrangling, statistical analysis (variance, distributions, hypothesis testing), and exploratory visualization.",
    "Problem-Solving Skills": "Algorithmic thinking, translating ambiguous technical specifications into efficient, modular, and resilient code.",
}

# Structured Scoring Meaning & Concrete Examples
SCORE_LEVEL_GUIDE = [
    {
        "range": "0 – 25",
        "tier": "Beginner",
        "meaning": "Conceptual or surface-level exposure only.",
        "example": "Recognizes terminology but cannot write working solutions or debug without step-by-step assistance.",
        "badge_color": "🔴",
    },
    {
        "range": "26 – 50",
        "tier": "Basic understanding",
        "meaning": "Understands fundamental syntax and standard patterns.",
        "example": "Can implement straightforward logic; struggles with edge cases, optimizations, or non-trivial problems.",
        "badge_color": "🟡",
    },
    {
        "range": "51 – 75",
        "tier": "Good understanding",
        "meaning": "Independent problem solver with practical competence.",
        "example": "Comfortably writes modular code, explains trade-offs, and solves typical medium interview problems.",
        "badge_color": "🔵",
    },
    {
        "range": "76 – 100",
        "tier": "Advanced understanding",
        "meaning": "Deep architectural mastery and optimization expertise.",
        "example": "Analyzes complex edge cases, understands runtime internals/memory models, and delivers highly optimized solutions.",
        "badge_color": "🟢",
    },
]

# Machine Learning Artifact Paths
MODELS_DIR = BASE_DIR / "models"
MODEL_PATH = MODELS_DIR / "readiness_model.joblib"
MODEL_METADATA_PATH = MODELS_DIR / "model_metadata.json"
SYNTHETIC_DATASET_PATH = MODELS_DIR / "synthetic_training_dataset.csv"

# Online Question Fetching, Ingestion & Caching Configuration (API keys strictly via .env)
ONLINE_FETCH_ENABLED = os.getenv("ONLINE_FETCH_ENABLED", "true").strip().lower() in ("1", "true", "yes")
ONLINE_FETCH_TIMEOUT_SECONDS = int(os.getenv("ONLINE_FETCH_TIMEOUT_SECONDS", "8") or 8)
ONLINE_FETCH_MAX_RETRIES = int(os.getenv("ONLINE_FETCH_MAX_RETRIES", "2") or 2)
CURRENT_AFFAIRS_FRESHNESS_DAYS = int(os.getenv("CURRENT_AFFAIRS_FRESHNESS_DAYS", "14") or 14)

INGESTION_BATCH_SIZE = int(os.getenv("INGESTION_BATCH_SIZE", "8") or 8)
INGESTION_REQUEST_DELAY_SECONDS = float(os.getenv("INGESTION_REQUEST_DELAY_SECONDS", "0.4") or 0.4)
INGESTION_SCHEDULE_INTERVAL_HOURS = int(os.getenv("INGESTION_SCHEDULE_INTERVAL_HOURS", "24") or 24)
SIMILARITY_DUPLICATE_THRESHOLD = float(os.getenv("SIMILARITY_DUPLICATE_THRESHOLD", "0.88") or 0.88)

STACKEXCHANGE_API_KEY = get_config_value("STACKEXCHANGE_API_KEY", "")
TAVILY_API_KEY = get_config_value("TAVILY_API_KEY", "")
NEWS_API_KEY = get_config_value("NEWS_API_KEY", "")
GEMINI_API_KEY = get_config_value("GEMINI_API_KEY", "")
