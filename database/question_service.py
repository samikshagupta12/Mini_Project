"""
Dynamic Question Retrieval & Management Service Layer for Real MongoDB.
Provides optimized MongoDB queries, compound filtering, server-side random sampling,
pagination, admin question CRUD, duplicate detection, statistics aggregation,
and student practice session tracking.
"""
from datetime import datetime, timezone
import re
import logging
from typing import Dict, Any, List, Optional, Tuple, Union

from bson import ObjectId
from pymongo.collection import Collection
from pymongo.database import Database
from pymongo.errors import PyMongoError, DuplicateKeyError

from database.connection import get_database
from database.collections import (
    get_questions_collection,
    get_practice_sessions_collection,
    to_object_id,
    serialize_doc,
)
from database.taxonomy import (
    normalize_difficulty,
    normalize_question_type,
    SUBJECTS,
    DIFFICULTY_LEVELS,
    QUESTION_TYPES,
    MULTI_DOMAIN_QUESTION_TYPES,
    get_category_for_field,
    expand_subject_aliases,
    expand_field_aliases,
)

logger = logging.getLogger(__name__)


# ============================================================================
# 1. DYNAMIC QUESTION RETRIEVAL & FILTERING (STUDENT & SYSTEM USE)
# ============================================================================

def build_filter_query(
    subjects: Optional[Union[str, List[str]]] = None,
    topics: Optional[Union[str, List[str]]] = None,
    difficulties: Optional[Union[str, List[str]]] = None,
    question_types: Optional[Union[str, List[str]]] = None,
    target_role: Optional[str] = None,
    is_active: Optional[bool] = True,
    search_query: Optional[str] = None,
    field_category: Optional[Union[str, List[str]]] = None,
    specific_field: Optional[Union[str, List[str]]] = None,
) -> Dict[str, Any]:
    """
    Constructs a MongoDB filter query matching exact student criteria.
    Supports multi-domain career category, specific field, single or multiple subjects,
    topics, difficulty tiers, and question types.
    """
    query: Dict[str, Any] = {}

    # 1. Active status (Soft-delete filter)
    if is_active is not None:
        query["is_active"] = is_active

    # 1b. Career Field Category Filter
    if field_category:
        if isinstance(field_category, str) and field_category.strip() and field_category != "All Categories":
            query["field_category"] = field_category.strip()
        elif isinstance(field_category, (list, tuple)) and len(field_category) > 0:
            cleaned_cats = [c.strip() for c in field_category if c and c != "All Categories"]
            if len(cleaned_cats) == 1:
                query["field_category"] = cleaned_cats[0]
            elif len(cleaned_cats) > 1:
                query["field_category"] = {"$in": cleaned_cats}

    # 1c. Specific Career Field Filter (preserves domain isolation while recognizing field synonyms)
    if specific_field:
        if isinstance(specific_field, str) and specific_field.strip() and specific_field != "All Fields":
            aliases = expand_field_aliases(specific_field.strip())
            query["specific_field"] = aliases[0] if len(aliases) == 1 else {"$in": aliases}
        elif isinstance(specific_field, (list, tuple)) and len(specific_field) > 0:
            cleaned_fields: List[str] = []
            for f in specific_field:
                if f and f != "All Fields":
                    for a in expand_field_aliases(f):
                        if a not in cleaned_fields:
                            cleaned_fields.append(a)
            if len(cleaned_fields) == 1:
                query["specific_field"] = cleaned_fields[0]
            elif len(cleaned_fields) > 1:
                query["specific_field"] = {"$in": cleaned_fields}

    # 2. Subject Filter (Single or Multiple, with canonical alias & SQL/Web topic support)
    raw_subs: List[str] = []
    if subjects:
        if isinstance(subjects, str) and subjects.strip() and subjects != "All Subjects":
            raw_subs = [subjects.strip()]
        elif isinstance(subjects, (list, tuple)) and len(subjects) > 0:
            raw_subs = [s.strip() for s in subjects if s and s != "All Subjects"]

    if raw_subs:
        # Handle Web Development subtopics cleanly when HTML/CSS/JavaScript are stored under Web Development
        if not topics and set(raw_subs) & {"HTML", "CSS", "JavaScript", "SQL"}:
            subject_or_clauses = []
            for rs in raw_subs:
                if rs in ("HTML", "CSS", "JavaScript"):
                    subject_or_clauses.append({"subject": rs})
                    subject_or_clauses.append({"subject": "Web Development", "topic": re.compile(re.escape(rs), re.IGNORECASE)})
                elif rs == "SQL":
                    subject_or_clauses.append({"subject": "SQL"})
                    subject_or_clauses.append({"subject": {"$in": ["Database Management System", "Database Management", "DBMS"]}, "topic": re.compile(r"\bSQL\b", re.IGNORECASE)})
                else:
                    aliases = expand_subject_aliases(rs)
                    subject_or_clauses.append({"subject": aliases[0] if len(aliases) == 1 else {"$in": aliases}})
            if "$or" in query:
                query = {"$and": [{"$or": query.pop("$or")}, {"$or": subject_or_clauses}, query]}
            else:
                query["$or"] = subject_or_clauses
        else:
            expanded_subs = expand_subject_aliases(raw_subs)
            if len(expanded_subs) == 1:
                query["subject"] = expanded_subs[0]
            elif len(expanded_subs) > 1:
                query["subject"] = {"$in": expanded_subs}

    # 3. Topic Filter (Single or Multiple)
    if topics:
        if isinstance(topics, str) and topics.strip() and topics != "All Topics":
            query["topic"] = topics.strip()
        elif isinstance(topics, (list, tuple)) and len(topics) > 0:
            cleaned_topics = [t.strip() for t in topics if t and t != "All Topics"]
            if cleaned_topics:
                if len(cleaned_topics) == 1:
                    query["topic"] = cleaned_topics[0]
                else:
                    query["topic"] = {"$in": cleaned_topics}

    # 4. Difficulty Filter (Single or Multiple with Case Normalization)
    if difficulties:
        if isinstance(difficulties, str) and difficulties.strip() and difficulties != "All Difficulties":
            norm_d = normalize_difficulty(difficulties)
            query["difficulty"] = {"$in": [norm_d, norm_d.upper(), norm_d.lower()]}
        elif isinstance(difficulties, (list, tuple)) and len(difficulties) > 0:
            diff_variants = []
            for d in difficulties:
                if d and d != "All Difficulties":
                    nd = normalize_difficulty(d)
                    diff_variants.extend([nd, nd.upper(), nd.lower()])
            if diff_variants:
                query["difficulty"] = {"$in": list(set(diff_variants))}

    # 5. Question Type Filter (Single or Multiple)
    if question_types:
        if isinstance(question_types, str) and question_types.strip() and question_types != "All Types":
            norm_q = normalize_question_type(question_types)
            query["question_type"] = norm_q
        elif isinstance(question_types, (list, tuple)) and len(question_types) > 0:
            cleaned_types = [normalize_question_type(q) for q in question_types if q and q != "All Types"]
            if cleaned_types:
                if len(cleaned_types) == 1:
                    query["question_type"] = cleaned_types[0]
                else:
                    query["question_type"] = {"$in": list(set(cleaned_types))}

    # 6. Target Role Filter (Optional)
    if target_role and target_role != "All Roles":
        query["$or"] = [
            {"target_role": target_role},
            {"target_role": "All"},
            {"target_role": None},
            {"target_role": {"$exists": False}},
        ]

    # 7. Text Search / Keyword Filter
    if search_query and search_query.strip():
        sq = search_query.strip()
        rgx = re.compile(re.escape(sq), re.IGNORECASE)
        text_clause = [
            {"question": rgx},
            {"tags": {"$in": [sq.lower()]}},
            {"topic": rgx},
            {"subject": rgx},
            {"question_id": rgx},
        ]
        if "$or" in query:
            query = {"$and": [{"$or": query.pop("$or")}, {"$or": text_clause}, query]}
        else:
            query["$or"] = text_clause

    return query


