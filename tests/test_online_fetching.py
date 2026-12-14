"""
Unit and Integration Tests for Online Interview Question Fetching,
Quality Validation, Fingerprint Deduplication, Admin Approval Queue,
and Permanent Real MongoDB Storage across Multi-Domain Career Fields.
"""
from datetime import datetime, timezone
import pytest

from database.collections import (
    get_questions_collection,
    get_practice_sessions_collection,
    init_db_indexes,
)
from database.connection import get_database, reset_connection
from database.question_repository import (
    compute_question_fingerprint,
    save_fetched_questions,
    get_pending_verification_questions,
    approve_question,
    reject_question,
    get_extended_question_stats,
    count_questions,
)
from database.question_service import record_practice_session, get_student_practice_history
from services.question_validator import validate_online_question, validate_fetched_batch
from services.online_question_fetcher import fetch_online_questions
from services.question_retrieval_service import retrieve_with_online_fallback
from tests.conftest import is_real_mongo_online


TEST_ONLINE_QID_PREFIX = "ONL-"
TEST_EMAIL = "online.practice.tester@test.edu"
TEST_TOPIC_UNIQUE = "__OnlineFetchTestTopic__"


@pytest.fixture(autouse=True)
def cleanup_online_test_records():
    """Removes synthetic online test questions and test practice sessions cleanly."""
    q_col = get_questions_collection()
    p_col = get_practice_sessions_collection()
    if q_col is not None:
        q_col.delete_many({"topic": TEST_TOPIC_UNIQUE})
    if p_col is not None:
        p_col.delete_many({"student_email": TEST_EMAIL})
    yield
    q_col = get_questions_collection()
    p_col = get_practice_sessions_collection()
    if q_col is not None:
        q_col.delete_many({"topic": TEST_TOPIC_UNIQUE})
    if p_col is not None:
        p_col.delete_many({"student_email": TEST_EMAIL})


# ----------------------------------------------------------------------------
# 1. QUALITY VALIDATION & ANTI-FABRICATION TESTS
# ----------------------------------------------------------------------------

def test_validator_rejects_snippets_duplicates_and_offdomain_leaks():
    """Rejects search snippets, boilerplate, off-domain leaks, and removes in-batch duplicates."""
    batch = [
        # Valid verified Technical MCQ
        {
            "question": "Which data structure guarantees LIFO (Last In First Out) retrieval?",
            "options": ["Queue", "Stack", "Heap", "Graph"],
            "correct_answer": "Stack",
            "explanation": "A stack pushes and pops from the top element.",
            "answer_verified": True,
            "source_name": "OpenTDB Computer Science API",
            "source_url": "https://opentdb.com/api.php?category=18",
            "question_type": "Multiple Choice Questions (MCQ)",
            "difficulty": "Beginner",
        },
        # Duplicate of first question (different whitespace/casing)
        {
            "question": "  which data structure guarantees LIFO (Last In First Out) retrieval? ",
            "options": ["Queue", "Stack", "Heap", "Graph"],
            "correct_answer": "Stack",
            "answer_verified": True,
            "source_name": "OpenTDB",
            "source_url": "https://opentdb.com/api.php",
        },
        # Reject truncated search snippet
        {
            "question": "Indian Constitution Article 32 empowers citizens to...",
            "source_name": "Web Search",
            "source_url": "https://example.com/polity",
        },
        # Reject boilerplate
        {
            "question": "Click here to subscribe now and read full UPSC polity answers.",
            "source_name": "Web Search",
            "source_url": "https://example.com/sub",
        },
        # Reject off-domain programming leak into UPSC Civil Services
        {
            "field_category": "Government and Civil Services",
            "specific_field": "UPSC Civil Services (IAS, IPS, IFS, etc.)",
            "question": "Explain Python decorator execution and CSS Grid alignment.",
            "source_name": "Blog",
            "source_url": "https://example.com/code",
        },
    ]

    tech_res = validate_fetched_batch(
        batch[:4],
        target_category="Technical and IT",
        target_field="Software Developer",
        target_subject="Data Structures and Algorithms",
        target_topic=TEST_TOPIC_UNIQUE,
        target_difficulty="Beginner",
    )
    assert len(tech_res["valid"]) == 1
    assert len(tech_res["rejected"]) == 3
    assert tech_res["valid"][0]["verified"] is True

    # Validate domain isolation check on batch[4] targeting UPSC
    ok_upsc, _, err_upsc = validate_online_question(
        batch[4],
        target_category="Government and Civil Services",
        target_field="UPSC Civil Services (IAS, IPS, IFS, etc.)",
        target_subject="Indian Constitution and Polity",
        target_topic=TEST_TOPIC_UNIQUE,
    )
    assert ok_upsc is False
    assert "Off-domain" in err_upsc


