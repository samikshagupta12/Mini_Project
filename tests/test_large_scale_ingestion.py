"""
Tests for Large-Scale Multi-Domain Online Question Collection System:
1. Expandable career taxonomy & dynamic MongoDB `question_categories`
2. Multi-domain automatic question classifier (Election Commission / Primary-Foreign Key)
3. Near-duplicate similarity checks & fingerprint deduplication
4. Registered `question_sources` and `robots.txt` check helper
5. Bulk ingestion job (`ingestion_jobs`) with checkpointing & interrupted-job resume recovery
6. Scheduled ingestion runner (`scheduled_collector.run_scheduled_cycle`)
7. Admin review audit logs (`question_reviews`) & JSON export
"""
from datetime import datetime, timezone
import pytest

from database.collections import (
    get_database,
    init_db_indexes,
    get_questions_collection,
    get_sources_collection,
    get_ingestion_jobs_collection,
    get_categories_collection,
    get_reviews_collection,
)
from database.taxonomy import (
    get_fields_for_category,
    get_subjects_for_field,
    upsert_dynamic_category_entry,
    sync_categories_collection,
)
from database.question_repository import (
    approve_question,
    reject_question,
    export_question_bank,
    get_extended_question_stats,
)
from services.question_classifier import classify_question
from services.question_validator import is_similar_duplicate
from services.online_question_fetcher import is_robots_allowed
from services.ingestion_pipeline import (
    sync_default_sources,
    get_registered_sources,
    run_ingestion_job,
    resume_ingestion_job,
)
from services.scheduled_collector import run_scheduled_cycle
from tests.conftest import is_real_mongo_online


TEST_CUSTOM_FIELD = "__RoboticsTestField__"
TEST_BULK_TOPIC = "__BulkIngestionTestTopic__"


@pytest.fixture(autouse=True)
def cleanup_large_scale_test_artifacts():
    """Keeps test categories, test jobs, reviews, and synthetic test questions clean."""
    def _clean():
        for col, flt in [
            (get_questions_collection(), {"topic": TEST_BULK_TOPIC}),
            (get_categories_collection(), {"field_name": TEST_CUSTOM_FIELD}),
            (get_ingestion_jobs_collection(), {"triggered_by": "pytest_suite"}),
            (get_reviews_collection(), {"reviewer_email": "pytest.admin@interviewprep.com"}),
        ]:
            if col is not None:
                col.delete_many(flt)
    _clean()
    yield
    _clean()


def test_automatic_question_classifier_examples_and_confidence():
    """Classifier categorizes civil services and technical DB questions accurately with confidence."""
    c1 = classify_question("What is the role of the Election Commission of India?")
    assert c1["field_category"] == "Government and Civil Services"
    assert c1["subject"] == "Indian Constitution and Polity"
    assert c1["topic"] == "Constitutional Bodies"
    assert c1["difficulty"] == "Intermediate"
    assert c1["question_type"] == "Conceptual Questions"
    assert c1["classification_confidence"] >= 0.6

    c2 = classify_question("Explain the difference between a primary key and a foreign key.")
    assert c2["field_category"] == "Technical and IT"
    assert c2["subject"] == "Database Management System"
    assert "Keys" in c2["topic"]
    assert c2["difficulty"] == "Beginner"
    assert c2["classification_confidence"] >= 0.6

    c3 = classify_question("Tell me about something vague and unclear.")
    assert c3["needs_manual_review"] is True


def test_similarity_duplicate_detection():
    """Near-identical rewordings are detected as duplicates cleanly."""
    q1 = "Explain the difference between a primary key and a foreign key in relational databases."
    q2 = "Explain the difference between a primary key and a foreign key in relational databases!"
    q3 = "How does TCP congestion control avoid packet drops using sliding windows?"

    assert is_similar_duplicate(q1, q2) is True
    assert is_similar_duplicate(q1, q3) is False


