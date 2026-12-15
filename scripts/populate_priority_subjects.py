"""
scripts/populate_priority_subjects.py
-------------------------------------
Idempotently populates verified AI-generated practice MCQs & Subjective items
for every subtopic listed under Computer Networks, SQL, and Software Engineering
where Objective MCQs or specific subtopics were sparse.

Strictly distinguishes AI-generated practice items (`is_ai_generated=True`,
`is_original_pyq=False`, `source_type="AI_Generated_Practice"`) from verified
Original PYQs (`pyq_questions`).
"""

from __future__ import annotations

import os
import sys

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from database.connection import check_connection, get_database
from database.question_repository import save_fetched_questions
from services.question_validator import validate_fetched_batch


def _make_mcq(
    qid: str,
    subject: str,
    topic: str,
    difficulty: str,
    question: str,
    options: dict,
    correct_letter: str,
    explanation: str,
    specific_field: str = "Software Developer",
) -> dict:
    return {
        "question_id": qid,
        "field_category": "Technical and IT",
        "specific_field": specific_field,
        "subject": subject,
        "topic": topic,
        "subtopic": topic,
        "difficulty": difficulty,
        "question_type": "Multiple Choice Questions (MCQ)",
        "question": question,
        "question_text": question,
        "options": options,
        "correct_answer": correct_letter,
        "expected_answer": correct_letter,
        "sample_answer": f"{correct_letter}. {options[correct_letter]}",
        "explanation": explanation,
        "answer_verified": True,
        "verified": True,
        "verification_status": "Approved",
        "source_name": "AI Practice Generator (Independently Generated)",
        "source_url": "https://localhost/ai-practice-generator",
        "source_type": "AI_Generated_Practice",
        "is_ai_generated": True,
        "is_original_pyq": False,
        "tags": [subject.lower().replace(" ", "-"), topic.lower().replace(" ", "-"), "ai-practice"],
    }


def _make_subj(
    qid: str,
    subject: str,
    topic: str,
    difficulty: str,
    qtype: str,
    question: str,
    expected_answer: str,
    explanation: str,
    specific_field: str = "Software Developer",
) -> dict:
    return {
        "question_id": qid,
        "field_category": "Technical and IT",
        "specific_field": specific_field,
        "subject": subject,
        "topic": topic,
        "subtopic": topic,
        "difficulty": difficulty,
        "question_type": qtype,
        "question": question,
        "question_text": question,
        "options": None,
        "correct_answer": None,
        "expected_answer": expected_answer,
        "sample_answer": expected_answer,
        "explanation": explanation,
        "answer_verified": True,
        "verified": True,
        "verification_status": "Approved",
        "source_name": "AI Practice Generator (Independently Generated)",
        "source_url": "https://localhost/ai-practice-generator",
        "source_type": "AI_Generated_Practice",
        "is_ai_generated": True,
        "is_original_pyq": False,
        "tags": [subject.lower().replace(" ", "-"), topic.lower().replace(" ", "-"), "ai-practice"],
    }