def test_validator_never_invents_unverified_answers():
    """Questions without an authentic verified answer stay unverified with empty correct_answer."""
    ok, doc, reason = validate_online_question(
        {
            "question": "Analyze the doctrine of Basic Structure in the Indian Constitution for judicial review.",
            "explanation": "Wikipedia summary explaining Kesavananda Bharati (1973).",
            "answer_verified": False,
            "correct_answer": "Should not leak as verified",
            "source_name": "Wikipedia (Wikimedia API)",
            "source_url": "https://en.wikipedia.org/wiki/Basic_structure_doctrine",
            "question_type": "Conceptual Questions",
            "difficulty": "Advanced",
        },
        target_category="Government and Civil Services",
        target_field="UPSC Civil Services (IAS, IPS, IFS, etc.)",
        target_subject="Indian Constitution and Polity",
        target_topic=TEST_TOPIC_UNIQUE,
        target_difficulty="Advanced",
    )
    assert ok is True, reason
    assert doc["verified"] is False
    assert doc["verification_status"] in ("Pending", "pending_verification")
    assert doc["correct_answer"] is None
    assert doc["expected_answer"] is None
    assert doc["sample_answer"] is None


def test_missing_api_key_handled_honestly(monkeypatch):
    """Unconfigured optional NEWS_API_KEY reports not_configured cleanly without crashing."""
    import services.online_question_fetcher as fetcher

    monkeypatch.setattr(fetcher, "NEWS_API_KEY", "")
    # Isolate optional provider call
    items, status = fetcher._fetch_optional_newsapi_provider(
        "Government and Civil Services",
        "UPSC Civil Services (IAS, IPS, IFS, etc.)",
        "Current Affairs",
        "National Policy",
        "Intermediate",
        ["Current Affairs Questions"],
        3,
        4,
    )
    assert items == []
    assert "not_configured" in status


def test_online_fetcher_failure_handled_honestly(monkeypatch):
    """When network/HTTP providers fail, fetch_online_questions returns honest errors and 0 questions."""
    import services.online_question_fetcher as fetcher

    monkeypatch.setattr(fetcher, "_http_get_json", lambda url, timeout=5, retries=0: (None, "Simulated network timeout"))
    res = fetch_online_questions(
        field_category="Engineering",
        specific_field="Civil Engineering",
        subject="Structural Engineering",
        topic="Shear Force",
        difficulty="Intermediate",
        question_types=["Conceptual Questions"],
        max_results=5,
    )
    assert res["success"] is False
    assert res["questions"] == []
    assert len(res["errors"]) >= 1


# ----------------------------------------------------------------------------
# 2. REAL MONGODB STORAGE, DEDUPLICATION, REUSE & ADMIN VERIFICATION TESTS
# ----------------------------------------------------------------------------