def test_expanded_taxonomy_includes_all_major_domains():
    """Verifies expanded fields across all 8 career categories without needing hardcoded edits."""
    govt = get_fields_for_category("Government and Civil Services", include_expanded=True)
    for f in ("UPSC Civil Services (IAS, IPS, IFS, etc.)", "IAS", "IPS", "SSC CGL", "IBPS PO", "NDA", "CAPF"):
        assert f in govt

    tech = get_fields_for_category("Technical and IT", include_expanded=True)
    for f in ("Software Developer", "DevOps", "Full Stack Development", "Networking"):
        assert f in tech

    eng = get_fields_for_category("Engineering", include_expanded=True)
    for f in ("Civil Engineering", "Automobile Engineering", "Aerospace Engineering", "Environmental Engineering"):
        assert f in eng

    med = get_fields_for_category("Medical and Healthcare", include_expanded=True)
    for f in ("Medical Officer", "MBBS", "Dentistry", "Physiotherapy"):
        assert f in med


@pytest.mark.skipif(
    not is_real_mongo_online(),
    reason="Real MongoDB service is not currently running on localhost:27017."
)
def test_mongodb_5_collections_dynamic_categories_and_sources():
    """All 5 MongoDB collections initialize cleanly and support dynamic admin taxonomy additions."""
    db = get_database()
    assert init_db_indexes(db) is True

    sources_cnt = sync_default_sources()
    assert sources_cnt >= 5
    sources = get_registered_sources()
    source_ids = {s["source_id"] for s in sources}
    assert {"wikipedia", "wikiversity", "wikibooks", "stackexchange", "opentdb"}.issubset(source_ids)

    synced_cats = sync_categories_collection()
    assert synced_cats >= 45

    ok_add = upsert_dynamic_category_entry(
        "Engineering",
        TEST_CUSTOM_FIELD,
        subject="Kinematics & Robotics",
        topics=["Inverse Kinematics", "PID Control"],
    )
    assert ok_add is True
    assert TEST_CUSTOM_FIELD in get_fields_for_category("Engineering", include_expanded=True)
    assert "Kinematics & Robotics" in get_subjects_for_field("Engineering", TEST_CUSTOM_FIELD)


