"""
Multi-Domain Taxonomy and Canonical Hierarchy for the AI Interview Preparation System.
Preserves all 18 Technical/CS subjects while expanding into 8 career categories:
  A. Government and Civil Services
  B. Technical and IT
  C. Engineering
  D. Medical and Healthcare
  E. Teaching and Education
  F. Management and Business
  G. Law and Judiciary
  H. Other Professional Fields
"""
from typing import Dict, List, Any, Optional

# ============================================================================
# 1. LEGACY / CORE TECHNICAL TAXONOMY (18 STANDARD SUBJECTS — PRESERVED)
# ============================================================================

SUBJECTS: List[str] = [
    "Python",
    "Java",
    "C Programming",
    "C++",
    "Data Structures and Algorithms",
    "Database Management System",
    "SQL",
    "Operating System",
    "Computer Networks",
    "Object-Oriented Programming",
    "Machine Learning",
    "Artificial Intelligence",
    "Data Science",
    "HTML",
    "CSS",
    "JavaScript",
    "Computer Fundamentals",
    "Software Engineering",
]

SUBJECT_TOPICS_MAP: Dict[str, List[str]] = {
    "Python": [
        "Variables and Data Types",
        "Operators and Expressions",
        "Control Flow and Loops",
        "Functions and Lambdas",
        "Object-Oriented Python",
        "Exception Handling",
        "File Handling and I/O",
        "Modules and Packages",
        "Generators and Iterators",
        "Decorators and Metaprogramming",
        "Memory Management and GIL",
        "Standard Libraries and Collections",
    ],
    "Java": [
        "JVM, JRE, and JDK Architecture",
        "Data Types and Control Statements",
        "Object-Oriented Programming in Java",
        "Inheritance, Interfaces, and Abstract Classes",
        "Exception Handling",
        "Java Collections Framework",
        "Multithreading and Concurrency",
        "Generics and Annotations",
        "Java 8+ Features (Lambdas, Streams, Optional)",
        "Memory Management and Garbage Collection",
        "File I/O and Serialization",
    ],
    "C Programming": [
        "Variables, Types, and Storage Classes",
        "Operators, Expressions, and Precedence",
        "Control Statements and Loops",
        "Functions and Recursion",
        "Pointers and Pointer Arithmetic",
        "Dynamic Memory Allocation (malloc, free, calloc, realloc)",
        "Arrays and String Manipulation",
        "Structures, Unions, and Bit Fields",
        "Preprocessor Directives and Macros",
        "File Handling in C",
    ],
    "C++": [
        "Basics and Control Structures",
        "Pointers, References, and Const Correctness",
        "Object-Oriented Programming in C++",
        "Constructors, Destructors, and Rule of Five/Zero",
        "Operator Overloading",
        "Templates and Generic Programming",
        "Standard Template Library (STL Containers, Iterators, Algorithms)",
        "Move Semantics and Rvalue References",
        "Smart Pointers (unique_ptr, shared_ptr, weak_ptr)",
        "Exception Handling in C++",
    ],
    "Data Structures and Algorithms": [
        "Arrays and Strings",
        "Linked Lists (Singly, Doubly, Circular)",
        "Stacks and Queues",
        "Trees and Binary Search Trees",
        "Heaps and Priority Queues",
        "Hash Tables and Hash Maps",
        "Graphs and Graph Algorithms (BFS, DFS, Dijkstra)",
        "Recursion and Backtracking",
        "Sorting and Searching Algorithms",
        "Dynamic Programming (0/1 Knapsack, LCS, LIS)",
        "Greedy Algorithms",
        "Time and Space Complexity (Big-O)",
    ],
    "Database Management System": [
        "Database Architecture and 3-Tier Schema",
        "Entity-Relationship (ER) Modeling",
        "Relational Model and Constraints",
        "Keys (Primary, Foreign, Candidate, Super)",
        "Functional Dependencies and Normalization (1NF, 2NF, 3NF, BCNF)",
        "Transactions and ACID Properties",
        "Concurrency Control and Locking Protocols",
        "Deadlocks and Recovery Techniques",
        "Indexing, B-Trees, and B+ Trees",
        "Storage Structures and Query Optimization",
    ],
    "SQL": [
        "DDL, DML, DCL, and TCL Statements",
        "Filtering, Sorting, and Pattern Matching",
        "Aggregate Functions and GROUP BY / HAVING",
        "SQL Joins (INNER, LEFT, RIGHT, FULL, CROSS, SELF)",
        "Subqueries, Nested Queries, and Correlated Subqueries",
        "Common Table Expressions (CTEs) and Recursive CTEs",
        "Window Functions (ROW_NUMBER, RANK, DENSE_RANK, NTILE)",
        "Indexes, Views, and Materialized Views",
        "Stored Procedures, Triggers, and Functions",
        "Query Optimization and Execution Plans",
    ],
    "Operating System": [
        "OS Structure, Kernel, and System Calls",
        "Process Management and PCB",
        "Threads, Multithreading, and Hyperthreading",
        "CPU Scheduling Algorithms (FCFS, SJF, Round Robin, Priority)",
        "Process Synchronization, Mutex, and Semaphores",
        "Deadlocks (Coffman Conditions, Prevention, Avoidance, Detection)",
        "Memory Management and Swapping",
        "Paging, Segmentation, and Virtual Memory",
        "Page Replacement Algorithms (FIFO, LRU, Optimal)",
        "File Systems and Disk Scheduling (SCAN, C-SCAN)",
    ],
    "Computer Networks": [
        "OSI Model and TCP/IP Architecture",
        "Physical and Data Link Layers (Framing, MAC, Ethernet, ARP)",
        "Network Layer (IPv4, IPv6, Subnetting, CIDR)",
        "Routing Protocols (OSPF, BGP, RIP)",
        "Transport Layer Protocols (TCP Handshake, UDP, Flow & Congestion Control)",
        "Application Layer Protocols (HTTP/HTTPS, DNS, FTP, SMTP, DHCP)",
        "Network Security, SSL/TLS, and Cryptography",
        "Socket Programming and Port Multiplexing",
        "Firewalls, NAT, and VPNs",
    ],
    "Object-Oriented Programming": [
        "Core Concepts (Classes, Objects, State, Behavior)",
        "Encapsulation and Data Hiding",
        "Abstraction and Abstract Classes",
        "Inheritance and Types of Inheritance",
        "Polymorphism (Method Overloading and Overriding)",
        "Interfaces, Contracts, and Protocols",
        "Coupling, Cohesion, and Class Relationships",
        "SOLID Design Principles",
        "Creational Design Patterns (Singleton, Factory, Builder)",
        "Structural and Behavioral Design Patterns (Observer, Strategy, Adapter)",
    ],
    "Machine Learning": [
        "Supervised vs Unsupervised vs Reinforcement Learning",
        "Linear and Logistic Regression",
        "Decision Trees, CART, and Pruning",
        "Ensemble Methods (Random Forest, Gradient Boosting, XGBoost)",
        "Support Vector Machines (SVM)",
        "Clustering Algorithms (K-Means, Hierarchical, DBSCAN)",
        "Dimensionality Reduction (PCA, t-SNE)",
        "Model Evaluation Metrics (Accuracy, Precision, Recall, F1, ROC-AUC)",
        "Overfitting, Underfitting, and Bias-Variance Tradeoff",
        "Regularization Techniques (L1 Lasso, L2 Ridge, ElasticNet)",
        "Cross-Validation Strategies (K-Fold, Stratified)",
    ],
    "Artificial Intelligence": [
        "Search Algorithms (Breadth-First, Depth-First, A* Search)",
        "Adversarial Search and Minimax Algorithm with Alpha-Beta Pruning",
        "Knowledge Representation and Propositional Logic",
        "Expert Systems and Inference Engines",
        "Natural Language Processing (NLP) Foundations",
        "Computer Vision Foundations",
        "Neural Networks and Deep Learning Basics",
        "Reinforcement Learning (Markov Decision Processes, Q-Learning)",
        "AI Ethics, Bias, and Explainability",
    ],
    "Data Science": [
        "Data Collection, Wrangling, and Cleaning",
        "Exploratory Data Analysis (EDA)",
        "Data Manipulation with Pandas and NumPy",
        "Statistical Measures (Mean, Median, Mode, Variance, Std Dev)",
        "Probability Distributions (Normal, Binomial, Poisson)",
        "Hypothesis Testing and p-values (t-test, ANOVA, Chi-Square)",
        "Outlier Detection and Handling",
        "Feature Engineering and Scaling (MinMax, Standard)",
        "Data Visualization (Matplotlib, Seaborn)",
    ],
    "HTML": [
        "Document Structure, DOCTYPE, and Metadata",
        "Semantic HTML5 Elements (header, nav, article, section, footer)",
        "Text Formatting, Links, and Media (img, audio, video)",
        "HTML Forms, Form Validation, and Input Types",
        "Tables and Lists",
        "HTML5 APIs (Canvas, Geolocation, Drag & Drop)",
        "Web Storage (localStorage, sessionStorage, Cookies)",
        "Accessibility (ARIA, Screen Readers, Keyboard Nav)",
        "SEO Meta Tags and Open Graph",
    ],
    "CSS": [
        "CSS Selectors, Specificity, and Cascade Rules",
        "CSS Box Model (margin, border, padding, content)",
        "Display Properties and Normal Flow",
        "CSS Flexbox Layout",
        "CSS Grid Layout",
        "Positioning (static, relative, absolute, fixed, sticky)",
        "Responsive Web Design and Media Queries",
        "CSS Transitions, Transforms, and Keyframe Animations",
        "CSS Variables (Custom Properties) and Preprocessors",
        "BEM Methodology and CSS Architecture",
    ],
    "JavaScript": [
        "Variables, Scopes (Block, Function, Global), and Hoisting",
        "Data Types, Coercion, and Equality Operators",
        "Functions, Closures, and Higher-Order Functions",
        "Object Creation, Prototypes, and Prototypal Inheritance",
        "ES6+ Features (Arrow Functions, Destructuring, Spread, Rest)",
        "Asynchronous JavaScript (Callbacks, Promises, async/await)",
        "Event Loop, Microtasks, and Call Stack",
        "DOM Manipulation and Event Handling (Bubbling, Capturing)",
        "Error Handling (try-catch, Custom Errors)",
        "Modules (CommonJS vs ES Modules)",
    ],
    "Computer Fundamentals": [
        "Number Systems (Binary, Octal, Decimal, Hexadecimal) and Conversions",
        "Computer Architecture and Von Neumann vs Harvard Model",
        "CPU Components (ALU, Control Unit, Registers, Clock)",
        "Memory Hierarchy (Registers, Cache L1/L2/L3, RAM, ROM, Secondary)",
        "Logic Gates, Boolean Algebra, and Truth Tables",
        "Instruction Cycle (Fetch, Decode, Execute, Store)",
        "Input/Output Interfacing and Interrupts",
        "BIOS, UEFI, and Boot Process",
        "Data Representation (ASCII, Unicode, UTF-8, Two's Complement)",
    ],
    "Software Engineering": [
        "Software Development Life Cycle (SDLC) Models (Waterfall, Agile, Scrum, Kanban)",
        "Software Requirements Engineering and SRS",
        "System Architecture and Software Design Principles",
        "Software Testing (Unit, Integration, System, Acceptance, TDD)",
        "Version Control Systems (Git Branching, Merging, Rebase)",
        "Continuous Integration and Continuous Deployment (CI/CD)",
        "Code Refactoring, Technical Debt, and Code Smells",
        "Design Patterns and Architectural Patterns (MVC, Microservices)",
        "Software Quality Metrics and Verification",
    ],
}

