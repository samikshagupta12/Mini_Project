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
            "status_message": f"Question Bank: {db_count_before} matching questions available (retrieved directly without unnecessary online search).",
            "error_message": None,
        }

    # STEP 4–8: Controlled Multi-Subject / Multi-Difficulty Online Fetching & Permanent Storage
    target_subjects = list(dict.fromkeys(subjects)) if subjects else ["Core Concepts"]
    target_diffs = list(dict.fromkeys(diffs)) if diffs else ["Intermediate"]
    topic_pool = list(dict.fromkeys(topics)) if topics else []

    all_raw_items: List[Dict[str, Any]] = []
    all_valid_docs: List[Dict[str, Any]] = []
    all_rejected_docs: List[Dict[str, Any]] = []
    combined_provider_statuses: Dict[str, Any] = {}
    fetch_errors: List[str] = []
    save_errors: List[str] = []
    newly_stored = 0
    dups_skipped = 0

    needed_additional = max(1, requested_count - db_count_before) if not force_online_fetch else fetch_batch_size
    max_batches = max(6, len(target_subjects) * len(target_diffs))
    batch_pairs = [
        (subj, diff)
        for diff in target_diffs
        for subj in target_subjects
    ][:max_batches]

    for idx_batch, (subj, diff) in enumerate(batch_pairs):
        if not force_online_fetch and (db_count_before + newly_stored) >= requested_count:
            break
        remaining_batches = max(1, len(batch_pairs) - idx_batch)
        remaining_gap = max(1, needed_additional - newly_stored)
        per_batch_n = min(12, max(fetch_batch_size, (remaining_gap // remaining_batches) + 3))
        target_topic = topic_pool[idx_batch % len(topic_pool)] if topic_pool else subj

        try:
            fetch_report = fetch_online_questions(
                field_category=resolved_cat,
                specific_field=specific_field,
                subject=subj,
                topic=target_topic,
                difficulty=diff,
                question_types=qtypes,
                max_results=per_batch_n,
            )
        except Exception as exc:
            fetch_errors.append(str(exc))
            continue

        batch_raw = fetch_report.get("questions", [])
        all_raw_items.extend(batch_raw)
        fetch_errors.extend(fetch_report.get("errors", []))
        for p_name, p_stat in (fetch_report.get("provider_statuses") or {}).items():
            combined_provider_statuses[p_name] = p_stat

        if not batch_raw:
            continue

        # Validate, clean, deduplicate, and classify strictly within this subject + difficulty slice
        val_report = validate_fetched_batch(
            batch_raw,
            target_category=resolved_cat,
            target_field=specific_field,
            target_subject=subj,
            target_topic=target_topic,
            target_difficulty=diff,
            target_qtype=qtypes[0],
        )
        batch_valid = val_report["valid"]
        batch_rejected = val_report["rejected"]
        all_valid_docs.extend(batch_valid)
        all_rejected_docs.extend(batch_rejected)

        # Duplicate-safe permanent storage
        if batch_valid:
            save_res = save_fetched_questions(batch_valid)
            newly_stored += save_res.get("inserted", 0)
            dups_skipped += save_res.get("skipped_duplicates", 0)
            save_errors.extend(save_res.get("errors", []))

    # STEP 9: Re-query combined matching pool from database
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

    all_errors = fetch_errors + save_errors
    error_message = "; ".join(all_errors) if (all_errors and newly_stored == 0 and len(all_raw_items) == 0) else None

    if newly_stored > 0:
        status_msg = (
            f"Retrieved {len(all_valid_docs)} valid online question(s); "
            f"{newly_stored} new question(s) saved permanently to Question Bank"
            + (f" ({dups_skipped} duplicate(s) skipped)." if dups_skipped else ".")
        )
    elif len(all_raw_items) > 0 and dups_skipped > 0:
        status_msg = (
            f"Online search returned {len(all_raw_items)} item(s); {dups_skipped} duplicate(s) already existed in the Question Bank "
            f"and {len(all_rejected_docs)} did not pass quality validation."
        )
    elif all_errors:
        status_msg = f"Online fetching encountered provider errors ({'; '.join(all_errors[:2])}). Showing available Question Bank questions."
    else:
        status_msg = "Online providers returned no additional matching questions for these exact filters. Showing available Question Bank questions."

    return {
        "questions": combined_qs,
        "query_category": query_cat_after,
        "query_field": query_field_after,
        "db_count_before": db_count_before,
        "online_triggered": True,
        "online_fetched_raw": len(all_raw_items),
        "online_valid_count": len(all_valid_docs),
        "online_rejected_count": len(all_rejected_docs),
        "newly_stored_count": newly_stored,
        "duplicates_skipped_count": dups_skipped,
        "total_available_after": total_after,
        "provider_statuses": combined_provider_statuses,
        "status_message": status_msg,
        "error_message": error_message,
    }
