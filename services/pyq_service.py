"""
services/pyq_service.py
-----------------------
Original Previous Year Questions (PYQs) discovery, official PDF/answer-key
extraction, Real MongoDB persistence (`pyq_questions`, `pyq_import_jobs`,
`pyq_bookmarks`), bookmarking, filtering, and multi-format grading
(`MCQ`, `MSQ`, `NAT`, `Descriptive`, `Essay`, `Case Study`).

Strict Authenticity Rules:
- Never paraphrases or rewrites original PYQ wording.
- Never converts MSQ/NAT/Descriptive PYQs into artificial 4-option MCQs.
- Keeps ORIGINAL PYQ, VERIFIED ANSWER (official key), and AI EXPLANATION
  strictly separated.
- Reports unavailable / TLS-failed / non-extractable authorities honestly.
"""

from __future__ import annotations

import io
import logging
import re
import ssl
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from bs4 import BeautifulSoup
from pypdf import PdfReader
from pymongo.errors import DuplicateKeyError, PyMongoError

from database.collections import (
    get_database,
    get_pyq_bookmarks_collection,
    get_pyq_import_jobs_collection,
    get_pyq_questions_collection,
    init_db_indexes,
)
from question_sources.base_source import BaseQuestionSource, SourceMetadata
from services.duplicate_detector import compute_pyq_fingerprint

logger = logging.getLogger(__name__)