def retrieve_questions(
    subjects: Optional[Union[str, List[str]]] = None,
    topics: Optional[Union[str, List[str]]] = None,
    difficulties: Optional[Union[str, List[str]]] = None,
    question_types: Optional[Union[str, List[str]]] = None,
    count: int = 10,
    shuffle: bool = True,
    exclude_ids: Optional[List[str]] = None,
    skip: int = 0,
    limit: Optional[int] = None,
    projection: Optional[Dict[str, int]] = None,
    field_category: Optional[Union[str, List[str]]] = None,
    specific_field: Optional[Union[str, List[str]]] = None,
    search_query: Optional[str] = None,
    is_active: Optional[bool] = True,
) -> List[Dict[str, Any]]:
    """
    Dynamically queries MongoDB for matching interview questions across career fields.
    Uses MongoDB server-side $sample aggregation when shuffle=True for efficient random retrieval.
    Applies strict pagination and projection to avoid memory overhead.
    """
    col = get_questions_collection()
    if col is None:
        logger.error("Cannot retrieve questions: MongoDB questions collection unavailable.")
        return []

    filter_query = build_filter_query(
        subjects=subjects,
        topics=topics,
        difficulties=difficulties,
        question_types=question_types,
        is_active=is_active,
        field_category=field_category,
        specific_field=specific_field,
        search_query=search_query,
    )

    if exclude_ids and len(exclude_ids) > 0:
        filter_query["question_id"] = {"$nin": exclude_ids}

    # Default projection if not specified
    proj = projection or {
        "_id": 1,
        "question_id": 1,
        "field_category": 1,
        "specific_field": 1,
        "subject": 1,
        "topic": 1,
        "subtopic": 1,
        "difficulty": 1,
        "question_type": 1,
        "target_role": 1,
        "question": 1,
        "options": 1,
        "correct_answer": 1,
        "expected_answer": 1,
        "sample_answer": 1,
        "answer": 1,
        "explanation": 1,
        "sample_code": 1,
        "expected_output": 1,
        "time_complexity": 1,
        "space_complexity": 1,
        "tags": 1,
        "marks": 1,
        "estimated_time": 1,
        "is_active": 1,
        "source_name": 1,
        "source_url": 1,
        "source_type": 1,
        "source_date": 1,
        "fingerprint": 1,
        "verified": 1,
        "verification_status": 1,
        "fetched_at": 1,
        "last_verified_at": 1,
        "created_at": 1,
    }

    try:
        # Shuffle with server-side $sample aggregation
        if shuffle:
            target_size = min(max(count, 1), 50)
            pipeline = [
                {"$match": filter_query},
                {"$sample": {"size": target_size}},
            ]
            if proj:
                pipeline.append({"$project": proj})

            cursor = col.aggregate(pipeline)
            docs = list(cursor)
            return docs

        # Deterministic / Paginated query
        fetch_limit = limit or count
        cursor = col.find(filter_query, projection=proj).sort("created_at", -1).skip(skip).limit(fetch_limit)
        return list(cursor)

    except PyMongoError as e:
        logger.error(f"MongoDB error in retrieve_questions: {e}")
        return []