@pytest.mark.skipif(
    not is_real_mongo_online(),
    reason="Real MongoDB service is not currently running on localhost:27017."
)
def test_mongodb_short_circuit_when_sufficient_questions_exist(monkeypatch):
    """STEP 3: When MongoDB already has enough matching questions, online fetching is NOT triggered."""
    db = get_database()
    init_db_indexes(db)

    # Seed 3 distinct verified UPSC Beginner questions under unique test topic
    distinct_prompts = [
        ("How do Writ petitions under Article 32 protect Fundamental Rights?", "Article 32 empowers the Supreme Court to issue writs like Habeas Corpus and Mandamus."),
        ("Explain how the Seventh Schedule divides legislative subjects between Union and States.", "It separates legislative authority into Union, State, and Concurrent Lists."),
        ("What makes the Directive Principles of State Policy non-justiciable yet fundamental to governance?", "Under Article 37, DPSPs guide state legislation and socio-economic justice without direct court enforcement."),
    ]
    seed_docs = [
        {
            "field_category": "Government and Civil Services",
            "specific_field": "UPSC Civil Services (IAS, IPS, IFS, etc.)",
            "subject": "Indian Constitution and Polity",
            "topic": TEST_TOPIC_UNIQUE,
            "difficulty": "Beginner",
            "question_type": "Conceptual Questions",
            "question": q_txt,
            "correct_answer": ans_txt,
            "expected_answer": ans_txt,
            "explanation": "Constitutional law evaluation.",
            "answer_verified": True,
            "source_name": "Curated Test Bank",
            "source_url": "https://example.edu/constitution",
        }
        for q_txt, ans_txt in distinct_prompts
    ]
    val = validate_fetched_batch(
        seed_docs,
        target_category="Government and Civil Services",
        target_field="UPSC Civil Services (IAS, IPS, IFS, etc.)",
        target_subject="Indian Constitution and Polity",
        target_topic=TEST_TOPIC_UNIQUE,
        target_difficulty="Beginner",
        target_qtype="Conceptual Questions",
    )
    save_res = save_fetched_questions(val["valid"])
    assert save_res["inserted"] == 3

    # Ensure online fetcher explodes if accidentally invoked
    monkeypatch.setattr(
        "services.question_retrieval_service.fetch_online_questions",
        lambda **kwargs: (_ for _ in ()).throw(AssertionError("Online fetcher should NOT be called!")),
    )

    rep = retrieve_with_online_fallback(
        field_category="Government and Civil Services",
        specific_field="UPSC Civil Services (IAS, IPS, IFS, etc.)",
        subjects=["Indian Constitution and Polity"],
        topics=[TEST_TOPIC_UNIQUE],
        difficulties=["Beginner"],
        question_types=["Conceptual Questions"],
        requested_count=2,
    )
    assert rep["online_triggered"] is False
    assert rep["db_count_before"] == 3
    assert len(rep["questions"]) == 2
    assert rep["questions"][0]["difficulty"] == "Beginner"