TOPIC_SUBTOPICS_MAP: Dict[str, Dict[str, List[str]]] = {
    "Python": {
        "Variables and Data Types": ["Primitive Types", "Mutability vs Immutability", "Type Casting", "Memory Identity id()"],
        "Control Flow and Loops": ["if-elif-else", "for Loops", "while Loops", "break/continue/else"],
        "Functions and Lambdas": ["Positional vs Keyword Arguments", "*args and **kwargs", "Scope and LEGB", "Lambda Functions"],
        "Object-Oriented Python": ["Classes and Objects", "dunder methods __init__, __str__", "Inheritance and super()", "Abstract Base Classes"],
        "Generators and Iterators": ["yield statement", "Iterator Protocol __iter__ and __next__", "Generator Expressions", "Infinite Sequences"],
        "Decorators and Metaprogramming": ["Function Decorators", "functools.wraps", "Parameterized Decorators", "Class Decorators"],
        "Memory Management and GIL": ["Reference Counting", "Garbage Collection cycles", "CPython GIL mechanics", "Multiprocessing vs Threading"],
    },
    "Data Structures and Algorithms": {
        "Arrays and Strings": ["Two Pointers", "Sliding Window", "Prefix Sums", "In-place Reversal"],
        "Trees and Binary Search Trees": ["BST Insertion/Deletion", "Inorder, Preorder, Postorder", "Lowest Common Ancestor", "Balanced Trees (AVL/Red-Black)"],
        "Dynamic Programming (0/1 Knapsack, LCS, LIS)": ["Memoization vs Tabulation", "0/1 Knapsack Pattern", "Longest Common Subsequence", "State Optimization"],
        "Time and Space Complexity (Big-O)": ["Worst, Average, Best Case", "Asymptotic Analysis", "Amortized Analysis", "Space Complexity"],
    },
    "Database Management System": {
        "Keys (Primary, Foreign, Candidate, Super)": ["Primary Key Constraints", "Foreign Key Referential Integrity", "Candidate Keys", "Composite Keys"],
        "Functional Dependencies and Normalization (1NF, 2NF, 3NF, BCNF)": ["1NF Atomicity", "2NF Partial Dependencies", "3NF Transitive Dependencies", "BCNF Strict Superkey"],
        "Transactions and ACID Properties": ["Atomicity", "Consistency", "Isolation Levels", "Durability and Write-Ahead Log"],
        "Indexing, B-Trees, and B+ Trees": ["Clustered vs Non-Clustered Indexes", "B+ Tree Fanout", "Composite Index Prefix Rule", "Disk I/O Costs"],
    },
    "SQL": {
        "SQL Joins (INNER, LEFT, RIGHT, FULL, CROSS, SELF)": ["INNER JOIN", "LEFT OUTER JOIN", "Self Joins", "Cross Product"],
        "Window Functions (ROW_NUMBER, RANK, DENSE_RANK, NTILE)": ["ROW_NUMBER()", "DENSE_RANK() vs RANK()", "PARTITION BY", "OVER (ORDER BY)"],
        "Common Table Expressions (CTEs) and Recursive CTEs": ["Non-recursive CTEs", "Recursive CTEs for Hierarchies", "Query Readability"],
    },
    "Operating System": {
        "Process Management and PCB": ["Process States", "Context Switching", "PCB Structure", "fork() and exec()"],
        "CPU Scheduling Algorithms (FCFS, SJF, Round Robin, Priority)": ["Preemptive vs Non-Preemptive", "Round Robin Time Quantum", "SJF Starvation", "Priority Inversion"],
        "Deadlocks (Coffman Conditions, Prevention, Avoidance, Detection)": ["Coffman 4 Conditions", "Resource Allocation Graph", "Banker's Algorithm", "Circular Wait Prevention"],
        "Paging, Segmentation, and Virtual Memory": ["Page Tables and TLB", "Page Fault Handling", "Thrashing and Working Set", "Segmentation vs Paging"],
    },
    "Computer Networks": {
        "OSI Model and TCP/IP Architecture": ["7-Layer OSI Model", "TCP/IP 4-Layer Model", "Encapsulation & Decapsulation", "PDU Types"],
        "Transport Layer Protocols (TCP Handshake, UDP, Flow & Congestion Control)": ["TCP 3-Way Handshake", "TCP 4-Way Teardown", "Flow Control (Sliding Window)", "Congestion Control (Slow Start)"],
        "Application Layer Protocols (HTTP/HTTPS, DNS, FTP, SMTP, DHCP)": ["HTTP/1.1 vs HTTP/2 vs HTTP/3", "TLS Handshake", "DNS Resolution Process", "REST Principles"],
    },
    "Object-Oriented Programming": {
        "Encapsulation and Data Hiding": ["Access Specifiers", "Getters and Setters", "Invariants Protection"],
        "Polymorphism (Method Overloading and Overriding)": ["Compile-time Overloading", "Runtime Overriding", "Virtual Tables (vtable)"],
        "SOLID Design Principles": ["Single Responsibility", "Open/Closed Principle", "Liskov Substitution", "Interface Segregation", "Dependency Inversion"],
    },
    "Machine Learning": {
        "Decision Trees, CART, and Pruning": ["Gini Impurity", "Information Gain / Entropy", "Pre-pruning vs Post-pruning", "Feature Importance"],
        "Model Evaluation Metrics (Accuracy, Precision, Recall, F1, ROC-AUC)": ["Confusion Matrix", "Precision vs Recall Tradeoff", "F1 Harmonic Mean", "ROC-AUC Curve"],
        "Overfitting, Underfitting, and Bias-Variance Tradeoff": ["High Bias vs High Variance", "Learning Curves", "Cross-Validation", "Regularization"],
    },
}

DIFFICULTY_LEVELS: List[str] = [
    "Beginner",
    "Intermediate",
    "Advanced",
]

# Core 7 Technical Question Types (Preserved for existing tests & technical track)
QUESTION_TYPES: List[str] = [
    "Multiple Choice Questions (MCQ)",
    "Technical Interview Questions",
    "Coding Questions",
    "Conceptual Questions",
    "Scenario-Based Questions",
    "Output Prediction Questions",
    "Problem-Solving Questions",
]

# Extended Multi-Domain Question Types
MULTI_DOMAIN_QUESTION_TYPES: List[str] = [
    "Multiple Choice Questions (MCQ)",
    "HR Questions",
    "General Interview Questions",
    "Technical Questions",
    "Technical Interview Questions",
    "Coding Questions",
    "Subject-Specific Questions",
    "Conceptual Questions",
    "Situational Questions",
    "Scenario-Based Questions",
    "Personality-Based Questions",
    "Output Prediction Questions",
    "Problem-Solving Questions",
    "Current Affairs Questions",
    "Practical Questions",
    "Case Studies",
    "Subjective",
]

TARGET_ROLES: List[str] = [
    "Software Engineer",
    "Backend Developer",
    "Frontend Developer",
    "Full Stack Developer",
    "Data Scientist",
    "Machine Learning Engineer",
    "Data Analyst",
    "DevOps / Infrastructure Engineer",
]

# ============================================================================
# 2. MULTI-DOMAIN CAREER CATEGORIES & FIELDS (A - H)
# ============================================================================

