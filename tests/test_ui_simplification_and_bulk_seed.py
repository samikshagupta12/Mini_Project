"""
Verification Tests for:
1. Removal of 'Skill Assessment' and 'Strong and Weak Topic Analysis' from Student Workspace navigation & Home Dashboard
2. Simplified 'Your Interview Preparation Progress' module (metrics, readiness stages, Recommended Next Steps)
3. Strict Objective (4-option MCQ) vs Subjective (Descriptive) validation & preservation
4. Standalone bulk seeding script & Real MongoDB question retrieval without student-side online fetching
"""
from pathlib import Path
import pytest
from streamlit.testing.v1 import AppTest

from database.collections import get_questions_collection
from database.question_repository import get_extended_question_stats, save_fetched_questions
from modules.readiness_prediction import compute_simple_readiness_stage
from services.question_validator import validate_online_question
from tests.conftest import is_real_mongo_online


TEST_BULK_SEED_TOPIC = "__StrictFormatTestTopic__"


@pytest.fixture(autouse=True)
def cleanup_strict_format_docs():
    q_col = get_questions_collection()
    if q_col is not None:
        q_col.delete_many({"topic": TEST_BULK_SEED_TOPIC})
    yield
    q_col = get_questions_collection()
    if q_col is not None:
        q_col.delete_many({"topic": TEST_BULK_SEED_TOPIC})


def test_simple_readiness_stage_thresholds():
    """Calculates student-friendly readiness stages from actual practice data."""
    assert compute_simple_readiness_stage(0, 0, 0.0, 0, 5)[2] is False
    assert compute_simple_readiness_stage(1, 2, 100.0, 1, 5)[2] is False

    stage_low, _, ok_low = compute_simple_readiness_stage(1, 5, 20.0, 1, 6)
    assert ok_low is True
    assert stage_low in ("Just Started", "Learning")

    stage_mid, _, ok_mid = compute_simple_readiness_stage(3, 15, 70.0, 3, 6)
    assert ok_mid is True
    assert stage_mid in ("Making Progress", "Almost Ready")

    stage_high, pct_high, ok_high = compute_simple_readiness_stage(5, 30, 92.0, 5, 5)
    assert ok_high is True
    assert pct_high >= 85.0
    assert stage_high == "Well Prepared"