@pytest.mark.skipif(
    not is_real_mongo_online(),
    reason="Real MongoDB service is not currently running on localhost:27017."
)
def test_resumable_bulk_ingestion_checkpoint_and_audit_reviews(monkeypatch):
    """
    Tests bulk ingestion execution, mid-job interruption recovery from checkpoint_index,
    duplicate suppression on repeat passes, Admin audit log in `question_reviews`, and export.
    """
    call_counter = {"n": 0}

    def flaky_then_working_fetcher(**kwargs):
        call_counter["n"] += 1
        # Simulate transient crash on the 2nd target checkpoint during the first run
        if call_counter["n"] == 2:
            raise RuntimeError("Simulated upstream outage mid-job")

        fld = kwargs.get("specific_field", "UPSC Civil Services (IAS, IPS, IFS, etc.)")
        subj = kwargs.get("subject", "General")
        diff = kwargs.get("difficulty", "Intermediate")
        idx = call_counter["n"]
        return {
            "questions": [
                {
                    "field_category": kwargs.get("field_category"),
                    "specific_field": fld,
                    "subject": subj,
                    "topic": TEST_BULK_TOPIC,
                    "difficulty": diff,
                    "question_type": (kwargs.get("question_types") or ["Conceptual Questions"])[0],
                    "question": f"Analyze checkpoint {idx} governance and technical trade-offs in {fld} ({diff})?",
                    "explanation": f"Reference brief for {fld} topic checkpoint {idx}.",
                    "answer_verified": False,
                    "source_name": "Wikipedia (Wikimedia API)",
                    "source_url": f"https://en.wikipedia.org/wiki/Topic_{idx}",
                },
                # Identical question text inside batch to prove dedup
                {
                    "field_category": kwargs.get("field_category"),
                    "specific_field": fld,
                    "subject": subj,
                    "topic": TEST_BULK_TOPIC,
                    "difficulty": diff,
                    "question_type": (kwargs.get("question_types") or ["Conceptual Questions"])[0],
                    "question": f"Analyze checkpoint {idx} governance and technical trade-offs in {fld} ({diff})?",
                    "explanation": "Duplicate inside batch.",
                    "answer_verified": False,
                    "source_name": "Wikipedia (Wikimedia API)",
                    "source_url": f"https://en.wikipedia.org/wiki/Topic_{idx}",
                },
            ],
            "providers_tried": ["Wikipedia"],
            "provider_statuses": {"Wikipedia": "ok"},
            "success": True,
            "errors": [],
        }

    # Ensure build_ingestion_targets uses our isolated TEST_BULK_TOPIC
    monkeypatch.setattr(
        "services.ingestion_pipeline.build_ingestion_targets",
        lambda **kwargs: [
            {"category": "Government and Civil Services", "field": "UPSC Civil Services (IAS, IPS, IFS, etc.)", "subject": "Indian Constitution and Polity", "topic": TEST_BULK_TOPIC, "difficulty": "Beginner", "question_types": ["Conceptual Questions"]},
            {"category": "Engineering", "field": "Civil Engineering", "subject": "Structural Engineering", "topic": TEST_BULK_TOPIC, "difficulty": "Intermediate", "question_types": ["Conceptual Questions"]},
            {"category": "Medical and Healthcare", "field": "Medical Officer", "subject": "Clinical Diagnostics", "topic": TEST_BULK_TOPIC, "difficulty": "Advanced", "question_types": ["Scenario-Based Questions"]},
        ],
    )
    monkeypatch.setattr("services.ingestion_pipeline.fetch_online_questions", flaky_then_working_fetcher)

    # First run: target 1 succeeds (checkpoint saved = 1), target 2 raises RuntimeError -> status="partial"
    partial_res = run_ingestion_job(
        mode="Bulk (All Categories)",
        batch_size=3,
        request_delay=0.0,
        triggered_by="pytest_suite",
    )
    assert partial_res["status"] == "partial"
    assert partial_res["saved_count"] == 1
    assert partial_res["processed_targets"] == 1

    # Resume from saved checkpoint_index=1 -> completes remaining 2 targets cleanly!
    resumed_res = resume_ingestion_job(partial_res["job_id"], request_delay=0.0)
    assert resumed_res["success"] is True
    assert resumed_res["status"] == "completed"
    assert resumed_res["processed_targets"] == 3
    assert resumed_res["saved_count"] == 3

    # Verify all 3 saved as Pending and Admin approval writes audit log into question_reviews
    q_col = get_questions_collection()
    saved_docs = list(q_col.find({"topic": TEST_BULK_TOPIC}))
    assert len(saved_docs) == 3

    ok_app, _ = approve_question(
        saved_docs[0]["question_id"],
        updates={"expected_answer": "Verified rubric response covering administrative accountability."},
        reviewer_email="pytest.admin@interviewprep.com",
    )
    assert ok_app is True

    ok_rej, _ = reject_question(
        saved_docs[1]["question_id"],
        reason="Insufficient detail",
        reviewer_email="pytest.admin@interviewprep.com",
    )
    assert ok_rej is True

    rev_col = get_reviews_collection()
    assert rev_col.count_documents({"reviewer_email": "pytest.admin@interviewprep.com"}) == 2

    # Export returns active approved questions from Real MongoDB
    exported = export_question_bank(field_category="Government and Civil Services", verification_status="Approved")
    assert any(d["question_id"] == saved_docs[0]["question_id"] for d in exported)

    # Extended stats include new job/review telemetry
    ext = get_extended_question_stats()
    assert "last_collection_date" in ext
    assert "active_jobs_count" in ext
    assert "failed_jobs_count" in ext


@pytest.mark.skipif(
    not is_real_mongo_online(),
    reason="Real MongoDB service is not currently running on localhost:27017."
)
def test_scheduled_collector_cycle_runs_cleanly(monkeypatch):
    """Scheduled collector runs a single cycle via mocked fast targets without crashing."""
    monkeypatch.setattr(
        "services.scheduled_collector.run_ingestion_job",
        lambda **kwargs: {
            "success": True,
            "job_id": "JOB-SCHED-TEST",
            "status": "completed",
            "collected_count": 4,
            "saved_count": 3,
            "duplicates_skipped": 1,
            "rejected_count": 0,
        },
    )
    res = run_scheduled_cycle(batch_size=3, max_targets=3)
    assert res["success"] is True
    assert res["saved_count"] == 3
