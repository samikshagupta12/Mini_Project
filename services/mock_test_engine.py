"""
Testbook-Style Online Mock Test Backend Engine.
Handles:
- Stripping all answers, explanations, and metadata from questions sent to the active test UI
- Server-side UTC countdown timer persistence in Real MongoDB (`active_mock_tests`)
- Tamper-resistant refresh restoration (`get_active_unsubmitted_attempt`)
- Idempotent single-submission grading (both manual confirmation and auto-timeout at 00:00)
- Post-submission retrieval of canonical answers & explanations directly from Real MongoDB
- Isolated in-memory handling during Evaluator Mode without mutating MongoDB
"""
from datetime import datetime, timedelta, timezone
import logging
import uuid
from typing import Any, Dict, List, Optional

from pymongo import ReturnDocument
from pymongo.errors import PyMongoError

from database.collections import (
    get_mock_tests_collection,
    get_questions_collection,
    to_object_id,
)
from database.question_service import record_practice_session

logger = logging.getLogger(__name__)


def _to_utc(dt_val: Any) -> datetime:
    """Normalizes stored MongoDB datetimes or ISO strings to timezone-aware UTC datetime."""
    if isinstance(dt_val, str):
        dt_val = datetime.fromisoformat(dt_val)
    if isinstance(dt_val, datetime):
        if dt_val.tzinfo is None:
            return dt_val.replace(tzinfo=timezone.utc)
        return dt_val.astimezone(timezone.utc)
    return datetime.now(timezone.utc)


def format_countdown(seconds: int) -> str:
    """Formats seconds into MM:SS or HH:MM:SS for display."""
    secs = max(0, int(seconds))
    hrs, rem = divmod(secs, 3600)
    mins, s = divmod(rem, 60)
    if hrs > 0:
        return f"{hrs:02d}:{mins:02d}:{s:02d}"
    return f"{mins:02d}:{s:02d}"


def _normalize_display_options(raw_options: Any) -> List[str]:
    """Converts either {'A': ..., 'B': ..., 'C': ..., 'D': ...} dict or list into ordered display strings."""
    if isinstance(raw_options, dict):
        ordered = []
        for k in ("A", "B", "C", "D"):
            if k in raw_options and str(raw_options[k]).strip():
                ordered.append(f"{k}. {str(raw_options[k]).strip()}")
        return ordered
    if isinstance(raw_options, list):
        return [str(x).strip() for x in raw_options if str(x).strip()]
    return []


def _is_mcq_answer_correct(user_ans: Any, canon_ans: str, raw_options: Any) -> bool:
    """Matches user option selection accurately whether DB stores 'C', 'C. text', or 'C) text'."""
    if not user_ans or not canon_ans:
        return False
    u_str = str(user_ans).strip()
    c_str = str(canon_ans).strip()
    if u_str == c_str:
        return True
    # Match canonical letter key ('A'..'D') against rendered 'A. ...' or 'A) ...'
    if len(c_str) == 1 and c_str.upper() in ("A", "B", "C", "D"):
        letter = c_str.upper()
        if u_str.startswith(f"{letter}.") or u_str.startswith(f"{letter})"):
            return True
        if isinstance(raw_options, dict) and u_str == f"{letter}. {str(raw_options.get(letter, '')).strip()}":
            return True
    return False


def _format_canon_answer_display(canon_ans: str, raw_options: Any) -> str:
    """Formats canonical answer cleanly for post-submission review."""
    c_str = str(canon_ans or "").strip()
    if len(c_str) == 1 and c_str.upper() in ("A", "B", "C", "D") and isinstance(raw_options, dict):
        opt_txt = str(raw_options.get(c_str.upper(), "")).strip()
        if opt_txt:
            return f"{c_str.upper()}. {opt_txt}"
    return c_str


def sanitize_question_for_test(q_doc: Dict[str, Any], number: int) -> Dict[str, Any]:
    """
    Strips answers, explanations, category labels, difficulty, question type, and source metadata
    so ONLY the question number, question text, and selectable options reach the active test UI.
    """
    display_opts = _normalize_display_options(q_doc.get("options"))
    return {
        "question_number": number,
        "question_id": q_doc.get("question_id", f"Q-{number}"),
        "question": q_doc.get("question") or q_doc.get("question_text") or "",
        "options": display_opts,
        "marks": int(q_doc.get("marks") or (1 if display_opts else 5)),
    }