def count_matching_questions(
    subjects: Optional[Union[str, List[str]]] = None,
    topics: Optional[Union[str, List[str]]] = None,
    difficulties: Optional[Union[str, List[str]]] = None,
    question_types: Optional[Union[str, List[str]]] = None,
    is_active: Optional[bool] = True,
    search_query: Optional[str] = None,
    field_category: Optional[Union[str, List[str]]] = None,
    specific_field: Optional[Union[str, List[str]]] = None,
) -> int:
    """Returns the count of matching questions in MongoDB without loading documents."""
    col = get_questions_collection()
    if col is None:
        return 0
    query = build_filter_query(
        subjects=subjects,
        topics=topics,
        difficulties=difficulties,
        question_types=question_types,
        is_active=is_active,
        search_query=search_query,
        field_category=field_category,
        specific_field=specific_field,
    )
    try:
        return col.count_documents(query)
    except PyMongoError as e:
        logger.error(f"Error counting questions: {e}")
        return 0


# ============================================================================
# 2. QUESTION BANK ADMIN MANAGEMENT & CRUD (ADMIN OPERATIONAL LAYER)
# ============================================================================

def add_new_question(doc: Dict[str, Any]) -> Tuple[bool, str, Optional[str]]:
    """
    Inserts a newly authored question document into Real MongoDB.
    Validates document structure, generates unique ID if needed, and prevents duplicates.
    Returns: (success: bool, message: str, question_id: Optional[str])
    """
    col = get_questions_collection()
    if col is None:
        return False, "Database connection unavailable.", None

    q_id = doc.get("question_id", "").strip()
    if not q_id:
        import uuid
        subj_prefix = doc.get("subject", "GEN")[:3].upper()
        q_id = f"{subj_prefix}-{str(uuid.uuid4())[:8].upper()}"
        doc["question_id"] = q_id

    # Check for duplicate question_id
    if col.find_one({"question_id": q_id}):
        return False, f"A question with ID '{q_id}' already exists in MongoDB.", None

    # Check for exact duplicate question text
    clean_text = doc.get("question", "").strip()
    if clean_text:
        duplicate_text = col.find_one({"question": {"$regex": f"^{re.escape(clean_text)}$", "$options": "i"}})
        if duplicate_text:
            return False, f"Duplicate detected: Question matches existing ID '{duplicate_text.get('question_id')}'.", None

    now = datetime.now(timezone.utc)
    doc["created_at"] = doc.get("created_at") or now
    doc["updated_at"] = now
    doc["is_active"] = doc.get("is_active", True)

    # Ensure answer & category compatibility aliases
    ans = doc.get("correct_answer") or doc.get("expected_answer") or doc.get("answer") or doc.get("sample_answer") or ""
    if ans:
        doc.setdefault("correct_answer", ans)
        doc.setdefault("answer", ans)
        doc.setdefault("expected_answer", ans)
    if not doc.get("field_category") and doc.get("specific_field"):
        doc["field_category"] = get_category_for_field(doc["specific_field"]) or "Technical and IT"
    elif not doc.get("field_category"):
        doc["field_category"] = "Technical and IT"

    try:
        col.insert_one(doc)
        logger.info(f"Question '{q_id}' added successfully to Real MongoDB.")
        return True, f"Question '{q_id}' saved successfully to Real MongoDB!", q_id
    except DuplicateKeyError:
        return False, f"Duplicate question ID '{q_id}'.", None
    except PyMongoError as e:
        logger.error(f"Error inserting question: {e}")
        return False, f"Database error: {str(e)}", None