CAREER_CATEGORIES: List[Dict[str, Any]] = [
    {
        "code": "A",
        "name": "Government and Civil Services",
        "icon": "🏛️",
        "description": "Civil services personality tests, administrative ethics, constitution, banking, defence, PSU, and public sector interviews.",
        "is_technical_ml_eligible": False,
        "fields": [
            "UPSC Civil Services (IAS, IPS, IFS, etc.)",
            "State PCS",
            "SSC",
            "Banking (IBPS, SBI, RBI)",
            "Railway Recruitment",
            "Defence Services",
            "Police Services",
            "PSU Interviews",
        ],
    },
    {
        "code": "B",
        "name": "Technical and IT",
        "icon": "💻",
        "description": "Software engineering, algorithms, programming languages, AI/ML, data science, cloud infrastructure, databases, and QA.",
        "is_technical_ml_eligible": True,
        "fields": [
            "Software Developer",
            "Python Developer",
            "Java Developer",
            "Web Developer",
            "Data Scientist",
            "AI/ML Engineer",
            "Cybersecurity",
            "Database Administrator",
            "Cloud Computing",
            "Software Tester",
        ],
    },
    {
        "code": "C",
        "name": "Engineering",
        "icon": "⚙️",
        "description": "Core engineering interviews covering structural, thermal, power systems, electronics, chemical process, and computer hardware.",
        "is_technical_ml_eligible": False,
        "fields": [
            "Civil Engineering",
            "Mechanical Engineering",
            "Electrical Engineering",
            "Electronics Engineering",
            "Chemical Engineering",
            "Computer Engineering",
        ],
    },
    {
        "code": "D",
        "name": "Medical and Healthcare",
        "icon": "🩺",
        "description": "Clinical reasoning, patient care protocols, pharmacology, healthcare management, and biomedical research interviews.",
        "is_technical_ml_eligible": False,
        "fields": [
            "Medical Officer",
            "Nursing",
            "Pharmacy",
            "Healthcare Administration",
            "Medical Research",
        ],
    },
    {
        "code": "E",
        "name": "Teaching and Education",
        "icon": "📚",
        "description": "Pedagogy, classroom management, curriculum design, academic research defense, and faculty selection panels.",
        "is_technical_ml_eligible": False,
        "fields": [
            "School Teacher",
            "College Lecturer",
            "Assistant Professor",
            "Teaching Interviews",
            "Research and Academic Interviews",
        ],
    },
    {
        "code": "F",
        "name": "Management and Business",
        "icon": "💼",
        "description": "MBA admissions, leadership, corporate finance, marketing strategy, HR, business analytics, and commercial sales.",
        "is_technical_ml_eligible": False,
        "fields": [
            "MBA Interviews",
            "Human Resources",
            "Marketing",
            "Finance",
            "Business Analyst",
            "Sales and Management",
        ],
    },
    {
        "code": "G",
        "name": "Law and Judiciary",
        "icon": "⚖️",
        "description": "Judicial services, courtroom advocacy, constitutional & corporate law, legal drafting, and jurisprudence panels.",
        "is_technical_ml_eligible": False,
        "fields": [
            "Judiciary",
            "Advocate",
            "Legal Associate",
            "Corporate Law",
            "Legal Research",
        ],
    },
    {
        "code": "H",
        "name": "Other Professional Fields",
        "icon": "🌐",
        "description": "Specialized professional domains including journalism, aviation, hospitality, social work, and industrial R&D.",
        "is_technical_ml_eligible": False,
        "fields": [
            "Journalism",
            "Hotel Management",
            "Hospitality",
            "Aviation",
            "Social Work",
            "Research and Development",
        ],
    },
]

# Relevant Question Types per Career Category (Rule 4: Only show relevant question types)
CATEGORY_QUESTION_TYPES: Dict[str, List[str]] = {
    "Government and Civil Services": [
        "Personality-Based Questions",
        "Current Affairs Questions",
        "Situational Questions",
        "Scenario-Based Questions",
        "Subject-Specific Questions",
        "General Interview Questions",
        "Conceptual Questions",
        "Multiple Choice Questions (MCQ)",
    ],
    "Technical and IT": [
        "Multiple Choice Questions (MCQ)",
        "Technical Interview Questions",
        "Coding Questions",
        "Conceptual Questions",
        "Scenario-Based Questions",
        "Output Prediction Questions",
        "Problem-Solving Questions",
        "HR Questions",
    ],
    "Engineering": [
        "Subject-Specific Questions",
        "Technical Questions",
        "Conceptual Questions",
        "Practical Questions",
        "Scenario-Based Questions",
        "Problem-Solving Questions",
        "Situational Questions",
        "Case Studies",
        "Multiple Choice Questions (MCQ)",
        "HR Questions",
    ],
    "Medical and Healthcare": [
        "Subject-Specific Questions",
        "Scenario-Based Questions",
        "Situational Questions",
        "Case Studies",
        "Practical Questions",
        "Conceptual Questions",
        "Personality-Based Questions",
        "General Interview Questions",
        "Multiple Choice Questions (MCQ)",
    ],
    "Teaching and Education": [
        "Subject-Specific Questions",
        "Situational Questions",
        "Practical Questions",
        "Conceptual Questions",
        "Personality-Based Questions",
        "General Interview Questions",
        "HR Questions",
        "Multiple Choice Questions (MCQ)",
    ],
    "Management and Business": [
        "HR Questions",
        "Case Studies",
        "Scenario-Based Questions",
        "Situational Questions",
        "Personality-Based Questions",
        "Problem-Solving Questions",
        "General Interview Questions",
        "Conceptual Questions",
        "Multiple Choice Questions (MCQ)",
    ],
    "Law and Judiciary": [
        "Subject-Specific Questions",
        "Case Studies",
        "Scenario-Based Questions",
        "Situational Questions",
        "Conceptual Questions",
        "Personality-Based Questions",
        "General Interview Questions",
        "Current Affairs Questions",
    ],
    "Other Professional Fields": [
        "General Interview Questions",
        "HR Questions",
        "Situational Questions",
        "Scenario-Based Questions",
        "Practical Questions",
        "Case Studies",
        "Personality-Based Questions",
        "Subject-Specific Questions",
        "Current Affairs Questions",
    ],
}

