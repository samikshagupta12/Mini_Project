"""
services/duplicate_detector.py
------------------------------
Unified duplicate-detection service for both regular interview questions and
Original Previous Year Questions (PYQs), reusing repository fingerprinting and
Jaccard token similarity checks.
"""

from __future__ import annotations

import hashlib
import re
from typing import Iterable, Optional

from database.question_repository import (
    compute_question_fingerprint,
    normalize_question_text,
)
from services.question_validator import is_similar_duplicate


def compute_pyq_fingerprint(
    exam_name: str,
    exam_year: int,
    paper_name: str,
    question_number: str,
    question_text: str,
) -> str:
    """Compute a deterministic SHA-256 deduplication key for an original PYQ.

    Includes `(exam_name, exam_year, paper_name, question_number, normalized text)`
    so identical questions from the same official paper cannot be inserted twice,
    even if re-imported across sync runs.
    """
    norm_exam = re.sub(r"\s+", " ", str(exam_name or "").strip().lower())
    norm_paper = re.sub(r"\s+", " ", str(paper_name or "").strip().lower())
    norm_qno = re.sub(r"\s+", "", str(question_number or "").strip().lower())
    content_fp = compute_question_fingerprint(question_text or "")
    raw_key = f"{norm_exam}|{int(exam_year)}|{norm_paper}|{norm_qno}|{content_fp}"
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


def is_duplicate_text(
    candidate_text: str,
    existing_fingerprints: Iterable[str],
    existing_texts: Optional[Iterable[str]] = None,
) -> bool:
    """Return True if candidate matches an existing fingerprint or high-similarity text."""
    fp = compute_question_fingerprint(candidate_text)
    if fp in set(existing_fingerprints):
        return True
    if existing_texts:
        for prev in existing_texts:
            if is_similar_duplicate(candidate_text, prev):
                return True
    return False


__all__ = [
    "normalize_question_text",
    "compute_question_fingerprint",
    "compute_pyq_fingerprint",
    "is_similar_duplicate",
    "is_duplicate_text",
]