def update_existing_question(question_id: str, updates: Dict[str, Any]) -> Tuple[bool, str]:
    """
    Updates an existing question document in Real MongoDB by question_id.
    """
    col = get_questions_collection()
    if col is None:
        return False, "Database connection unavailable."

    updates["updated_at"] = datetime.now(timezone.utc)
    if "correct_answer" in updates:
        updates["answer"] = updates["correct_answer"]

    try:
        result = col.update_one({"question_id": question_id}, {"$set": updates})
        if result.matched_count == 0:
            return False, f"Question with ID '{question_id}' not found."
        return True, f"Question '{question_id}' updated successfully!"
    except PyMongoError as e:
        logger.error(f"Error updating question '{question_id}': {e}")
        return False, f"Database update error: {str(e)}"


def toggle_question_active_status(question_id: str, is_active: bool) -> Tuple[bool, str]:
    """
    Soft-deletes or restores a question by toggling is_active.
    Avoids permanent destructive deletion.
    """
    col = get_questions_collection()
    if col is None:
        return False, "Database connection unavailable."

    action_name = "activated" if is_active else "deactivated (soft-deleted)"
    try:
        result = col.update_one(
            {"question_id": question_id},
            {"$set": {"is_active": is_active, "updated_at": datetime.now(timezone.utc)}}
        )
        if result.matched_count == 0:
            return False, f"Question with ID '{question_id}' not found."
        return True, f"Question '{question_id}' {action_name} successfully."
    except PyMongoError as e:
        return False, f"Database error: {str(e)}"