# Field-Specific Subject -> Topics Mapping (Structured per Prompt Section 3)
FIELD_SUBJECTS_TOPICS: Dict[str, Dict[str, List[str]]] = {
    # --- A. GOVERNMENT AND CIVIL SERVICES ---
    "UPSC Civil Services (IAS, IPS, IFS, etc.)": {
        "Personal Background and DAF": [
            "Personal Background and Introduction",
            "Why Civil Services?",
            "Hobbies and Personal Interests",
            "Graduation Subject",
        ],
        "Indian Constitution and Polity": [
            "Fundamental Rights, DPSP and Constitutional Framework",
            "Parliament, Federalism and Centre-State Relations",
            "Judiciary and Constitutional Bodies",
            "Governance and Administration",
        ],
        "Current Affairs & International Issues": [
            "Current Affairs",
            "National and International Issues",
            "Foreign Policy and Diplomacy",
            "Public Policy and Government Schemes",
        ],
        "Indian Economy": [
            "Fiscal Policy and Budget",
            "Monetary Policy and Financial Inclusion",
            "Agriculture, Industry and Infrastructure",
        ],
        "History and Geography": [
            "Modern Indian History and Culture",
            "Indian Geography and Environment",
            "Disaster Management and Climate Resilience",
        ],
        "Ethics, Integrity & Situational": [
            "Ethics and Integrity",
            "Situational and Decision-Making Questions",
            "Administrative Dilemma Case Studies",
        ],
    },
    "State PCS": {
        "State Administration & Polity": [
            "State Executive, Legislature and Governance",
            "Panchayati Raj and Urban Local Bodies",
            "State-Specific Economy and Development",
        ],
        "Personal Profile & Public Service": [
            "Personal Background and Introduction",
            "Why State Civil Services?",
            "State History, Culture and Geography",
        ],
        "Current Affairs & Situational": [
            "Regional and National Current Affairs",
            "Situational and Decision-Making Questions",
            "Ethics in Public Administration",
        ],
    },
    "SSC": {
        "General Awareness & Polity": [
            "Indian Constitution Basics",
            "Current Affairs and Government Schemes",
            "Static GK, Science and Geography",
        ],
        "Quantitative & Reasoning Aptitude": [
            "Quantitative Reasoning and Data Interpretation",
            "Logical and Analytical Reasoning",
        ],
        "Administrative Readiness": [
            "Personal Background and Introduction",
            "Role of Central Government Ministries",
            "Work Ethics and Integrity",
        ],
    },
    "Banking (IBPS, SBI, RBI)": {
        "Banking & Financial Awareness": [
            "RBI Monetary Policy and Tools (Repo, CRR, SLR)",
            "NPAs, Basel Norms and Risk Management",
            "Digital Banking, UPI and Financial Inclusion",
        ],
        "Indian Economy & Current Affairs": [
            "Inflation, GDP and Union Budget",
            "Current Economic Affairs",
            "Priority Sector Lending and Rural Banking",
        ],
        "HR & Customer Situational": [
            "Personal Background and Why Banking?",
            "Customer Conflict Resolution Scenarios",
            "Ethics and Compliance in Banking",
        ],
    },
    "Railway Recruitment": {
        "Indian Railways Operations & Safety": [
            "Railway Zones, Modernization and Dedicated Freight Corridors",
            "Safety Systems and Operations Management",
            "Passenger Services and Infrastructure",
        ],
        "General Awareness & Aptitude": [
            "Technical & Operational Fundamentals",
            "Current Affairs",
            "Situational Responsibility",
        ],
    },
    "Defence Services": {
        "Officer Like Qualities (OLQ) & Psychology": [
            "Personal Introduction and Motivation to Join",
            "Leadership and Team Command Scenarios",
            "Stress Management and Quick Decision Making",
        ],
        "Defence & Geopolitics": [
            "Indian Armed Forces Structure and Modernization",
            "National Security and Border Challenges",
            "International Geopolitics and Current Affairs",
        ],
    },
    "Police Services": {
        "Law, Order & Policing": [
            "IPC/BNS, CrPC/BNSS and Constitutional Safeguards",
            "Crowd Management and Crisis Response",
            "Cybercrime Investigation and Forensics",
        ],
        "Ethics & Community Policing": [
            "Integrity Under Pressure",
            "Community Relations and Human Rights",
            "Situational Decision Making",
        ],
    },
    "PSU Interviews": {
        "Core Engineering / Management Domain": [
            "Core Technical Fundamentals",
            "Industrial Safety and Quality Standards",
            "Project Work and Practical Application",
        ],
        "PSU Sector & HR": [
            "Why Public Sector Enterprise?",
            "Teamwork and Relocation Readiness",
            "Company Operations and Energy/Infrastructure Trends",
        ],
    },

    # --- B. TECHNICAL AND IT ---
    "Software Developer": {
        "Programming Fundamentals": SUBJECT_TOPICS_MAP["Python"][:6] + SUBJECT_TOPICS_MAP["Computer Fundamentals"][:3],
        "Data Structures and Algorithms": SUBJECT_TOPICS_MAP["Data Structures and Algorithms"],
        "Object-Oriented Programming": SUBJECT_TOPICS_MAP["Object-Oriented Programming"],
        "Database Management System": SUBJECT_TOPICS_MAP["Database Management System"],
        "SQL": SUBJECT_TOPICS_MAP["SQL"],
        "Operating System": SUBJECT_TOPICS_MAP["Operating System"],
        "Computer Networks": SUBJECT_TOPICS_MAP["Computer Networks"],
        "Software Engineering": SUBJECT_TOPICS_MAP["Software Engineering"],
    },
    "Python Developer": {
        "Python": SUBJECT_TOPICS_MAP["Python"],
        "Data Structures and Algorithms": SUBJECT_TOPICS_MAP["Data Structures and Algorithms"][:6],
        "Object-Oriented Programming": SUBJECT_TOPICS_MAP["Object-Oriented Programming"][:6],
        "Database Management System": SUBJECT_TOPICS_MAP["Database Management System"][:5],
        "SQL": SUBJECT_TOPICS_MAP["SQL"][:5],
        "Software Engineering": SUBJECT_TOPICS_MAP["Software Engineering"][:5],
    },
    "Java Developer": {
        "Java": SUBJECT_TOPICS_MAP["Java"],
        "Object-Oriented Programming": SUBJECT_TOPICS_MAP["Object-Oriented Programming"],
        "Data Structures and Algorithms": SUBJECT_TOPICS_MAP["Data Structures and Algorithms"][:6],
        "Database Management System": SUBJECT_TOPICS_MAP["Database Management System"][:6],
        "SQL": SUBJECT_TOPICS_MAP["SQL"][:5],
        "Software Engineering": SUBJECT_TOPICS_MAP["Software Engineering"][:5],
    },
    "Web Developer": {
        "HTML": SUBJECT_TOPICS_MAP["HTML"],
        "CSS": SUBJECT_TOPICS_MAP["CSS"],
        "JavaScript": SUBJECT_TOPICS_MAP["JavaScript"],
        "Computer Networks": SUBJECT_TOPICS_MAP["Computer Networks"][4:7],
        "SQL": SUBJECT_TOPICS_MAP["SQL"][:5],
        "Software Engineering": SUBJECT_TOPICS_MAP["Software Engineering"][:5],
    },
    "Data Scientist": {
        "Data Science": SUBJECT_TOPICS_MAP["Data Science"],
        "Machine Learning": SUBJECT_TOPICS_MAP["Machine Learning"],
        "Python": SUBJECT_TOPICS_MAP["Python"][:6],
        "SQL": SUBJECT_TOPICS_MAP["SQL"],
    },
    "AI/ML Engineer": {
        "Machine Learning": SUBJECT_TOPICS_MAP["Machine Learning"],
        "Artificial Intelligence": SUBJECT_TOPICS_MAP["Artificial Intelligence"],
        "Python": SUBJECT_TOPICS_MAP["Python"],
        "Data Science": SUBJECT_TOPICS_MAP["Data Science"][:5],
        "Data Structures and Algorithms": SUBJECT_TOPICS_MAP["Data Structures and Algorithms"][:5],
    },
    "Cybersecurity": {
        "Computer Networks": SUBJECT_TOPICS_MAP["Computer Networks"],
        "Operating System": SUBJECT_TOPICS_MAP["Operating System"],
        "Computer Fundamentals": SUBJECT_TOPICS_MAP["Computer Fundamentals"],
        "Software Engineering": ["Secure Coding and OWASP Top 10", "Vulnerability Assessment", "Incident Response"],
    },
    "Database Administrator": {
        "Database Management System": SUBJECT_TOPICS_MAP["Database Management System"],
        "SQL": SUBJECT_TOPICS_MAP["SQL"],
        "Operating System": SUBJECT_TOPICS_MAP["Operating System"][:5],
    },
    "Cloud Computing": {
        "Computer Networks": SUBJECT_TOPICS_MAP["Computer Networks"],
        "Operating System": SUBJECT_TOPICS_MAP["Operating System"],
        "Software Engineering": SUBJECT_TOPICS_MAP["Software Engineering"],
        "Database Management System": SUBJECT_TOPICS_MAP["Database Management System"][:5],
    },
    "Software Tester": {
        "Software Engineering": SUBJECT_TOPICS_MAP["Software Engineering"],
        "Python": SUBJECT_TOPICS_MAP["Python"][:6],
        "SQL": SUBJECT_TOPICS_MAP["SQL"][:5],
        "JavaScript": SUBJECT_TOPICS_MAP["JavaScript"][:4],
    },

    # --- C. ENGINEERING ---
    "Civil Engineering": {
        "Structural Engineering": ["Beam Bending and Shear Force", "RCC and Steel Design Principles", "Limit State vs Working Stress Method"],
        "Building Materials": ["Cement Hydration and Grades", "Concrete Mix Design and Slump Test", "Steel Reinforcement Properties"],
        "Surveying": ["Total Station and Theodolite Traversing", "Leveling and Contouring", "GIS and GPS Surveying"],
        "Soil Mechanics": ["Atterberg Limits and Soil Classification", "Bearing Capacity and Foundation Types", "Consolidation and Compaction"],
        "Transportation Engineering": ["Highway Geometric Design", "Flexible vs Rigid Pavements", "Traffic Engineering Basics"],
        "Environmental Engineering": ["Water Quality and Treatment Processes", "BOD, COD and Wastewater Management", "Solid Waste Management"],
        "Construction Management": ["CPM and PERT Scheduling", "Tendering, Estimation and Costing", "Quality Assurance and Safety"],
        "Practical Site-Based Questions": ["Site Inspection Checklists", "Curing Defects and Honeycomb Repair", "Handling Contractor Delays"],
    },
    "Mechanical Engineering": {
        "Thermodynamics & Heat Transfer": ["Laws of Thermodynamics and Entropy", "Carnot, Otto and Diesel Cycles", "Conduction, Convection and Radiation"],
        "Fluid Mechanics & Hydraulics": ["Bernoulli Principle and Continuity Equation", "Centrifugal Pumps and Cavitation", "Laminar vs Turbulent Flow"],
        "Strength of Materials & Machine Design": ["Stress-Strain Curve and Factor of Safety", "Gears, Bearings and Shaft Design", "Failure Theories"],
        "Manufacturing & Production": ["CNC Machining and Casting Defects", "Welding Processes and NDT Inspection", "Six Sigma and Lean Manufacturing"],
    },
    "Electrical Engineering": {
        "Electrical Machines & Transformers": ["Transformer Efficiency and Losses", "Induction Motor Starting and Slip", "Synchronous Generators"],
        "Power Systems & Protection": ["Transmission Line Losses and Corona", "Circuit Breakers and Relays", "Load Flow and Grid Stability"],
        "Control Systems & Circuits": ["Kirchhoff Laws and AC Phasors", "PID Controllers and Stability Criteria", "Power Factor Correction"],
    },
    "Electronics Engineering": {
        "Analog & Digital Electronics": ["BJT, MOSFET and Op-Amp Circuits", "Combinational and Sequential Logic", "ADC and DAC Conversion"],
        "Embedded Systems & Microcontrollers": ["Interrupts, Timers and PWM", "SPI, I2C and UART Protocols", "RTOS Basics"],
        "Signal Processing & Communication": ["Sampling Theorem and Fourier Transform", "Modulation (AM, FM, QAM)", "Antennas and RF Basics"],
    },
    "Chemical Engineering": {
        "Thermodynamics & Reaction Engineering": ["Chemical Equilibrium and Gibbs Energy", "CSTR vs PFR Reactor Design", "Catalyst Kinetics"],
        "Transport Phenomena & Unit Operations": ["Distillation Columns and McCabe-Thiele Method", "Heat Exchanger Design", "Fluidization and Filtration"],
        "Process Safety & Control": ["HAZOP Analysis", "PID Control Loops", "Effluent Treatment and Sustainability"],
    },
    "Computer Engineering": {
        "Computer Architecture & Hardware": SUBJECT_TOPICS_MAP["Computer Fundamentals"],
        "Operating Systems & Embedded": SUBJECT_TOPICS_MAP["Operating System"],
        "C Programming & Low-Level Systems": SUBJECT_TOPICS_MAP["C Programming"],
        "Computer Networks": SUBJECT_TOPICS_MAP["Computer Networks"][:5],
    },

    # --- D. MEDICAL AND HEALTHCARE ---
    "Medical Officer": {
        "Clinical Medicine & Diagnostics": ["Acute Emergency Triage and Stabilization", "Differential Diagnosis Workflow", "Infectious Disease Management"],
        "Pharmacology & Patient Safety": ["Drug Interactions and Contraindications", "Antibiotic Stewardship", "Adverse Drug Reaction Protocols"],
        "Medical Ethics & Public Health": ["Informed Consent and Confidentiality", "Rural Primary Healthcare Delivery", "Epidemic Outbreak Response"],
    },
    "Nursing": {
        "Patient Care & Clinical Procedures": ["Vital Signs Monitoring and Assessment", "IV Cannulation and Medication Safety", "Infection Control and Asepsis"],
        "Critical Care & Emergency": ["CPR / BLS Protocols", "Post-Operative Monitoring", "Patient Fall and Pressure Ulcer Prevention"],
        "Communication & Empathy": ["De-escalating Anxious Families", "Shift Handover (SBAR Protocol)", "Ethical Patient Advocacy"],
    },
    "Pharmacy": {
        "Pharmacology & Therapeutics": ["Pharmacokinetics and Pharmacodynamics (ADME)", "Therapeutic Drug Monitoring", "Dosage Calculations"],
        "Regulatory & Quality Assurance": ["GMP and Pharmacovigilance", "Prescription Auditing and Dispensing Errors", "Cold Chain Storage"],
    },
    "Healthcare Administration": {
        "Hospital Operations & Quality": ["NABH/JCI Accreditation Standards", "Patient Flow and Bed Capacity Planning", "Medical Inventory Supply Chain"],
        "Health Policy & Finance": ["Insurance Claims and Billing Ethics", "Health Information Management (HIPAA/EHR)", "Conflict Management in Clinical Teams"],
    },
    "Medical Research": {
        "Clinical Trials & Biostatistics": ["Phase I-IV Trial Design", "Randomization, Blinding and Bias Control", "Sample Size and Survival Analysis"],
        "Research Ethics & Publications": ["IRB / Ethics Committee Approval", "Informed Consent in Vulnerable Groups", "Systematic Reviews and Meta-Analysis"],
    },

    # --- E. TEACHING AND EDUCATION ---
    "School Teacher": {
        "Pedagogy & Lesson Planning": ["Differentiated Instruction Strategies", "Bloom Taxonomy in Learning Objectives", "Formative vs Summative Assessment"],
        "Classroom Management": ["Handling Disruptive Behavior Constructively", "Inclusive Education (NEP / Special Needs)", "Parent-Teacher Communication"],
        "Subject Demonstration": ["Explaining Complex Topics Simply", "Interactive Teaching Aids and EdTech"],
    },
    "College Lecturer": {
        "Higher Education Pedagogy": ["Outcome-Based Education (OBE)", "Designing University Syllabi & Labs", "Mentoring Undergraduate Projects"],
        "Academic Assessment & Ethics": ["Fair Rubric Grading", "Preventing Academic Plagiarism", "Integrating Industry Trends into Lectures"],
    },
    "Assistant Professor": {
        "Research & Grants": ["Articulating PhD/Postdoc Research Impact", "Writing Sponsored Research Proposals", "Publishing in Peer-Reviewed Journals"],
        "Academic Teaching & Service": ["Balancing Teaching Load and Lab Research", "Curriculum Innovation", "Guiding Masters and PhD Scholars"],
    },
    "Teaching Interviews": {
        "Instructional Design & Engagement": ["Active Learning Techniques", "Addressing Diverse Learning Paces", "Demo Lesson Delivery"],
        "Professional Motivation": ["Why Teaching?", "Handling Constructive Feedback from Leadership"],
    },
    "Research and Academic Interviews": {
        "Research Methodology": ["Literature Gap Identification", "Experimental Design and Reproducibility", "Statistical Rigor"],
        "Academic Career Vision": ["5-Year Research Roadmap", "Interdisciplinary Collaboration", "Research Ethics"],
    },

    # --- F. MANAGEMENT AND BUSINESS ---
    "MBA Interviews": {
        "Personal Story & Career Goals": ["Tell Me About Yourself & Career Progression", "Why MBA and Why Now?", "Short-Term vs Long-Term Goals"],
        "Business Awareness & Leadership": ["Current Macroeconomic and Industry Trends", "Leadership Failures and Lessons Learned", "Ethical Dilemmas in Business"],
    },
    "Human Resources": {
        "Talent Acquisition & Retention": ["Structured Behavioral Interviewing", "Employer Branding and Onboarding", "Reducing Employee Attrition"],
        "Employee Relations & HR Policy": ["Conflict Resolution Between Teams", "Performance Appraisal Frameworks (OKRs/KPIs)", "Labor Compliance and Workplace Diversity"],
    },
    "Marketing": {
        "Brand Strategy & Positioning": ["STP (Segmentation, Targeting, Positioning)", "4Ps/7Ps Marketing Mix", "Product Launch GTM Plan"],
        "Digital Marketing & Analytics": ["CAC vs LTV Optimization", "Funnel Conversion Metrics", "Content vs Performance Marketing ROI"],
    },
    "Finance": {
        "Corporate Finance & Valuation": ["3 Financial Statements Linkages", "DCF Valuation and WACC", "NPV vs IRR Capital Budgeting"],
        "Risk, Markets & Ratio Analysis": ["Liquidity, Solvency and Profitability Ratios", "Working Capital Management", "Macroeconomic Interest Rate Impacts"],
    },
    "Business Analyst": {
        "Requirements & Process Modeling": ["BRD, FRD and User Stories", "Root Cause Analysis and Process Mapping", "Stakeholder Alignment"],
        "Data Analytics & KPI Design": ["SQL and Dashboard KPI Selection", "A/B Testing Evaluation", "Translating Data Insights to Business Action"],
    },
    "Sales and Management": {
        "B2B/B2C Sales Execution": ["Consultative Selling and Discovery Calls", "Handling Price Objections", "Pipeline Forecasting and Quota Management"],
        "Team Management": ["Coaching Underperforming Reps", "Territory Planning and Key Account Retention"],
    },

    # --- G. LAW AND JUDICIARY ---
    "Judiciary": {
        "Constitutional & Criminal Law": ["Constitutional Bench Principles & Fundamental Rights", "Evidence Act / BSA Admissibility", "Procedural Fairness (CPC & CrPC/BNSS)"],
        "Judicial Ethics & Judgment Writing": ["Judicial Impartiality and Conflict of Interest", "Case Management and Backlog Reduction", "Applying Precedents vs Statutory Interpretation"],
    },
    "Advocate": {
        "Litigation & Courtroom Craft": ["Framing Plaints, Written Statements and Petitions", "Cross-Examination Strategy", "Oral Advocacy and Bench Management"],
        "Client Counseling & Ethics": ["Bar Council Professional Ethics", "Managing Client Expectations", "Alternative Dispute Resolution (ADR)"],
    },
    "Legal Associate": {
        "Legal Drafting & Due Diligence": ["Contract Clauses (Indemnity, Termination, Force Majeure)", "Due Diligence Checklists", "Legal Research and Case Briefs"],
        "Regulatory Compliance": ["Statutory Filings and Risk Mitigation", "Intellectual Property Basics"],
    },
    "Corporate Law": {
        "M&A, Governance & Contracts": ["Mergers and Acquisitions Structuring", "Corporate Governance and Board Duties", "Shareholders Agreements"],
        "Insolvency & Competition Law": ["IBC Resolution Process", "Antitrust and Regulatory Clearances"],
    },
    "Legal Research": {
        "Jurisprudence & Comparative Law": ["Doctrinal vs Empirical Legal Research", "Statutory Construction Rules", "Policy Impact Analysis"],
    },

    # --- H. OTHER PROFESSIONAL FIELDS ---
    "Journalism": {
        "Reporting, Fact-Checking & Media Ethics": ["Verifying Sources Under Deadline", "Defamation, Privacy and Media Law", "Unbiased Investigative Reporting"],
        "Digital Storytelling": ["Headlines and Audience Engagement", "Crisis Reporting"],
    },
    "Hotel Management": {
        "Front Office & Guest Relations": ["Handling Irate Guests with Empathy", "Revenue Management and Occupancy Yield", "VIP Protocol and Concierge Excellence"],
        "Food, Beverage & Operations": ["HACCP Food Safety Standards", "Banquet Planning and Cost Control"],
    },
    "Hospitality": {
        "Service Excellence & Operations": ["Service Recovery Paradox", "Cross-Cultural Guest Etiquette", "Team Coordination During Peak Seasons"],
    },
    "Aviation": {
        "Safety, Crew Resource Management & Regulations": ["CRM (Crew Resource Management) and Safety Culture", "Handling In-Flight / Ground Emergencies", "DGCA/FAA Compliance and Passenger Care"],
    },
    "Social Work": {
        "Community Intervention & Welfare Policy": ["Needs Assessment in Marginalized Communities", "Casework Ethics and Confidentiality", "NGO Program Monitoring and Impact Evaluation"],
    },
    "Research and Development": {
        "Innovation, Prototyping & IP": ["Stage-Gate R&D Lifecycle", "Patentability and Prior Art Search", "Scaling Lab Prototypes to Production"],
    },
}

