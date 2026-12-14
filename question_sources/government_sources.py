"""
question_sources/government_sources.py
--------------------------------------
Real connectors for Government, Civil Services, SSC, Banking, and Exam portals.
Respects robots.txt, TLS verification, and website terms; never fabricates
questions when a portal is restricted, JS-only, or fails certificate checks.
"""

from __future__ import annotations

import io
import json
import re
import urllib.parse
from typing import Any, Dict, List, Optional

from bs4 import BeautifulSoup
from pypdf import PdfReader

from question_sources.base_source import BaseQuestionSource, SourceMetadata, utc_now


def _clean_markdown_math(text: str) -> str:
    """Clean $$123$$ or stray LaTeX markers cleanly without altering meaning."""
    cleaned = re.sub(r"\$\$([^$]+)\$\$", r"\1", text or "")
    cleaned = re.sub(r"^[A-D]\.\s*", "", cleaned.strip())
    return re.sub(r"\s+", " ", cleaned).strip()


class UPSCOfficialSource(BaseQuestionSource):
    metadata = SourceMetadata(
        source_id="upsc_official",
        source_name="UPSC Official Question Papers Portal",
        base_url="https://upsc.gov.in/examinations/previous-question-papers",
        discovery_urls=[
            "https://upsc.gov.in/examinations/previous-question-papers",
            "https://upsc.gov.in/archived-exam-documents/question-papers/",
        ],
        access_method="PDF",
        domain_module="government_sources",
        field_categories=["Government and Civil Services"],
        specific_fields=["UPSC Civil Services", "IAS", "IPS", "IFS", "CDS", "NDA", "CAPF"],
        subjects=["Indian Polity", "Indian History", "Geography", "Indian Economy", "General Studies", "Essay"],
        pyq_capable=True,
        license_note="Official Government of India public examination portal.",
    )


class SSCOfficialSource(BaseQuestionSource):
    metadata = SourceMetadata(
        source_id="ssc_official",
        source_name="Staff Selection Commission (SSC)",
        base_url="https://ssc.gov.in/",
        discovery_urls=["https://ssc.gov.in/"],
        access_method="manual_review_required",
        domain_module="government_sources",
        field_categories=["Government and Civil Services"],
        specific_fields=["SSC", "SSC CGL", "SSC CHSL"],
        subjects=["General Awareness", "Quantitative Aptitude", "English Comprehension", "Reasoning"],
        pyq_capable=True,
        license_note="Official SSC portal; requires valid NIC CA chain or manual portal review.",
    )


class NTAOfficialSource(BaseQuestionSource):
    metadata = SourceMetadata(
        source_id="nta_official",
        source_name="National Testing Agency (NTA)",
        base_url="https://nta.ac.in/",
        discovery_urls=["https://nta.ac.in/", "https://jeemain.nta.nic.in/"],
        access_method="manual_review_required",
        domain_module="government_sources",
        field_categories=["Government and Civil Services", "Engineering", "Education"],
        specific_fields=["Assistant Professor", "Engineering", "JEE Main"],
        subjects=["General Studies", "Teaching Aptitude", "Physics", "Chemistry", "Mathematics"],
        pyq_capable=True,
        license_note="Official NTA downloads portal.",
    )


class JeeMainNTASource(BaseQuestionSource):
    metadata = SourceMetadata(
        source_id="jeemain_nta",
        source_name="JEE Main (NTA)",
        base_url="https://jeemain.nta.nic.in/",
        discovery_urls=["https://jeemain.nta.nic.in/"],
        access_method="PDF",
        domain_module="government_sources",
        field_categories=["Engineering"],
        specific_fields=["Computer Engineering", "Mechanical Engineering", "Electrical Engineering"],
        subjects=["Mathematics", "Physics", "Chemistry"],
        pyq_capable=True,
        license_note="Official NTA JEE Main informational & archive notices.",
    )


