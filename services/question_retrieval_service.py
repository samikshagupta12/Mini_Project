"""
Intelligent Multi-Domain Question Retrieval Orchestrator.
Implements cache-first MongoDB retrieval with selective online fallback, strict validation,
duplicate prevention, and permanent Real MongoDB persistence:
  STEP 1: Accept user criteria (category, field, subject, topic, difficulty, question type, count).
  STEP 2: Query existing Real MongoDB question bank first.
  STEP 3: If sufficient matching questions already exist, return directly (no unnecessary network calls).
  STEP 4: If missing/insufficient (or Current Affairs stale / explicit fetch requested), search online.
  STEP 5-7: Validate, deduplicate, and classify fetched questions via question_validator.
  STEP 8: Store valid new questions permanently in Real MongoDB via question_repository.
  STEP 9: Re-query combined matching questions from Real MongoDB and report honest counts.
"""
import logging
from typing import Dict, Any, List, Optional, Tuple

from config.settings import CURRENT_AFFAIRS_FRESHNESS_DAYS
from database.taxonomy import (
    SHARED_TECH_SUBJECTS,
    expand_field_aliases,
    get_category_for_field,
    DIFFICULTY_LEVELS,
)
from database.question_repository import (
    query_questions,
    count_questions,
    save_fetched_questions,
    has_fresh_current_affairs,
)
from services.online_question_fetcher import fetch_online_questions
from services.question_validator import validate_fetched_batch

logger = logging.getLogger(__name__)


def resolve_query_scope(
    field_category: str,
    specific_field: str,
    subjects: Optional[List[str]],
    topics: Optional[List[str]],
    difficulties: Optional[List[str]],
    question_types: Optional[List[str]],
) -> Tuple[str, Optional[str], int]:
    """
    Computes exact MongoDB scope count without fetching documents.
    Non-technical fields are strictly isolated by specific_field (with field-synonym expansion).
    Within Technical and IT, shared core CS/Web/DB subjects query the full Technical and IT pool
    so role selection (e.g. Web Developer vs Python Developer) never hides SQL, CN, OS, DSA, or SE.
    """
    if field_category == "Technical and IT" and subjects and any(s in SHARED_TECH_SUBJECTS for s in subjects):
        cat_count = count_questions(
            field_category="Technical and IT",
            subjects=subjects,
            topics=topics if topics else None,
            difficulties=difficulties,
            question_types=question_types,
            is_active=True,
        )
        return "Technical and IT", None, cat_count

    strict_count = count_questions(
        field_category=field_category,
        specific_field=specific_field,
        subjects=subjects,
        topics=topics if topics else None,
        difficulties=difficulties,
        question_types=question_types,
        is_active=True,
    )
    if field_category != "Technical and IT":
        aliases = expand_field_aliases(specific_field)
        if len(aliases) > 1:
            alias_count = count_questions(
                field_category=field_category,
                specific_field=aliases,
                subjects=subjects,
                topics=topics if topics else None,
                difficulties=difficulties,
                question_types=question_types,
                is_active=True,
            )
            if alias_count > strict_count:
                return field_category, aliases, alias_count
        return field_category, specific_field, strict_count

    if strict_count > 0:
        return field_category, specific_field, strict_count

    cat_count = count_questions(
        field_category="Technical and IT",
        subjects=subjects,
        topics=topics if topics else None,
        difficulties=difficulties,
        question_types=question_types,
        is_active=True,
    )
    return "Technical and IT", None, cat_count