# Expandable Extended Career Fields (A-H) synced cleanly into MongoDB question_categories
EXPANDED_CATEGORY_FIELDS: Dict[str, List[str]] = {
    "Government and Civil Services": [
        "IAS", "IPS", "IFS", "SSC CGL", "SSC CHSL",
        "IBPS PO", "SBI PO", "RBI Grade B",
        "CDS", "NDA", "CAPF", "Public Sector Undertakings",
    ],
    "Technical and IT": [
        "C and C++", "JavaScript", "Full Stack Development", "Frontend Development",
        "Backend Development", "Data Structures and Algorithms", "Database Management",
        "SQL", "Artificial Intelligence", "Machine Learning", "Data Science",
        "Networking", "DevOps",
    ],
    "Engineering": [
        "Automobile Engineering", "Aerospace Engineering", "Environmental Engineering",
    ],
    "Medical and Healthcare": [
        "MBBS", "Dentistry", "Physiotherapy",
    ],
    "Teaching and Education": [
        "PGT", "TGT", "PRT", "Professor", "Academic Research", "Education Administration",
    ],
    "Management and Business": [
        "MBA", "Accounting", "Project Management", "Operations Management", "Entrepreneurship",
    ],
    "Law and Judiciary": [
        "Civil Judge", "Criminal Law", "Constitutional Law",
    ],
    "Other Professional Fields": [
        "Tourism", "Agriculture", "Design", "Architecture", "Public Relations",
    ],
}

