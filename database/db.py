"""
Database Facade & Unified Access Layer for Real MongoDB.
Provides unified access to Real MongoDB client singletons, collection getters,
indexes, document serialization, and question service operations.
"""
from typing import Optional, Tuple, Dict, Any, List
from pymongo import MongoClient
from pymongo.database import Database
from pymongo.collection import Collection

from database.connection import (
    get_mongo_client,
    get_database,
    check_connection,
    get_connection_details,
    reset_connection,
    test_and_set_mongo_uri,
    get_beginner_connection_guide,
)
from database.collections import (
    get_students_collection,
    get_questions_collection,
    get_assessments_collection,
    get_readiness_collection,
    get_roadmaps_collection,
    get_practice_sessions_collection,
    get_sessions_collection,
    get_research_data_collection,
    init_db_indexes,
    to_object_id,
    serialize_doc,
)
from database.question_service import (
    retrieve_questions,
    count_matching_questions,
    add_new_question,
    update_existing_question,
    toggle_question_active_status,
    find_duplicate_questions,
    get_question_bank_statistics,
    bulk_import_questions,
    record_practice_session,
    get_student_practice_history,
    get_student_practice_analytics,
    get_student_all_fields_summary,
    get_recommended_questions_for_field,
)

# Standard alias names
get_client = get_mongo_client
get_db = get_database
check_db_connection = check_connection

__all__ = [
    "get_client",
    "get_mongo_client",
    "get_db",
    "get_database",
    "check_connection",
    "check_db_connection",
    "get_connection_details",
    "reset_connection",
    "test_and_set_mongo_uri",
    "get_beginner_connection_guide",
    "get_students_collection",
    "get_questions_collection",
    "get_assessments_collection",
    "get_readiness_collection",
    "get_roadmaps_collection",
    "get_practice_sessions_collection",
    "get_sessions_collection",
    "get_research_data_collection",
    "init_db_indexes",
    "to_object_id",
    "serialize_doc",
    "retrieve_questions",
    "count_matching_questions",
    "add_new_question",
    "update_existing_question",
    "toggle_question_active_status",
    "find_duplicate_questions",
    "get_question_bank_statistics",
    "bulk_import_questions",
    "record_practice_session",
    "get_student_practice_history",
    "get_student_practice_analytics",
    "get_student_all_fields_summary",
    "get_recommended_questions_for_field",
]