def find_duplicate_questions() -> List[Dict[str, Any]]:
    """
    Scans the MongoDB question bank for potential duplicates based on exact or trimmed question text.
    Returns grouped list of duplicated question records.
    """
    col = get_questions_collection()
    if col is None:
        return []

    pipeline = [
        {"$group": {
            "_id": {"$toLower": {"$trim": {"input": "$question"}}},
            "count": {"$sum": 1},
            "question_ids": {"$push": "$question_id"},
            "subjects": {"$push": "$subject"},
            "difficulties": {"$push": "$difficulty"},
            "sample_question": {"$first": "$question"},
        }},
        {"$match": {"count": {"$gt": 1}}},
        {"$sort": {"count": -1}},
    ]

    try:
        results = list(col.aggregate(pipeline))
        return results
    except PyMongoError as e:
        logger.error(f"Error finding duplicate questions: {e}")
        return []


def get_question_bank_statistics() -> Dict[str, Any]:
    """
    Executes MongoDB aggregation pipelines to calculate comprehensive question bank metrics:
    total count, active count, category breakdown, specific field breakdown, subject breakdown,
    difficulty breakdown, and question type breakdown.
    """
    col = get_questions_collection()
    if col is None:
        return {
            "total_questions": 0,
            "active_questions": 0,
            "inactive_questions": 0,
            "category_breakdown": {},
            "field_breakdown": {},
            "subject_breakdown": {},
            "difficulty_breakdown": {},
            "type_breakdown": {},
        }

    try:
        total = col.count_documents({})
        active = col.count_documents({"is_active": True})
        inactive = total - active

        # Field Category breakdown
        cat_pipeline = [
            {"$group": {"_id": "$field_category", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}},
        ]
        cat_data = {r["_id"] or "Technical and IT": r["count"] for r in col.aggregate(cat_pipeline)}

        # Specific Field breakdown
        field_pipeline = [
            {"$group": {"_id": "$specific_field", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}},
        ]
        field_data = {r["_id"] or "General": r["count"] for r in col.aggregate(field_pipeline)}

        # Subject breakdown
        subj_pipeline = [
            {"$group": {"_id": "$subject", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}},
        ]
        subj_data = {r["_id"] or "Unknown": r["count"] for r in col.aggregate(subj_pipeline)}

        # Difficulty breakdown
        diff_pipeline = [
            {"$group": {"_id": "$difficulty", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}},
        ]
        diff_data = {r["_id"] or "Unknown": r["count"] for r in col.aggregate(diff_pipeline)}

        # Question Type breakdown
        type_pipeline = [
            {"$group": {"_id": "$question_type", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}},
        ]
        type_data = {r["_id"] or "Unknown": r["count"] for r in col.aggregate(type_pipeline)}

        return {
            "total_questions": total,
            "active_questions": active,
            "inactive_questions": inactive,
            "category_breakdown": cat_data,
            "field_breakdown": field_data,
            "subject_breakdown": subj_data,
            "difficulty_breakdown": diff_data,
            "type_breakdown": type_data,
        }

    except PyMongoError as e:
        logger.error(f"Error computing question statistics: {e}")
        return {
            "total_questions": 0,
            "active_questions": 0,
            "inactive_questions": 0,
            "category_breakdown": {},
            "field_breakdown": {},
            "subject_breakdown": {},
            "difficulty_breakdown": {},
            "type_breakdown": {},
        }