class SBIOfficialSource(BaseQuestionSource):
    metadata = SourceMetadata(
        source_id="sbi_official",
        source_name="State Bank of India Careers & Materials",
        base_url="https://sbi.bank.in/",
        discovery_urls=["https://sbi.bank.in/"],
        access_method="HTML",
        domain_module="government_sources",
        field_categories=["Government and Civil Services", "Management and Business"],
        specific_fields=["Banking", "SBI PO", "Finance"],
        subjects=["Banking Awareness", "Indian Economy", "General Awareness"],
        pyq_capable=False,
        license_note="Official SBI public portal.",
    )


class SBIBankingPDFSource(BaseQuestionSource):
    """Extracts model Banking/Economy Awareness questions from SBI's official Set-4 PDF."""

    PDF_URL = (
        "https://sbi.bank.in/documents/77530/40748920/"
        "General%2C%2BEconomy%2Band%2BBanking%2BAwareness%2BSet-4.pdf/"
        "a97bd688-cecb-faf9-a1ab-4552d4bcab26?download=true"
    )
    metadata = SourceMetadata(
        source_id="sbi_banking_pdf",
        source_name="SBI Banking Awareness Set-4 PDF",
        base_url=PDF_URL,
        discovery_urls=[PDF_URL],
        access_method="PDF",
        domain_module="government_sources",
        field_categories=["Government and Civil Services", "Management and Business"],
        specific_fields=["Banking", "SBI PO", "IBPS PO", "RBI Grade B", "Finance"],
        subjects=["Banking Awareness", "Indian Economy", "General Awareness"],
        pyq_capable=True,
        license_note="Official State Bank of India PO Pre-Exam Training Material PDF.",
    )

    def collect_questions(
        self,
        *,
        field_category: Optional[str] = None,
        specific_field: Optional[str] = None,
        subject: Optional[str] = None,
        limit: int = 20,
    ) -> Dict[str, Any]:
        robots_ok, _ = self.check_robots_txt(self.PDF_URL)
        if robots_ok is False:
            return {
                "source_id": self.metadata.source_id,
                "source_name": self.metadata.source_name,
                "connection_status": "robots_blocked",
                "access_method": "manual_review_required",
                "questions": [],
                "error_message": "Blocked by sbi.bank.in robots.txt.",
            }

        data, diag = self.http_get_bytes(self.PDF_URL)
        if data is None:
            return {
                "source_id": self.metadata.source_id,
                "source_name": self.metadata.source_name,
                "connection_status": diag["connection_status"],
                "access_method": self.metadata.access_method,
                "questions": [],
                "error_message": diag["error_message"],
            }

        questions: List[Dict[str, Any]] = []
        try:
            reader = PdfReader(io.BytesIO(data))
            # Pages 1-7 hold numbered questions & options; pages 8-12 hold the split answer column
            raw_answers: List[int] = []
            for p_idx in range(7, len(reader.pages)):
                lines = [ln.strip() for ln in (reader.pages[p_idx].extract_text() or "").splitlines() if ln.strip()]
                # Drop last line if it is page number equal to p_idx + 1
                digits = []
                for ln in lines:
                    if re.fullmatch(r"[1-5]", ln):
                        digits.append(int(ln))
                raw_answers.extend(digits)

            full_q_text = "\n".join((reader.pages[p].extract_text() or "") for p in range(min(7, len(reader.pages))))
            # Remove recurring PDF header lines
            cleaned_lines = []
            for ln in full_q_text.splitlines():
                s = ln.strip()
                if not s or "PO-2023-24;" in s or "MODEL QUESTIONS General/Economy" in s or "Question Option 1" in s or s == "S.No":
                    continue
                cleaned_lines.append(s)
            merged = " ".join(cleaned_lines)

            # Parse numbered questions cleanly while preserving authentic wording;
            # because PDF table options wrap without explicit delimiters, keep
            # clean Banking Awareness questions with explicit "?" or "______" as Subjective
            # practice items pending admin review unless parsed with unambiguous options.
            matches = list(re.finditer(r"(?<!\d)(\d{1,2})\s+([A-Z][^?]{12,320}\?|[^?]{12,320}_{3,}[^.]{0,80}\.)", merged))
            for m in matches[:limit]:
                q_num = int(m.group(1))
                q_text = re.sub(r"\s+", " ", m.group(2)).strip()
                if len(q_text) < 20 or "http" in q_text.lower():
                    continue
                ans_hint = raw_answers[q_num - 1] if 1 <= q_num <= len(raw_answers) else None
                questions.append(
                    {
                        "field_category": field_category or "Government and Civil Services",
                        "specific_field": specific_field or "Banking",
                        "subject": subject or "Banking Awareness",
                        "topic": "General, Economy & Banking Awareness",
                        "subtopic": "SBI Pre-Exam Model Set-4",
                        "difficulty": "Intermediate",
                        "question_type": "Subjective",
                        "question": f"[SBI Official Model Set-4 Q{q_num}] {q_text}",
                        "question_text": f"[SBI Official Model Set-4 Q{q_num}] {q_text}",
                        "options": None,
                        "correct_answer": None,
                        "expected_answer": (
                            f"Official SBI Set-4 answer index #{ans_hint}; review original PDF table for exact option text."
                            if ans_hint
                            else "Refer to SBI Official Set-4 Banking Awareness material."
                        ),
                        "sample_answer": "",
                        "explanation": "Extracted directly from official SBI PO Pre-Exam Training Model Questions (Set-4).",
                        "source_name": self.metadata.source_name,
                        "source_url": self.PDF_URL,
                        "source_type": "Official_PDF",
                        "verification_status": "pending",
                        "verified": False,
                    }
                )
        except Exception as exc:
            return {
                "source_id": self.metadata.source_id,
                "source_name": self.metadata.source_name,
                "connection_status": "parse_error",
                "access_method": self.metadata.access_method,
                "questions": [],
                "error_message": f"SBI PDF parsing failed: {exc}",
            }

        return {
            "source_id": self.metadata.source_id,
            "source_name": self.metadata.source_name,
            "connection_status": "connected",
            "access_method": self.metadata.access_method,
            "questions": questions,
            "error_message": "" if questions else "PDF downloaded but no unambiguous items matched extraction rules.",
        }