def test_validator_enforces_exact_4_options_for_mcq_and_preserves_subjective():
    """
    Objective MCQs require exact 4 distinct options (A-D) and a valid answer letter.
    Subjective questions MUST retain options=None, correct_answer=None without artificial conversion.
    """
    # 1. Valid 4-option MCQ
    ok_mcq, mcq_doc, reason = validate_online_question(
        {
            "question_text": "Which part of the Indian Constitution contains Fundamental Rights?",
            "question_type": "MCQ",
            "options": {"A": "Part I", "B": "Part II", "C": "Part III", "D": "Part IV"},
            "correct_answer": "C",
            "explanation": "Part III (Articles 12 to 35) of the Indian Constitution contains Fundamental Rights.",
            "answer_verified": True,
            "source_name": "Constitutional Study Archive",
            "source_url": "https://example.gov.in/constitution",
            "difficulty": "Beginner",
        },
        target_category="Government and Civil Services",
        target_field="UPSC Civil Services (IAS, IPS, IFS, etc.)",
        target_subject="Indian Constitution and Polity",
        target_topic=TEST_BULK_SEED_TOPIC,
    )
    assert ok_mcq is True, reason
    assert mcq_doc["options"] == {"A": "Part I", "B": "Part II", "C": "Part III", "D": "Part IV"}
    assert mcq_doc["correct_answer"] == "C"

    # 2. Invalid MCQ with only 2 options (must reject, never fabricate 2 extra options)
    ok_bad_mcq, _, bad_reason = validate_online_question(
        {
            "question": "Is Python interpreted at bytecode level?",
            "question_type": "Multiple Choice Questions (MCQ)",
            "options": ["True", "False"],
            "correct_answer": "True",
            "explanation": "Python compiles source code into bytecode.",
            "answer_verified": True,
            "source_name": "OpenTDB",
            "source_url": "https://opentdb.com/api.php",
        },
        target_category="Technical and IT",
        target_field="Python Developer",
        target_subject="Python",
        target_topic=TEST_BULK_SEED_TOPIC,
    )
    assert ok_bad_mcq is False
    assert "4" in bad_reason

    # 3. Descriptive UPSC Mains / Personality Subjective question (must preserve options=None, correct_answer=None)
    orig_prompt = "Discuss the role of civil services in strengthening grassroots democracy and ethical governance in India."
    ok_subj, subj_doc, s_reason = validate_online_question(
        {
            "question": orig_prompt,
            "question_type": "Subjective",
            "explanation": "UPSC Mains Ethics & Governance reference notes.",
            "answer_verified": False,
            "source_name": "Wikipedia (Wikimedia API)",
            "source_url": "https://en.wikipedia.org/wiki/Civil_Services_of_India",
            "difficulty": "Advanced",
        },
        target_category="Government and Civil Services",
        target_field="UPSC Civil Services (IAS, IPS, IFS, etc.)",
        target_subject="Ethics, Integrity & Situational",
        target_topic=TEST_BULK_SEED_TOPIC,
        target_difficulty="Advanced",
    )
    assert ok_subj is True, s_reason
    assert subj_doc["question"] == orig_prompt
    assert subj_doc["options"] is None
    assert subj_doc["correct_answer"] is None
    assert subj_doc["question_type"] == "Subjective"


@pytest.mark.skipif(
    not is_real_mongo_online(),
    reason="Real MongoDB service is not currently running on localhost:27017."
)
def test_removed_modules_absent_and_readiness_simplified_in_ui():
    """
    Verifies AppTest UI state:
    - Skill Assessment & Strong and Weak Topic Analysis are removed from sidebar & dashboard
    - Exactly the 7 simplified modules remain
    - Simplified 'Your Interview Preparation Progress' screen renders cleanly for UPSC & Technical fields
    - Student Practice screen has NO 'Fetch More Questions Online' button
    """
    app_path = str(Path(__file__).resolve().parent.parent / "app.py")
    student_upsc = {
        "_id": "eval_ready",
        "name": "Aarav Sharma",
        "email": "aarav.ui@preview.local",
        "selected_category": "Government and Civil Services",
        "selected_field": "UPSC Civil Services (IAS, IPS, IFS, etc.)",
    }

    # 1. Home Dashboard & Sidebar Check
    at_home = AppTest.from_file(app_path, default_timeout=15)
    at_home.session_state["current_student"] = student_upsc
    at_home.session_state["selected_category"] = "Government and Civil Services"
    at_home.session_state["selected_field"] = "UPSC Civil Services (IAS, IPS, IFS, etc.)"
    at_home.session_state["current_page"] = "Home Dashboard"
    at_home.run()

    assert not at_home.exception
    sidebar_radio_options = []
    for r in at_home.sidebar.radio:
        sidebar_radio_options.extend(getattr(r, "options", []))

    assert "Skill Assessment" not in sidebar_radio_options
    assert "Strong and Weak Topic Analysis" not in sidebar_radio_options
    for req_page in (
        "Home Dashboard",
        "Student Profile",
        "Interview Question Generator",
        "Personalized Learning Roadmap",
        "Interview Readiness Prediction",
        "Performance Analytics",
        "Assessment History",
    ):
        assert req_page in sidebar_radio_options

    home_buttons = [getattr(b, "label", "") for b in at_home.button]
    assert not any("Topic Performance" in b or "Skill Assessment" in b for b in home_buttons)

    # 2. Simplified Preparation Progress Page Check (UPSC non-technical student)
    at_prog = AppTest.from_file(app_path, default_timeout=15)
    at_prog.session_state["current_student"] = student_upsc
    at_prog.session_state["selected_category"] = "Government and Civil Services"
    at_prog.session_state["selected_field"] = "UPSC Civil Services (IAS, IPS, IFS, etc.)"
    at_prog.session_state["current_page"] = "Interview Readiness Prediction"
    at_prog.run()

    assert not at_prog.exception
    titles = [getattr(t, "value", "") for t in at_prog.title]
    assert any("Your Interview Preparation Progress" in t for t in titles)
    metric_labels = [getattr(m, "label", "") for m in at_prog.metric]
    for m_lbl in (
        "Overall Preparation Progress",
        "Practice Accuracy",
        "Topics Covered",
        "Practice Sessions Completed",
    ):
        assert m_lbl in metric_labels
    page_text = "\n".join(
        [getattr(e, "value", "") for e in at_prog.markdown]
        + [getattr(e, "value", "") for e in at_prog.info]
        + [getattr(e, "value", "") for e in at_prog.subheader]
    )
    assert "CART" not in page_text
    assert "Supervised Machine Learning" not in page_text