def bulk_import_questions(
    questions: List[Dict[str, Any]],
    skip_existing: bool = True
) -> Dict[str, Any]:
    """
    Performs an idempotent bulk import of question documents into Real MongoDB.
    Checks uniqueness of question_id, normalizes fields, and provides detailed summary.
    """
    col = get_questions_collection()
    if col is None:
        return {"success": False, "inserted": 0, "skipped": 0, "errors": ["Database unavailable."]}

    now = datetime.now(timezone.utc)
    inserted = 0
    skipped = 0
    errors: List[str] = []

    for idx, raw_doc in enumerate(questions):
        doc = dict(raw_doc)
        q_id = doc.get("question_id", "").strip()
        if not q_id:
            errors.append(f"Row {idx+1}: Missing required 'question_id'.")
            continue

        doc["difficulty"] = normalize_difficulty(doc.get("difficulty"))
        doc["question_type"] = normalize_question_type(doc.get("question_type"))
        doc["is_active"] = doc.get("is_active", True)
        doc["created_at"] = doc.get("created_at") or now
        doc["updated_at"] = now

        if not doc.get("field_category") and doc.get("specific_field"):
            doc["field_category"] = get_category_for_field(doc["specific_field"]) or "Technical and IT"
        elif not doc.get("field_category"):
            doc["field_category"] = "Technical and IT"

        # Answer aliases
        ans = doc.get("correct_answer") or doc.get("expected_answer") or doc.get("answer") or doc.get("sample_answer") or ""
        if ans:
            doc.setdefault("correct_answer", ans)
            doc.setdefault("answer", ans)
            doc.setdefault("expected_answer", ans)

        try:
            existing = col.find_one({"question_id": q_id})
            if existing:
                if skip_existing:
                    skipped += 1
                else:
                    col.update_one({"question_id": q_id}, {"$set": doc})
                    inserted += 1
            else:
                col.insert_one(doc)
                inserted += 1
        except Exception as ex:
            errors.append(f"Question '{q_id}': {str(ex)}")

    return {
        "success": len(errors) == 0,
        "inserted": inserted,
        "skipped": skipped,
        "errors": errors,
    }


# ============================================================================
# 3. STUDENT PRACTICE SESSION PERSISTENCE & HISTORY (PRACTICE ENGINE)
# ============================================================================