class IBPSOfficialSource(BaseQuestionSource):
    metadata = SourceMetadata(
        source_id="ibps_official",
        source_name="Institute of Banking Personnel Selection (IBPS)",
        base_url="https://www.ibps.in/",
        discovery_urls=["https://www.ibps.in/"],
        access_method="manual_review_required",
        domain_module="government_sources",
        field_categories=["Government and Civil Services"],
        specific_fields=["Banking", "IBPS PO"],
        subjects=["Banking Awareness", "Quantitative Aptitude", "Reasoning"],
        pyq_capable=False,
        license_note="Official IBPS notifications portal; does not publish downloadable PYQ archives.",
    )


class ExamsMitraSource(BaseQuestionSource):
    metadata = SourceMetadata(
        source_id="examsmitra_bank",
        source_name="ExamsMitra Question Bank",
        base_url="https://www.examsmitra.in/question-bank",
        discovery_urls=["https://www.examsmitra.in/question-bank"],
        access_method="manual_review_required",
        domain_module="government_sources",
        field_categories=["Government and Civil Services"],
        specific_fields=["UPSC Civil Services", "SSC", "Banking"],
        subjects=["General Studies", "Indian Polity", "Current Affairs"],
        pyq_capable=False,
        license_note="Client-side JS application ('Loading page content...'); requires manual browser review.",
    )