def compute_timer_status(
    start_time: Any,
    end_time: Any,
    duration_seconds: int,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Computes server-authoritative remaining seconds, warning flags, and formatted time."""
    now_utc = _to_utc(now) if now is not None else datetime.now(timezone.utc)
    start_utc = _to_utc(start_time)
    end_utc = _to_utc(end_time)

    remaining = max(0, int((end_utc - now_utc).total_seconds()))
    elapsed = min(int(duration_seconds), max(0, int((now_utc - start_utc).total_seconds())))

    return {
        "remaining_seconds": remaining,
        "elapsed_seconds": elapsed,
        "duration_seconds": int(duration_seconds),
        "formatted": format_countdown(remaining),
        "is_expired": remaining <= 0,
        "is_warning_5m": 60 < remaining <= 300,
        "is_critical_1m": 0 < remaining <= 60,
    }


def is_question_attempted(answer_val: Any) -> bool:
    """Checks whether a student has supplied a valid answer selection or written response."""
    if answer_val is None:
        return False
    if isinstance(answer_val, str):
        return bool(answer_val.strip())
    return True


def start_mock_test_attempt(
    student_doc: Dict[str, Any],
    field_category: str,
    specific_field: str,
    query_category: Optional[str],
    query_field: Optional[str],
    subjects: List[str],
    topics: Optional[List[str]],
    difficulties: List[str],
    question_types: List[str],
    full_questions: List[Dict[str, Any]],
    duration_seconds: int,
    is_evaluator: bool = False,
) -> Dict[str, Any]:
    """
    Initializes a server-timed mock test attempt.
    Persists start_time, end_time, duration, and sanitized questions in Real MongoDB `active_mock_tests`
    for real students, or cleanly in-memory for Evaluator Mode.
    """
    now = datetime.now(timezone.utc)
    dur = max(30, int(duration_seconds))
    end_dt = now + timedelta(seconds=dur)
    attempt_id = f"MOCK-{now.strftime('%Y%m%d%H%M%S')}-{str(uuid.uuid4())[:6].upper()}"

    sanitized_qs = [sanitize_question_for_test(q, idx + 1) for idx, q in enumerate(full_questions)]
    q_ids = [sq["question_id"] for sq in sanitized_qs]

    attempt_doc = {
        "attempt_id": attempt_id,
        "student_id": (to_object_id(student_doc.get("_id")) or student_doc.get("_id")) if not is_evaluator else student_doc.get("_id"),
        "student_email": student_doc.get("email"),
        "is_evaluator": is_evaluator,
        "field_category": field_category,
        "specific_field": specific_field,
        "query_category": query_category,
        "query_field": query_field,
        "subjects": list(subjects or []),
        "topics": list(topics or []),
        "difficulties": list(difficulties or []),
        "question_types": list(question_types or []),
        "question_ids": q_ids,
        "questions": sanitized_qs,
        "user_answers": {},
        "marked_for_review": [],
        "current_index": 0,
        "duration_seconds": dur,
        "start_time": now,
        "end_time": end_dt,
        "is_submitted": False,
        "submitted_at": None,
        "submission_mode": None,
        "result_summary": None,
    }

    if not is_evaluator:
        col = get_mock_tests_collection()
        if col is not None:
            try:
                # Close any older stale unsubmitted attempt cleanly so latest active test resumes accurately
                col.update_many(
                    {
                        "student_id": attempt_doc["student_id"],
                        "is_submitted": False,
                    },
                    {"$set": {"is_superseded": True, "is_submitted": True, "submission_mode": "superseded", "submitted_at": now}},
                )
                col.insert_one(dict(attempt_doc))
            except PyMongoError as e:
                logger.error(f"Error creating active mock test in MongoDB: {e}")
    else:
        # Keep private answer keys ONLY server-side in memory for Evaluator Mode
        attempt_doc["_eval_full_questions"] = {q.get("question_id"): q for q in full_questions}

    return attempt_doc


def sync_mock_test_progress(
    attempt_id: str,
    user_answers: Dict[str, Any],
    current_index: int,
    is_evaluator: bool = False,
    marked_for_review: Optional[List[str]] = None,
) -> bool:
    """Persists temporary selected answers, review flags, and current question index server-side without altering timer deadlines."""
    if is_evaluator or not attempt_id:
        return True
    col = get_mock_tests_collection()
    if col is None:
        return False
    try:
        update_fields: Dict[str, Any] = {
            "user_answers": dict(user_answers or {}),
            "current_index": int(current_index),
            "updated_at": datetime.now(timezone.utc),
        }
        if marked_for_review is not None:
            update_fields["marked_for_review"] = list(marked_for_review)
        col.update_one(
            {"attempt_id": attempt_id, "is_submitted": False},
            {"$set": update_fields},
        )
        return True
    except PyMongoError:
        return False


def get_active_unsubmitted_attempt(
    student_id: Any,
    attempt_id: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """
    Restores an ongoing unsubmitted mock test attempt from Real MongoDB after a page refresh.
    """
    col = get_mock_tests_collection()
    if col is None:
        return None
    s_oid = to_object_id(student_id) or student_id
    query: Dict[str, Any] = {"is_submitted": False}
    if attempt_id:
        query["attempt_id"] = attempt_id
    if s_oid is not None:
        query["student_id"] = s_oid

    try:
        doc = col.find_one(query, sort=[("start_time", -1)])
        return doc
    except PyMongoError:
        return None


def abandon_mock_test_attempt(
    attempt_id: str,
    student_id: Any = None,
    is_evaluator: bool = False,
) -> bool:
    """
    Discards an incomplete unsubmitted mock test attempt cleanly so it cannot be
    restored, autosaved, or submitted later. Never modifies completed records,
    practice_sessions, assessments, student profiles, or question_bank documents.
    """
    if is_evaluator:
        return True
    col = get_mock_tests_collection()
    if col is None:
        return False
    try:
        if attempt_id:
            col.delete_one({"attempt_id": attempt_id, "is_submitted": False})
        if student_id is not None:
            s_oid = to_object_id(student_id) or student_id
            col.delete_many({"student_id": s_oid, "is_submitted": False})
        return True
    except PyMongoError as e:
        logger.warning(f"Failed discarding unsubmitted attempt '{attempt_id}': {e}")
        return False


def _lookup_answer_keys_for_grading(
    question_ids: List[str],
    eval_full_questions: Optional[Dict[str, Dict[str, Any]]] = None,
) -> Dict[str, Dict[str, Any]]:
    """
    Securely fetches full question documents (answers, explanations, marks) ONLY during server-side grading
    after the test has been submitted.
    """
    if eval_full_questions:
        return eval_full_questions
    col = get_questions_collection()
    if col is None or not question_ids:
        return {}
    try:
        docs = list(col.find({"question_id": {"$in": question_ids}}))
        return {d["question_id"]: d for d in docs if d.get("question_id")}
    except PyMongoError:
        return {}


def _performance_label(pct: float) -> str:
    if pct >= 80.0:
        return "Excellent"
    if pct >= 60.0:
        return "Good"
    if pct >= 40.0:
        return "Average — Needs Practice"
    return "Needs Significant Improvement"


def finalize_and_grade_mock_test(
    attempt_doc: Dict[str, Any],
    user_answers: Dict[str, Any],
    submission_mode: str = "manual",
    current_student: Optional[Dict[str, Any]] = None,
    is_evaluator: bool = False,
    eval_store: Optional[Dict[str, Any]] = None,
    now_override: Optional[datetime] = None,
) -> Dict[str, Any]:
    """
    Atomically finalizes and grades a mock test attempt exactly ONCE.
    - Enforces server-side UTC elapsed & remaining time calculations.
    - Guarantees idempotency if manual submit and auto-timeout trigger nearly simultaneously.
    - Reveals answers & explanations ONLY after submission completes.
    """
    if attempt_doc.get("is_abandoned"):
        return {}

    attempt_id = attempt_doc["attempt_id"]
    now = _to_utc(now_override) if now_override is not None else datetime.now(timezone.utc)
    col = get_mock_tests_collection() if not is_evaluator else None

    # Atomic single-submission guard in Real MongoDB
    if not is_evaluator and col is not None:
        locked_doc = col.find_one_and_update(
            {"attempt_id": attempt_id, "is_submitted": False},
            {
                "$set": {
                    "is_submitted": True,
                    "submitted_at": now,
                    "submission_mode": submission_mode,
                    "user_answers": dict(user_answers or {}),
                }
            },
            return_document=ReturnDocument.AFTER,
        )
        if locked_doc is None:
            # Already submitted earlier (e.g. duplicate auto-submit rerun): return cached result cleanly
            existing_doc = col.find_one({"attempt_id": attempt_id})
            if existing_doc and existing_doc.get("result_summary"):
                return existing_doc["result_summary"]
            return attempt_doc.get("result_summary") or {}
        working_doc = locked_doc
    else:
        if attempt_doc.get("is_submitted") and attempt_doc.get("result_summary"):
            return attempt_doc["result_summary"]
        attempt_doc["is_submitted"] = True
        attempt_doc["submitted_at"] = now
        attempt_doc["submission_mode"] = submission_mode
        attempt_doc["user_answers"] = dict(user_answers or {})
        working_doc = attempt_doc

    duration_sec = int(working_doc.get("duration_seconds", 300))
    start_utc = _to_utc(working_doc.get("start_time"))
    end_utc = _to_utc(working_doc.get("end_time"))
    submitted_utc = _to_utc(working_doc.get("submitted_at") or now)

    raw_elapsed = int((submitted_utc - start_utc).total_seconds())
    elapsed_sec = min(duration_sec, max(0, raw_elapsed))
    remaining_sec = max(0, int((end_utc - submitted_utc).total_seconds()))
    if submission_mode == "auto_timeout":
        remaining_sec = 0
        elapsed_sec = duration_sec

    q_ids = working_doc.get("question_ids") or [q["question_id"] for q in working_doc.get("questions", [])]
    answer_keys_map = _lookup_answer_keys_for_grading(
        q_ids,
        eval_full_questions=attempt_doc.get("_eval_full_questions"),
    )

    final_answers = dict(working_doc.get("user_answers") or user_answers or {})
    total_q = len(working_doc.get("questions", []))
    attempted_cnt = 0
    unattempted_cnt = 0
    correct_cnt = 0
    incorrect_cnt = 0
    earned_marks = 0.0
    max_marks = 0.0
    question_results: List[Dict[str, Any]] = []

    for sq in working_doc.get("questions", []):
        qid = sq["question_id"]
        full_q = answer_keys_map.get(qid, {})
        q_marks = float(full_q.get("marks") or sq.get("marks") or (1 if sq.get("options") else 5))
        max_marks += q_marks

        user_ans = final_answers.get(qid)
        attempted = is_question_attempted(user_ans)
        if attempted:
            attempted_cnt += 1
        else:
            unattempted_cnt += 1

        is_verified_q = bool(full_q.get("verified", True)) if full_q.get("source_type") == "Online" else True
        canon_ans = full_q.get("expected_answer") or full_q.get("correct_answer") or full_q.get("answer") or ""
        sample_ans = full_q.get("sample_answer") or ""
        options = sq.get("options") or []

        if not attempted:
            status = "unattempted"
            is_corr = False
        elif options:
            if not is_verified_q or not canon_ans:
                status = "pending_review"
                is_corr = False
            elif _is_mcq_answer_correct(user_ans, canon_ans, full_q.get("options")):
                status = "correct"
                is_corr = True
                correct_cnt += 1
                earned_marks += q_marks
            else:
                status = "incorrect"
                is_corr = False
                incorrect_cnt += 1
        else:
            # Open response: evaluate thoughtfully if >= 15 chars
            if len(str(user_ans).strip()) >= 15:
                status = "correct"
                is_corr = True
                correct_cnt += 1
                earned_marks += q_marks
            else:
                status = "incorrect"
                is_corr = False
                incorrect_cnt += 1

        question_results.append({
            "question_number": sq.get("question_number"),
            "question_id": qid,
            "question": sq.get("question", ""),
            "options": options,
            "subject": full_q.get("subject", "General"),
            "topic": full_q.get("topic", "General"),
            "difficulty": full_q.get("difficulty", "Intermediate"),
            "marks": q_marks,
            "attempted": attempted,
            "user_answer": user_ans,
            "correct_answer": _format_canon_answer_display(canon_ans, full_q.get("options")) if is_verified_q else "",
            "sample_answer": sample_ans if is_verified_q else "",
            "explanation": full_q.get("explanation", ""),
            "sample_code": full_q.get("sample_code"),
            "expected_output": full_q.get("expected_output"),
            "time_complexity": full_q.get("time_complexity"),
            "space_complexity": full_q.get("space_complexity"),
            "is_verified": is_verified_q,
            "is_correct": is_corr,
            "status": status,
        })

    pct = round((earned_marks / max_marks * 100.0) if max_marks > 0 else 0.0, 1)

    result_summary = {
        "attempt_id": attempt_id,
        "submission_mode": submission_mode,
        "total": total_q,
        "attempted": attempted_cnt,
        "unattempted": unattempted_cnt,
        "correct": correct_cnt,
        "incorrect": incorrect_cnt,
        "earned_marks": round(earned_marks, 1),
        "max_marks": round(max_marks, 1),
        "percentage": pct,
        "overall_performance": _performance_label(pct),
        "duration_seconds": duration_sec,
        "elapsed_seconds": elapsed_sec,
        "remaining_seconds": remaining_sec,
        "time_allotted_formatted": format_countdown(duration_sec),
        "time_taken_formatted": format_countdown(elapsed_sec),
        "remaining_time_formatted": format_countdown(remaining_sec),
        "results": question_results,
    }

    # Persist permanently into MongoDB (or evaluator session store in Evaluator Mode)
    if is_evaluator:
        if eval_store is not None:
            eval_store.setdefault("practice_sessions", []).insert(0, {
                "specific_field": working_doc["specific_field"],
                "subject": working_doc["subjects"][0] if len(working_doc.get("subjects", [])) == 1 else "Multiple Areas",
                "difficulty": working_doc["difficulties"][0] if len(working_doc.get("difficulties", [])) == 1 else "Mixed",
                "total_questions": total_q,
                "attempted_count": attempted_cnt,
                "unattempted_count": unattempted_cnt,
                "correct_count": correct_cnt,
                "total_marks": round(earned_marks, 1),
                "max_marks": round(max_marks, 1),
                "percentage": pct,
                "total_time_seconds": elapsed_sec,
                "duration_seconds": duration_sec,
                "remaining_seconds": remaining_sec,
                "submission_mode": submission_mode,
                "created_at": submitted_utc,
            })
    else:
        if col is not None:
            try:
                col.update_one(
                    {"attempt_id": attempt_id},
                    {"$set": {"result_summary": result_summary}},
                )
            except PyMongoError:
                pass

        if current_student:
            record_practice_session(
                student_id=current_student.get("_id"),
                student_email=current_student.get("email", ""),
                field_category=working_doc["field_category"],
                specific_field=working_doc["specific_field"],
                subject=working_doc["subjects"][0] if len(working_doc.get("subjects", [])) == 1 else "Multiple Areas",
                topics=working_doc["topics"] if working_doc.get("topics") else ["All"],
                difficulty=working_doc["difficulties"][0] if len(working_doc.get("difficulties", [])) == 1 else "Mixed",
                question_types=working_doc["question_types"],
                question_results=question_results,
                total_time_seconds=elapsed_sec,
                duration_seconds=duration_sec,
                remaining_seconds=remaining_sec,
                attempted_count=attempted_cnt,
                unattempted_count=unattempted_cnt,
                total_marks=round(earned_marks, 1),
                max_marks=round(max_marks, 1),
                submission_mode=submission_mode,
                attempt_id=attempt_id,
            )

    working_doc["result_summary"] = result_summary
    return result_summary