def record_practice_session(
    student_id: Any,
    student_email: str,
    subject: str,
    topics: List[str],
    difficulty: str,
    question_types: List[str],
    question_results: List[Dict[str, Any]],
    total_time_seconds: int = 0,
    field_category: Optional[str] = None,
    specific_field: Optional[str] = None,
    duration_seconds: Optional[int] = None,
    remaining_seconds: Optional[int] = None,
    attempted_count: Optional[int] = None,
    unattempted_count: Optional[int] = None,
    total_marks: Optional[float] = None,
    max_marks: Optional[float] = None,
    submission_mode: Optional[str] = None,
    attempt_id: Optional[str] = None,
) -> Tuple[bool, str, Optional[str]]:
    """
    Saves a completed student practice test attempt into Real MongoDB 'practice_sessions' collection.
    Tracks field_category, specific_field, timing, and marks so each career field maintains
    independent progress while preserving all prior history.
    """
    col = get_practice_sessions_collection()
    if col is None:
        return False, "Database connection unavailable.", None

    s_id = to_object_id(student_id)
    total_questions = len(question_results)
    correct_count = sum(1 for q in question_results if q.get("is_correct", False))
    incorrect_count = total_questions - correct_count
    percentage = round((correct_count / total_questions * 100.0) if total_questions > 0 else 0.0, 1)

    # Calculate topic-wise scores for this practice session
    topic_breakdown: Dict[str, Dict[str, int]] = {}
    for qr in question_results:
        t = qr.get("topic", "General")
        if t not in topic_breakdown:
            topic_breakdown[t] = {"total": 0, "correct": 0}
        topic_breakdown[t]["total"] += 1
        if qr.get("is_correct", False):
            topic_breakdown[t]["correct"] += 1

    resolved_cat = field_category or (get_category_for_field(specific_field) if specific_field else None)

    session_doc = {
        "student_id": s_id,
        "student_email": student_email,
        "field_category": resolved_cat,
        "specific_field": specific_field,
        "subject": subject,
        "topics": topics,
        "difficulty": difficulty,
        "question_types": question_types,
        "total_questions": total_questions,
        "attempted_count": attempted_count if attempted_count is not None else total_questions,
        "unattempted_count": unattempted_count if unattempted_count is not None else 0,
        "correct_count": correct_count,
        "incorrect_count": incorrect_count,
        "total_marks": total_marks if total_marks is not None else float(correct_count),
        "max_marks": max_marks if max_marks is not None else float(total_questions),
        "percentage": percentage,
        "topic_breakdown": topic_breakdown,
        "question_results": question_results,
        "total_time_seconds": total_time_seconds,
        "duration_seconds": duration_seconds,
        "remaining_seconds": remaining_seconds,
        "submission_mode": submission_mode or "manual",
        "attempt_id": attempt_id,
        "created_at": datetime.now(timezone.utc),
    }

    try:
        res = col.insert_one(session_doc)
        logger.info(f"Recorded practice session for student '{student_email}' ({specific_field or subject}) in Real MongoDB.")
        return True, f"Practice session saved successfully! (Score: {correct_count}/{total_questions} - {percentage}%)", str(res.inserted_id)
    except PyMongoError as e:
        logger.error(f"Error saving practice session: {e}")
        return False, f"Database error saving practice session: {str(e)}", None