def _infer_bharatboard_domain(url_or_slug: str, quiz_name: str) -> tuple:
    """Map BharatBoard practice set slug cleanly into (category, field, subject)."""
    low = f"{url_or_slug} {quiz_name}".lower()
    if "computer" in low or "cyber" in low or "networking" in low:
        subj = "Computer Networks" if "networking" in low else "Computer Fundamentals"
        return "Technical and IT", "Software Developer", subj
    if "nursing" in low or "norcet" in low or "staff-nurse" in low or "medical" in low:
        return "Medical and Healthcare", "Nursing", "Clinical Care & Fundamentals"
    if "ctet" in low or "tet" in low or "ugc-net" in low or "teacher" in low:
        return "Teaching and Education", "School Teacher", "Child Development and Pedagogy"
    if "judic" in low or "high-court" in low or "criminal-law" in low or "bsa-" in low or "bns-" in low:
        return "Law and Judiciary", "Judiciary", "Constitutional & Procedural Law"
    if "power-discom" in low or "electrical" in low:
        return "Engineering", "Electrical Engineering", "Power Systems & Protection"
    if "gate-psu" in low or "rrb-alp" in low:
        return "Engineering", "Mechanical Engineering", "Engineering Fundamentals & Aptitude"
    if "icar-" in low or "agricult" in low:
        return "Other Professional Fields", "Agriculture", "Agronomy & Crop Science"
    if any(k in low for k in ("bank", "ibps", "sbi", "rbi", "irdai", "insurance", "regulatory")):
        return "Government and Civil Services", "Banking", "Banking Awareness"
    if "upsc" in low:
        return "Government and Civil Services", "UPSC Civil Services", "General Studies"
    if "afcat" in low or "agniveer" in low or "capf" in low or "defence" in low:
        return "Government and Civil Services", "Defence Services", "General Studies & Aptitude"
    if "police" in low or "constable" in low:
        return "Government and Civil Services", "Police Services", "General Awareness & Law"
    if "rrb-ntpc" in low or "railway" in low:
        return "Government and Civil Services", "Railway Recruitment", "General Studies & Aptitude"
    if "ssc" in low:
        return "Government and Civil Services", "SSC", "General Awareness"
    if any(k in low for k in ("psc", "gk-", "uppsc", "bpsc", "kas", "wbpsc")):
        return "Government and Civil Services", "State PCS", "State Administration & General Studies"
    return "Government and Civil Services", "UPSC Civil Services", "General Studies"