EXPANDED_FIELD_SUBJECTS_TOPICS: Dict[str, Dict[str, List[str]]] = {
    "IAS": {
        "Indian Constitution and Polity": ["Constitutional Bodies", "Fundamental Rights & DPSP", "Federalism & Governance"],
        "Public Administration & Ethics": ["Civil Services Integrity", "District Administration", "Citizen-Centric Governance"],
        "Indian Economy & Current Affairs": ["Fiscal & Monetary Policy", "Government Welfare Schemes", "International Relations"],
    },
    "IPS": {
        "Internal Security & Law Enforcement": ["Law and Order Management", "Cybercrime Policing", "Disaster Response"],
        "Constitutional Law & CrPC/BNSS": ["Bharatiya Nagarik Suraksha Sanhita", "Human Rights in Policing", "Evidence & Investigation"],
    },
    "IFS": {
        "Foreign Policy & Diplomacy": ["Bilateral & Multilateral Diplomacy", "Neighbourhood First Policy", "Global Climate Negotiations"],
        "International Trade & Diaspora": ["Trade Treaties", "Consular Crisis Management", "United Nations Frameworks"],
    },
    "SSC CGL": {
        "General Awareness & Polity": ["Constitution Highlights", "Economic Survey", "Science in Everyday Life"],
        "Quantitative & Analytical Reasoning": ["Statistical Data Interpretation", "Arithmetic Efficiency", "Logical Reasoning"],
    },
    "SSC CHSL": {
        "General Intelligence & Awareness": ["Clerical Accuracy & Reasoning", "National Institutions", "Current Events"],
    },
    "IBPS PO": {
        "Banking Awareness & Monetary Policy": ["RBI Tools (Repo, CRR, SLR)", "NPA Recovery & Basel Norms", "Priority Sector Lending"],
        "Digital Banking & Customer Service": ["UPI & Payment Systems", "KYC/AML Compliance", "Financial Inclusion"],
    },
    "SBI PO": {
        "Public Sector Banking & Credit Appraisal": ["Credit Risk Assessment", "MSME Financing", "Inflation & RBI Mandate"],
    },
    "RBI Grade B": {
        "Monetary Economics & Central Banking": ["Monetary Policy Transmission", "Liquidity Management", "Systemic Risk"],
        "Finance & Regulatory Policy": ["Fintech Regulation", "NBFC Supervision", "International Capital Flows"],
    },
    "CDS": {
        "Defence Knowledge & Leadership": ["Officer Like Qualities (OLQs)", "Geo-Strategic Challenges", "Joint Services Operations"],
    },
    "NDA": {
        "SSB Leadership & Current Affairs": ["Officer Like Qualities", "Logical Problem Solving", "National Security Awareness"],
    },
    "CAPF": {
        "Border & Internal Security": ["Paramilitary Operations", "Disaster Relief Coordination", "Human Rights & Discipline"],
    },
    "Public Sector Undertakings": {
        "Core Engineering / Management Principles": ["Project Execution in PSUs", "Public Procurement & Ethics", "Industrial Safety"],
    },
    "DevOps": {
        "CI/CD, Containers & IaC": ["Docker & Kubernetes Orchestration", "CI/CD Pipelines", "Terraform & Infrastructure as Code"],
        "Observability & SRE": ["Monitoring, Alerting & SLOs", "Incident Postmortems", "Zero-Downtime Deployments"],
    },
    "Full Stack Development": {
        "Frontend Architecture & APIs": ["REST & GraphQL API Design", "State Management", "Authentication & Security"],
        "Backend & Databases": ["Relational vs NoSQL Persistence", "Caching & Pagination", "Scalability Patterns"],
    },
    "Frontend Development": {
        "HTML, CSS & Modern JavaScript": ["Browser Rendering & DOM", "Responsive Layouts (Flexbox/Grid)", "Async Event Loop"],
        "Accessibility & Performance": ["Web Vitals & Bundle Optimization", "ARIA Accessibility", "State & Component Architecture"],
    },
    "Backend Development": {
        "Distributed APIs & Data Modeling": ["Database Transactions & Indexing", "Concurrency & Async Workers", "Rate Limiting & Auth"],
    },
    "Automobile Engineering": {
        "Powertrain, EVs & Vehicle Dynamics": ["IC Engine Thermodynamics", "Battery Management Systems (BMS)", "Braking & Suspension Design"],
    },
    "Aerospace Engineering": {
        "Aerodynamics, Propulsion & Avionics": ["Lift, Drag & Airfoil Theory", "Jet & Rocket Propulsion Cycles", "Flight Stability & Control"],
    },
    "Environmental Engineering": {
        "Water Treatment & EIA": ["Wastewater Treatment Processes", "Air Quality Monitoring", "Environmental Impact Assessment (EIA)"],
    },
    "MBBS": {
        "Clinical Medicine & Ethics": ["Differential Diagnosis", "Emergency Triage", "Medical Ethics & Patient Consent"],
    },
    "Dentistry": {
        "Oral Pathology & Clinical Care": ["Preventive Dentistry", "Endodontics & Sterilization", "Patient Communication"],
    },
    "Physiotherapy": {
        "Rehabilitation & Biomechanics": ["Musculoskeletal Assessment", "Neuro-Rehabilitation", "Post-Operative Recovery Protocols"],
    },
    "PGT": {
        "Senior Secondary Pedagogy": ["Concept Mastery", "Lab & Board Exam Readiness", "Student Mentorship"],
    },
    "TGT": {
        "Secondary Classroom Teaching": ["Inclusive Lesson Planning", "Formative Assessment", "Classroom Management"],
    },
    "PRT": {
        "Foundational Literacy & Care": ["Activity-Based Learning", "Child Psychology", "Parent Communication"],
    },
    "Professor": {
        "Research Leadership & Curriculum": ["Grant Acquisition & Publications", "Doctoral Supervision", "Accreditation & Academic Governance"],
    },
    "Academic Research": {
        "Methodology, Peer Review & Grants": ["Experimental Design", "Research Ethics & Plagiarism Prevention", "Statistical Validity"],
    },
    "Education Administration": {
        "Institutional Policy & Quality": ["NEP / Accreditation Standards", "Faculty Development", "Campus Operations"],
    },
    "MBA": {
        "Strategy, Leadership & Case Solving": ["Market Entry & Competitive Advantage", "Financial Ratios & Valuation", "Organizational Behavior"],
    },
    "Accounting": {
        "Financial Reporting & Audit": ["Accrual vs Cash Accounting", "Balance Sheet & Cash Flow Reconciliation", "Tax & Audit Controls"],
    },
    "Project Management": {
        "Agile, Scope & Risk Control": ["Critical Path Method (CPM)", "Stakeholder Management", "Risk Mitigation Plans"],
    },
    "Operations Management": {
        "Supply Chain, Lean & Six Sigma": ["Inventory EOQ & JIT", "Bottleneck Analysis (TOC)", "Quality Control Charts"],
    },
    "Entrepreneurship": {
        "Venture Building & Unit Economics": ["Product-Market Fit", "CAC, LTV & Burn Rate", "Go-To-Market & Fundraising"],
    },
    "Civil Judge": {
        "CPC, Evidence & Judgment Writing": ["Civil Procedure Code (CPC)", "Specific Relief & Contracts", "Judicial Reasoning"],
    },
    "Criminal Law": {
        "BNS / BNSS & Trial Procedure": ["FIR, Bail & Charge Framing", "Burden of Proof", "Witness Examination"],
    },
    "Constitutional Law": {
        "Fundamental Rights & Judicial Review": ["Writ Jurisdiction", "Basic Structure Doctrine", "Centre-State Legislative Powers"],
    },
    "Tourism": {
        "Destination Management & Sustainable Tourism": ["Itinerary Operations", "Customer Experience", "Eco-Tourism Policy"],
    },
    "Agriculture": {
        "Agronomy, Soil Health & Agri-Tech": ["Sustainable Crop Rotation", "Precision Irrigation", "Agricultural Supply Chains"],
    },
    "Design": {
        "UI/UX, Visual Systems & Usability": ["User Research & Wireframing", "Design Systems & Accessibility", "Usability Testing"],
    },
    "Architecture": {
        "Spatial Design, Codes & Sustainability": ["Passive Solar & Green Building", "Structural Loads & Materials", "Urban Zoning Norms"],
    },
    "Public Relations": {
        "Media Relations & Crisis Communications": ["Stakeholder Messaging", "Reputation Management", "Press Strategy"],
    },
}


# Precomputed lookups
ALL_CAREER_CATEGORY_NAMES: List[str] = [c["name"] for c in CAREER_CATEGORIES]


def _get_db_dynamic_categories() -> List[Dict[str, Any]]:
    """Safely fetches admin-created custom categories/fields from Real MongoDB when connected."""
    try:
        from database.collections import get_categories_collection
        col = get_categories_collection()
        if col is None:
            return []
        return list(col.find({"is_active": True}))
    except Exception:
        return []


def upsert_dynamic_category_entry(
    category_name: str,
    field_name: str,
    subject: Optional[str] = None,
    topics: Optional[List[str]] = None,
) -> bool:
    """
    Allows administrators to add new career fields, subjects, and topics permanently in MongoDB
    `question_categories` without modifying application source code.
    """
    from datetime import datetime, timezone
    from database.collections import get_categories_collection

    col = get_categories_collection()
    if col is None or not category_name or not field_name:
        return False

    clean_cat = category_name.strip()
    clean_field = field_name.strip()
    now = datetime.now(timezone.utc)

    existing = col.find_one({"category_name": clean_cat, "field_name": clean_field})
    subjects_list = list(existing.get("subjects", [])) if existing else []
    topics_map = dict(existing.get("topics_map", {})) if existing else {}

    if subject and subject.strip():
        clean_subj = subject.strip()
        if clean_subj not in subjects_list:
            subjects_list.append(clean_subj)
        existing_topics = list(topics_map.get(clean_subj, []))
        for t in (topics or ["Core Concepts", "Practical Applications"]):
            ct = str(t).strip()
            if ct and ct not in existing_topics:
                existing_topics.append(ct)
        topics_map[clean_subj] = existing_topics

    col.update_one(
        {"category_name": clean_cat, "field_name": clean_field},
        {
            "$set": {
                "category_name": clean_cat,
                "field_name": clean_field,
                "subjects": subjects_list,
                "topics_map": topics_map,
                "is_active": True,
                "updated_at": now,
            },
            "$setOnInsert": {"created_at": now},
        },
        upsert=True,
    )
    return True