def get_student_practice_history(
    student_id: Any,
    limit: int = 20,
    specific_field: Optional[str] = None,
    field_category: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    Retrieves student's practice test history from Real MongoDB ordered by creation date descending.
    Optionally filters by specific_field or field_category to maintain field-separated progress.
    """
    col = get_practice_sessions_collection()
    if col is None:
        return []

    s_id = to_object_id(student_id)
    query: Dict[str, Any] = {"student_id": s_id}
    if specific_field:
        query["specific_field"] = specific_field
    elif field_category:
        query["field_category"] = field_category

    try:
        cursor = col.find(query).sort("created_at", -1).limit(limit)
        return list(cursor)
    except PyMongoError as e:
        logger.error(f"Error fetching practice history: {e}")
        return []


def get_student_practice_analytics(
    student_id: Any,
    specific_field: Optional[str] = None,
    field_category: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Computes aggregate practice statistics for a student (optionally scoped to a specific field):
    total practice sessions, total questions attempted, overall correct percentage,
    subject-wise performance, and topic-wise strong/weak areas.
    """
    history = get_student_practice_history(
        student_id, limit=100, specific_field=specific_field, field_category=field_category
    )
    if not history:
        return {
            "total_sessions": 0,
            "total_questions": 0,
            "total_correct": 0,
            "overall_accuracy": 0.0,
            "subject_performance": {},
            "topic_performance": {},
            "weak_practice_topics": [],
            "strong_practice_topics": [],
        }

    total_sessions = len(history)
    total_q = sum(s.get("total_questions", 0) for s in history)
    total_c = sum(s.get("correct_count", 0) for s in history)
    overall_acc = round((total_c / total_q * 100.0) if total_q > 0 else 0.0, 1)

    subj_perf: Dict[str, Dict[str, int]] = {}
    topic_perf: Dict[str, Dict[str, int]] = {}

    for s in history:
        subj = s.get("subject", "General")
        if subj not in subj_perf:
            subj_perf[subj] = {"total": 0, "correct": 0}
        subj_perf[subj]["total"] += s.get("total_questions", 0)
        subj_perf[subj]["correct"] += s.get("correct_count", 0)

        # Topic breakdown
        tb = s.get("topic_breakdown", {})
        for t, data in tb.items():
            if t not in topic_perf:
                topic_perf[t] = {"total": 0, "correct": 0}
            topic_perf[t]["total"] += data.get("total", 0)
            topic_perf[t]["correct"] += data.get("correct", 0)

    # Compute percentages
    subject_results = {}
    for k, v in subj_perf.items():
        pct = round((v["correct"] / v["total"] * 100.0) if v["total"] > 0 else 0.0, 1)
        subject_results[k] = {"total": v["total"], "correct": v["correct"], "accuracy": pct}

    topic_results = {}
    weak_topics = []
    strong_topics = []
    for k, v in topic_perf.items():
        pct = round((v["correct"] / v["total"] * 100.0) if v["total"] > 0 else 0.0, 1)
        topic_results[k] = {"total": v["total"], "correct": v["correct"], "accuracy": pct}
        if pct >= 75.0:
            strong_topics.append(k)
        elif pct < 50.0:
            weak_topics.append(k)

    return {
        "total_sessions": total_sessions,
        "total_questions": total_q,
        "total_correct": total_c,
        "overall_accuracy": overall_acc,
        "subject_performance": subject_results,
        "topic_performance": topic_results,
        "weak_practice_topics": weak_topics,
        "strong_practice_topics": strong_topics,
    }


def get_student_all_fields_summary(student_id: Any) -> List[Dict[str, Any]]:
    """
    Aggregates practice performance separately for each career field the student has practiced,
    preserving complete multi-domain history across field switches.
    """
    col = get_practice_sessions_collection()
    if col is None:
        return []
    s_id = to_object_id(student_id)
    try:
        pipeline = [
            {"$match": {"student_id": s_id}},
            {"$group": {
                "_id": {
                    "field_category": {"$ifNull": ["$field_category", "Technical and IT"]},
                    "specific_field": {"$ifNull": ["$specific_field", "General Practice"]},
                },
                "sessions": {"$sum": 1},
                "total_questions": {"$sum": "$total_questions"},
                "correct_count": {"$sum": "$correct_count"},
                "last_practiced": {"$max": "$created_at"},
            }},
            {"$sort": {"last_practiced": -1}},
        ]
        rows = []
        for r in col.aggregate(pipeline):
            tq = r.get("total_questions", 0)
            cc = r.get("correct_count", 0)
            acc = round((cc / tq * 100.0) if tq > 0 else 0.0, 1)
            rows.append({
                "field_category": r["_id"]["field_category"],
                "specific_field": r["_id"]["specific_field"],
                "sessions": r.get("sessions", 0),
                "total_questions": tq,
                "correct_count": cc,
                "accuracy": acc,
                "last_practiced": r.get("last_practiced"),
            })
        return rows
    except PyMongoError as e:
        logger.error(f"Error computing multi-field practice summary: {e}")
        return []


def get_recommended_questions_for_field(
    student_id: Any,
    field_category: Optional[str],
    specific_field: Optional[str],
    limit: int = 5,
) -> List[Dict[str, Any]]:
    """
    Recommends practice questions from Real MongoDB tailored to the student's selected career field,
    prioritizing weak topics from prior field practice sessions.
    """
    analytics = get_student_practice_analytics(student_id, specific_field=specific_field)
    weak_topics = analytics.get("weak_practice_topics", [])

    if weak_topics:
        weak_qs = retrieve_questions(
            field_category=field_category,
            specific_field=specific_field,
            topics=weak_topics,
            count=limit,
            shuffle=True,
        )
        if weak_qs:
            return weak_qs

    return retrieve_questions(
        field_category=field_category,
        specific_field=specific_field,
        count=limit,
        shuffle=True,
    )