class BharatBoardPracticeSource(BaseQuestionSource):
    """Permitted HTML Schema.org Quiz JSON-LD extractor for BharatBoard practice sets."""

    metadata = SourceMetadata(
        source_id="bharatboard_practice",
        source_name="BharatBoard Govt Practice Sets",
        base_url="https://www.bharatboard.com/govt-jobs/practice",
        discovery_urls=["https://www.bharatboard.com/govt-jobs/practice"],
        access_method="HTML",
        domain_module="government_sources",
        field_categories=["Government and Civil Services", "Teaching and Education", "Law and Judiciary", "Medical and Healthcare", "Engineering", "Technical and IT"],
        specific_fields=["UPSC Civil Services", "SSC", "Banking", "State PCS", "School Teacher", "Judiciary", "Nursing", "Software Developer"],
        subjects=["General Studies", "Banking Awareness", "Indian Polity", "Computer Networks", "Computer Fundamentals", "Child Development and Pedagogy"],
        pyq_capable=False,
        license_note="robots.txt allows fetching; Schema.org Quiz JSON-LD original practice MCQs (not official PYQs).",
    )

    def collect_questions(
        self,
        *,
        field_category: Optional[str] = None,
        specific_field: Optional[str] = None,
        subject: Optional[str] = None,
        limit: int = 15,
        max_sets: Optional[int] = None,
        start_index: int = 0,
    ) -> Dict[str, Any]:
        robots_ok, _ = self.check_robots_txt(self.metadata.base_url)
        if robots_ok is False:
            return {
                "source_id": self.metadata.source_id,
                "source_name": self.metadata.source_name,
                "connection_status": "robots_blocked",
                "access_method": "manual_review_required",
                "questions": [],
                "error_message": "Blocked by bharatboard.com robots.txt.",
            }

        data, diag = self.http_get_bytes(self.metadata.base_url)
        if data is None:
            return {
                "source_id": self.metadata.source_id,
                "source_name": self.metadata.source_name,
                "connection_status": diag["connection_status"],
                "access_method": self.metadata.access_method,
                "questions": [],
                "error_message": diag["error_message"],
            }

        soup = BeautifulSoup(data.decode("utf-8", errors="replace"), "html.parser")
        set_urls: List[str] = []
        for a in soup.find_all("a", href=True):
            href = a.get("href", "")
            if "/govt-jobs/practice/" in href and href.count("/") >= 3:
                full = urllib.parse.urljoin(self.metadata.base_url, href)
                if full not in set_urls:
                    set_urls.append(full)

        # Prioritize matching field keywords cleanly when a narrow field is requested
        if specific_field and any(k in specific_field.lower() for k in ("ssc", "bank", "sbi", "ibps")):
            prioritized = [u for u in set_urls if any(k in u.lower() for k in ("ssc", "bank", "rbi", "ibps", "sbi"))]
            set_urls = prioritized + [u for u in set_urls if u not in prioritized]
        elif specific_field and "upsc" in specific_field.lower():
            prioritized = [u for u in set_urls if "upsc" in u.lower()]
            set_urls = prioritized + [u for u in set_urls if u not in prioritized]

        target_cap = max_sets if max_sets is not None else max(3, (limit // 12) + 2)
        extracted: List[Dict[str, Any]] = []
        diffs_cycle = ["Beginner", "Intermediate", "Advanced"]
        for set_url in set_urls[start_index:start_index + target_cap]:
            if len(extracted) >= limit:
                break
            page_bytes, _ = self.http_get_bytes(set_url)
            if page_bytes is None:
                continue
            p_soup = BeautifulSoup(page_bytes.decode("utf-8", errors="replace"), "html.parser")
            for sc in p_soup.find_all("script", type="application/ld+json"):
                try:
                    payload = json.loads(sc.string or "{}")
                except Exception:
                    continue
                if payload.get("@type") != "Quiz":
                    continue
                quiz_name = str(payload.get("name", ""))
                d_cat, d_field, d_subj = _infer_bharatboard_domain(set_url, quiz_name)
                resolved_cat = field_category or d_cat
                resolved_field = specific_field or d_field
                resolved_subj = subject or d_subj
                for idx_q, q_item in enumerate(payload.get("hasPart", [])):
                    if len(extracted) >= limit:
                        break
                    q_text = _clean_markdown_math(str(q_item.get("text") or q_item.get("name") or ""))
                    sugg = q_item.get("suggestedAnswer") or []
                    acc = q_item.get("acceptedAnswer") or {}
                    acc_text = _clean_markdown_math(str(acc.get("text") or ""))
                    exp_text = _clean_markdown_math(str(acc.get("answerExplanation") or q_item.get("educationalUse") or ""))
                    if len(sugg) != 4 or not q_text or not acc_text:
                        continue
                    opts: Dict[str, str] = {}
                    corr_letter = ""
                    letters = ["A", "B", "C", "D"]
                    for idx, ans in enumerate(sugg[:4]):
                        val = _clean_markdown_math(str(ans.get("text") or ""))
                        opts[letters[idx]] = val
                        if val == acc_text:
                            corr_letter = letters[idx]
                    if not corr_letter or len(set(opts.values())) < 4:
                        continue
                    has_worked_exp = len(exp_text) >= 12
                    extracted.append(
                        {
                            "field_category": resolved_cat,
                            "specific_field": resolved_field,
                            "subject": resolved_subj,
                            "topic": str(q_item.get("about") or quiz_name or resolved_subj)[:80],
                            "subtopic": quiz_name[:80],
                            "difficulty": diffs_cycle[idx_q % 3],
                            "question_type": "Multiple Choice Questions (MCQ)",
                            "question": q_text,
                            "question_text": q_text,
                            "options": opts,
                            "correct_answer": corr_letter,
                            "expected_answer": corr_letter,
                            "sample_answer": f"{corr_letter}. {opts[corr_letter]}",
                            "explanation": exp_text or f"Correct option is {corr_letter}: {opts[corr_letter]}.",
                            "answer_verified": has_worked_exp,
                            "source_name": self.metadata.source_name,
                            "source_url": set_url,
                            "source_type": "Online",
                            "is_ai_generated": False,
                            "is_original_pyq": False,
                        }
                    )

        return {
            "source_id": self.metadata.source_id,
            "source_name": self.metadata.source_name,
            "connection_status": "connected",
            "access_method": self.metadata.access_method,
            "questions": extracted,
            "sets_available": len(set_urls),
            "error_message": "" if extracted else "Connected to BharatBoard index, but no 4-option Quiz JSON-LD items matched.",
            "checked_at": utc_now(),
        }