# Supported Original PYQ catalog (official portals & verifiable PDF/Key archives)
PYQ_PAPER_CATALOG: List[Dict[str, Any]] = [
    {
        "catalog_id": "gate_cs1_2025",
        "exam_name": "GATE CS (Computer Science)",
        "exam_year": 2025,
        "paper_name": "CS1 (Computer Science & IT - Shift 1)",
        "field_category": "Technical and IT",
        "specific_field": "Software Developer",
        "subject": "Computer Science & Engineering",
        "source_name": "IIT GATE Official Archive (gate2026.iitg.ac.in)",
        "source_url": "https://gate2026.iitg.ac.in/download.html",
        "qp_pdf_url": "https://gate2026.iitg.ac.in/doc/download/2025/CS12025.pdf",
        "key_pdf_url": "https://gate2026.iitg.ac.in/doc/download/2025_Key/CS1_Keys.pdf",
        "parser": "gate_pdf_pair",
    },
    {
        "catalog_id": "gate_da_2025",
        "exam_name": "GATE DA (Data Science & AI)",
        "exam_year": 2025,
        "paper_name": "DA (Data Science & Artificial Intelligence)",
        "field_category": "Technical and IT",
        "specific_field": "Data Scientist",
        "subject": "Data Science & Artificial Intelligence",
        "source_name": "IIT GATE Official Archive (gate2026.iitg.ac.in)",
        "source_url": "https://gate2026.iitg.ac.in/download.html",
        "qp_pdf_url": "https://gate2026.iitg.ac.in/doc/download/2025/DA2025.pdf",
        "key_pdf_url": "https://gate2026.iitg.ac.in/doc/download/2025_Key/DA_Keys.pdf",
        "parser": "gate_pdf_pair",
    },
    {
        "catalog_id": "gate_ce1_2025",
        "exam_name": "GATE CE (Civil Engineering)",
        "exam_year": 2025,
        "paper_name": "CE1 (Civil Engineering - Shift 1)",
        "field_category": "Engineering",
        "specific_field": "Civil Engineering",
        "subject": "Civil Engineering",
        "source_name": "IIT GATE Official Archive (gate2026.iitg.ac.in)",
        "source_url": "https://gate2026.iitg.ac.in/download.html",
        "qp_pdf_url": "https://gate2026.iitg.ac.in/doc/download/2025/CE12025.pdf",
        "key_pdf_url": "https://gate2026.iitg.ac.in/doc/download/2025_Key/CE1_Keys.pdf",
        "parser": "gate_pdf_pair",
    },
    {
        "catalog_id": "gate_me_2025",
        "exam_name": "GATE ME (Mechanical Engineering)",
        "exam_year": 2025,
        "paper_name": "ME (Mechanical Engineering)",
        "field_category": "Engineering",
        "specific_field": "Mechanical Engineering",
        "subject": "Mechanical Engineering",
        "source_name": "IIT GATE Official Archive (gate2026.iitg.ac.in)",
        "source_url": "https://gate2026.iitg.ac.in/download.html",
        "qp_pdf_url": "https://gate2026.iitg.ac.in/doc/download/2025/ME2025.pdf",
        "key_pdf_url": "https://gate2026.iitg.ac.in/doc/download/2025_Key/ME_Keys.pdf",
        "parser": "gate_pdf_pair",
    },
    {
        "catalog_id": "gate_ee_2025",
        "exam_name": "GATE EE (Electrical Engineering)",
        "exam_year": 2025,
        "paper_name": "EE (Electrical Engineering)",
        "field_category": "Engineering",
        "specific_field": "Electrical Engineering",
        "subject": "Electrical Engineering",
        "source_name": "IIT GATE Official Archive (gate2026.iitg.ac.in)",
        "source_url": "https://gate2026.iitg.ac.in/download.html",
        "qp_pdf_url": "https://gate2026.iitg.ac.in/doc/download/2025/EE2025.pdf",
        "key_pdf_url": "https://gate2026.iitg.ac.in/doc/download/2025_Key/EE_Keys.pdf",
        "parser": "gate_pdf_pair",
    },
    {
        "catalog_id": "gate_cs2_2025",
        "exam_name": "GATE CS (Computer Science)",
        "exam_year": 2025,
        "paper_name": "CS2 (Computer Science & IT - Shift 2)",
        "field_category": "Technical and IT",
        "specific_field": "Software Developer",
        "subject": "Computer Science & Engineering",
        "source_name": "IIT GATE Official Archive (gate2026.iitg.ac.in)",
        "source_url": "https://gate2026.iitg.ac.in/download.html",
        "qp_pdf_url": "https://gate2026.iitg.ac.in/doc/download/2025/CS22025.pdf",
        "key_pdf_url": "https://gate2026.iitg.ac.in/doc/download/2025_Key/CS2_Keys.pdf",
        "parser": "gate_pdf_pair",
    },
    {
        "catalog_id": "gate_ce2_2025",
        "exam_name": "GATE CE (Civil Engineering)",
        "exam_year": 2025,
        "paper_name": "CE2 (Civil Engineering - Shift 2)",
        "field_category": "Engineering",
        "specific_field": "Civil Engineering",
        "subject": "Civil Engineering",
        "source_name": "IIT GATE Official Archive (gate2026.iitg.ac.in)",
        "source_url": "https://gate2026.iitg.ac.in/download.html",
        "qp_pdf_url": "https://gate2026.iitg.ac.in/doc/download/2025/CE22025.pdf",
        "key_pdf_url": "https://gate2026.iitg.ac.in/doc/download/2025_Key/CE2_Keys.pdf",
        "parser": "gate_pdf_pair",
    },
    {
        "catalog_id": "gate_cs1_2024",
        "exam_name": "GATE CS (Computer Science)",
        "exam_year": 2024,
        "paper_name": "CS1 (Computer Science & IT - 2024 Shift 1)",
        "field_category": "Technical and IT",
        "specific_field": "Software Developer",
        "subject": "Computer Science & Engineering",
        "source_name": "IIT GATE Official Archive (gate2026.iitg.ac.in)",
        "source_url": "https://gate2026.iitg.ac.in/download.html",
        "qp_pdf_url": "https://gate2026.iitg.ac.in/doc/download/2024/CS124S5.pdf",
        "key_pdf_url": "https://gate2026.iitg.ac.in/doc/download/2024/CS1FinalAnswerKey.pdf",
        "parser": "gate_pdf_pair",
    },
    {
        "catalog_id": "gate_cs2_2024",
        "exam_name": "GATE CS (Computer Science)",
        "exam_year": 2024,
        "paper_name": "CS2 (Computer Science & IT - 2024 Shift 2)",
        "field_category": "Technical and IT",
        "specific_field": "Software Developer",
        "subject": "Computer Science & Engineering",
        "source_name": "IIT GATE Official Archive (gate2026.iitg.ac.in)",
        "source_url": "https://gate2026.iitg.ac.in/download.html",
        "qp_pdf_url": "https://gate2026.iitg.ac.in/doc/download/2024/CS224S6.pdf",
        "key_pdf_url": "https://gate2026.iitg.ac.in/doc/download/2024/CS2FinalAnswerKey.pdf",
        "parser": "gate_pdf_pair",
    },
    {
        "catalog_id": "gate_da_2024",
        "exam_name": "GATE DA (Data Science & AI)",
        "exam_year": 2024,
        "paper_name": "DA (Data Science & AI - 2024)",
        "field_category": "Technical and IT",
        "specific_field": "Data Scientist",
        "subject": "Data Science & Artificial Intelligence",
        "source_name": "IIT GATE Official Archive (gate2026.iitg.ac.in)",
        "source_url": "https://gate2026.iitg.ac.in/download.html",
        "qp_pdf_url": "https://gate2026.iitg.ac.in/doc/download/2024/DA24S1.pdf",
        "key_pdf_url": "https://gate2026.iitg.ac.in/doc/download/2024/DAFinalAnswerKey.pdf",
        "parser": "gate_pdf_pair",
    },
    {
        "catalog_id": "gate_ce1_2024",
        "exam_name": "GATE CE (Civil Engineering)",
        "exam_year": 2024,
        "paper_name": "CE1 (Civil Engineering - 2024)",
        "field_category": "Engineering",
        "specific_field": "Civil Engineering",
        "subject": "Civil Engineering",
        "source_name": "IIT GATE Official Archive (gate2026.iitg.ac.in)",
        "source_url": "https://gate2026.iitg.ac.in/download.html",
        "qp_pdf_url": "https://gate2026.iitg.ac.in/doc/download/2024/CE124S3.pdf",
        "key_pdf_url": "https://gate2026.iitg.ac.in/doc/download/2024/CE1FinalAnswerKey.pdf",
        "parser": "gate_pdf_pair",
    },
    {
        "catalog_id": "gate_me_2024",
        "exam_name": "GATE ME (Mechanical Engineering)",
        "exam_year": 2024,
        "paper_name": "ME (Mechanical Engineering - 2024)",
        "field_category": "Engineering",
        "specific_field": "Mechanical Engineering",
        "subject": "Mechanical Engineering",
        "source_name": "IIT GATE Official Archive (gate2026.iitg.ac.in)",
        "source_url": "https://gate2026.iitg.ac.in/download.html",
        "qp_pdf_url": "https://gate2026.iitg.ac.in/doc/download/2024/ME24S2.pdf",
        "key_pdf_url": "https://gate2026.iitg.ac.in/doc/download/2024/MEFinalAnswerKey.pdf",
        "parser": "gate_pdf_pair",
    },
    {
        "catalog_id": "gate_ee_2024",
        "exam_name": "GATE EE (Electrical Engineering)",
        "exam_year": 2024,
        "paper_name": "EE (Electrical Engineering - 2024)",
        "field_category": "Engineering",
        "specific_field": "Electrical Engineering",
        "subject": "Electrical Engineering",
        "source_name": "IIT GATE Official Archive (gate2026.iitg.ac.in)",
        "source_url": "https://gate2026.iitg.ac.in/download.html",
        "qp_pdf_url": "https://gate2026.iitg.ac.in/doc/download/2024/EE24S8.pdf",
        "key_pdf_url": "https://gate2026.iitg.ac.in/doc/download/2024/EEFinalAnswerKey.pdf",
        "parser": "gate_pdf_pair",
    },
    {
        "catalog_id": "gate_ec_2024",
        "exam_name": "GATE EC (Electronics Engineering)",
        "exam_year": 2024,
        "paper_name": "EC (Electronics & Communication - 2024)",
        "field_category": "Engineering",
        "specific_field": "Electronics Engineering",
        "subject": "Electronics & Communication",
        "source_name": "IIT GATE Official Archive (gate2026.iitg.ac.in)",
        "source_url": "https://gate2026.iitg.ac.in/download.html",
        "qp_pdf_url": "https://gate2026.iitg.ac.in/doc/download/2024/EC24S7.pdf",
        "key_pdf_url": "https://gate2026.iitg.ac.in/doc/download/2024/ECFinalAnswerKey.pdf",
        "parser": "gate_pdf_pair",
    },
    {
        "catalog_id": "gate_cs_2023",
        "exam_name": "GATE CS (Computer Science)",
        "exam_year": 2023,
        "paper_name": "CS (Computer Science & IT - 2023)",
        "field_category": "Technical and IT",
        "specific_field": "Software Developer",
        "subject": "Computer Science & Engineering",
        "source_name": "IIT GATE Official Archive (gate2026.iitg.ac.in)",
        "source_url": "https://gate2026.iitg.ac.in/download.html",
        "qp_pdf_url": "https://gate2026.iitg.ac.in/doc/download/2023/cs_2023.pdf",
        "key_pdf_url": "https://gate2026.iitg.ac.in/doc/download/Answer_keys2023/CS_ANS_GATE2023.pdf",
        "parser": "gate_pdf_pair",
    },
    {
        "catalog_id": "gate_ec_2025",
        "exam_name": "GATE EC (Electronics Engineering)",
        "exam_year": 2025,
        "paper_name": "EC (Electronics & Communication)",
        "field_category": "Engineering",
        "specific_field": "Electronics Engineering",
        "subject": "Electronics & Communication",
        "source_name": "IIT GATE Official Archive (gate2026.iitg.ac.in)",
        "source_url": "https://gate2026.iitg.ac.in/download.html",
        "qp_pdf_url": "https://gate2026.iitg.ac.in/doc/download/2025/EC2025.pdf",
        "key_pdf_url": "https://gate2026.iitg.ac.in/doc/download/2025_Key/EC_Keys.pdf",
        "parser": "gate_pdf_pair",
    },
    {
        "catalog_id": "upsc_cse_official",
        "exam_name": "UPSC Civil Services (Prelims & Mains)",
        "exam_year": 2025,
        "paper_name": "UPSC Official Previous Papers Portal",
        "field_category": "Government and Civil Services",
        "specific_field": "UPSC Civil Services",
        "subject": "General Studies & Essay",
        "source_name": "UPSC Official Website (upsc.gov.in)",
        "source_url": "https://upsc.gov.in/archived-exam-documents/question-papers/",
        "qp_pdf_url": "https://upsc.gov.in/archived-exam-documents/question-papers/",
        "key_pdf_url": None,
        "parser": "official_portal_archive",
    },
    {
        "catalog_id": "ctet_archive_official",
        "exam_name": "CTET (Teaching Eligibility)",
        "exam_year": 2024,
        "paper_name": "CTET Official Archive",
        "field_category": "Teaching and Education",
        "specific_field": "School Teacher",
        "subject": "Child Development and Pedagogy",
        "source_name": "CBSE CTET Official Archive (ctet.nic.in)",
        "source_url": "https://ctet.nic.in/archive/",
        "qp_pdf_url": "https://ctet.nic.in/archive/",
        "key_pdf_url": None,
        "parser": "official_portal_archive",
    },
    {
        "catalog_id": "jeemain_nta_official",
        "exam_name": "JEE Main (NTA)",
        "exam_year": 2025,
        "paper_name": "JEE Main Official Portal",
        "field_category": "Engineering",
        "specific_field": "Computer Engineering",
        "subject": "Physics, Chemistry & Mathematics",
        "source_name": "NTA JEE Main Portal (jeemain.nta.nic.in)",
        "source_url": "https://jeemain.nta.nic.in/",
        "qp_pdf_url": "https://jeemain.nta.nic.in/",
        "key_pdf_url": None,
        "parser": "official_portal_archive",
    },
]

