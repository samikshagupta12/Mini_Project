"""
Collection accessors, index management, document validation, and schema helpers.
Manages permanent collections and indexes for Real MongoDB.
"""
from datetime import datetime, timezone
from typing import Optional, Dict, Any, List
from bson import ObjectId
from pymongo.database import Database
from pymongo.collection import Collection
import pymongo
import logging

from database.connection import get_database

logger = logging.getLogger(__name__)


def to_object_id(val: Any) -> Optional[ObjectId]:
    """Converts a string or ObjectId to ObjectId safely."""
    if isinstance(val, ObjectId):
        return val
    if isinstance(val, str) and ObjectId.is_valid(val):
        return ObjectId(val)
    return None


def serialize_doc(doc: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Recursively converts ObjectId and datetime fields into strings for UI display."""
    if doc is None:
        return None
    res = {}
    for k, v in doc.items():
        if isinstance(v, ObjectId):
            res[k] = str(v)
        elif isinstance(v, datetime):
            res[k] = v.isoformat()
        elif isinstance(v, dict):
            res[k] = serialize_doc(v)
        elif isinstance(v, list):
            res[k] = [serialize_doc(i) if isinstance(i, dict) else (str(i) if isinstance(i, ObjectId) else i) for i in v]
        else:
            res[k] = v
    return res


# Collection getters
def get_students_collection(db: Optional[Database] = None) -> Optional[Collection]:
    db = db if db is not None else get_database()
    return db["students"] if db is not None else None


def get_questions_collection(db: Optional[Database] = None) -> Optional[Collection]:
    """Retrieves the centralized 'interview_questions' collection in Real MongoDB."""
    db = db if db is not None else get_database()
    return db["interview_questions"] if db is not None else None


def get_assessments_collection(db: Optional[Database] = None) -> Optional[Collection]:
    db = db if db is not None else get_database()
    return db["assessments"] if db is not None else None


def get_readiness_collection(db: Optional[Database] = None) -> Optional[Collection]:
    db = db if db is not None else get_database()
    return db["readiness_predictions"] if db is not None else None


def get_roadmaps_collection(db: Optional[Database] = None) -> Optional[Collection]:
    db = db if db is not None else get_database()
    return db["learning_roadmaps"] if db is not None else None


def get_practice_sessions_collection(db: Optional[Database] = None) -> Optional[Collection]:
    """Retrieves the 'practice_sessions' collection storing student practice test attempts."""
    db = db if db is not None else get_database()
    return db["practice_sessions"] if db is not None else None


def get_mock_tests_collection(db: Optional[Database] = None) -> Optional[Collection]:
    """Retrieves 'active_mock_tests' storing server-side timer deadlines and temporary test answers."""
    db = db if db is not None else get_database()
    return db["active_mock_tests"] if db is not None else None


def get_sessions_collection(db: Optional[Database] = None) -> Optional[Collection]:
    """User sessions collection for secure login persistence."""
    db = db if db is not None else get_database()
    return db["user_sessions"] if db is not None else None


def get_research_data_collection(db: Optional[Database] = None) -> Optional[Collection]:
    """Anonymized assessment & outcome records collected for academic model evaluation."""
    db = db if db is not None else get_database()
    return db["anonymized_research_data"] if db is not None else None


def get_sources_collection(db: Optional[Database] = None) -> Optional[Collection]:
    """Stores configured online question providers, permissions, and collection stats."""
    db = db if db is not None else get_database()
    return db["question_sources"] if db is not None else None


def get_ingestion_jobs_collection(db: Optional[Database] = None) -> Optional[Collection]:
    """Stores batch & scheduled online ingestion job status, metrics, and checkpoints."""
    db = db if db is not None else get_database()
    return db["ingestion_jobs"] if db is not None else None


def get_categories_collection(db: Optional[Database] = None) -> Optional[Collection]:
    """Stores expandable career categories, fields, subjects, and topics dynamically."""
    db = db if db is not None else get_database()
    return db["question_categories"] if db is not None else None


def get_reviews_collection(db: Optional[Database] = None) -> Optional[Collection]:
    """Stores administrator verification, approval, rejection, and reclassification audit logs."""
    db = db if db is not None else get_database()
    return db["question_reviews"] if db is not None else None


def get_pyq_questions_collection(db: Optional[Database] = None) -> Optional[Collection]:
    """Stores verified Original Previous Year Questions (PYQs) separately from practice/AI prompts."""
    db = db if db is not None else get_database()
    return db["pyq_questions"] if db is not None else None


def get_pyq_import_jobs_collection(db: Optional[Database] = None) -> Optional[Collection]:
    """Stores audit trail & extraction metrics for official PYQ PDF/archive import runs."""
    db = db if db is not None else get_database()
    return db["pyq_import_jobs"] if db is not None else None


def get_pyq_bookmarks_collection(db: Optional[Database] = None) -> Optional[Collection]:
    """Stores student-specific Original PYQ bookmarks."""
    db = db if db is not None else get_database()
    return db["pyq_bookmarks"] if db is not None else None


# MongoDB Document Validation Schema for interview_questions
INTERVIEW_QUESTIONS_SCHEMA = {
    "$jsonSchema": {
        "bsonType": "object",
        "required": [
            "question_id",
            "subject",
            "topic",
            "difficulty",
            "question_type",
            "question",
            "is_active",
        ],
        "properties": {
            "question_id": {
                "bsonType": "string",
                "description": "Unique, permanent business identifier for the question (e.g. PY-BEG-001 or UPSC-INT-001)",
            },
            "field_category": {
                "bsonType": ["string", "null"],
                "description": "Career domain category (e.g. Government and Civil Services, Technical and IT, Engineering, etc.)",
            },
            "specific_field": {
                "bsonType": ["string", "null"],
                "description": "Target interview career field (e.g. UPSC Civil Services (IAS, IPS, IFS, etc.), Civil Engineering, Software Developer)",
            },
            "subject": {
                "bsonType": "string",
                "description": "Subject or interview area within the selected career field",
            },
            "topic": {
                "bsonType": "string",
                "description": "Specific topic within the subject",
            },
            "subtopic": {
                "bsonType": ["string", "null"],
                "description": "Granular subtopic area",
            },
            "difficulty": {
                "bsonType": "string",
                "description": "Difficulty level: Beginner, Intermediate, or Advanced",
            },
            "question_type": {
                "bsonType": "string",
                "description": "Category of question: MCQ, Coding, HR, Situational, Current Affairs, Subject-Specific, etc.",
            },
            "target_role": {
                "bsonType": ["string", "null"],
                "description": "Primary job role target",
            },
            "question": {
                "bsonType": "string",
                "description": "Full problem or interview question prompt",
            },
            "options": {
                "bsonType": ["array", "object", "null"],
                "description": "4-option dictionary {'A','B','C','D'} or list for MCQs, null for Subjective",
            },
            "correct_answer": {
                "bsonType": ["string", "null"],
                "description": "Correct option letter ('A'..'D') or text for MCQs; null for Subjective",
            },
            "expected_answer": {
                "bsonType": ["string", "null"],
                "description": "Structured expected answer / key points evaluated in interview",
            },
            "sample_answer": {
                "bsonType": ["string", "null"],
                "description": "Ideal sample interview response",
            },
            "explanation": {
                "bsonType": ["string", "null"],
                "description": "In-depth explanation, rubric guidance, or breakdown",
            },
            "sample_code": {
                "bsonType": ["string", "null"],
                "description": "Sample solution code where applicable",
            },
            "expected_output": {
                "bsonType": ["string", "null"],
                "description": "Expected execution output for coding/prediction questions",
            },
            "tags": {
                "bsonType": ["array", "null"],
                "description": "Categorical indexing tags",
            },
            "marks": {
                "bsonType": ["int", "double", "long", "null"],
                "description": "Point weight or marks allocated to this question",
            },
            "estimated_time": {
                "bsonType": ["int", "double", "long", "null"],
                "description": "Estimated completion time in minutes",
            },
            "is_active": {
                "bsonType": "bool",
                "description": "Soft deletion / active availability flag",
            },
            "source_name": {
                "bsonType": ["string", "null"],
                "description": "Attribution source name for curated or online-fetched questions",
            },
            "source_url": {
                "bsonType": ["string", "null"],
                "description": "Original source URL for online-fetched questions",
            },
            "source_type": {
                "bsonType": ["string", "null"],
                "description": "Origin type: Seed, Admin, or Online",
            },
            "source_date": {
                "bsonType": ["string", "null"],
                "description": "Publication/source date (retained for Current Affairs questions)",
            },
            "source_published_date": {
                "bsonType": ["string", "null"],
                "description": "Canonical alias for source publication date",
            },
            "question_text": {
                "bsonType": ["string", "null"],
                "description": "Canonical alias for full question prompt",
            },
            "fingerprint": {
                "bsonType": ["string", "null"],
                "description": "Normalized SHA-256 fingerprint used for duplicate prevention",
            },
            "content_fingerprint": {
                "bsonType": ["string", "null"],
                "description": "Canonical alias for SHA-256 content fingerprint",
            },
            "verified": {
                "bsonType": ["bool", "null"],
                "description": "Whether answer & rubric have been verified",
            },
            "verification_status": {
                "bsonType": ["string", "null"],
                "description": "Pending, Approved, or Rejected",
            },
            "fetched_at": {
                "bsonType": ["date", "string", "null"],
                "description": "BSON timestamp when fetched from online provider",
            },
            "collected_at": {
                "bsonType": ["date", "string", "null"],
                "description": "BSON timestamp when collected by ingestion pipeline",
            },
            "last_verified_at": {
                "bsonType": ["date", "string", "null"],
                "description": "BSON timestamp when last verified by administrator or provider",
            },
            "created_at": {
                "bsonType": ["date", "string", "null"],
                "description": "Timestamp when question was created",
            },
            "updated_at": {
                "bsonType": ["date", "string", "null"],
                "description": "Timestamp of most recent update",
            },
        },
    }
}


def apply_questions_schema_validation(db: Database) -> bool:
    """Applies document validation rules to the interview_questions collection."""
    try:
        col_names = db.list_collection_names()
        if "interview_questions" not in col_names:
            db.create_collection("interview_questions", validator=INTERVIEW_QUESTIONS_SCHEMA)
            logger.info("Created 'interview_questions' collection with document schema validation.")
        else:
            db.command({
                "collMod": "interview_questions",
                "validator": INTERVIEW_QUESTIONS_SCHEMA,
                "validationLevel": "moderate",
            })
            logger.info("Updated 'interview_questions' collection validation rules.")
        return True
    except Exception as e:
        logger.warning(f"Could not apply document schema validation (often restricted on shared Atlas clusters): {e}")
        return False


def init_db_indexes(db: Optional[Database] = None) -> bool:
    """
    Initializes required single and compound indexes across all Real MongoDB collections:
    - subject, topic, difficulty, question_type, target_role, question_id, is_active
    - Compound indexes for high-frequency filter combinations
    - Text index for keyword search
    - Student unique email index
    - Practice sessions and assessment history indexes
    """
    db = db if db is not None else get_database()
    if db is None:
        return False

    try:
        # 1. Apply document validation to interview_questions
        apply_questions_schema_validation(db)

        # 2. interview_questions collection indexes
        q_col = db["interview_questions"]
        
        # Unique business key
        q_col.create_index("question_id", unique=True, name="idx_question_id_unique")
        q_col.create_index("fingerprint", unique=True, sparse=True, name="idx_fingerprint_unique")
        q_col.create_index("content_fingerprint", unique=True, sparse=True, name="idx_content_fingerprint_unique")
        
        # Single field indexes
        q_col.create_index("field_category", name="idx_field_category")
        q_col.create_index("specific_field", name="idx_specific_field")
        q_col.create_index("subject", name="idx_subject")
        q_col.create_index("topic", name="idx_topic")
        q_col.create_index("difficulty", name="idx_difficulty")
        q_col.create_index("question_type", name="idx_question_type")
        q_col.create_index("target_role", name="idx_target_role")
        q_col.create_index("is_active", name="idx_is_active")
        q_col.create_index("source_type", name="idx_source_type")
        q_col.create_index("verified", name="idx_verified")
        q_col.create_index("verification_status", name="idx_verification_status")
        q_col.create_index("fetched_at", name="idx_fetched_at")
        q_col.create_index("collected_at", name="idx_collected_at")
        q_col.create_index("created_at", name="idx_created_at")

        # Compound indexes for common multi-domain & subject filter combinations (Performance Optimization)
        q_col.create_index(
            [("specific_field", pymongo.ASCENDING), ("subject", pymongo.ASCENDING), ("difficulty", pymongo.ASCENDING), ("question_type", pymongo.ASCENDING), ("is_active", pymongo.ASCENDING)],
            name="idx_field_subj_diff_qtype_active"
        )
        q_col.create_index(
            [("field_category", pymongo.ASCENDING), ("specific_field", pymongo.ASCENDING), ("difficulty", pymongo.ASCENDING), ("is_active", pymongo.ASCENDING)],
            name="idx_cat_field_diff_active"
        )
        q_col.create_index(
            [("specific_field", pymongo.ASCENDING), ("subject", pymongo.ASCENDING), ("topic", pymongo.ASCENDING), ("difficulty", pymongo.ASCENDING), ("is_active", pymongo.ASCENDING)],
            name="idx_field_subj_topic_diff_active"
        )
        q_col.create_index(
            [("field_category", pymongo.ASCENDING), ("subject", pymongo.ASCENDING), ("question_type", pymongo.ASCENDING), ("is_active", pymongo.ASCENDING)],
            name="idx_cat_subj_type_active"
        )
        q_col.create_index(
            [("subject", pymongo.ASCENDING), ("difficulty", pymongo.ASCENDING), ("is_active", pymongo.ASCENDING)],
            name="idx_subject_diff_active"
        )
        q_col.create_index(
            [("subject", pymongo.ASCENDING), ("topic", pymongo.ASCENDING), ("difficulty", pymongo.ASCENDING), ("is_active", pymongo.ASCENDING)],
            name="idx_subject_topic_diff_active"
        )
        q_col.create_index(
            [("subject", pymongo.ASCENDING), ("question_type", pymongo.ASCENDING), ("difficulty", pymongo.ASCENDING), ("is_active", pymongo.ASCENDING)],
            name="idx_subject_type_diff_active"
        )
        q_col.create_index(
            [("difficulty", pymongo.ASCENDING), ("is_active", pymongo.ASCENDING)],
            name="idx_diff_active"
        )
        q_col.create_index(
            [("is_active", pymongo.ASCENDING), ("created_at", pymongo.DESCENDING)],
            name="idx_active_created"
        )

        # 3. students collection: unique email index
        db["students"].create_index("email", unique=True, name="idx_student_email_unique")

        # 4. assessments collection: student_id + created_at
        db["assessments"].create_index(
            [("student_id", pymongo.ASCENDING), ("created_at", pymongo.DESCENDING)],
            name="idx_assessment_student_date"
        )

        # 5. practice_sessions collection: student_id + created_at, subject, specific_field
        db["practice_sessions"].create_index(
            [("student_id", pymongo.ASCENDING), ("created_at", pymongo.DESCENDING)],
            name="idx_practice_student_date"
        )
        db["practice_sessions"].create_index(
            [("student_id", pymongo.ASCENDING), ("subject", pymongo.ASCENDING)],
            name="idx_practice_student_subject"
        )
        db["practice_sessions"].create_index(
            [("student_id", pymongo.ASCENDING), ("specific_field", pymongo.ASCENDING), ("created_at", pymongo.DESCENDING)],
            name="idx_practice_student_field_date"
        )

        # 6. readiness_predictions collection: student_id + created_at
        db["readiness_predictions"].create_index(
            [("student_id", pymongo.ASCENDING), ("created_at", pymongo.DESCENDING)],
            name="idx_readiness_student_date"
        )

        # 7. learning_roadmaps collection: student_id + assessment_id
        db["learning_roadmaps"].create_index(
            [("student_id", pymongo.ASCENDING), ("assessment_id", pymongo.ASCENDING)],
            name="idx_roadmap_student_assessment"
        )

        # 8. user_sessions collection: session_token unique, expires_at
        db["user_sessions"].create_index("session_token", unique=True, name="idx_session_token_unique")
        db["user_sessions"].create_index([("expires_at", pymongo.ASCENDING)], name="idx_session_expires")
        db["user_sessions"].create_index([("student_id", pymongo.ASCENDING)], name="idx_session_student")

        # 9. anonymized_research_data collection: created_at
        db["anonymized_research_data"].create_index([("created_at", pymongo.DESCENDING)], name="idx_research_date")

        # 10. question_sources collection
        db["question_sources"].create_index("source_id", unique=True, name="idx_source_id_unique")
        db["question_sources"].create_index([("enabled", pymongo.ASCENDING), ("source_type", pymongo.ASCENDING)], name="idx_source_enabled_type")

        # 11. ingestion_jobs collection
        db["ingestion_jobs"].create_index("job_id", unique=True, name="idx_ingestion_job_id_unique")
        db["ingestion_jobs"].create_index([("status", pymongo.ASCENDING), ("updated_at", pymongo.DESCENDING)], name="idx_ingestion_status_updated")

        # 12. question_categories collection (dynamic expandable taxonomy)
        db["question_categories"].create_index(
            [("category_name", pymongo.ASCENDING), ("field_name", pymongo.ASCENDING)],
            unique=True,
            name="idx_dynamic_category_field_unique"
        )

        # 13. question_reviews collection (admin audit trail)
        db["question_reviews"].create_index([("question_id", pymongo.ASCENDING), ("reviewed_at", pymongo.DESCENDING)], name="idx_review_qid_date")

        # 14. active_mock_tests collection (server-side timer & anti-manipulation persistence)
        db["active_mock_tests"].create_index("attempt_id", unique=True, name="idx_mock_attempt_id_unique")
        db["active_mock_tests"].create_index(
            [("student_id", pymongo.ASCENDING), ("is_submitted", pymongo.ASCENDING), ("start_time", pymongo.DESCENDING)],
            name="idx_mock_student_submitted_start"
        )

        # 15. pyq_questions collection (Original Previous Year Questions)
        pyq_col = db["pyq_questions"]
        pyq_col.create_index("pyq_fingerprint", unique=True, name="idx_pyq_fingerprint_unique")
        pyq_col.create_index("question_id", unique=True, name="idx_pyq_question_id_unique")
        pyq_col.create_index(
            [("exam_name", pymongo.ASCENDING), ("exam_year", pymongo.DESCENDING), ("is_active", pymongo.ASCENDING)],
            name="idx_pyq_exam_year_active",
        )
        pyq_col.create_index(
            [("field_category", pymongo.ASCENDING), ("exam_name", pymongo.ASCENDING), ("exam_year", pymongo.DESCENDING), ("question_format", pymongo.ASCENDING)],
            name="idx_pyq_cat_exam_year_fmt",
        )
        pyq_col.create_index(
            [("subject", pymongo.ASCENDING), ("topic", pymongo.ASCENDING), ("exam_year", pymongo.DESCENDING)],
            name="idx_pyq_subj_topic",
        )

        # 16. pyq_import_jobs collection
        db["pyq_import_jobs"].create_index("job_id", unique=True, name="idx_pyq_job_id_unique")
        db["pyq_import_jobs"].create_index(
            [("exam_name", pymongo.ASCENDING), ("exam_year", pymongo.DESCENDING), ("created_at", pymongo.DESCENDING)],
            name="idx_pyq_job_exam_year",
        )

        # 17. pyq_bookmarks collection
        db["pyq_bookmarks"].create_index(
            [("student_id", pymongo.ASCENDING), ("pyq_id", pymongo.ASCENDING)],
            unique=True,
            name="idx_pyq_bookmark_unique",
        )

        logger.info("Successfully verified and initialized all Real MongoDB indexes.")
        return True

    except Exception as e:
        logger.warning(f"Note during index initialization: {e}")
        return False