def sync_categories_collection() -> int:
    """Seeds core + expanded career categories and fields idempotently into MongoDB `question_categories`."""
    from datetime import datetime, timezone
    from database.collections import get_categories_collection

    col = get_categories_collection()
    if col is None:
        return 0

    synced = 0
    now = datetime.now(timezone.utc)
    for cat in CAREER_CATEGORIES:
        cat_name = cat["name"]
        all_fields = list(dict.fromkeys(list(cat["fields"]) + EXPANDED_CATEGORY_FIELDS.get(cat_name, [])))
        for field_name in all_fields:
            subj_map = FIELD_SUBJECTS_TOPICS.get(field_name) or EXPANDED_FIELD_SUBJECTS_TOPICS.get(field_name) or {}
            col.update_one(
                {"category_name": cat_name, "field_name": field_name},
                {
                    "$setOnInsert": {
                        "category_name": cat_name,
                        "field_name": field_name,
                        "subjects": list(subj_map.keys()),
                        "topics_map": subj_map,
                        "is_active": True,
                        "is_system_default": True,
                        "created_at": now,
                        "updated_at": now,
                    }
                },
                upsert=True,
            )
            synced += 1
    return synced


def get_all_categories() -> List[Dict[str, Any]]:
    """Returns ordered list of all career categories with metadata and fields."""
    return CAREER_CATEGORIES


def get_category_names() -> List[str]:
    """Returns canonical list of category names (plus any custom DB categories)."""
    names = list(ALL_CAREER_CATEGORY_NAMES)
    for doc in _get_db_dynamic_categories():
        cn = doc.get("category_name")
        if cn and cn not in names:
            names.append(cn)
    return names


def get_category_info(category_name: str) -> Optional[Dict[str, Any]]:
    """Returns category configuration dict by name."""
    for cat in CAREER_CATEGORIES:
        if cat["name"] == category_name:
            return cat
    return None


def get_fields_for_category(category_name: str, include_expanded: bool = True) -> List[str]:
    """Returns base, expanded, and admin-created MongoDB career fields belonging to a category."""
    cat = get_category_info(category_name)
    fields = list(cat["fields"]) if cat else []
    if include_expanded:
        for f in EXPANDED_CATEGORY_FIELDS.get(category_name, []):
            if f not in fields:
                fields.append(f)
        for doc in _get_db_dynamic_categories():
            if doc.get("category_name") == category_name:
                fn = doc.get("field_name")
                if fn and fn not in fields:
                    fields.append(fn)
    return fields


def get_all_specific_fields(include_expanded: bool = False) -> List[str]:
    """
    Returns flattened list of career fields across categories.
    By default returns the curated seeded base list; set include_expanded=True for all extended/custom fields.
    """
    res: List[str] = []
    for cat in CAREER_CATEGORIES:
        if include_expanded:
            for f in get_fields_for_category(cat["name"], include_expanded=True):
                if f not in res:
                    res.append(f)
        else:
            res.extend(cat["fields"])
    return res


def get_category_for_field(field_name: Optional[str]) -> Optional[str]:
    """Finds the parent category for a given base, expanded, or MongoDB-custom career field."""
    if not field_name:
        return None
    fn = field_name.strip().lower()
    for cat in CAREER_CATEGORIES:
        for f in cat["fields"]:
            if f.lower() == fn:
                return cat["name"]
    for cat_name, f_list in EXPANDED_CATEGORY_FIELDS.items():
        for f in f_list:
            if f.lower() == fn:
                return cat_name
    for doc in _get_db_dynamic_categories():
        if str(doc.get("field_name", "")).strip().lower() == fn:
            return doc.get("category_name")
    return None


def is_technical_ml_field(category_name: Optional[str], field_name: Optional[str] = None) -> bool:
    """
    Checks whether the selected field/category aligns with the Technical Decision Tree ML model.
    Rule 8: Only Technical and IT fields should invoke the CS Decision Tree model.
    """
    if category_name == "Technical and IT":
        return True
    if not category_name and field_name:
        return get_category_for_field(field_name) == "Technical and IT"
    return False


def get_question_types_for_category(category_name: Optional[str]) -> List[str]:
    """Returns only question types relevant to the selected career category."""
    if category_name and category_name in CATEGORY_QUESTION_TYPES:
        return list(CATEGORY_QUESTION_TYPES[category_name])
    return list(MULTI_DOMAIN_QUESTION_TYPES)


def get_subjects_for_field(category_name: Optional[str], field_name: Optional[str]) -> List[str]:
    """Returns field-specific interview areas / subjects (merging static, expanded, and MongoDB custom subjects)."""
    subjects_out: List[str] = []
    if field_name and field_name in FIELD_SUBJECTS_TOPICS:
        subjects_out.extend(FIELD_SUBJECTS_TOPICS[field_name].keys())
    elif field_name and field_name in EXPANDED_FIELD_SUBJECTS_TOPICS:
        subjects_out.extend(EXPANDED_FIELD_SUBJECTS_TOPICS[field_name].keys())

    # Merge any custom subjects persisted in MongoDB question_categories
    for doc in _get_db_dynamic_categories():
        if field_name and str(doc.get("field_name", "")).lower() == field_name.strip().lower():
            for s in (doc.get("subjects") or []):
                if s not in subjects_out:
                    subjects_out.append(s)

    if subjects_out:
        return subjects_out
    if category_name == "Technical and IT":
        return list(SUBJECTS)
    if category_name:
        for f in get_fields_for_category(category_name, include_expanded=False):
            if f in FIELD_SUBJECTS_TOPICS:
                return list(FIELD_SUBJECTS_TOPICS[f].keys())
    return ["Core Domain Concepts", "Situational Judgment", "Personal Background & Motivation"]


def get_topics_for_field_subject(field_name: Optional[str], subject: str) -> List[str]:
    """Returns topics for a specific career field + subject pair (including MongoDB custom topics)."""
    topics_out: List[str] = []
    if field_name and field_name in FIELD_SUBJECTS_TOPICS:
        subj_map = FIELD_SUBJECTS_TOPICS[field_name]
        if subject in subj_map:
            topics_out.extend(subj_map[subject])
    elif field_name and field_name in EXPANDED_FIELD_SUBJECTS_TOPICS:
        subj_map = EXPANDED_FIELD_SUBJECTS_TOPICS[field_name]
        if subject in subj_map:
            topics_out.extend(subj_map[subject])

    for doc in _get_db_dynamic_categories():
        if field_name and str(doc.get("field_name", "")).lower() == field_name.strip().lower():
            tmap = doc.get("topics_map") or {}
            if subject in tmap:
                for t in tmap[subject]:
                    if t not in topics_out:
                        topics_out.append(t)

    if topics_out:
        return topics_out
    if subject in SUBJECT_TOPICS_MAP:
        return list(SUBJECT_TOPICS_MAP[subject])
    return ["Core Concepts", "Practical Applications", "Case Studies"]


def normalize_difficulty(val: Optional[str]) -> str:
    """Normalizes difficulty string into canonical casing (Beginner, Intermediate, Advanced)."""
    if not val:
        return "Intermediate"
    v = val.strip().lower()
    if v in ("beginner", "beg", "easy"):
        return "Beginner"
    if v in ("advanced", "adv", "hard"):
        return "Advanced"
    return "Intermediate"


def normalize_question_type(val: Optional[str]) -> str:
    """
    Normalizes question type strings into canonical type labels.
    Preserves strict backward compatibility with the 7 core technical types while
    supporting all multi-domain interview question types.
    """
    if not val:
        return "Conceptual Questions"
    v = val.strip().lower()
    if "subjective" == v or "subjective" in v:
        return "Subjective"
    if "mcq" in v or "multiple choice" in v:
        return "Multiple Choice Questions (MCQ)"
    if "coding" in v or "programming" in v:
        return "Coding Questions"
    if "output" in v or "prediction" in v:
        return "Output Prediction Questions"
    if "scenario" in v:
        return "Scenario-Based Questions"
    if "case stud" in v:
        return "Case Studies"
    if "practical" in v:
        return "Practical Questions"
    if "problem" in v or "solving" in v:
        return "Problem-Solving Questions"
    if "technical interview" in v:
        return "Technical Interview Questions"
    if v == "technical questions" or v == "technical":
        return "Technical Questions" if "question" in v else "Technical Interview Questions"
    if "interview" in v and "general" not in v:
        return "Technical Interview Questions"
    if "hr" in v or "human resource" in v:
        return "HR Questions"
    if "general interview" in v or "general" == v:
        return "General Interview Questions"
    if "subject" in v:
        return "Subject-Specific Questions"
    if "situational" in v:
        return "Situational Questions"
    if "personality" in v:
        return "Personality-Based Questions"
    if "current affair" in v:
        return "Current Affairs Questions"
    return "Conceptual Questions"


def get_topics_for_subject(subject: str) -> List[str]:
    """Returns topics list for a given subject (searches technical & multi-domain maps)."""
    if subject in SUBJECT_TOPICS_MAP:
        return SUBJECT_TOPICS_MAP[subject]
    for field_map in FIELD_SUBJECTS_TOPICS.values():
        if subject in field_map:
            return field_map[subject]
    for field_map in EXPANDED_FIELD_SUBJECTS_TOPICS.values():
        if subject in field_map:
            return field_map[subject]
    return ["General Concepts", "Fundamentals", "Advanced Topics"]


def get_subtopics_for_topic(subject: str, topic: str) -> List[str]:
    """Returns subtopics list for a subject and topic."""
    subj_dict = TOPIC_SUBTOPICS_MAP.get(subject, {})
    return subj_dict.get(topic, ["Core Concepts", "Practical Analysis", "Real-World Examples"])