_PYQ_HELPER_SOURCE = BaseQuestionSource(timeout=25, max_retries=2)
_PYQ_HELPER_SOURCE.metadata = SourceMetadata(
    source_id="pyq_pdf_fetcher",
    source_name="Official PYQ PDF Extractor",
    base_url="https://gate2026.iitg.ac.in/download.html",
    discovery_urls=[],
    access_method="PDF",
    domain_module="pyq_service",
)


# ---------------------------------------------------------------------------
# Official GATE PDF & Answer Key Parsers
# ---------------------------------------------------------------------------

def _parse_gate_answer_key_pdf(pdf_bytes: bytes) -> Dict[int, Dict[str, Any]]:
    """Parse IIT GATE final answer key table into {q_no: {q_type, section, key, marks}}."""
    reader = PdfReader(io.BytesIO(pdf_bytes))
    full_text = "\n".join((p.extract_text() or "") for p in reader.pages)
    keys: Dict[int, Dict[str, Any]] = {}

    # Format: "<q_no> <session> <MCQ|MSQ|NAT> <Section> <Key/Range> <Marks>"
    pattern = re.compile(
        r"^\s*(\d{1,3})\s+\d+\s+(MCQ|MSQ|NAT)\s+([A-Z0-9\-]+)\s+(.+?)\s+(\d+)\s*$",
        re.MULTILINE,
    )
    for m in pattern.finditer(full_text):
        q_no = int(m.group(1))
        q_fmt = m.group(2).strip().upper()
        section = m.group(3).strip()
        ans_key = re.sub(r"\s+", " ", m.group(4)).strip()
        marks = int(m.group(5))
        keys[q_no] = {
            "question_format": q_fmt,
            "section": section,
            "official_answer": ans_key,
            "marks": marks,
        }
    return keys