def retrieve_with_online_fallback(
    field_category: Optional[str],
    specific_field: str,
    subjects: List[str],
    topics: Optional[List[str]] = None,
    difficulties: Optional[List[str]] = None,
    question_types: Optional[List[str]] = None,
    requested_count: int = 5,
    shuffle: bool = True,
    force_online_fetch: bool = False,
    fetch_batch_size: int = 8,
) -> Dict[str, Any]:
    """
    Executes the full MongoDB-first + Online-fallback + Validation + Storage pipeline.
    Returns matching questions along with transparent counts for UI & diagnostics.
    """
    resolved_cat = field_category or get_category_for_field(specific_field) or "Technical and IT"
    diffs = difficulties if difficulties else list(DIFFICULTY_LEVELS)
    qtypes = question_types if question_types else ["Conceptual Questions"]

    # STEP 2: Check Real MongoDB first
    query_cat, query_field, db_count_before = resolve_query_scope(
        resolved_cat,
        specific_field,
        subjects,
        topics,
        diffs,
        qtypes,
    )

    # Refresh Current Affairs only if stale (> CURRENT_AFFAIRS_FRESHNESS_DAYS)
    ca_selected = any("current affairs" in qt.lower() for qt in qtypes)
    ca_stale = ca_selected and not has_fresh_current_affairs(specific_field, max_age_days=CURRENT_AFFAIRS_FRESHNESS_DAYS)

    # STEP 3: Short-circuit if MongoDB already holds sufficient matching questions (preferring Approved first)
    needs_online = force_online_fetch or (db_count_before < requested_count) or ca_stale
    if not needs_online:
        existing_qs = query_questions(
            field_category=query_cat,
            specific_field=query_field,
            subjects=subjects,
            topics=topics if topics else None,
            difficulties=diffs,
            question_types=qtypes,
            count=max(requested_count * 2, requested_count),
            shuffle=shuffle,
            is_active=True,
        )
        # Prioritize verified/approved questions cleanly ahead of pending items
        approved_first = [
            q for q in existing_qs
            if q.get("verified") is True or q.get("verification_status") in ("Approved", "approved", None)
        ]
        pending_rest = [q for q in existing_qs if q not in approved_first]
        ordered_qs = (approved_first + pending_rest)[:requested_count]
        return {
            "questions": ordered_qs,
            "query_category": query_cat,
            "query_field": query_field,
            "db_count_before": db_count_before,
            "online_triggered": False,
            "online_fetched_raw": 0,
            "online_valid_count": 0,
            "online_rejected_count": 0,
            "newly_stored_count": 0,
            "duplicates_skipped_count": 0,
            "total_available_after": db_count_before,
            "provider_statuses": {},
            "status_message": f"MongoDB Question Bank: {db_count_before} matching questions available (retrieved directly without unnecessary online search).",
            "error_message": None,
        }

    # STEP 4: Initiate Online Question Fetching
    target_subject = subjects[0] if subjects else "Core Concepts"
    target_topic = topics[0] if (topics and len(topics) > 0) else target_subject
    target_diff = diffs[0] if len(diffs) == 1 else "Intermediate"
    fetch_target_n = max(fetch_batch_size, (requested_count - db_count_before) + 2) if not force_online_fetch else fetch_batch_size

    fetch_report = fetch_online_questions(
        field_category=resolved_cat,
        specific_field=specific_field,
        subject=target_subject,
        topic=target_topic,
        difficulty=target_diff,
        question_types=qtypes,
        max_results=min(fetch_target_n, 12),
    )

    raw_items = fetch_report.get("questions", [])

    # STEP 5–7: Validate, clean, deduplicate, and classify
    val_report = validate_fetched_batch(
        raw_items,
        target_category=resolved_cat,
        target_field=specific_field,
        target_subject=target_subject,
        target_topic=target_topic,
        target_difficulty=target_diff,
        target_qtype=qtypes[0],
    )
    valid_docs = val_report["valid"]
    rejected_docs = val_report["rejected"]

    # STEP 8: Duplicate-safe permanent storage in Real MongoDB
    save_res = save_fetched_questions(valid_docs) if valid_docs else {
        "success": True,
        "inserted": 0,
        "skipped_duplicates": 0,
        "updated_metadata": 0,
        "inserted_ids": [],
        "errors": [],
    }

    newly_stored = save_res.get("inserted", 0)
    dups_skipped = save_res.get("skipped_duplicates", 0)

    # STEP 9: Re-query combined matching pool from Real MongoDB
    query_cat_after, query_field_after, total_after = resolve_query_scope(
        resolved_cat,
        specific_field,
        subjects,
        topics,
        diffs,
        qtypes,
    )
    combined_qs = query_questions(
        field_category=query_cat_after,
        specific_field=query_field_after,
        subjects=subjects,
        topics=topics if topics else None,
        difficulties=diffs,
        question_types=qtypes,
        count=requested_count,
        shuffle=shuffle,
        is_active=True,
    ) if total_after > 0 else []

    fetch_errors = list(fetch_report.get("errors", [])) + list(save_res.get("errors", []))
    error_message = "; ".join(fetch_errors) if (fetch_errors and newly_stored == 0 and len(raw_items) == 0) else None

    if newly_stored > 0:
        status_msg = (
            f"Retrieved {len(valid_docs)} valid online question(s); "
            f"{newly_stored} new question(s) permanently stored in MongoDB"
            + (f" ({dups_skipped} duplicate(s) skipped)." if dups_skipped else ".")
        )
    elif len(raw_items) > 0 and dups_skipped > 0:
        status_msg = (
            f"Online search returned {len(raw_items)} item(s); {dups_skipped} duplicate(s) already existed in MongoDB "
            f"and {len(rejected_docs)} did not pass quality validation."
        )
    elif fetch_errors:
        status_msg = f"Online fetching encountered provider errors ({'; '.join(fetch_errors[:2])}). Showing available MongoDB questions."
    else:
        status_msg = "Online providers returned no additional matching questions for these exact filters. Showing available MongoDB questions."

    return {
        "questions": combined_qs,
        "query_category": query_cat_after,
        "query_field": query_field_after,
        "db_count_before": db_count_before,
        "online_triggered": True,
        "online_fetched_raw": len(raw_items),
        "online_valid_count": len(valid_docs),
        "online_rejected_count": len(rejected_docs),
        "newly_stored_count": newly_stored,
        "duplicates_skipped_count": dups_skipped,
        "total_available_after": total_after,
        "provider_statuses": fetch_report.get("provider_statuses", {}),
        "status_message": status_msg,
        "error_message": error_message,
    }