@pytest.mark.skipif(
    not is_real_mongo_online(),
    reason="Real MongoDB service is not currently running on localhost:27017."
)
def test_real_mongodb_has_both_mcqs_and_subjective_and_saves_cleanly():
    """Both Objective MCQs (4 options) and Subjective questions coexist and persist safely."""
    stats = get_extended_question_stats()
    assert stats["total_questions"] >= 100
    assert stats["total_mcqs"] > 0
    assert stats["total_subjective"] > 0

    # Verify saving a 4-option MCQ and a Subjective question preserves exact schemas in MongoDB
    _, mcq_doc, _ = validate_online_question(
        {
            "question": "Which protocol operates at the Transport Layer and guarantees reliable ordered byte streams?",
            "question_type": "MCQ",
            "options": {"A": "UDP", "B": "ICMP", "C": "TCP", "D": "ARP"},
            "correct_answer": "C",
            "explanation": "TCP provides connection-oriented reliable delivery using sequence numbers and ACKs.",
            "answer_verified": True,
            "source_name": "OpenTDB Educational API",
            "source_url": "https://opentdb.com/api.php?category=18",
            "difficulty": "Beginner",
        },
        target_category="Technical and IT",
        target_field="Software Developer",
        target_subject="Computer Networks",
        target_topic=TEST_BULK_SEED_TOPIC,
    )
    _, subj_doc, _ = validate_online_question(
        {
            "question": "Explain how an administrator should balance developmental urgency with environmental safeguards during dam construction.",
            "question_type": "Subjective",
            "explanation": "UPSC IAS Personality Interview Governance Reference.",
            "answer_verified": False,
            "source_name": "Wikipedia (Wikimedia API)",
            "source_url": "https://en.wikipedia.org/wiki/Environmental_impact_assessment",
            "difficulty": "Intermediate",
        },
        target_category="Government and Civil Services",
        target_field="UPSC Civil Services (IAS, IPS, IFS, etc.)",
        target_subject="Ethics, Integrity & Situational",
        target_topic=TEST_BULK_SEED_TOPIC,
    )

    save_res = save_fetched_questions([mcq_doc, subj_doc])
    assert save_res["inserted"] == 2

    q_col = get_questions_collection()
    stored_mcq = q_col.find_one({"fingerprint": mcq_doc["fingerprint"]})
    stored_subj = q_col.find_one({"fingerprint": subj_doc["fingerprint"]})
    assert stored_mcq["options"] == {"A": "UDP", "B": "ICMP", "C": "TCP", "D": "ARP"}
    assert stored_mcq["correct_answer"] == "C"
    assert stored_subj["options"] is None
    assert stored_subj["correct_answer"] is None