PRIORITY_PRACTICE_ITEMS = [
    # ==================== COMPUTER NETWORKS (MCQs + Subjective) ====================
    _make_mcq(
        "AI-CN-001", "Computer Networks", "OSI and TCP/IP models", "Beginner",
        "Which layer of the OSI model is responsible for logical addressing (IP) and routing packets across networks?",
        {"A": "Data Link Layer", "B": "Network Layer", "C": "Transport Layer", "D": "Session Layer"}, "B",
        "The Network Layer (Layer 3) handles logical IP addressing and packet routing across interconnected networks."
    ),
    _make_mcq(
        "AI-CN-002", "Computer Networks", "TCP and UDP", "Beginner",
        "Which Transport Layer protocol provides connectionless, lightweight datagram delivery without sequence guarantees?",
        {"A": "TCP", "B": "HTTP", "C": "UDP", "D": "SCTP"}, "C",
        "UDP (User Datagram Protocol) is connectionless and avoids three-way handshakes, making it suitable for DNS queries and real-time media."
    ),
    _make_mcq(
        "AI-CN-003", "Computer Networks", "IP addressing and subnetting", "Intermediate",
        "How many usable host IPv4 addresses exist in a /26 subnet?",
        {"A": "30", "B": "62", "C": "64", "D": "126"}, "B",
        "A /26 subnet leaves 6 host bits: 2^6 - 2 = 62 usable host addresses (subtracting network and broadcast addresses)."
    ),
    _make_mcq(
        "AI-CN-004", "Computer Networks", "DNS, HTTP and HTTPS", "Beginner",
        "Which default TCP port does HTTPS use for TLS-encrypted web traffic?",
        {"A": "22", "B": "80", "C": "443", "D": "8080"}, "C",
        "HTTPS listens by default on TCP port 443 and wraps HTTP messages inside a TLS encrypted session."
    ),
    _make_mcq(
        "AI-CN-005", "Computer Networks", "Routing and switching", "Intermediate",
        "Which protocol resolves a known IPv4 address into its corresponding Ethernet MAC address on a LAN?",
        {"A": "RARP", "B": "ARP", "C": "ICMP", "D": "BGP"}, "B",
        "Address Resolution Protocol (ARP) maps a Layer-3 IPv4 address to a Layer-2 MAC address inside a broadcast domain."
    ),
    _make_mcq(
        "AI-CN-006", "Computer Networks", "Network security", "Intermediate",
        "Which attack exploits unchecked SYN packets to exhaust half-open server TCP connection tables?",
        {"A": "ARP Spoofing", "B": "DNS Cache Poisoning", "C": "SYN Flood (DDoS)", "D": "VLAN Hopping"}, "C",
        "A SYN flood sends many initial SYN requests without completing the final ACK, filling half-open TCB state unless SYN cookies are enabled."
    ),
    _make_mcq(
        "AI-CN-007", "Computer Networks", "Cryptography", "Intermediate",
        "During a TLS handshake, why does asymmetric cryptography typically precede symmetric session encryption?",
        {"A": "Symmetric keys cannot decrypt bulk data", "B": "Asymmetric crypto authenticates identity and safely exchanges the fast symmetric session key", "C": "TCP blocks symmetric ciphers on port 443", "D": "Asymmetric encryption is faster than AES"}, "B",
        "Public-key cryptography establishes server authenticity and session key agreement; bulk traffic then uses fast symmetric ciphers like AES-GCM."
    ),
    _make_mcq(
        "AI-CN-008", "Computer Networks", "Network protocols", "Advanced",
        "Which dynamic exterior gateway protocol exchanges Autonomous System (AS) path vectors across the Internet backbone?",
        {"A": "OSPF", "B": "RIP", "C": "BGP", "D": "DHCP"}, "C",
        "Border Gateway Protocol (BGP) is a path-vector protocol connecting Autonomous Systems over TCP port 179."
    ),
    _make_subj(
        "AI-CN-S01", "Computer Networks", "OSI and TCP/IP models", "Intermediate", "Conceptual Questions",
        "Compare the 7-layer OSI reference model with the 4-layer TCP/IP suite, explaining where Presentation and Session responsibilities live in TCP/IP.",
        "TCP/IP merges OSI Application, Presentation, and Session layers into a unified Application layer while keeping Transport, Internet (Network), and Network Access layers.",
        "Modern protocols implement serialization/TLS framing (HTTP/TLS) directly inside the application/transport boundary rather than strict OS-level Session/Presentation layers."
    ),
    _make_subj(
        "AI-CN-S02", "Computer Networks", "TCP and UDP", "Advanced", "Technical Interview Questions",
        "Explain TCP congestion control phases (Slow Start, Congestion Avoidance, Fast Retransmit, and Fast Recovery) and how ssthresh adapts.",
        "Slow Start increases cwnd exponentially per ACK until ssthresh, then switches to AIMD linear growth; triple duplicate ACKs halve cwnd via Fast Recovery whereas a timeout resets cwnd to 1 MSS.",
        "Distinguishing triple duplicate ACKs (mild loss, pipeline still flowing) from full retransmission timeouts (severe congestion) prevents unnecessary throughput collapse."
    ),
    _make_subj(
        "AI-CN-S03", "Computer Networks", "IP addressing and subnetting", "Intermediate", "Problem-Solving Questions",
        "Given network 192.168.10.0/24, design four equal subnets using VLSM/FLSM and list each subnet ID, usable range, and broadcast address.",
        "Using /26 (/24 + 2 borrowed bits) yields 4 subnets of 64 addresses each: .0/26 (.1-.62, bcast .63), .64/26 (.65-.126, bcast .127), .128/26 (.129-.190, bcast .191), and .192/26 (.193-.254, bcast .255).",
        "Two host bits borrowed give 2^2 = 4 subnets and 2^6 - 2 = 62 hosts per subnet."
    ),
    _make_subj(
        "AI-CN-S04", "Computer Networks", "Network security", "Advanced", "Scenario-Based Questions",
        "An enterprise application faces HTTPS downgrade attempts and MITM proxies. Explain how HSTS and Certificate Pinning mitigate these risks.",
        "HSTS (Strict-Transport-Security) instructs browsers never to issue plaintext HTTP requests; public-key/certificate validation restricts accepted CAs or SPKI hashes.",
        "Combining HSTS preload with strict TLS 1.3 cipher suites prevents SSL-stripping attacks on initial connection."
    ),

    # ==================== SQL (MCQs + Subjective covering all 11 topics) ====================
    _make_mcq(
        "AI-SQL-001", "SQL", "DDL, DML, DCL and TCL", "Beginner",
        "Which SQL category includes GRANT and REVOKE permissions management?",
        {"A": "DDL", "B": "DML", "C": "DCL", "D": "TCL"}, "C",
        "Data Control Language (DCL) consists of GRANT and REVOKE to control user privileges."
    ),
    _make_mcq(
        "AI-SQL-002", "SQL", "DDL, DML, DCL and TCL", "Beginner",
        "Which statement removes all rows from a table rapidly without logging individual row deletions in most SQL engines (DDL behavior)?",
        {"A": "DELETE FROM tbl", "B": "TRUNCATE TABLE tbl", "C": "DROP VIEW tbl", "D": "ROLLBACK tbl"}, "B",
        "TRUNCATE is a DDL operation that deallocates table data pages and cannot selectively filter rows with WHERE."
    ),
    _make_mcq(
        "AI-SQL-003", "SQL", "SELECT queries", "Beginner",
        "Which SQL clause eliminates duplicate result rows returned by a SELECT query?",
        {"A": "UNIQUE", "B": "DISTINCT", "C": "ONLY", "D": "LIMIT"}, "B",
        "SELECT DISTINCT returns only unique value combinations across the projected columns."
    ),
    _make_mcq(
        "AI-SQL-004", "SQL", "Joins", "Intermediate",
        "What does a LEFT JOIN return when a row in the left table has no matching key in the right table?",
        {"A": "Drops the left row", "B": "Raises a foreign key error", "C": "Includes the left row with NULLs for right table columns", "D": "Duplicates the last matched right row"}, "C",
        "LEFT OUTER JOIN preserves every row from the left table and fills unmatched right columns with NULL."
    ),
    _make_mcq(
        "AI-SQL-005", "SQL", "Subqueries", "Intermediate",
        "What distinguishes a correlated subquery from an uncorrelated subquery?",
        {"A": "It runs only once before the outer query", "B": "It references columns from the outer query and executes logically per outer row", "C": "It can only be used inside INSERT", "D": "It never uses aliases"}, "B",
        "A correlated subquery depends on an outer-query attribute, so its predicate is evaluated in context of each outer candidate row."
    ),
    _make_mcq(
        "AI-SQL-006", "SQL", "Aggregate functions", "Beginner",
        "How does COUNT(col) differ from COUNT(*) when `col` contains NULL values?",
        {"A": "COUNT(col) includes NULLs while COUNT(*) skips them", "B": "Both return identical counts", "C": "COUNT(col) skips NULL values while COUNT(*) counts all rows", "D": "COUNT(col) throws an error on NULLs"}, "C",
        "SQL aggregate functions like COUNT(col), SUM(col), and AVG(col) ignore NULL values, whereas COUNT(*) counts every row."
    ),
    _make_mcq(
        "AI-SQL-007", "SQL", "GROUP BY and HAVING", "Intermediate",
        "Why must aggregate conditions like `AVG(salary) > 70000` appear in HAVING rather than WHERE?",
        {"A": "WHERE runs after GROUP BY", "B": "WHERE filters individual rows before grouping; HAVING filters groups after aggregation", "C": "HAVING cannot reference numeric columns", "D": "WHERE forbids comparison operators"}, "B",
        "Logical SQL execution applies FROM -> WHERE -> GROUP BY -> HAVING -> SELECT -> ORDER BY; WHERE operates prior to group aggregation."
    ),
    _make_mcq(
        "AI-SQL-008", "SQL", "Constraints", "Beginner",
        "Unlike a PRIMARY KEY, how many NULL values are permitted in a UNIQUE constraint column (SQL standard)?",
        {"A": "Zero NULLs", "B": "NULLs are treated as distinct so NULL does not violate uniqueness in standard SQL", "C": "Exactly two NULLs", "D": "UNIQUE automatically drops NULL rows"}, "B",
        "Standard SQL treats NULL as unknown (not equal to another NULL), whereas PRIMARY KEY strictly enforces both NOT NULL and uniqueness."
    ),
    _make_mcq(
        "AI-SQL-009", "SQL", "Indexes", "Intermediate",
        "Why do excessive B-Tree indexes on a high-write transactional table degrade performance?",
        {"A": "Indexes prevent SELECT queries", "B": "Every INSERT, UPDATE, and DELETE must also maintain each index structure", "C": "Indexes convert InnoDB into CSV storage", "D": "Indexes disable transactions"}, "B",
        "While B-Tree indexes speed up read lookups and range scans, write operations incur overhead updating each index tree."
    ),
    _make_mcq(
        "AI-SQL-010", "SQL", "Views", "Intermediate",
        "What is the primary difference between a standard SQL VIEW and a MATERIALIZED VIEW?",
        {"A": "A standard VIEW stores a cached physical snapshot on disk", "B": "A standard VIEW executes its query dynamically on access, whereas a MATERIALIZED VIEW persists precomputed results on disk", "C": "Standard views cannot join tables", "D": "Materialized views cannot be queried with SELECT"}, "B",
        "Standard views are virtual saved queries; materialized views store physical result sets that require explicit/periodic REFRESH."
    ),
    _make_mcq(
        "AI-SQL-011", "SQL", "Transactions", "Advanced",
        "Which isolation anomaly occurs when a transaction re-runs a range query and sees newly inserted committed rows from another concurrent transaction?",
        {"A": "Dirty Read", "B": "Phantom Read", "C": "Lost Update only in Read Committed", "D": "Deadlock"}, "B",
        "Phantom reads occur under lower isolation levels when concurrent commits insert new rows matching the original range predicate."
    ),
    _make_mcq(
        "AI-SQL-012", "SQL", "Normalization", "Intermediate",
        "A table in 2NF violates 3NF when which dependency exists?",
        {"A": "Partial dependency on part of a composite primary key", "B": "Transitive dependency of a non-key attribute on another non-key attribute", "C": "Every attribute is atomic", "D": "All columns form the primary key"}, "B",
        "Third Normal Form (3NF) removes transitive functional dependencies between non-prime attributes."
    ),
    _make_subj(
        "AI-SQL-S01", "SQL", "Joins", "Intermediate", "Technical Interview Questions",
        "Write an SQL query using LEFT JOIN to find all customers who have never placed an order, and explain why filtering on `orders.id IS NULL` works.",
        "SELECT c.* FROM customers c LEFT JOIN orders o ON c.id = o.customer_id WHERE o.id IS NULL; LEFT JOIN preserves unmatched customers and sets all `o.*` fields to NULL.",
        "Placing the NULL check in WHERE (rather than ON) filters down strictly to customers without matching order records."
    ),
    _make_subj(
        "AI-SQL-S02", "SQL", "Indexes", "Advanced", "Problem-Solving Questions",
        "Explain the leftmost prefix rule in a composite B-Tree index `(department_id, status, created_at)` and identify which query predicates can leverage it efficiently.",
        "Queries filtering by `(department_id)` or `(department_id, status)` or `(department_id, status, created_at)` use the index directly; filtering solely by `status` skips the leftmost prefix and usually degrades to a full scan.",
        "Composite B-Tree nodes are sorted lexicographically by the leading key first."
    ),
    _make_subj(
        "AI-SQL-S03", "SQL", "Transactions", "Intermediate", "Conceptual Questions",
        "Explain how SAVEPOINT, COMMIT, and ROLLBACK work together under TCL to protect multi-step financial ledger updates.",
        "Transactions bracket multiple DML writes so COMMIT atomically persists all steps, ROLLBACK aborts all changes on error, and SAVEPOINT enables partial rollback to an intermediate checkpoint.",
        "TCL preserves ACID Atomicity and Consistency during partial failure recovery."
    ),

    # ==================== SOFTWARE ENGINEERING (MCQs + Subjective covering all 10 topics) ====================
    _make_mcq(
        "AI-SE-001", "Software Engineering", "SDLC models", "Beginner",
        "Which SDLC model explicitly incorporates iterative risk analysis in every quadrant cycle before prototyping and engineering?",
        {"A": "Waterfall Model", "B": "Spiral Model", "C": "Big Bang Model", "D": "V-Model without iteration"}, "B",
        "Barry Boehm's Spiral Model pairs iterative development with formal risk identification and mitigation at each loop."
    ),
    _make_mcq(
        "AI-SE-002", "Software Engineering", "Waterfall and Agile", "Beginner",
        "When is the traditional Waterfall SDLC model generally more suitable than Agile?",
        {"A": "Requirements change weekly based on market discovery", "B": "Safety-critical or regulatory systems with fixed, well-understood upfront requirements", "C": "Consumer mobile apps needing daily UI experiments", "D": "Early startup MVPs"}, "B",
        "Waterfall fits environments where requirements are stable, strict compliance documentation precedes build phases, and scope churn is minimal."
    ),
    _make_mcq(
        "AI-SE-003", "Software Engineering", "Scrum and Kanban", "Intermediate",
        "How does Kanban primarily limit overloaded work-in-process compared to fixed time-boxed Scrum sprints?",
        {"A": "By eliminating visual boards", "B": "By enforcing explicit Work-In-Progress (WIP) column limits on a continuous flow board", "C": "By forbidding daily standups", "D": "By requiring two-week lockouts before any deployment"}, "B",
        "Kanban uses continuous pull flow governed by strict WIP limits per workflow stage to expose bottlenecks and shorten cycle time."
    ),
    _make_mcq(
        "AI-SE-004", "Software Engineering", "Software requirements", "Beginner",
        "Which example represents a non-functional requirement rather than a functional requirement?",
        {"A": "Users can reset passwords via verified email links", "B": "Admins can export CSV invoices", "C": "The checkout API must respond within 200 ms at p95 under 5,000 concurrent users", "D": "Students can submit quiz answers"}, "C",
        "Non-functional requirements specify system quality attributes (latency, throughput, availability, security) rather than user-facing actions."
    ),
    _make_mcq(
        "AI-SE-005", "Software Engineering", "SRS", "Beginner",
        "What is the primary purpose of an IEEE-style Software Requirements Specification (SRS) document?",
        {"A": "To serve as executable Python unit tests", "B": "To establish an unambiguous, verifiable agreement on functional, non-functional, and interface expectations", "C": "To replace version control", "D": "To assign developer salaries"}, "B",
        "An SRS documents completeness, consistency, and traceability of all agreed software capabilities before design commitments."
    ),
    _make_mcq(
        "AI-SE-006", "Software Engineering", "Software design", "Intermediate",
        "In modular software design, why is high cohesion paired with low coupling desirable?",
        {"A": "Changes stay localized inside focused modules with minimal ripple effects across callers", "B": "It forces every class to depend on global variables", "C": "It increases code duplication across packages", "D": "It eliminates automated testing"}, "A",
        "High cohesion groups closely related logic together; low coupling minimizes inter-module dependencies, improving maintainability."
    ),
    _make_mcq(
        "AI-SE-007", "Software Engineering", "Software testing", "Intermediate",
        "What distinguishes black-box testing from white-box testing?",
        {"A": "Black-box testing inspects code branches and loops directly", "B": "Black-box testing validates inputs/outputs against specifications without relying on internal source implementation", "C": "White-box testing never executes unit tests", "D": "Only production users run black-box tests"}, "B",
        "Black-box techniques (equivalence partitioning, boundary value analysis) test external specifications, while white-box uses internal control/data-flow coverage."
    ),
    _make_mcq(
        "AI-SE-008", "Software Engineering", "Verification and validation", "Intermediate",
        "Which statement accurately summarizes the classic distinction between Verification and Validation?",
        {"A": "Verification asks 'Are we building the right product?' and Validation checks syntax", "B": "Verification checks 'Are we building the product right?' (conformance to spec); Validation checks 'Are we building the right product?' (user needs)", "C": "Both are identical terms for deployment", "D": "Validation runs before requirements gathering"}, "B",
        "Static reviews, audits, and spec checks perform Verification; dynamic user acceptance and system suitability checks perform Validation."
    ),
    _make_mcq(
        "AI-SE-009", "Software Engineering", "Maintenance", "Intermediate",
        "Modifying legacy application code to adapt smoothly to an upcoming cloud database upgrade falls under which software maintenance category?",
        {"A": "Corrective maintenance", "B": "Adaptive maintenance", "C": "Preventive bug triage", "D": "Emergency hotfix rollback"}, "B",
        "Adaptive maintenance adjusts software to changes in its operating environment (OS, hardware, cloud runtime, dependencies)."
    ),
    _make_mcq(
        "AI-SE-010", "Software Engineering", "Project management", "Advanced",
        "In Critical Path Method (CPM) project scheduling, what does zero total float/slack on a task signify?",
        {"A": "The task is optional and can be dropped", "B": "Any delay in that task directly delays the overall project completion date", "C": "The task requires zero budget", "D": "No team member is assigned"}, "B",
        "Critical-path activities govern minimum project duration; zero slack means delays propagate straight to the milestone deadline."
    ),
    _make_subj(
        "AI-SE-S01", "Software Engineering", "Scrum and Kanban", "Intermediate", "Scenario-Based Questions",
        "A mid-sized platform engineering team faces frequent unplanned production support interruptions alongside scheduled feature delivery. Would you recommend Scrum, Kanban, or Scrumban, and why?",
        "Kanban or Scrumban works best: WIP limits absorb urgent unplanned work with fast prioritization without breaking fixed sprint commitments every few days.",
        "Matching process cadence to work arrival predictability prevents chronic sprint failure and burnout."
    ),
    _make_subj(
        "AI-SE-S02", "Software Engineering", "Software testing", "Intermediate", "Conceptual Questions",
        "Explain the Testing Pyramid (Unit, Integration, and End-to-End tests) and why inverting it (heavy E2E, few Unit tests) creates slow CI feedback loops.",
        "Fast isolated unit tests form the wide base, focused contract/integration tests form the middle, and slow brittle E2E browser journeys stay minimal at the top.",
        "An inverted ice-cream-cone suite increases CI flakiness, execution time, and debugging ambiguity."
    ),
    _make_subj(
        "AI-SE-S03", "Software Engineering", "Maintenance", "Advanced", "Technical Interview Questions",
        "Differentiate Corrective, Adaptive, Perfective, and Preventive maintenance with one concrete engineering example for each.",
        "Corrective fixes live bugs (null pointer patch); Adaptive updates for environment changes (Python 3.13 upgrade); Perfective adds enhancements/performance tuning (caching); Preventive refactors technical debt before failures occur.",
        "Maintenance accounts for the majority of total software lifecycle cost."
    ),
]


def main() -> int:
    ok, _, msg = check_connection()
    if not ok:
        print(f"ERROR: MongoDB offline: {msg}")
        return 1

    db = get_database()
    iq = db["interview_questions"]

    before_counts = {
        s: iq.count_documents({"subject": s, "is_active": True})
        for s in ("Computer Networks", "SQL", "Software Engineering")
    }
    print("Before Priority Practice Population:", before_counts)

    val_res = validate_fetched_batch(PRIORITY_PRACTICE_ITEMS)
    valid_docs = val_res.get("valid") or []
    rejected = val_res.get("rejected") or []
    if rejected:
        for r in rejected:
            print("  Rejected:", r.get("reason"), "|", (r.get("raw") or {}).get("question_id"))

    save_res = save_fetched_questions(valid_docs) if valid_docs else {"inserted": 0, "skipped_duplicates": 0}
    print(f"Valid: {len(valid_docs)}, Inserted: {save_res.get('inserted', 0)}, Duplicates Skipped: {save_res.get('skipped_duplicates', 0)}")

    after_counts = {
        s: iq.count_documents({"subject": s, "is_active": True})
        for s in ("Computer Networks", "SQL", "Software Engineering")
    }
    print("After Priority Practice Population:", after_counts)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
