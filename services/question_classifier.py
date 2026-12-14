"""
Automatic Multi-Domain Question Classification Engine.
Analyzes incoming question text and source context to assign:
- field_category
- specific_field
- subject
- topic & subtopic
- difficulty (Beginner, Intermediate, Advanced)
- question_type (domain-appropriate)
- classification_confidence (0.0 - 1.0) so uncertain results route to Admin Review
"""
import re
from typing import Dict, Any, List, Optional, Tuple

from database.taxonomy import (
    get_category_for_field,
    get_question_types_for_category,
    normalize_difficulty,
    normalize_question_type,
)


# High-signal domain taxonomy rules:
# (category, specific_field, subject, topic, subtopic, keywords)
DOMAIN_CLASSIFICATION_RULES: List[Tuple[str, str, str, str, str, Tuple[str, ...]]] = [
    # --- A. GOVERNMENT AND CIVIL SERVICES ---
    (
        "Government and Civil Services",
        "UPSC Civil Services (IAS, IPS, IFS, etc.)",
        "Indian Constitution and Polity",
        "Constitutional Bodies",
        "Election Commission & CAG",
        ("election commission", "comptroller and auditor", "finance commission", "upsc body", "article 324", "constitutional body"),
    ),
    (
        "Government and Civil Services",
        "UPSC Civil Services (IAS, IPS, IFS, etc.)",
        "Indian Constitution and Polity",
        "Fundamental Rights, DPSP and Constitutional Framework",
        "Rights & Amendments",
        ("fundamental rights", "dpsp", "directive principles", "article 32", "article 21", "basic structure", "writ", "constituent assembly", "preamble", "parliament", "federalism", "governor", "supreme court of india", "indian constitution"),
    ),
    (
        "Government and Civil Services",
        "UPSC Civil Services (IAS, IPS, IFS, etc.)",
        "Indian Economy",
        "Fiscal Policy and Monetary Policy",
        "Budget & RBI",
        ("fiscal deficit", "monetary policy committee", "rbi", "repo rate", "niti aayog", "gst council", "inflation targeting", "financial inclusion", "indian economy"),
    ),
    (
        "Government and Civil Services",
        "UPSC Civil Services (IAS, IPS, IFS, etc.)",
        "Ethics, Integrity & Situational",
        "Public Administration Ethics",
        "Probity in Governance",
        ("civil services", "ias", "ips", "district magistrate", "district collector", "probity", "rti", "governance", "disaster relief", "lokpal", "citizens charter"),
    ),
    (
        "Government and Civil Services",
        "Banking (IBPS, SBI, RBI)",
        "Banking Awareness & Monetary Policy",
        "Monetary Policy & Banking Regulation",
        "Credit & NPA",
        ("npa", "non-performing asset", "basel", "crr", "slr", "kyc", "aml", "priority sector lending", "upi", "commercial bank", "ibps", "sbi"),
    ),
    # --- B. TECHNICAL AND IT ---
    (
        "Technical and IT",
        "Software Developer",
        "Database Management System",
        "Keys (Primary, Foreign, Candidate, Super)",
        "Relational Integrity",
        ("primary key", "foreign key", "candidate key", "super key", "referential integrity", "normal form", "1nf", "2nf", "3nf", "bcnf", "normalization", "acid properties", "transaction isolation", "dbms", "b-tree"),
    ),
    (
        "Technical and IT",
        "Software Developer",
        "SQL",
        "SQL Joins and Window Functions",
        "Queries & Aggregation",
        ("sql", "inner join", "left join", "dense_rank", "window function", "group by", "having clause", "cte", "common table expression"),
    ),
    (
        "Technical and IT",
        "Python Developer",
        "Python",
        "Core Python and Data Structures",
        "Iterables, GIL & Memory",
        ("python", "decorator", "generator", "yield", "tuple", "list comprehension", "cpython", "gil", "asyncio", "pandas", "dunder"),
    ),
    (
        "Technical and IT",
        "Java Developer",
        "Java",
        "JVM and Concurrency",
        "Collections & Threads",
        ("jvm", "jre", "jdk", "garbage collection", "hashmap", "concurrenthashmap", "stream api", "java"),
    ),
    (
        "Technical and IT",
        "Software Developer",
        "Data Structures and Algorithms",
        "Trees, Graphs & Complexity",
        "Asymptotic & Algorithmic Design",
        ("binary search tree", "linked list", "dynamic programming", "big-o", "time complexity", "space complexity", "hash table", "stack", "queue", "dijkstra", "quicksort", "mergesort"),
    ),
    (
        "Technical and IT",
        "Software Developer",
        "Operating System",
        "Processes, Threads & Deadlocks",
        "Scheduling & Virtual Memory",
        ("deadlock", "coffman", "paging", "virtual memory", "semaphore", "mutex", "cpu scheduling", "context switch", "kernel", "thread"),
    ),
    (
        "Technical and IT",
        "Software Developer",
        "Computer Networks",
        "TCP/IP, HTTP & Security",
        "Transport & Application Layer",
        ("tcp", "udp", "three-way handshake", "osi model", "dns", "https", "tls", "ssl", "subnetting", "cidr", "firewall"),
    ),
    (
        "Technical and IT",
        "Software Developer",
        "Object-Oriented Programming",
        "SOLID & Polymorphism",
        "Encapsulation & Inheritance",
        ("encapsulation", "polymorphism", "inheritance", "abstraction", "solid principles", "liskov", "singleton", "factory pattern", "vtable"),
    ),
    (
        "Technical and IT",
        "AI/ML Engineer",
        "Machine Learning",
        "Supervised Learning & Evaluation",
        "Bias-Variance & Regularization",
        ("overfitting", "underfitting", "bias-variance", "gradient descent", "decision tree", "random forest", "precision", "recall", "roc-auc", "cross-validation", "regularization", "neural network"),
    ),
    # --- C. ENGINEERING ---
    (
        "Engineering",
        "Civil Engineering",
        "Soil Mechanics",
        "Shear Strength & Foundations",
        "Consolidation & Bearing Capacity",
        ("terzaghi", "soil mechanics", "effective stress", "shear strength", "consolidation", "bearing capacity", "triaxial", "slump test", "reinforced concrete", "bending moment", "water-cement ratio", "theodolite"),
    ),
    (
        "Engineering",
        "Mechanical Engineering",
        "Thermodynamics & Fluid Mechanics",
        "Heat Cycles & Turbines",
        "Efficiency & Bernoulli",
        ("carnot", "rankine", "entropy", "bernoulli", "reynolds number", "cantilever", "gear train", "cnc", "welding", "heat exchanger"),
    ),
    (
        "Engineering",
        "Electrical Engineering",
        "Power Systems & Machines",
        "Transformers & Protection",
        "AC Grids & Drives",
        ("transformer", "induction motor", "power factor", "circuit breaker", "relay protection", "kirchhoff", "thevenin", "synchronous generator"),
    ),
    # --- D. MEDICAL AND HEALTHCARE ---
    (
        "Medical and Healthcare",
        "Medical Officer",
        "Clinical Diagnostics & Ethics",
        "Emergency Triage & Patient Care",
        "Protocol & Safety",
        ("triage", "differential diagnosis", "informed consent", "sepsis", "pharmacokinetics", "bioavailability", "sterile", "patient safety", "clinical trial", "epidemiology"),
    ),
    # --- E. TEACHING AND EDUCATION ---
    (
        "Teaching and Education",
        "School Teacher",
        "Pedagogy & Classroom Management",
        "Assessment & Inclusive Learning",
        "Instructional Design",
        ("bloom's taxonomy", "formative assessment", "summative assessment", "lesson plan", "classroom management", "inclusive education", "pedagogy", "curriculum"),
    ),
    # --- F. MANAGEMENT AND BUSINESS ---
    (
        "Management and Business",
        "Finance",
        "Corporate Finance & Analytics",
        "Valuation & Capital Budgeting",
        "Cash Flow & Risk",
        ("npv", "irr", "wacc", "ebitda", "working capital", "balance sheet", "cash flow", "kpi", "roi", "unit economics", "market segmentation", "swot"),
    ),
    # --- G. LAW AND JUDICIARY ---
    (
        "Law and Judiciary",
        "Judiciary",
        "Constitutional & Procedural Law",
        "Jurisprudence & Evidence",
        "Rights & Burden of Proof",
        ("writ", "res judicata", "burden of proof", "estoppel", "tort", "contract act", "fiduciary", "arbitration", "due diligence", "jurisdiction", "precedent"),
    ),
    # --- H. OTHER PROFESSIONAL FIELDS ---
    (
        "Other Professional Fields",
        "Journalism",
        "Media Ethics & Reporting",
        "Verification & Press Standards",
        "Fact-Checking",
        ("fact-checking", "editorial", "right of reply", "defamation", "hospitality", "guest recovery", "crew resource management", "aviation safety", "social work", "agroecology"),
    ),
]