def _clean_gate_question_block(raw_block: str) -> str:
    lines: List[str] = []
    for ln in raw_block.splitlines():
        s = ln.strip()
        if not s:
            continue
        if re.search(r"Organising Institute:\s*IIT", s, re.IGNORECASE):
            continue
        if re.match(r"^Q\.\d+\s*[–\-]\s*Q\.\d+\s+Carry", s, re.IGNORECASE):
            continue
        if re.match(r"^(General Aptitude|Computer Science|Data Science|Civil Engineering|Mechanical Engineering|Electrical Engineering|Electronics)", s) and len(s) < 65:
            continue
        lines.append(s)
    return "\n".join(lines).strip()


def _parse_gate_question_paper_pdf(
    pdf_bytes: bytes,
    answer_keys: Dict[int, Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Extract verbatim IIT GATE questions paired with official answer keys.

    Skips any question referencing embedded raster graphics/tables that cannot be
    represented accurately in plain text (`see figure`, unreadable symbol formulas).
    """
    reader = PdfReader(io.BytesIO(pdf_bytes))
    full_text = "\n".join((p.extract_text() or "") for p in reader.pages)

    # Split at genuine question headers: line beginning with `Q.<num> `
    matches = list(re.finditer(r"(?m)^\s*Q\.(\d{1,3})\s+", full_text))
    extracted: List[Dict[str, Any]] = []

    for idx, m in enumerate(matches):
        q_no = int(m.group(1))
        start = m.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(full_text)
        raw_block = _clean_gate_question_block(full_text[start:end])
        if len(raw_block) < 25:
            continue

        key_info = answer_keys.get(q_no)
        if not key_info:
            continue

        q_fmt = key_info["question_format"]
        official_ans = key_info["official_answer"]
        marks = key_info["marks"]
        section = key_info["section"]

        # Skip questions that rely on unextracted diagram figures or corrupted glyph fonts
        lower_blk = raw_block.lower()
        if any(phrase in lower_blk for phrase in ("shown in the figure", "following figure", "given figure", "figure below", "circuit shown")):
            continue
        if raw_block.count("\ufffd") >= 2:
            continue

        if q_fmt in ("MCQ", "MSQ"):
            # Extract options (A) ... (B) ... (C) ... (D) ... (supports both newline & inline table formatting)
            opt_match = re.search(
                r"(?s)^(.*?)\n\s*\(A\)\s*(.*?)\n\s*\(B\)\s*(.*?)\n\s*\(C\)\s*(.*?)\n\s*\(D\)\s*(.*)$",
                raw_block,
            ) or re.search(
                r"(?s)^(.*?)\s+\(A\)\s*(.*?)\s+\(B\)\s*(.*?)\s+\(C\)\s*(.*?)\s+\(D\)\s*(.*)$",
                raw_block,
            )
            if not opt_match:
                continue
            q_stem = re.sub(r"\s+", " ", opt_match.group(1)).strip()
            opts = {
                "A": re.sub(r"\s+", " ", opt_match.group(2)).strip(),
                "B": re.sub(r"\s+", " ", opt_match.group(3)).strip(),
                "C": re.sub(r"\s+", " ", opt_match.group(4)).strip(),
                "D": re.sub(r"\s+", " ", opt_match.group(5)).strip(),
            }
            if len(q_stem) < 15 or any(len(v) == 0 for v in opts.values()) or len(set(opts.values())) < 4:
                continue
            # Validate official key letters match A..D (or GATE 'MTA' marks-to-all)
            if official_ans.upper() == "MTA":
                pass
            else:
                parts = [p.strip().upper() for p in re.split(r"[;,]", official_ans) if p.strip()]
                if not parts or any(p not in ("A", "B", "C", "D") for p in parts):
                    continue
        else:
            # NAT (Numerical Answer Type): preserve stem verbatim, no forced options
            q_stem = re.sub(r"\s+", " ", raw_block).strip()
            if len(q_stem) < 20:
                continue
            opts = None

        extracted.append(
            {
                "question_number": f"Q.{q_no}",
                "q_num_int": q_no,
                "question_format": q_fmt,
                "section": section,
                "question_text": q_stem,
                "options": opts,
                "official_answer": official_ans,
                "marks": marks,
            }
        )

    return extracted


# ---------------------------------------------------------------------------
# Import / Ingestion Operations into `pyq_questions` & `pyq_import_jobs`
# ---------------------------------------------------------------------------

def import_pyq_from_catalog(
    catalog_id: str,
    *,
    max_questions: int = 40,
    triggered_by: str = "admin",
) -> Dict[str, Any]:
    """Import Original PYQs from an authentic configured exam archive into Real MongoDB."""
    db = get_database()
    if db is not None:
        init_db_indexes(db)
    pyq_col = get_pyq_questions_collection()
    jobs_col = get_pyq_import_jobs_collection()

    entry = next((c for c in PYQ_PAPER_CATALOG if c["catalog_id"] == catalog_id), None)
    if entry is None:
        return {"success": False, "error": f"Unknown PYQ catalog entry '{catalog_id}'."}
    if pyq_col is None:
        return {"success": False, "error": "Real MongoDB connection is offline."}

    now = datetime.now(timezone.utc)
    job_id = f"pyq_{catalog_id}_{now.strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:5]}"

    def _record_job(
        status: str,
        *,
        extracted: int = 0,
        inserted: int = 0,
        duplicates: int = 0,
        error_msg: str = "",
    ) -> Dict[str, Any]:
        doc = {
            "job_id": job_id,
            "catalog_id": catalog_id,
            "exam_name": entry["exam_name"],
            "exam_year": entry["exam_year"],
            "paper_name": entry["paper_name"],
            "source_name": entry["source_name"],
            "source_url": entry["source_url"],
            "qp_pdf_url": entry.get("qp_pdf_url"),
            "key_pdf_url": entry.get("key_pdf_url"),
            "status": status,
            "extracted_count": extracted,
            "inserted_count": inserted,
            "duplicates_skipped": duplicates,
            "error_message": error_msg,
            "triggered_by": triggered_by,
            "created_at": now,
            "completed_at": datetime.now(timezone.utc),
        }
        if jobs_col is not None:
            try:
                jobs_col.insert_one(dict(doc))
            except PyMongoError as exc:
                logger.warning(f"Failed saving pyq_import_jobs record: {exc}")
        return doc

    if entry["parser"] == "official_portal_archive":
        # Probe live official archive URL honestly (checks TLS & PDF links)
        robots_ok, robots_note = _PYQ_HELPER_SOURCE.check_robots_txt(entry["source_url"])
        if robots_ok is False:
            job = _record_job("failed", error_msg=f"Blocked by robots.txt ({robots_note}).")
            return {"success": False, "job": job, "error": job["error_message"]}

        data, diag = _PYQ_HELPER_SOURCE.http_get_bytes(entry["source_url"])
        if data is None:
            job = _record_job("failed", error_msg=diag.get("error_message") or diag.get("connection_status"))
            return {"success": False, "job": job, "error": job["error_message"]}

        # Inspect HTML for paired QP+Key PDFs; report honestly when portal requires manual verification
        soup = BeautifulSoup(data.decode("utf-8", errors="replace"), "html.parser")
        pdf_links = [
            urllib.parse.urljoin(entry["source_url"], a.get("href", ""))
            for a in soup.find_all("a", href=True)
            if ".pdf" in a.get("href", "").lower()
        ]
        msg = (
            f"Portal reachable (HTTP {diag.get('http_status')}, {len(pdf_links)} PDF links detected), "
            f"but no automated question+answer-key pairing schema is available for {entry['exam_name']}. "
            f"Marked for admin manual PDF verification rather than guessing answers."
        )
        job = _record_job("manual_review_required", error_msg=msg)
        return {"success": False, "job": job, "error": msg}

    # Automated IIT GATE PDF + Final Answer Key Pair Import
    qp_url = entry["qp_pdf_url"]
    key_url = entry["key_pdf_url"]
    qp_bytes, qp_diag = _PYQ_HELPER_SOURCE.http_get_bytes(qp_url)
    if qp_bytes is None:
        job = _record_job("failed", error_msg=f"Question paper PDF failed: {qp_diag.get('error_message')}")
        return {"success": False, "job": job, "error": job["error_message"]}

    key_bytes, key_diag = _PYQ_HELPER_SOURCE.http_get_bytes(key_url)
    if key_bytes is None:
        job = _record_job("failed", error_msg=f"Answer key PDF failed: {key_diag.get('error_message')}")
        return {"success": False, "job": job, "error": job["error_message"]}

    answer_keys = _parse_gate_answer_key_pdf(key_bytes)
    parsed_items = _parse_gate_question_paper_pdf(qp_bytes, answer_keys)[:max_questions]

    inserted = 0
    duplicates = 0
    for item in parsed_items:
        fp = compute_pyq_fingerprint(
            entry["exam_name"],
            entry["exam_year"],
            entry["paper_name"],
            item["question_number"],
            item["question_text"],
        )
        qid = f"PYQ-{catalog_id.upper()}-{item['question_number'].replace('.', '')}"
        section_topic = "General Aptitude" if item["section"] == "GA" else entry["subject"]
        qt_low = item["question_text"].lower()
        subj_assigned = entry["subject"]
        if item["section"] == "GA":
            subj_assigned = "General Aptitude"
        elif "GATE CS" in entry["exam_name"] or "GATE DA" in entry["exam_name"]:
            if any(k in qt_low for k in ("tcp", "udp", "ip ", "subnet", "cidr", "routing", "osi", "arp", "dns", "mac", "csma", "ethernet", "congestion")):
                subj_assigned = "Computer Networks"
            elif any(k in qt_low for k in ("sql", "relational algebra", "b-tree", "b+ tree", "normal form", "bcnf", "serializab", "acid", "foreign key", "transaction", "tuple")):
                subj_assigned = "Database Management System"
            elif any(k in qt_low for k in ("deadlock", "semaphore", "page fault", "virtual memory", "tlb", "paging", "context switch", "scheduling", "process", "thread", "fork(")):
                subj_assigned = "Operating System"
            elif any(k in qt_low for k in ("binary search", "avl", "heap", "dijkstra", "spanning tree", "dfs", "bfs", "time complexity", "asymptotic", "sorting", "quicksort", "mergesort", "linked list", "stack", "queue", "tree")):
                subj_assigned = "Data Structures and Algorithms"
            elif any(k in qt_low for k in ("gradient descent", "regression", "classification", "clustering", "k-means", "svm", "neural", "entropy", "bayes", "pca")):
                subj_assigned = "Machine Learning"
        doc = {
            "question_id": qid,
            "pyq_fingerprint": fp,
            "is_original_pyq": True,
            "content_label": "ORIGINAL PYQ",
            "field_category": entry["field_category"],
            "specific_field": entry["specific_field"],
            "exam_name": entry["exam_name"],
            "exam_year": int(entry["exam_year"]),
            "paper_name": entry["paper_name"],
            "subject": subj_assigned,
            "topic": section_topic,
            "question_number": item["question_number"],
            "question_format": item["question_format"],
            "question_text": item["question_text"],
            "passage_or_case": None,
            "options": item["options"],
            "official_answer": item["official_answer"],
            "answer_label": "VERIFIED ANSWER",
            "ai_explanation": None,
            "marks": item["marks"],
            "source_name": entry["source_name"],
            "source_url": entry["source_url"],
            "source_pdf_url": qp_url,
            "answer_key_pdf_url": key_url,
            "source_type": "Official_PDF",
            "verification_status": "Verified",
            "is_active": True,
            "imported_at": now,
            "created_at": now,
            "updated_at": now,
        }
        try:
            pyq_col.insert_one(doc)
            inserted += 1
        except DuplicateKeyError:
            duplicates += 1
        except PyMongoError as exc:
            logger.warning(f"PYQ insert warning for {qid}: {exc}")

    job = _record_job(
        "completed",
        extracted=len(parsed_items),
        inserted=inserted,
        duplicates=duplicates,
    )
    return {
        "success": True,
        "job": job,
        "extracted": len(parsed_items),
        "inserted": inserted,
        "duplicates_skipped": duplicates,
    }


def save_verified_pyq_manual(doc_input: Dict[str, Any]) -> Tuple[bool, str]:
    """Allow authorized administrators to insert an authentic PYQ preserving original format."""
    pyq_col = get_pyq_questions_collection()
    if pyq_col is None:
        return False, "Real MongoDB connection unavailable."

    exam_name = str(doc_input.get("exam_name") or "").strip()
    exam_year = int(doc_input.get("exam_year") or 2024)
    paper_name = str(doc_input.get("paper_name") or "General Paper").strip()
    q_no = str(doc_input.get("question_number") or "Q.1").strip()
    q_text = str(doc_input.get("question_text") or "").strip()
    q_fmt = str(doc_input.get("question_format") or "Descriptive").strip()

    if not exam_name or len(q_text) < 15:
        return False, "Exam name and complete original question text (>=15 chars) are required."

    fp = compute_pyq_fingerprint(exam_name, exam_year, paper_name, q_no, q_text)
    now = datetime.now(timezone.utc)
    qid = str(doc_input.get("question_id") or f"PYQ-ADM-{uuid.uuid4().hex[:8].upper()}")

    official_ans = doc_input.get("official_answer")
    official_ans_clean = str(official_ans).strip() if official_ans and str(official_ans).strip() else None

    doc = {
        "question_id": qid,
        "pyq_fingerprint": fp,
        "is_original_pyq": True,
        "content_label": "ORIGINAL PYQ",
        "field_category": str(doc_input.get("field_category") or "Government and Civil Services").strip(),
        "specific_field": str(doc_input.get("specific_field") or exam_name).strip(),
        "exam_name": exam_name,
        "exam_year": exam_year,
        "paper_name": paper_name,
        "subject": str(doc_input.get("subject") or "General Studies").strip(),
        "topic": str(doc_input.get("topic") or "Previous Year Paper").strip(),
        "question_number": q_no,
        "question_format": q_fmt,
        "question_text": q_text,
        "passage_or_case": str(doc_input.get("passage_or_case") or "").strip() or None,
        "options": doc_input.get("options") if q_fmt in ("MCQ", "MSQ") else None,
        "official_answer": official_ans_clean,
        "answer_label": "VERIFIED ANSWER" if official_ans_clean else None,
        "ai_explanation": str(doc_input.get("ai_explanation") or "").strip() or None,
        "marks": int(doc_input.get("marks") or (1 if q_fmt == "MCQ" else 10)),
        "source_name": str(doc_input.get("source_name") or "Official Exam Paper").strip(),
        "source_url": str(doc_input.get("source_url") or "").strip(),
        "source_pdf_url": str(doc_input.get("source_pdf_url") or "").strip(),
        "source_type": "Official_Admin_Verified",
        "verification_status": "Verified" if official_ans_clean else "Pending",
        "is_active": True,
        "imported_at": now,
        "created_at": now,
        "updated_at": now,
    }
    try:
        pyq_col.insert_one(doc)
        return True, f"Inserted Original PYQ '{qid}'."
    except DuplicateKeyError:
        return False, "Duplicate PYQ detected (same exam, year, paper, question number & text)."
    except PyMongoError as exc:
        return False, f"MongoDB insert error: {exc}"


# ---------------------------------------------------------------------------
# Retrieval, Filtering, Bookmarks & Grading
# ---------------------------------------------------------------------------

def _build_pyq_scope_query(
    field_category: Optional[str] = None,
    specific_field: Optional[str] = None,
    exam_name: Optional[str] = None,
    exam_year: Optional[int] = None,
    paper_name: Optional[str] = None,
    subject: Optional[str] = None,
    question_format: Optional[str] = None,
    only_verified: bool = False,
) -> Dict[str, Any]:
    """Constructs a strict domain-isolated MongoDB query for `pyq_questions`."""
    q: Dict[str, Any] = {"is_active": True}
    if field_category and field_category != "All":
        q["field_category"] = field_category
    if specific_field and specific_field != "All Fields":
        from database.taxonomy import expand_field_aliases
        aliases = expand_field_aliases(specific_field)
        q["specific_field"] = {"$in": aliases} if len(aliases) > 1 else aliases[0]
    if exam_name and exam_name != "All":
        q["exam_name"] = exam_name
    if exam_year:
        q["exam_year"] = int(exam_year)
    if paper_name and paper_name != "All":
        q["paper_name"] = paper_name
    if subject and subject != "All":
        q["subject"] = subject
    if question_format and question_format != "All":
        q["question_format"] = question_format
    if only_verified:
        q["verification_status"] = "Verified"
    return q


def get_pyq_filter_options(
    field_category: Optional[str] = None,
    specific_field: Optional[str] = None,
    exam_name: Optional[str] = None,
) -> Dict[str, List[Any]]:
    """Return distinct available PYQ filter values scoped strictly to the user's career domain & exam."""
    col = get_pyq_questions_collection()
    if col is None:
        return {"exams": [], "years": [], "papers": [], "subjects": [], "formats": []}
    exam_scope_q = _build_pyq_scope_query(
        field_category=field_category,
        specific_field=specific_field,
    )
    detail_scope_q = _build_pyq_scope_query(
        field_category=field_category,
        specific_field=specific_field,
        exam_name=exam_name,
    )
    try:
        return {
            "exams": sorted(x for x in col.distinct("exam_name", exam_scope_q) if x),
            "years": sorted((x for x in col.distinct("exam_year", detail_scope_q) if x), reverse=True),
            "papers": sorted(x for x in col.distinct("paper_name", detail_scope_q) if x),
            "subjects": sorted(x for x in col.distinct("subject", detail_scope_q) if x),
            "formats": sorted(x for x in col.distinct("question_format", detail_scope_q) if x),
        }
    except PyMongoError:
        return {"exams": [], "years": [], "papers": [], "subjects": [], "formats": []}


def query_pyqs(
    *,
    field_category: Optional[str] = None,
    specific_field: Optional[str] = None,
    exam_name: Optional[str] = None,
    exam_year: Optional[int] = None,
    paper_name: Optional[str] = None,
    subject: Optional[str] = None,
    question_format: Optional[str] = None,
    only_verified: bool = False,
    limit: int = 20,
    shuffle: bool = False,
) -> List[Dict[str, Any]]:
    """Query matching Original PYQs directly from Real MongoDB with strict career-domain filtering."""
    col = get_pyq_questions_collection()
    if col is None:
        return []
    q = _build_pyq_scope_query(
        field_category=field_category,
        specific_field=specific_field,
        exam_name=exam_name,
        exam_year=exam_year,
        paper_name=paper_name,
        subject=subject,
        question_format=question_format,
        only_verified=only_verified,
    )

    try:
        if shuffle:
            pipeline = [{"$match": q}, {"$sample": {"size": max(1, int(limit))}}]
            return list(col.aggregate(pipeline))
        return list(
            col.find(q).sort([("exam_year", -1), ("question_number", 1)]).limit(max(1, int(limit)))
        )
    except PyMongoError:
        return []


def grade_pyq_attempt(pyqs: List[Dict[str, Any]], user_answers: Dict[str, Any]) -> Dict[str, Any]:
    """Evaluate PYQ submission accurately across MCQ, MSQ, NAT, and Descriptive formats.

    Objective formats (`MCQ`, `MSQ`, `NAT`) are checked against `official_answer`.
    Descriptive / Essay / Case Study items never force MCQ grading.
    """
    total = len(pyqs)
    attempted = 0
    correct = 0
    incorrect = 0
    subjective_written = 0
    total_marks = 0.0
    earned_marks = 0.0
    rows: List[Dict[str, Any]] = []

    for q in pyqs:
        qid = str(q.get("question_id"))
        fmt = str(q.get("question_format") or "MCQ").upper()
        marks = float(q.get("marks") or 1)
        off_ans = q.get("official_answer")
        u_val = user_answers.get(qid)

        if fmt in ("DESCRIPTIVE", "UPSC MAINS", "ESSAY", "CASE STUDY", "SUBJECTIVE"):
            written = str(u_val or "").strip()
            has_ans = bool(written)
            if has_ans:
                attempted += 1
                subjective_written += 1
            rows.append(
                {
                    "question_id": qid,
                    "question_format": fmt,
                    "marks": marks,
                    "user_answer": written or "Not Attempted",
                    "official_answer": off_ans or "Self-Evaluation / Official Rubric Pending",
                    "is_correct": None,
                    "requires_self_review": True,
                }
            )
            continue

        total_marks += marks
        has_ans = bool(u_val) if not isinstance(u_val, list) else len(u_val) > 0
        if not has_ans:
            rows.append(
                {
                    "question_id": qid,
                    "question_format": fmt,
                    "marks": marks,
                    "user_answer": "Unattempted",
                    "official_answer": off_ans or "Key Unavailable",
                    "is_correct": False,
                    "requires_self_review": False,
                }
            )
            continue

        attempted += 1
        is_ok = False
        if off_ans and str(off_ans).upper() == "MTA":
            is_ok = True
        elif fmt == "MCQ" and off_ans:
            is_ok = str(u_val).strip().upper() == str(off_ans).strip().upper()
        elif fmt == "MSQ" and off_ans:
            expected_set = {x.strip().upper() for x in re.split(r"[;,]", str(off_ans)) if x.strip()}
            given_set = {str(x).strip().upper() for x in (u_val if isinstance(u_val, list) else [u_val]) if str(x).strip()}
            is_ok = bool(expected_set) and given_set == expected_set
        elif fmt == "NAT" and off_ans:
            try:
                num = float(str(u_val).strip())
                m_rng = re.match(r"^\s*(-?\d+(?:\.\d+)?)\s*to\s*(-?\d+(?:\.\d+)?)\s*$", str(off_ans), re.IGNORECASE)
                if m_rng:
                    lo, hi = float(m_rng.group(1)), float(m_rng.group(2))
                    is_ok = lo <= num <= hi
                else:
                    is_ok = abs(num - float(str(off_ans).strip())) <= 1e-3
            except ValueError:
                is_ok = False

        if is_ok:
            correct += 1
            earned_marks += marks
        else:
            incorrect += 1

        rows.append(
            {
                "question_id": qid,
                "question_format": fmt,
                "marks": marks,
                "user_answer": ", ".join(u_val) if isinstance(u_val, list) else str(u_val),
                "official_answer": off_ans or "Key Unavailable",
                "is_correct": is_ok,
                "requires_self_review": False,
            }
        )

    pct = round((earned_marks / total_marks) * 100, 1) if total_marks > 0 else 0.0
    return {
        "total_questions": total,
        "attempted": attempted,
        "unattempted": total - attempted,
        "correct": correct,
        "incorrect": incorrect,
        "subjective_written": subjective_written,
        "total_objective_marks": total_marks,
        "earned_objective_marks": earned_marks,
        "percentage": pct,
        "details": rows,
    }


def toggle_pyq_bookmark(student_id: str, pyq_id: str) -> bool:
    """Bookmark or unbookmark an Original PYQ for a student. Returns new state (True=bookmarked)."""
    col = get_pyq_bookmarks_collection()
    if col is None or not student_id or not pyq_id:
        return False
    existing = col.find_one({"student_id": str(student_id), "pyq_id": str(pyq_id)})
    if existing:
        col.delete_one({"_id": existing["_id"]})
        return False
    col.insert_one(
        {
            "student_id": str(student_id),
            "pyq_id": str(pyq_id),
            "created_at": datetime.now(timezone.utc),
        }
    )
    return True


def get_student_pyq_bookmarks(student_id: str) -> List[str]:
    col = get_pyq_bookmarks_collection()
    if col is None or not student_id:
        return []
    return [d["pyq_id"] for d in col.find({"student_id": str(student_id)}, {"pyq_id": 1})]


def get_pyq_admin_stats() -> Dict[str, Any]:
    """Return real MongoDB statistics for Original PYQs and import jobs."""
    col = get_pyq_questions_collection()
    jobs_col = get_pyq_import_jobs_collection()
    if col is None:
        return {"total": 0, "verified": 0, "pending": 0, "by_exam": [], "by_format": [], "recent_jobs": []}
    try:
        total = col.count_documents({"is_active": True})
        verified = col.count_documents({"is_active": True, "verification_status": "Verified"})
        pending = col.count_documents({"is_active": True, "verification_status": {"$ne": "Verified"}})
        by_exam = list(
            col.aggregate(
                [
                    {"$match": {"is_active": True}},
                    {"$group": {"_id": {"exam": "$exam_name", "year": "$exam_year"}, "count": {"$sum": 1}}},
                    {"$sort": {"_id.year": -1, "_id.exam": 1}},
                ]
            )
        )
        by_format = list(
            col.aggregate(
                [
                    {"$match": {"is_active": True}},
                    {"$group": {"_id": "$question_format", "count": {"$sum": 1}}},
                    {"$sort": {"count": -1}},
                ]
            )
        )
        recent_jobs = (
            list(jobs_col.find({}, {"_id": 0}).sort("created_at", -1).limit(20))
            if jobs_col is not None
            else []
        )
        return {
            "total": total,
            "verified": verified,
            "pending": pending,
            "by_exam": by_exam,
            "by_format": by_format,
            "recent_jobs": recent_jobs,
        }
    except PyMongoError:
        return {"total": 0, "verified": 0, "pending": 0, "by_exam": [], "by_format": [], "recent_jobs": []}
