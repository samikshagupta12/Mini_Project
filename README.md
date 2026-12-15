<div align="center">

# 🎓 AI INTERVIEW PREPARATION SYSTEM
### *A Multi-Domain Platform for Interview Practice, Verified Official Previous Year Questions (PYQs), Personalized Roadmaps, and Readiness Evaluation*

[![Python](https://img.shields.io/badge/Python-3.10%20%7C%203.13-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.30+-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](https://streamlit.io/)
[![Scikit-Learn](https://img.shields.io/badge/scikit--learn-Decision%20Trees-F7931E?style=for-the-badge&logo=scikit-learn&logoColor=white)](https://scikit-learn.org/)
[![MongoDB](https://img.shields.io/badge/MongoDB-Real%20MongoDB%20%26%20Atlas-47A248?style=for-the-badge&logo=mongodb&logoColor=white)](https://www.mongodb.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=for-the-badge)](https://opensource.org/licenses/MIT)
[![Tests: Pytest](https://img.shields.io/badge/Tests-144%20Passed-brightgreen?style=for-the-badge&logo=pytest&logoColor=white)](https://pytest.org/)

</div>

---

## 📑 Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Problem Statement & Academic Objectives](#2-problem-statement--academic-objectives)
3. [End-to-End System Architecture](#3-end-to-end-system-architecture)
4. [Technology Stack](#4-technology-stack)
5. [Application Modules & User Interface](#5-application-modules--user-interface)
6. [Machine Learning Pipeline](#6-machine-learning-pipeline)
   - [Model Architecture & Hyperparameters](#model-architecture--hyperparameters)
   - [Feature Engineering & Formulation](#feature-engineering--formulation)
   - [Synthetic Training Data Generation](#synthetic-training-data-generation)
   - [Model Evaluation & Confusion Matrix](#model-evaluation--confusion-matrix)
   - [Academic Disclaimer & Ethical AI](#academic-disclaimer--ethical-ai)
7. [Database Architecture & MongoDB Schema](#7-database-architecture--mongodb-schema)
   - [Collection Specifications](#collection-specifications)
   - [Indexing Strategies](#indexing-strategies)
   - [Database Modes & Storage Persistence](#database-modes--storage-persistence)
8. [Directory Structure](#8-directory-structure)
9. [Installation & Setup Instructions](#9-installation--setup-instructions)
10. [Execution Guide](#10-execution-guide)
11. [Automated Test Suite](#11-automated-test-suite)
12. [Troubleshooting & Windows Security Guidelines](#12-troubleshooting--windows-security-guidelines)
13. [Contributing Guidelines](#13-contributing-guidelines)
14. [License](#14-license)
15. [Copyright & Intellectual Property](#15-copyright--intellectual-property)

---

## 1. Executive Summary

The **AI INTERVIEW PREPARATION SYSTEM** is a multi-domain interview preparation platform built with Python, Streamlit, Pandas, Matplotlib, Scikit-learn, and a persistent Question Bank Database. It supports structured career preparation across **8 career categories and 50+ career fields** (Technical & IT, Government & Civil Services, Engineering, Medical & Healthcare, Teaching & Education, Management & Business, Law & Judiciary, and Other Professional Fields).

Instead of relying on static JSON files or hardcoded demo data, all interview questions, **Original Previous Year Questions (PYQs)**, student accounts, timed mock test states, and practice histories are stored permanently in the centralized **Question Bank Database** (`6,698` stored questions across `interview_questions` and `pyq_questions`). Students practice in a distraction-free, **Testbook-style timed mock test interface** with answers hidden until submission and safe Exit Without Saving confirmation, review official PYQs preserving `MCQ`, `MSQ`, `NAT`, and `Descriptive` formats, track simplified readiness progress, and follow personalized learning roadmaps.

---

## 2. Problem Statement & Academic Objectives

### The Problem
- **Unstructured Interview Preparation:** Aspirants across technical, government, civil services, engineering, medical, education, management, and law domains often lack field-specific practice repositories backed by authentic sources.
- **Premature Answer Exposure:** Many practice tools reveal answers or labels immediately, preventing realistic mock-exam simulation.
- **Unverified Question Mixing:** Simulated practice items and official Previous Year Questions (PYQs) are frequently mixed together without format fidelity or source attribution.

### Core Platform Objectives
1. **Multi-Domain Preparation:** Organize structured practice across **8 career categories and 50+ career fields**, allowing candidates to select and switch their active interview field after sign-in.
2. **Timed Mock Testing & Original PYQs:** Deliver Testbook-style timed mock exams (`MCQ`, `Subjective`) and official verified PYQs (`MCQ`, `MSQ`, `NAT`, `Descriptive`) with answers hidden until submission.
3. **Practice-Grounded Readiness & Roadmapping:** Compute beginner-friendly preparation stages (`Just Started` through `Well Prepared`), actionable next steps, and interactive learning roadmaps directly from real practice history, while preserving Scikit-learn Decision Tree evaluation strictly for Technical & IT profiles.
4. **Scalable Real MongoDB Architecture:** Connect permitted external APIs, JSON-LD quiz repositories, and official exam PDFs into an indexed **MongoDB** database with duplicate fingerprinting and admin verification.
5. **Academic Rigor & Transparency:** Explicitly distinguish official PYQs from practice/AI-generated questions and document synthetic ML training assumptions.

---

## 3. End-to-End System Architecture

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                                 PRESENTATION LAYER                                     │
│                            Streamlit Multi-Page Web App                                │
│   ┌──────────────┬──────────────┬──────────────┬──────────────┬───────────────────┐    │
│   │ Home Dash    │ Student Prof │ Question Test│ Original PYQs│ Learning Roadmap  │    │
│   ├──────────────┼──────────────┼──────────────┼──────────────┼───────────────────┤    │
│   │ Progress Hub │ Analytics    │ History      │ Eval Mode    │ Admin Panel       │    │
│   └──────────────┴──────────────┴──────────────┴──────────────┴───────────────────┘    │
└───────────────────────────────────────────┬────────────────────────────────────────────┘
                                            │
                                            ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                                  LOGIC & UTILITY LAYER                                 │
│  ┌───────────────────────┬───────────────────────┬──────────────────────────────────┐  │
│  │     Validators        │        Helpers        │         Session Manager          │  │
│  │ (Email, Scores, Qs)   │  (Thresholds, Stats)  │    (Student State, Caching)      │  │
│  └───────────────────────┴───────────────────────┴──────────────────────────────────┘  │
└─────────────────────┬───────────────────────────────────────────┬──────────────────────┘
                      │                                           │
                      ▼                                           ▼
┌───────────────────────────────────────────┐   ┌────────────────────────────────────────┐
│          MACHINE LEARNING LAYER           │   │             DATA ACCESS LAYER          │
│   ┌───────────────────────────────────┐   │   │   ┌────────────────────────────────┐   │
│   │  DecisionTreeClassifier (CART)    │   │   │   │  PyMongo Client Pool           │   │
│   │  - Max Depth: 6                   │   │   │   │  - Server Timeout: 2000ms      │   │
│   │  - Min Samples Leaf: 6            │   │   │   │  - Auto-Index Initialization   │   │
│   │  - Criterion: Gini Impurity       │   │   │   └───────────────┬────────────────┘   │
│   ├───────────────────────────────────┤   │   │                   │                    │
│   │  Joblib Serialized Artifacts      │   │   │                   ▼                    │
│   │  - readiness_model.joblib         │   │   │   ┌────────────────────────────────┐   │
│   │  - model_metadata.json            │   │   │   │  Real MongoDB Database Engine  │   │
│   └───────────────────────────────────┘   │   │   │  (Local daemon or Atlas cloud) │   │
└───────────────────────────────────────────┘   │   └────────────────────────────────┘   │
                                                └────────────────────────────────────────┘
```

---

## 4. Technology Stack

| Layer | Component | Version | Functional Purpose |
| :--- | :--- | :--- | :--- |
| **Runtime Environment** | Python | `3.10` / `3.13` | Core execution runtime |
| **Web Interface** | Streamlit | `^1.30.0` | Responsive multi-page web application and interactive widgets |
| **Machine Learning** | Scikit-learn | `^1.3.0` | Decision Tree training, evaluation, cross-validation, and metrics |
| **Data Manipulation** | Pandas | `^2.0.0` | Tabular data manipulation, aggregations, and dataframe transformations |
| **Numerical Computing** | NumPy | `^1.24.0` | Vectorized operations, array transformations, and statistical metrics |
| **Data Visualization** | Matplotlib | `^3.7.0` | Multi-panel figures, bar charts, line plots, and confusion matrix heatmaps |
| **Database Driver** | PyMongo | `^4.6.0` | Official Python driver for MongoDB BSON document transactions |
| **Database Engine** | Real MongoDB | `6.0+` / `7.0+` / `Atlas` | High-performance document database with compound indexes & schema validation |
| **Model Serialization** | Joblib | `^1.3.0` | High-performance serialization of trained scikit-learn models |
| **Authentication** | bcrypt, hashlib | `^4.0.0` / Stdlib | Salted PBKDF2 / bcrypt secure password hashing & timing-safe verification |
| **Configuration** | python-dotenv | `^1.0.0` | Secure environment variable parsing from `.env` files |
| **Document Parsing** | pypdf, beautifulsoup4 | `^4.0` / `^4.12` | Official exam PDF/key extraction and HTML Quiz JSON-LD parsing |
| **Testing Framework** | Pytest | `^7.4.0` / `9.x` | Automated test suite (**144 passing unit & live integration tests**) |

---

## 5. Application Modules & User Interface

The platform features an adaptive, role-aware sidebar navigation structure designed to prevent cognitive clutter and strictly protect student privacy:
- **Unauthenticated View:** Shows a clean **Secure Student Portal** sidebar (`Not Logged In`) with Sign In, Registration (no interview field required at signup), 1-Click Evaluator Access, and a separate Administrator Access Portal without exposing internal database details or URL session tokens.
- **Student Workspace:** Clean 6-item sidebar navigation (**Home**, **Practice Questions**, **Previous Year Questions**, **Learning Roadmap**, **Progress and History**, and **Profile**) with user-friendly Question Bank wording throughout every student page.
- **Administrator Hub:** Password-protected console (configured strictly via `.env` `ADMIN_EMAIL` / `ADMIN_PASSWORD` with fail-closed authentication) for multi-domain question curation, source health probing, sync execution, official PYQ paper imports, verification queues, and DB connection switching.

1. **🏠 Multi-Domain Home Dashboard (`modules/home_dashboard.py`):**
   - Clean card-based selection across **8 career categories & 50+ career fields** persisted per student account, with an easy **Change Interview Field** action at any time.
   - Displays live Available Questions counts, Recent Practice Activity, Overall Accuracy, and quick actions (**Start Practice**, **Previous Year Questions**, **View Progress**, **Learning Roadmap**).

2. **🎯 Testbook-Style Question Practice Runner (`modules/question_generator.py`, `services/mock_test_engine.py`, `services/question_retrieval_service.py`):**
   - Clean mock test configuration with sensible defaults, collapsed optional topic/advanced filters, and **DB-first + controlled multi-subject / multi-difficulty online fallback** (`retrieve_with_online_fallback()`) that skips unnecessary online calls when sufficient matching questions exist.
   - Clean exam interface showing only the question number and prompt during an active test—all metadata tags, source labels, answers, and explanations remain hidden until final submission.
   - Server-side persistent countdown timer (`active_mock_tests` collection) with **Mark for Review** toggle & color-coded palette, 5-minute warning, 1-minute alert, confirmation popup before submission, automatic submission on expiry, confirmation-gated **Exit Without Saving** cleanup, and post-submission mistake review.

3. **📜 Original Previous Year Questions (`modules/pyq_practice.py`, `services/pyq_service.py`):**
   - Dedicated repository (`pyq_questions`) storing **846 verified Original IIT GATE (2023–2025)** papers with official answer keys.
   - Simple 4-filter bar (**Examination**, **Year**, **Subject**, **Question Format**), authentic format preservation (`MCQ`, `MSQ`, `NAT`, `Descriptive`, `Essay`, `Case Study`), per-student bookmarks (`pyq_bookmarks`), timed mode, and clear separation between `ORIGINAL PYQ` / `VERIFIED ANSWER (Official Key)` and `AI EXPLANATION`.

4. **📊 Preparation Progress, Analytics & Roadmap (`modules/readiness_prediction.py`, `modules/learning_roadmap.py`, `modules/analytics.py`, `modules/assessment_history.py`):**
   - Combined cleanly inside **Progress and History** tabs (`Preparation Progress`, `Performance Analytics`, `Assessment History`) alongside interactive **Learning Roadmap** tracking.
   - Student-friendly **"Your Interview Preparation Progress"** view showing Overall Preparation Progress, Practice Accuracy, Topics Covered, Practice Sessions Completed, 5 stage labels (`Just Started`, `Learning`, `Making Progress`, `Almost Ready`, `Well Prepared`), and practice-grounded **Recommended Next Steps**.
   - Preserves Scikit-learn Decision Tree evaluation strictly for Technical & IT profiles when technical score records exist.

5. **🛡️ Question Bank Admin & Monitoring (`modules/admin_questions.py`):**
   - Displays live combined MongoDB totals (`interview_questions` + `pyq_questions`), Objective vs Subjective split, Verified PYQs, AI-generated practice count, duplicates skipped, failed jobs, per-field/subject/topic/difficulty/format breakdowns, source health table (`Sync Sources Now`, `Full Multi-Source Expansion`, `Probe All Connections`, `Retry Failed`), Verification Queue, and Official PYQ import history.

---

## 6. Machine Learning Pipeline

### Current Application Integration (`modules/readiness_prediction.py`, `ml/predict.py`)
In the current multi-domain student workflow, **Interview Readiness Prediction** prioritizes real practice performance stored in the database via `compute_simple_readiness_stage(...)` (weighted `50%` practice accuracy, `30%` subject/topic coverage, `20%` session consistency across 5 stages: `Just Started`, `Learning`, `Making Progress`, `Almost Ready`, `Well Prepared`).

The trained Scikit-learn `DecisionTreeClassifier` (`ml/predict.py`, with pure-Python CART fallback in `ml/compat.py`) runs exclusively for **Technical & IT** career profiles (`is_technical_ml_field`) when 10-topic technical score records exist (such as in 1-Click Evaluator Testing Mode via `utils/evaluator_mode.py` or historical technical score snapshots), ensuring non-technical careers (`UPSC`, `Engineering`, `Medical`, `Law`, etc.) are never evaluated using technical software criteria.

### Model Architecture & Hyperparameters
When active for Technical & IT evaluation, the engine uses the **Classification and Regression Trees (CART)** implementation in `sklearn.tree.DecisionTreeClassifier`:

```python
DecisionTreeClassifier(
    criterion="gini",           # Gini Impurity metric for optimal split discovery
    max_depth=6,                # Constrained depth to prevent overfitting
    min_samples_split=12,       # Minimum samples required to split an internal node
    min_samples_leaf=6,         # Minimum samples required at a leaf node
    random_state=42             # Deterministic seed for reproducible evaluation
)
```

### Feature Engineering & Formulation
The model evaluates an 11-dimensional feature vector $\mathbf{x} \in \mathbb{R}^{11}$:

$$\mathbf{x} = \begin{bmatrix} s_1 & s_2 & s_3 & s_4 & s_5 & s_6 & s_7 & s_8 & s_9 & s_{10} & \bar{s} \end{bmatrix}^T$$

Where:
- $s_1, \dots, s_{10} \in [0, 100]$ represent scores for each evaluated topic.
- $\bar{s} = \frac{1}{10} \sum_{i=1}^{10} s_i$ represents the Overall Average Score.

### Target Classes
$$\mathcal{Y} \in \{\text{"Beginner / Needs Improvement"}, \text{"Intermediate / Partially Ready"}, \text{"Interview Ready"}\}$$

### Synthetic Training Data Generation & Dataset Isolation
To satisfy academic project evaluation without exposing private student records, `ml/train_model.py` generates 800 synthetic student observations based on pedagogical heuristics:
- **Beginner Archetype (30%):** $\mu = 38, \sigma = 12$ across topics.
- **Intermediate Archetype (45%):** $\mu = 64, \sigma = 11$ across topics.
- **Interview Ready Archetype (25%):** $\mu = 83, \sigma = 8$ across topics.
- **Labeling Rules:**
  * Candidates with $\bar{s} \ge 74\%$ and foundational scores in DSA $\ge 65\%$ and Problem-Solving $\ge 65\%$ are labeled **Interview Ready**.
  * Candidates with $\bar{s} < 50\%$ or foundational scores in DSA $< 42\%$ and Problem-Solving $< 42\%$ are labeled **Beginner / Needs Improvement**.
  * All remaining candidates are labeled **Intermediate / Partially Ready**.
- **Label Noise:** 3% randomized label noise is injected to simulate human interviewer borderline variance and prevent artificial 100% test accuracy.
- **Strict Data Isolation:** Generated synthetic observations are exported directly to `models/synthetic_training_dataset.csv`. Synthetic training records are **never** commingled or saved into MongoDB student collections (`students`, `practice_sessions`). MongoDB stores exclusively authentic user data.

### Model Evaluation: Holdout Testing & 5-Fold Cross-Validation
To guarantee statistical rigor beyond a single train/test split, the Decision Tree Classifier is evaluated using both an 80/20 stratified holdout partition (160 test instances) and **5-Fold Stratified Cross-Validation** across the entire dataset:

#### 1. 5-Fold Stratified Cross-Validation Summary
| Metric | Mean Cross-Validation Score | Standard Deviation ($\sigma$) |
| :--- | :---: | :---: |
| **CV Accuracy** | **95.75%** | $\pm 2.48\%$ |
| **CV Weighted F1-Score** | **95.74%** | $\pm 2.50\%$ |
| **CV Weighted Precision** | **95.94%** | $\pm 2.36\%$ |
| **CV Weighted Recall** | **95.75%** | $\pm 2.48\%$ |

#### 2. Holdout Test Set Performance (80/20 Split)
| Metric | Weighted Average | Macro Average |
| :--- | :---: | :---: |
| **Accuracy** | **95.63%** | — |
| **Precision** | **0.9566** | **0.9592** |
| **Recall** | **0.9563** | **0.9541** |
| **F1-Score** | **0.9559** | **0.9560** |

#### 3. Per-Class Classification Report
| Readiness Tier | Precision | Recall | F1-Score | Holdout Support |
| :--- | :---: | :---: | :---: | :---: |
| **Beginner / Needs Improvement** | **0.9565** | **1.0000** | **0.9778** | 44 |
| **Intermediate / Partially Ready** | **0.9474** | **0.9600** | **0.9536** | 75 |
| **Interview Ready** | **0.9737** | **0.9024** | **0.9367** | 41 |

#### 4. Holdout Confusion Matrix
```
                         PREDICTED
                 Needs Impr.  Partially Ready  Interview Ready
ACTUAL
Needs Impr.          44              0                0
Partially Ready       2             72                1
Interview Ready       0              4               37
```

### Academic Demonstration Disclaimer & Ethical AI Guidance
> **Academic Transparency Notice & Confidence Reframing:**  
> The Decision Tree Classifier deployed in this platform is an **academic demonstration prototype** trained on synthetic pedagogical rules for Technical & IT score profiles.  
> 
> **Important Distinction: Model Confidence vs. Hiring Probability:**  
> The prediction confidence score ($C\%$) reflects the classifier's internal mathematical alignment with the corresponding readiness archetype. **It does NOT represent a real-world probability of being hired or receiving a commercial job offer.** Live technical interviews involve qualitative dimensions including behavioral communication, whiteboard problem breakdown, team dynamic fit, and fluctuating organizational hiring bars.

---

## 7. Database Architecture & MongoDB Schema

The system utilizes Real MongoDB (`mongodb://localhost:27017` or MongoDB Atlas, database `ai_interview_system`) as its primary persistence engine via `database/connection.py` and `database/collections.py`.

### Primary Collection Specifications

#### 1. `students` Collection
Stores student identity, authentication hashes, and persisted career field selection.
```json
{
  "_id": {"$oid": "671e2a1b9f1d2e0012a4b891"},
  "name": "Jane Doe",
  "email": "jane.doe@university.edu",
  "education": "B.Tech / B.E. (Computer Science / IT)",
  "course": "Computer Science and Engineering",
  "selected_category": "Technical and IT",
  "selected_field": "Software Developer",
  "target_role": "Software Developer",
  "preferred_language": "Python",
  "created_at": {"$date": "2026-10-27T10:00:00.000Z"},
  "updated_at": {"$date": "2026-10-27T10:00:00.000Z"}
}
```

#### 2. `interview_questions` Collection
Stores curated, online-collected, and AI-labelled practice questions (`5,852` active records across all 8 career categories).
```json
{
  "question_id": "AI-SQL-004",
  "field_category": "Technical and IT",
  "specific_field": "Software Developer",
  "subject": "SQL",
  "topic": "Joins",
  "difficulty": "Intermediate",
  "question_type": "Multiple Choice Questions (MCQ)",
  "question": "What does a LEFT JOIN return when a row in the left table has no matching key in the right table?",
  "options": {"A": "...", "B": "...", "C": "...", "D": "..."},
  "correct_answer": "C",
  "explanation": "LEFT OUTER JOIN preserves every row from the left table and fills unmatched right columns with NULL.",
  "source_name": "AI Practice Generator (Independently Generated)",
  "source_type": "AI_Generated_Practice",
  "is_ai_generated": true,
  "is_original_pyq": false,
  "verification_status": "Approved",
  "is_active": true
}
```

#### 3. `pyq_questions`, `pyq_import_jobs` & `pyq_bookmarks` Collections
Stores verified **Original Previous Year Questions (`846` IIT GATE 2023–2025 questions)** separately from practice questions, preserving exact `MCQ`, `MSQ`, `NAT`, `Descriptive`, `Essay`, and `Case Study` formats, official answer keys, and student bookmarks.

#### 4. `active_mock_tests` Collection
Persists ongoing Testbook-style timed mock attempts (`start_time`, `end_time`, `duration_seconds`, temporary answers, `current_index`, and single-submission lock) and cleanly removes discarded attempts when **Exit Without Saving** is confirmed.

#### 5. `practice_sessions` Collection
Stores completed student practice attempts, per-question reviews, subject/topic accuracy, and timing analytics in Real MongoDB.

#### 6. `learning_roadmaps` & `readiness_predictions` Collections
Stores interactive student roadmap task completion and cached readiness evaluation snapshots.

#### 7. `question_sources`, `ingestion_jobs`, `question_categories` & `question_reviews` Collections
Tracks the 19 registered source connectors (connection status, HTTP codes, imported counts), resumable batch/sync checkpoints, expandable career field taxonomies, and admin approval audit logs.

### Indexing Strategies
The database layer (`database/collections.py`) ensures unique and compound indexes automatically:
- `students`: Unique index on `email`.
- `interview_questions`: Unique `question_id` & `fingerprint` indexes, single and compound indexes on `(field_category, specific_field, subject, topic, difficulty, question_type, is_active)`, plus text index for keyword search.
- `practice_sessions`: Compound indexes on `(student_id, created_at DESC)`, `(student_id, specific_field, created_at DESC)`, and `(student_id, subject)`.
- `learning_roadmaps` & `readiness_predictions`: Student-scoped indexes (`(student_id, created_at DESC)`, `(student_id, assessment_id)`).
- `pyq_questions`, `pyq_import_jobs`, `pyq_bookmarks`: Unique `pyq_fingerprint` (`(exam_name, exam_year, paper_name, question_number, content_fingerprint)`), unique `question_id`, `(field_category, exam_name, exam_year DESC, question_format)`, and unique `(student_id, pyq_id)` bookmarks.
- `question_sources`, `ingestion_jobs`, `question_categories`, `question_reviews`, `active_mock_tests`, `user_sessions`: Unique keys (`source_id`, `job_id`, `(category_name, field_name)`, `attempt_id`, `session_token`) and status/deadline indexes.

### Real MongoDB Permanent Database Architecture

The system operates strictly with **Real MongoDB** for permanent, durable storage:
- **No Mock or Demo Databases:** In-memory mocks, `mongomock`, and temporary JSON question files are completely prohibited and excluded.
- **Permanent Persistence:** All student profiles, practice test sessions, active timed mock attempts, verified PYQs, learning roadmaps, and question bank records persist permanently across application and server restarts.
- **Singleton Connection Pool & Ping Verification:** A single centralized PyMongo client verifies connectivity via `client.admin.command('ping')` with a 2000ms server selection timeout.
- **Safe Preservation of Existing Records:** The connection layer never purges or drops existing student profiles, historical records, or question documents.
- **Flexible Deployment:** Supports both local MongoDB (`mongodb://localhost:27017`, database `ai_interview_system`) and MongoDB Atlas Cloud via `.env`.

---

## 8. Directory Structure

```
AI_Interview/
├── app.py                      # Streamlit application entrypoint & role-aware routing
├── config.py                   # Legacy configuration compatibility shim
├── requirements.txt            # Production dependencies (PyMongo, Streamlit, pypdf, bs4, Scikit-learn)
├── README.md                   # Complete architectural, operational, and database documentation
├── .env.example                # Environment variable configuration template
├── .env                        # Active environment configuration (excluded from Git)
├── .gitignore                  # Git tracking exclusion rules
├── run.bat / setup.bat         # Windows helper launch and environment setup scripts
│
├── config/
│   ├── __init__.py
│   └── settings.py             # MongoDB, online sync intervals, thresholds, and ML artifact paths
│
├── database/
│   ├── __init__.py
│   ├── connection.py           # Real MongoDB singleton client pool & ping verification
│   ├── collections.py          # Indexed MongoDB collection accessors & JSON Schema validation
│   ├── taxonomy.py             # 8 career categories, 50+ fields, shared CS subject aliases & topics
│   ├── question_repository.py  # Fingerprinting, duplicate-safe upserts, stats & export
│   ├── question_service.py     # Filtered retrieval, pagination, admin CRUD & practice history
│   ├── api_fetcher.py          # External CS question sync & taxonomy normalizer
│   ├── multi_domain_seeds.py   # Multi-domain curated Objective + Subjective seeds
│   ├── seed_questions.py       # Core technical seed bank
│   └── db.py                   # Centralized database facade
│
├── question_sources/           # Modular online discovery & compliance connectors (19 sources)
│   ├── __init__.py
│   ├── base_source.py          # HTTP, strict TLS, robots.txt & client-SPA detector
│   ├── registry.py             # Centralized source registry synced to MongoDB `question_sources`
│   ├── government_sources.py   # UPSC, SSC, NTA, JEE Main, SBI PDF, IBPS, ExamsMitra, BharatBoard
│   ├── technical_sources.py    # GeeksforGeeks, GATE IIT Archives, StackExchange API v2.3, OpenTDB
│   ├── education_sources.py    # CTET Archive & Wikiversity
│   ├── engineering_sources.py  # GATE Engineering & Wikibooks
│   ├── medical_sources.py      # Wikipedia Medical & Healthcare API
│   └── management_sources.py   # Business, Finance & Law Wikimedia API
│
├── services/
│   ├── __init__.py
│   ├── online_question_fetcher.py    # Keyless API connectors (OpenTDB, StackExchange, Wikimedia)
│   ├── question_collector.py         # Multi-source batch & full-expansion collector
│   ├── duplicate_detector.py         # Normalization, SHA-256 & PYQ fingerprinting
│   ├── question_classifier.py        # Rule-based multi-domain subject/difficulty/type classifier
│   ├── question_validator.py         # Strict 4-option MCQ validation & Subjective preservation
│   ├── question_retrieval_service.py # Shared-subject & field-scoped query resolution
│   ├── pyq_service.py                # Official GATE 2023-2025 PDF/Key extractor & PYQ grading
│   ├── mock_test_engine.py           # Server-side Testbook timer, abandon cleanup & grading
│   ├── ingestion_pipeline.py         # Resumable checkpointed ingestion jobs
│   ├── scheduled_collector.py        # Scheduled multi-domain batch collector
│   └── sync_scheduler.py             # Daily sync coordinator with concurrent lock protection
│
├── scripts/
│   ├── seed_question_bank.py         # Standalone idempotent multi-domain seeding CLI
│   ├── populate_priority_subjects.py # Idempotent priority CS subtopic practice populator
│   └── run_question_sync.py          # Standalone sync CLI (--once, --expand, --probe-only, --daemon)
│
├── modules/                    # Active routed Streamlit UI pages & helpers
│   ├── __init__.py
│   ├── login.py                # Secure auth + 1-Click Evaluator Testing Mode selection
│   ├── home_dashboard.py       # Career field selector & area counts
│   ├── student_profile.py      # Student profile management
│   ├── question_generator.py   # Testbook-style timed mock test, Exit Without Saving & history
│   ├── pyq_practice.py         # Student Original PYQ practice & bookmarks
│   ├── learning_roadmap.py     # Personalized learning roadmap
│   ├── readiness_prediction.py # Simplified Preparation Progress & Technical ML evaluation
│   ├── analytics.py            # Matplotlib analytics charts
│   ├── assessment_history.py   # Practice & attempt history viewer
│   ├── computation_engine.py   # Role-weighted & Evaluator scoring helper
│   ├── prep_materials.py       # Curated study guide helpers
│   └── admin_questions.py      # Admin monitoring, source sync, verification queue & PYQ importer
│
├── ml/
│   ├── __init__.py
│   ├── train_model.py          # Decision Tree training script & synthetic dataset generator
│   ├── predict.py              # ML inference service
│   ├── model_evaluation.py     # Metrics & confusion matrix loader
│   └── compat.py               # Pure-Python CART Decision Tree fallback
│
├── models/                     # Trained model artifact & metadata (excluded from Git via .gitignore)
├── utils/                      # Auth, validators, helpers, session & evaluator state
└── tests/                      # Automated unit, UI (AppTest), Exit Without Saving & live database integration tests
```

---

## 9. Installation & Setup Instructions

### Prerequisites
- **Python:** Version `3.10` or higher (`3.13` supported).
- **Package Manager:** `pip`.
- **Database:** Real MongoDB Community Server (`localhost:27017`) or a free [MongoDB Atlas](https://www.mongodb.com/cloud/atlas) cluster.

---

### Step 1: Open the Project Directory
```powershell
cd C:\Users\samik\Desktop\AI_Interview
```

### Step 2: Configure Environment Variables
Copy `.env.example` to create `.env`:
```powershell
Copy-Item .env.example .env
```
Default `.env` configuration (Real MongoDB Active):
```ini
MONGODB_URI=mongodb://localhost:27017
MONGODB_DATABASE=ai_interview_system
```
*(To use MongoDB Atlas Cloud, set `MONGODB_URI=mongodb+srv://<username>:<password>@cluster0.mongodb.net/?retryWrites=true&w=majority`)*.

### Step 3: Install Required Dependencies
```powershell
python -m pip install -r requirements.txt
```

### Step 4: Start MongoDB
- **Windows (Service):**
  ```powershell
  net start MongoDB
  ```
- **Windows (Manual Daemon):**
  ```powershell
  mongod --dbpath "C:\data\db"
  ```
- **macOS (Homebrew):**
  ```bash
  brew services start mongodb-community
  ```
- **Linux (systemd):**
  ```bash
  sudo systemctl start mongod
  ```

### Step 5: Seed & Synchronize the Real MongoDB Question Bank
Initialize and populate the permanent multi-domain question bank across all 8 career categories, 3 difficulties, and both Objective (4-option MCQ) & Subjective questions:
```powershell
python scripts/seed_question_bank.py
python scripts/populate_priority_subjects.py
```
Probe online sources, run bulk multi-source expansion (StackExchange, BharatBoard, SBI PDF, OpenTDB & IIT GATE PYQs), or start automatic synchronization independently of Streamlit:
```powershell
python scripts/run_question_sync.py --probe-only
python scripts/run_question_sync.py --expand
python scripts/run_question_sync.py --once
python scripts/run_question_sync.py --daemon --interval-hours 24
```
*(Both seeding and synchronization are idempotent and duplicate-safe against Real MongoDB).*

### Step 6: Verify & Train the Machine Learning Model
Generate the synthetic dataset, run 5-fold cross-validation, and verify the Decision Tree:
```powershell
python -m ml.train_model
```

---

## 10. Execution Guide

### Launch the Streamlit Web Application

Run the application using the signed Python module launcher (`-m streamlit` avoids Windows Application Control issues on `.exe` shims):

```powershell
python -m streamlit run app.py
```

Streamlit will initialize the local HTTP server (`http://localhost:8501`). Students can practice multi-domain interview questions or **Previous Year Questions (PYQs)**, while administrators can manage question sources, sync jobs, verification queues, and official PYQ imports under **Admin Access Portal**.

---

## 11. Automated Test Suite

The test suite validates multi-domain taxonomy & aliases, Real MongoDB query filtering, DB-first + multi-subject/multi-difficulty online fallback, server-side Testbook timer, **Mark for Review** & **Exit Without Saving** cleanup, online source connectors, duplicate fingerprinting, Original PYQ parsing & MSQ/NAT/Descriptive grading, evaluator mode isolation, UI security boundaries (`AppTest`, zero URL session tokens, fail-closed admin env auth, cross-user profile isolation, zero student-facing MongoDB branding), admin CRUD & verification, ML inference & sanitization, and password security across **144 test cases**:

```powershell
.\venv\Scripts\python.exe -m pytest tests/ -v
```

### Latest Verified Run Summary
```text
144 passed, 6 warnings
```
*(All unit and live Real MongoDB integration checks executed cleanly against active MongoDB `localhost:27017` / `ai_interview_system`).*

---

## 12. Troubleshooting & Database Diagnostics

### 1. MongoDB Connection Offline (Startup Guide)
- **Symptom:** The sidebar shows `🔴 Real MongoDB: Disconnected` or the main screen displays the **Database Offline** guide.
- **Explanation:** The application is configured to connect to your real, persistent database, but the MongoDB service is not currently running on your machine or Atlas is unreachable.
- **Resolution by Operating System:**

  #### Windows
  Open PowerShell as Administrator and run:
  ```powershell
  net start MongoDB
  ```
  Or start the service via Windows Services (`services.msc` -> find `MongoDB Server` -> click *Start*).

  #### macOS
  Open Terminal and run:
  ```bash
  brew services start mongodb-community
  ```

  #### Linux (Ubuntu / Debian)
  Open Terminal and run:
  ```bash
  sudo systemctl start mongod
  sudo systemctl status mongod
  ```

  #### Cloud MongoDB Atlas (Free Cluster)
  If you do not wish to run a local daemon, paste your MongoDB Atlas URI into `.env` (or via the in-app connection tester):
  ```ini
  MONGODB_URI=mongodb+srv://<username>:<password>@cluster0.mongodb.net/?retryWrites=true&w=majority
  MONGODB_DATABASE=ai_interview_system
  ```

### 2. Windows Defender / Smart App Control Blocking `.exe`
- **Cause:** Windows Defender Application Control (WDAC) or Windows 11 Smart App Control blocks newly created, unsigned `.exe` wrapper binaries located inside user profile paths (`venv\Scripts\streamlit.exe`).
- **Solution:** Execute Streamlit and Pytest directly via the Microsoft-signed Python interpreter module flag:
  ```powershell
  python -m streamlit run app.py
  python -m pytest tests/ -v
  ```

---

## 13. Contributing Guidelines

1. **Fork the Repository:** Create your feature branch (`git checkout -b feature/NewFeature`).
2. **Follow Code Quality Standards:** Ensure all docstrings, type hints, and PEP 8 conventions are maintained.
3. **Run Unit Tests:** Verify all unit tests pass before submitting changes (`python -m pytest tests/`).
4. **Commit & Push:** Submit a clean Pull Request with a descriptive summary of modifications.

---

## 14. License

This project is licensed under the **MIT License**.

```
MIT License

Copyright (c) 2026 AI INTERVIEW PREPARATION SYSTEM Contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

---

## 15. Copyright & Intellectual Property

```
==============================================================================
© 2026 AI INTERVIEW PREPARATION SYSTEM. All Rights Reserved.
Authored and Engineered as an Academic Demonstration Project in Advanced
Machine Learning, Database Architecture, and Interactive Web Engineering.
==============================================================================
```