def _infer_difficulty(q_lower: str, hint_diff: Optional[str] = None) -> str:
    """Estimates question difficulty tier from linguistic complexity markers."""
    beginner_markers = ("define ", "difference between", "compare ", "list the", "basic ", "fundamental ", "what is a ", "what is an ")
    intermediate_markers = ("role of", "significance of", "explain how", "why is", "how does")
    advanced_markers = ("design a distributed", "critically evaluate", "architect", "optimize", "trade-off", "edge case", "systemic reform", "500,000", "consolidation")

    if any(m in q_lower for m in advanced_markers):
        return "Advanced"
    if any(m in q_lower for m in intermediate_markers):
        return "Intermediate"
    if any(m in q_lower for m in beginner_markers):
        return "Beginner"
    if hint_diff:
        return normalize_difficulty(hint_diff)
    return "Intermediate"


def _infer_question_type(q_lower: str, category: str, has_options: bool, hint_qtype: Optional[str] = None) -> str:
    """Assigns the most suitable domain-relevant question type."""
    allowed = get_question_types_for_category(category)
    if has_options and "Multiple Choice Questions (MCQ)" in allowed:
        return "Multiple Choice Questions (MCQ)"
    if any(k in q_lower for k in ("current affairs", "recent", "scheme", "budget", "summit", "2025", "2026")) and "Current Affairs Questions" in allowed:
        return "Current Affairs Questions"
    if any(k in q_lower for k in ("write a function", "write a query", "implement", "complexity", "snippet")) and "Coding Questions" in allowed:
        return "Coding Questions"
    if any(k in q_lower for k in ("suppose", "imagine", "posted as", "on site", "patient arrives", "if a ", "case study", "scenario")):
        if "Scenario-Based Questions" in allowed:
            return "Scenario-Based Questions"
        if "Situational Questions" in allowed:
            return "Situational Questions"
    if "technical" in (hint_qtype or "").lower() and "Technical Questions" in allowed:
        return "Technical Questions"
    if "difference between" in q_lower and category == "Technical and IT":
        return "Technical Interview Questions" if "Technical Interview Questions" in allowed else allowed[0]
    if hint_qtype:
        norm = normalize_question_type(hint_qtype)
        if norm in allowed:
            return norm
    return "Conceptual Questions" if "Conceptual Questions" in allowed else allowed[0]