@pytest.mark.skipif(
    not is_real_mongo_online(),
    reason="Real MongoDB service is not currently running on localhost:27017."
)
def test_insufficient_db_triggers_online_fetch_dedup_and_persists_across_restart(monkeypatch):
    """
    Tests Scenarios 2, 3, 4, 7, 9, 10, 11, 13, 15, 16:
    - 1 existing question + request 4 triggers online fetch
    - Validated questions save with BSON datetime & unique fingerprint
    - Repeated online duplicates do NOT insert duplicate records
    - Existing & new questions persist across MongoDB connection reset (restart simulation)
    - Admin review can approve/reject pending questions
    - Practice session history saves cleanly
    """
    # Step A: Insert 1 pre-existing Civil Engineering Intermediate question
    existing_val = validate_fetched_batch(
        [{
            "question": "How does effective stress govern the shear strength of saturated cohesive soils?",
            "correct_answer": "By Terzaghi's principle, shear strength depends on effective normal stress rather than total stress.",
            "explanation": "Drainage conditions control pore water pressure dissipation.",
            "answer_verified": True,
            "source_name": "University Geotechnical Notes",
            "source_url": "https://example.edu/geotech",
            "difficulty": "Intermediate",
            "question_type": "Conceptual Questions",
        }],
        target_category="Engineering",
        target_field="Civil Engineering",
        target_subject="Soil Mechanics",
        target_topic=TEST_TOPIC_UNIQUE,
        target_difficulty="Intermediate",
        target_qtype="Conceptual Questions",
    )
    assert save_fetched_questions(existing_val["valid"])["inserted"] == 1

    # Mock deterministic online response returning 1 duplicate + 2 new valid + 1 invalid snippet
    def fake_online_fetch(**kwargs):
        return {
            "questions": [
                # Duplicate of existing DB question
                {
                    "question": "How does effective stress govern the shear strength of saturated cohesive soils?",
                    "explanation": "Should be skipped as duplicate without overwriting existing answer.",
                    "answer_verified": False,
                    "source_name": "Wikipedia (Wikimedia API)",
                    "source_url": "https://en.wikipedia.org/wiki/Effective_stress",
                    "difficulty": "Intermediate",
                    "question_type": "Conceptual Questions",
                },
                # New pending-verification Civil Engineering question
                {
                    "question": "Evaluate consolidation settlement mechanisms and time-rate behavior in compressible clay strata.",
                    "explanation": "Wikipedia summary of Terzaghi 1D consolidation theory.",
                    "answer_verified": False,
                    "source_name": "Wikipedia (Wikimedia API)",
                    "source_url": "https://en.wikipedia.org/wiki/Consolidation_(soil)",
                    "difficulty": "Intermediate",
                    "question_type": "Conceptual Questions",
                },
                # New verified Civil Engineering question
                {
                    "question": "Why are shear keys used beneath retaining wall bases on sloped clay foundations?",
                    "correct_answer": "Shear keys mobilize passive resistance deeper in stiffer strata to prevent horizontal sliding.",
                    "explanation": "Increases factor of safety against sliding failure.",
                    "answer_verified": True,
                    "source_name": "Engineering StackExchange",
                    "source_url": "https://engineering.stackexchange.com/questions/example",
                    "difficulty": "Intermediate",
                    "question_type": "Conceptual Questions",
                },
                # Invalid snippet (must be rejected)
                {
                    "question": "Click here to view soil mechanics PDF...",
                    "source_name": "Bad Snippet",
                    "source_url": "https://example.com/bad",
                },
            ],
            "providers_tried": ["Wikipedia", "StackExchange"],
            "provider_statuses": {"Wikipedia": "ok", "StackExchange": "ok"},
            "success": True,
            "errors": [],
        }

    monkeypatch.setattr("services.question_retrieval_service.fetch_online_questions", fake_online_fetch)

    rep = retrieve_with_online_fallback(
        field_category="Engineering",
        specific_field="Civil Engineering",
        subjects=["Soil Mechanics"],
        topics=[TEST_TOPIC_UNIQUE],
        difficulties=["Intermediate"],
        question_types=["Conceptual Questions"],
        requested_count=4,
    )

    assert rep["online_triggered"] is True
    assert rep["db_count_before"] == 1
    assert rep["online_valid_count"] == 3
    assert rep["online_rejected_count"] == 1
    assert rep["newly_stored_count"] == 2
    assert rep["duplicates_skipped_count"] == 1
    assert rep["total_available_after"] == 3
    assert len(rep["questions"]) == 3  # Requested 4, honestly returns the 3 available

    # Verify BSON datetime and provenance in Real MongoDB
    q_col = get_questions_collection()
    stored_docs = list(q_col.find({"topic": TEST_TOPIC_UNIQUE}))
    assert len(stored_docs) == 3
    pending_docs = [d for d in stored_docs if not d.get("verified")]
    assert len(pending_docs) == 1
    assert isinstance(pending_docs[0]["fetched_at"], datetime)
    assert isinstance(pending_docs[0]["created_at"], datetime)
    assert pending_docs[0]["correct_answer"] in (None, "")  # Never fabricated!

    # Verify Admin queue & Approval workflow
    queue = get_pending_verification_questions(
        field_category="Engineering",
        specific_field="Civil Engineering",
        verification_status="pending_verification",
    )
    pending_qids = [q["question_id"] for q in queue]
    assert pending_docs[0]["question_id"] in pending_qids

    ok_app, _ = approve_question(
        pending_docs[0]["question_id"],
        updates={"expected_answer": "Admin-verified Terzaghi primary & secondary consolidation answer."},
    )
    assert ok_app is True

    # Simulate application restart by resetting MongoDB client cache
    reset_connection()

    reused_rep = retrieve_with_online_fallback(
        field_category="Engineering",
        specific_field="Civil Engineering",
        subjects=["Soil Mechanics"],
        topics=[TEST_TOPIC_UNIQUE],
        difficulties=["Intermediate"],
        question_types=["Conceptual Questions"],
        requested_count=3,
    )
    assert reused_rep["online_triggered"] is False
    assert len(reused_rep["questions"]) == 3

    # Extended stats reflect online provenance & source breakdown
    ext_stats = get_extended_question_stats()
    assert ext_stats["online_fetched_count"] >= 2
    assert "source_breakdown" in ext_stats

    # Save practice session cleanly
    ok_sess, _, sess_id = record_practice_session(
        student_id=None,
        student_email=TEST_EMAIL,
        field_category="Engineering",
        specific_field="Civil Engineering",
        subject="Soil Mechanics",
        topics=[TEST_TOPIC_UNIQUE],
        difficulty="Intermediate",
        question_types=["Conceptual Questions"],
        question_results=[
            {
                "question_id": q["question_id"],
                "subject": q["subject"],
                "topic": q["topic"],
                "difficulty": q["difficulty"],
                "user_answer": "Terzaghi effective stress explanation...",
                "correct_answer": q.get("correct_answer", ""),
                "is_correct": True,
            }
            for q in reused_rep["questions"]
        ],
        total_time_seconds=45,
    )
    assert ok_sess is True
    assert sess_id is not None