SUBJECT_ALIASES = {
    "Computer Networks": ["Computer Networks", "Computer Networking", "Networking", "CN"],
    "Computer Networking": ["Computer Networks", "Computer Networking", "Networking", "CN"],
    "Networking": ["Computer Networks", "Computer Networking", "Networking", "CN"],
    "CN": ["Computer Networks", "Computer Networking", "Networking", "CN"],
    "SQL": ["SQL", "Structured Query Language", "Database Queries"],
    "Structured Query Language": ["SQL", "Structured Query Language", "Database Queries"],
    "Database Queries": ["SQL", "Structured Query Language", "Database Queries"],
    "Software Engineering": ["Software Engineering", "Software Development", "SDLC", "Software Design"],
    "Software Development": ["Software Engineering", "Software Development", "SDLC", "Software Design"],
    "SDLC": ["Software Engineering", "Software Development", "SDLC", "Software Design"],
    "Software Design": ["Software Engineering", "Software Development", "SDLC", "Software Design"],
    "Operating System": ["Operating System", "Operating Systems", "OS"],
    "Operating Systems": ["Operating System", "Operating Systems", "OS"],
    "OS": ["Operating System", "Operating Systems", "OS"],
    "Database Management System": ["Database Management System", "Database Management", "DBMS"],
    "Database Management": ["Database Management System", "Database Management", "DBMS"],
    "DBMS": ["Database Management System", "Database Management", "DBMS"],
    "Data Structures and Algorithms": ["Data Structures and Algorithms", "DSA"],
    "DSA": ["Data Structures and Algorithms", "DSA"],
    "Programming Fundamentals": ["Programming Fundamentals", "Python", "C Programming", "Computer Fundamentals"],
    "HTML": ["HTML", "Web Development"],
    "CSS": ["CSS", "Web Development"],
    "JavaScript": ["JavaScript", "Web Development"],
    "HTML, CSS & Modern JavaScript": ["HTML, CSS & Modern JavaScript", "HTML", "CSS", "JavaScript", "Web Development"],
    "Frontend Architecture & APIs": ["Frontend Architecture & APIs", "HTML", "CSS", "JavaScript", "Web Development"],
    "Backend & Databases": ["Backend & Databases", "Database Management System", "SQL", "Software Engineering", "Python"],
    "Distributed APIs & Data Modeling": ["Distributed APIs & Data Modeling", "Database Management System", "SQL", "Software Engineering", "Computer Networks"],
    "CI/CD, Containers & IaC": ["CI/CD, Containers & IaC", "Operating System", "Computer Networks", "Software Engineering"],
    "Banking & Financial Awareness": ["Banking & Financial Awareness", "Banking Awareness"],
    "Banking Awareness": ["Banking Awareness", "Banking & Financial Awareness"],
    "Banking Awareness & Monetary Policy": ["Banking Awareness & Monetary Policy", "Banking Awareness", "Banking & Financial Awareness"],
    "Indian Economy & Current Affairs": ["Indian Economy & Current Affairs", "General Studies", "Current Affairs & International Issues"],
    "Defence Knowledge & Leadership": ["Defence Knowledge & Leadership", "General Studies & Aptitude", "Defence & Geopolitics"],
    "Constitutional Law & CrPC/BNSS": ["Constitutional Law & CrPC/BNSS", "General Studies", "Indian Constitution and Polity"],
    "Current Affairs & International Issues": ["Current Affairs & International Issues", "General Studies", "Current Affairs"],
    "State Administration & Polity": ["State Administration & Polity", "State Administration & General Studies"],
    "General Awareness & Polity": ["General Awareness & Polity", "General Awareness"],
    "Constitutional & Criminal Law": ["Constitutional & Criminal Law", "Constitutional & Procedural Law"],
    "Thermodynamics & Heat Transfer": ["Thermodynamics & Heat Transfer", "Engineering Fundamentals & Aptitude"],
    "Defence & Geopolitics": ["Defence & Geopolitics", "General Studies & Aptitude"],
    "Law, Order & Policing": ["Law, Order & Policing", "General Awareness & Law"],
    "General Awareness & Aptitude": ["General Awareness & Aptitude", "General Studies & Aptitude"],
    "Patient Care & Clinical Procedures": ["Patient Care & Clinical Procedures", "Clinical Care & Fundamentals"],
    "Pedagogy & Lesson Planning": ["Pedagogy & Lesson Planning", "Child Development and Pedagogy", "Pedagogy and Teaching Methods"],
    "Agronomy, Soil Health & Agri-Tech": ["Agronomy, Soil Health & Agri-Tech", "Agronomy & Crop Science"],
}

CANONICAL_SUBJECT_LOOKUP = {
    "computer networks": "Computer Networks",
    "computer networking": "Computer Networks",
    "networking": "Computer Networks",
    "cn": "Computer Networks",
    "sql": "SQL",
    "structured query language": "SQL",
    "database queries": "SQL",
    "software engineering": "Software Engineering",
    "software development": "Software Engineering",
    "sdlc": "Software Engineering",
    "software design": "Software Engineering",
    "operating system": "Operating System",
    "operating systems": "Operating System",
    "os": "Operating System",
    "database management system": "Database Management System",
    "database management": "Database Management System",
    "dbms": "Database Management System",
    "data structures and algorithms": "Data Structures and Algorithms",
    "dsa": "Data Structures and Algorithms",
}


def normalize_subject_name(raw_subject: Optional[str]) -> str:
    """Map equivalent subject aliases to their canonical subject without merging distinct subjects."""
    s_clean = str(raw_subject or "").strip()
    if not s_clean:
        return "General"
    return CANONICAL_SUBJECT_LOOKUP.get(s_clean.lower(), s_clean)

SHARED_TECH_SUBJECTS = {
    "HTML",
    "CSS",
    "JavaScript",
    "Web Development",
    "Computer Networks",
    "Computer Networking",
    "Networking",
    "CN",
    "SQL",
    "Structured Query Language",
    "Database Queries",
    "Database Management System",
    "Database Management",
    "DBMS",
    "Operating System",
    "Operating Systems",
    "OS",
    "Data Structures and Algorithms",
    "DSA",
    "Python",
    "Java",
    "C Programming",
    "C++",
    "Object-Oriented Programming",
    "Software Engineering",
    "Software Development",
    "SDLC",
    "Software Design",
    "Artificial Intelligence",
    "Machine Learning",
    "Data Science",
    "Computer Fundamentals",
    "Programming Fundamentals",
    "HTML, CSS & Modern JavaScript",
    "Frontend Architecture & APIs",
    "Backend & Databases",
    "Distributed APIs & Data Modeling",
    "CI/CD, Containers & IaC",
}

FIELD_ALIASES = {
    "UPSC Civil Services": ["UPSC Civil Services", "UPSC Civil Services (IAS, IPS, IFS, etc.)", "IAS", "IPS", "IFS"],
    "UPSC Civil Services (IAS, IPS, IFS, etc.)": ["UPSC Civil Services", "UPSC Civil Services (IAS, IPS, IFS, etc.)", "IAS", "IPS", "IFS"],
    "IAS": ["IAS", "UPSC Civil Services", "UPSC Civil Services (IAS, IPS, IFS, etc.)"],
    "IPS": ["IPS", "UPSC Civil Services", "UPSC Civil Services (IAS, IPS, IFS, etc.)"],
    "IFS": ["IFS", "UPSC Civil Services", "UPSC Civil Services (IAS, IPS, IFS, etc.)"],
    "Banking": ["Banking", "Banking (IBPS, SBI, RBI)", "IBPS PO", "SBI PO", "RBI Grade B"],
    "Banking (IBPS, SBI, RBI)": ["Banking", "Banking (IBPS, SBI, RBI)", "IBPS PO", "SBI PO", "RBI Grade B"],
    "IBPS PO": ["IBPS PO", "Banking", "Banking (IBPS, SBI, RBI)"],
    "SBI PO": ["SBI PO", "Banking", "Banking (IBPS, SBI, RBI)"],
    "RBI Grade B": ["RBI Grade B", "Banking", "Banking (IBPS, SBI, RBI)"],
    "SSC": ["SSC", "SSC CGL", "SSC CHSL"],
    "SSC CGL": ["SSC CGL", "SSC", "SSC CHSL"],
    "SSC CHSL": ["SSC CHSL", "SSC", "SSC CGL"],
    "Defence Services": ["Defence Services", "CDS", "NDA", "CAPF"],
    "CDS": ["CDS", "Defence Services"],
    "NDA": ["NDA", "Defence Services"],
    "CAPF": ["CAPF", "Defence Services"],
    "PSU Interviews": ["PSU Interviews", "Public Sector Undertakings"],
    "Public Sector Undertakings": ["Public Sector Undertakings", "PSU Interviews"],
    "Software Developer": ["Software Developer", "Software Development"],
    "Software Development": ["Software Developer", "Software Development"],
}


def expand_subject_aliases(subjects) -> List[str]:
    """Expand subject name(s) with canonical & compatible taxonomy aliases."""
    items = [subjects] if isinstance(subjects, str) else list(subjects or [])
    expanded: List[str] = []
    for s in items:
        s_clean = str(s or "").strip()
        if not s_clean or s_clean == "All Subjects":
            continue
        if s_clean not in expanded:
            expanded.append(s_clean)
        for alias in SUBJECT_ALIASES.get(s_clean, []):
            if alias not in expanded:
                expanded.append(alias)
    return expanded


def expand_field_aliases(field_name: str) -> List[str]:
    """Expand synonymous career field labels without cross-domain mixing."""
    f_clean = str(field_name or "").strip()
    if not f_clean or f_clean == "All Fields":
        return []
    aliases = list(FIELD_ALIASES.get(f_clean, [f_clean]))
    if f_clean not in aliases:
        aliases.insert(0, f_clean)
    return aliases