def classify_question(
    question_text: str,
    answer_text: str = "",
    hint_category: Optional[str] = None,
    hint_field: Optional[str] = None,
    hint_subject: Optional[str] = None,
    hint_topic: Optional[str] = None,
    hint_difficulty: Optional[str] = None,
    hint_question_type: Optional[str] = None,
    has_options: bool = False,
) -> Dict[str, Any]:
    """
    Classifies a question into Category, Specific Field, Subject, Topic, Subtopic,
    Difficulty, and domain-valid Question Type with a confidence score (0.0 - 1.0).
    """
    combined = f"{question_text or ''} {answer_text or ''}".strip().lower()
    q_lower = (question_text or "").strip().lower()

    best_score = 0
    best_rule = None

    for rule in DOMAIN_CLASSIFICATION_RULES:
        cat, field, subj, top, subtop, kws = rule
        hits = 0
        for kw in kws:
            if kw in combined:
                hits += 2 if kw in q_lower else 1
        # Boost slightly if matches provided category/field context
        if hint_category and cat == hint_category:
            hits += 1
        if hits > best_score:
            best_score = hits
            best_rule = rule

    if best_rule and best_score >= 2:
        cat, field, subj, top, subtop, _ = best_rule
        confidence = min(0.95, 0.55 + (best_score * 0.1))
        # Preserve specific target sub-field if inside same category
        resolved_cat = cat
        resolved_field = hint_field if (hint_field and get_category_for_field(hint_field) == cat) else field
    else:
        resolved_field = hint_field or "Software Developer"
        resolved_cat = hint_category or get_category_for_field(resolved_field) or "Technical and IT"
        subj = hint_subject or "Core Concepts"
        top = hint_topic or subj
        subtop = top
        confidence = 0.35 if best_score == 0 else 0.50

    diff = _infer_difficulty(q_lower, hint_diff=hint_difficulty)
    qtype = _infer_question_type(q_lower, resolved_cat, has_options=has_options, hint_qtype=hint_question_type)

    return {
        "field_category": resolved_cat,
        "specific_field": resolved_field,
        "subject": subj,
        "topic": top,
        "subtopic": subtop,
        "difficulty": diff,
        "question_type": qtype,
        "classification_confidence": round(confidence, 2),
        "needs_manual_review": confidence < 0.45,
    }