@pytest.mark.skipif(
    not is_real_mongo_online(),
    reason="Real MongoDB service is not currently running on localhost:27017."
)
def test_live_wikipedia_and_opentdb_online_fetch_end_to_end():
    """
    Live integration check hitting free public educational APIs (Wikipedia / OpenTDB)
    to verify real HTTP parsing, validation, and permanent MongoDB persistence for
    both UPSC Civil Services and Technical & IT.
    """
    # Live UPSC online fetch via Wikipedia public API
    upsc_res = fetch_online_questions(
        field_category="Government and Civil Services",
        specific_field="UPSC Civil Services (IAS, IPS, IFS, etc.)",
        subject="Indian Constitution and Polity",
        topic="Fundamental Rights",
        difficulty="Intermediate",
        question_types=["Conceptual Questions"],
        max_results=3,
        timeout=8,
    )
    assert "Wikipedia" in upsc_res["providers_tried"]
    # If online, verify fetched items validate cleanly; if external host unreachable, ensure honest error state
    if upsc_res["questions"]:
        val = validate_fetched_batch(
            upsc_res["questions"],
            target_category="Government and Civil Services",
            target_field="UPSC Civil Services (IAS, IPS, IFS, etc.)",
            target_subject="Indian Constitution and Polity",
            target_topic=TEST_TOPIC_UNIQUE,
            target_difficulty="Intermediate",
            target_qtype="Conceptual Questions",
        )
        assert len(val["valid"]) >= 1
        save_res = save_fetched_questions(val["valid"])
        assert save_res["success"] is True
        assert (save_res["inserted"] + save_res["skipped_duplicates"]) >= 1

    # Live Technical & IT fetch via OpenTDB
    tech_res = fetch_online_questions(
        field_category="Technical and IT",
        specific_field="Python Developer",
        subject="Python",
        topic="Data Structures",
        difficulty="Beginner",
        question_types=["Multiple Choice Questions (MCQ)"],
        max_results=3,
        timeout=8,
    )
    assert "OpenTDB" in tech_res["providers_tried"]
    if tech_res["questions"]:
        assert tech_res["questions"][0]["field_category"] == "Technical and IT"


@pytest.mark.skipif(
    not is_real_mongo_online(),
    reason="Real MongoDB service is not currently running on localhost:27017."
)
def test_streamlit_practice_and_admin_ui_render_online_fetching_controls():
    """Verifies updated Student Practice & Admin UI render retrieval status, fetch button, and verification metrics."""
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    from config.settings import ADMIN_EMAIL, ADMIN_PASSWORD
    from utils.auth import authenticate_admin

    app_path = str(Path(__file__).resolve().parent.parent / "app.py")

    # 1. Student Practice Page UI
    at_student = AppTest.from_file(app_path, default_timeout=15)
    at_student.session_state["current_student"] = {
        "_id": "eval_ready",
        "name": "UI Practice Check",
        "email": "ui.practice@preview.local",
        "selected_category": "Government and Civil Services",
        "selected_field": "UPSC Civil Services (IAS, IPS, IFS, etc.)",
    }
    at_student.session_state["selected_category"] = "Government and Civil Services"
    at_student.session_state["selected_field"] = "UPSC Civil Services (IAS, IPS, IFS, etc.)"
    at_student.session_state["current_page"] = "Interview Question Generator"
    at_student.run()

    assert not at_student.exception
    student_text = "\n".join(
        [getattr(el, "value", "") for el in at_student.markdown]
        + [getattr(el, "label", "") for el in at_student.button]
    )
    assert "Question Bank Availability" in student_text
    assert "Start Mock Test" in student_text
    assert "Fetch More Questions Online" not in student_text
    assert "Fetch Questions Online" not in student_text

    # 2. Admin Panel Verification Queue & Metrics UI
    ok_adm, admin_doc, _ = authenticate_admin(ADMIN_EMAIL, ADMIN_PASSWORD)
    assert ok_adm is True
    at_admin = AppTest.from_file(app_path, default_timeout=15)
    at_admin.session_state["is_admin"] = True
    at_admin.session_state["current_admin"] = admin_doc
    at_admin.session_state["current_page"] = "Admin and Question Management"
    at_admin.run()

    assert not at_admin.exception
    admin_metrics = [getattr(m, "label", "") for m in at_admin.metric]
    assert "Total MCQs (4-Opt)" in admin_metrics
    assert "Total Subjective" in admin_metrics
    assert "Pending Review" in admin_metrics

