"""
Initial Question Bank Population and Idempotent Seeding Script for Real MongoDB.
Covers all 18 standard computer science and software engineering subjects across
all 3 difficulty tiers (Beginner, Intermediate, Advanced) and diverse question types
(MCQ, Coding, Technical Interview, Conceptual, Scenario-Based, Output Prediction, Problem-Solving).
"""
import sys
import logging
from datetime import datetime, timezone
from typing import List, Dict, Any, Tuple

from config.settings import MONGODB_DATABASE, MONGODB_URI
from database.connection import get_mongo_client, get_database, check_connection
from database.collections import get_questions_collection, init_db_indexes
from database.taxonomy import (
    SUBJECTS,
    DIFFICULTY_LEVELS,
    QUESTION_TYPES,
    normalize_difficulty,
    normalize_question_type,
    get_category_for_field,
)
from database.multi_domain_seeds import MULTI_DOMAIN_SEED_QUESTIONS

SUBJECT_TO_DEFAULT_TECH_FIELD = {
    "Python": "Python Developer",
    "Java": "Java Developer",
    "HTML": "Web Developer",
    "CSS": "Web Developer",
    "JavaScript": "Web Developer",
    "Machine Learning": "AI/ML Engineer",
    "Artificial Intelligence": "AI/ML Engineer",
    "Data Science": "Data Scientist",
}

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

# ============================================================================
# COMPREHENSIVE CURATED REPOSITORY OF HIGH-QUALITY INTERVIEW QUESTIONS
# Spanning all 18 subjects, all 3 difficulty levels, and all 7 question types.
# ============================================================================

SEED_QUESTIONS: List[Dict[str, Any]] = [
    # ------------------------------------------------------------------------
    # 1. PYTHON
    # ------------------------------------------------------------------------
    {
        "question_id": "PY-BEG-001",
        "subject": "Python",
        "topic": "Variables and Data Types",
        "subtopic": "Mutability vs Immutability",
        "difficulty": "Beginner",
        "question_type": "Multiple Choice Questions (MCQ)",
        "target_role": "Software Engineer",
        "question": "Which of the following data types in Python is mutable?",
        "options": ["A) tuple", "B) str", "C) list", "D) frozenset"],
        "correct_answer": "C) list",
        "answer": "C) list",
        "explanation": "In Python, lists, dictionaries, and sets are mutable (their contents can be modified in place without altering object identity). Tuples, strings, integers, and frozensets are immutable.",
        "sample_code": "a = [1, 2, 3]\na.append(4)  # Modifies in place; id(a) remains constant",
        "expected_output": "[1, 2, 3, 4]",
        "tags": ["python", "mutability", "list", "tuple"],
        "marks": 1,
        "estimated_time": 2,
    },
    {
        "question_id": "PY-INT-001",
        "subject": "Python",
        "topic": "Generators and Iterators",
        "subtopic": "yield statement",
        "difficulty": "Intermediate",
        "question_type": "Coding Questions",
        "target_role": "Backend Developer",
        "question": "Write a generator function `fibonacci_stream()` that produces an infinite sequence of Fibonacci numbers using `yield`. Then show how to take the first N numbers.",
        "options": [],
        "correct_answer": "```python\ndef fibonacci_stream():\n    a, b = 0, 1\n    while True:\n        yield a\n        a, b = b, a + b\n\ndef get_first_n_fib(n):\n    gen = fibonacci_stream()\n    return [next(gen) for _ in range(n)]\n```",
        "answer": "```python\ndef fibonacci_stream():\n    a, b = 0, 1\n    while True:\n        yield a\n        a, b = b, a + b\n```",
        "explanation": "Generators yield values lazily on demand without allocating memory for the entire infinite stream. This operates in O(1) space complexity.",
        "sample_code": "def fibonacci_stream():\n    a, b = 0, 1\n    while True:\n        yield a\n        a, b = b, a + b\n\nimport itertools\nprint(list(itertools.islice(fibonacci_stream(), 6)))",
        "expected_output": "[0, 1, 1, 2, 3, 5]",
        "tags": ["python", "generators", "yield", "fibonacci", "lazy-evaluation"],
        "marks": 10,
        "estimated_time": 10,
    },
    {
        "question_id": "PY-ADV-001",
        "subject": "Python",
        "topic": "Memory Management and GIL",
        "subtopic": "CPython GIL mechanics",
        "difficulty": "Advanced",
        "question_type": "Technical Interview Questions",
        "target_role": "Software Engineer",
        "question": "Explain the Global Interpreter Lock (GIL) in CPython. How does it affect CPU-bound versus I/O-bound multi-threaded programs, and how do you achieve true CPU parallelism in Python?",
        "options": [],
        "correct_answer": "The GIL is a mutual exclusion lock used by CPython's memory manager to ensure only one native thread executes Python bytecode at any given moment, preventing race conditions on reference counts. For I/O-bound tasks (network, disk), threads release the GIL during syscalls, allowing concurrency. For CPU-bound tasks, the GIL prevents execution across multiple cores. True CPU parallelism is achieved via the `multiprocessing` module, C extensions that release the GIL, or alternative runtimes like PyPy-STM / nogil Python 3.13.",
        "answer": "The GIL ensures thread-safe memory management in CPython by permitting only one native thread to run bytecode at once.",
        "explanation": "CPython reference counting is not inherently thread-safe without atomic counters. Rather than paying atomic overhead on every reference increment, CPython uses the GIL. For CPU-bound workloads, using `concurrent.futures.ProcessPoolExecutor` bypasses the GIL by spawning separate OS processes with isolated address spaces.",
        "sample_code": "from concurrent.futures import ProcessPoolExecutor\n\ndef cpu_task(n):\n    return sum(i * i for i in range(n))\n\n# Bypasses GIL by using separate processes with independent Python interpreters",
        "expected_output": "Processes run concurrently on distinct CPU cores.",
        "tags": ["python", "gil", "multiprocessing", "concurrency", "memory"],
        "marks": 5,
        "estimated_time": 8,
    },

    # ------------------------------------------------------------------------
    # 2. JAVA
    # ------------------------------------------------------------------------
    {
        "question_id": "JAVA-BEG-001",
        "subject": "Java",
        "topic": "JVM, JRE, and JDK Architecture",
        "subtopic": "Platform Independence",
        "difficulty": "Beginner",
        "question_type": "Conceptual Questions",
        "target_role": "Software Engineer",
        "question": "Why is Java referred to as 'Write Once, Run Anywhere' (WORA), and what role does the JVM play?",
        "options": [],
        "correct_answer": "Java source code (.java) is compiled by `javac` into intermediate, platform-neutral bytecode (.class). The Java Virtual Machine (JVM) executes this bytecode by translating it into host-specific native machine instructions at runtime. Because JVM implementations exist for Windows, Linux, and macOS, compiled bytecode runs identically across platforms.",
        "answer": "Java compiles to platform-independent bytecode which is interpreted or JIT-compiled by platform-specific JVMs.",
        "explanation": "The JVM abstracts away hardware architecture and operating system system calls. The Just-In-Time (JIT) compiler compiles frequently executed bytecode ('hot spots') directly into native machine code for high performance.",
        "sample_code": "// Compile: javac App.java -> App.class\n// Execute: java App (runs on any platform with a JVM)",
        "expected_output": "Platform-neutral execution.",
        "tags": ["java", "jvm", "bytecode", "wora", "architecture"],
        "marks": 2,
        "estimated_time": 4,
    },
    {
        "question_id": "JAVA-INT-001",
        "subject": "Java",
        "topic": "Java Collections Framework",
        "subtopic": "HashMap Internal Working",
        "difficulty": "Intermediate",
        "question_type": "Technical Interview Questions",
        "target_role": "Backend Developer",
        "question": "How does `HashMap` work internally in Java 8+? What happens when a hash collision occurs, and when does a bucket transition to a Red-Black Tree?",
        "options": [],
        "correct_answer": "Java HashMap uses an array of Node buckets (`Node<K,V>[] table`). When `put(key, value)` is invoked, `hashCode()` is hashed to determine bucket index: `(n - 1) & hash`. If collisions occur, entries are stored in a linked list. In Java 8+, once a bucket reaches `TREEIFY_THRESHOLD = 8` entries and total table capacity is at least 64, the linked list transforms into a balanced Red-Black Tree (`TreeNode`), improving worst-case search time from O(N) to O(log N).",
        "answer": "HashMap hashes keys to bucket indices. Collisions use linked lists until length exceeds 8, where it converts to a Red-Black tree.",
        "explanation": "This treeification prevents Denial-of-Service attacks where adversarial input hashes deliberately collide into a single bucket to cause O(N) lookup degradation.",
        "sample_code": "Map<String, Integer> map = new HashMap<>();\nmap.put(\"alpha\", 1);\n// Bucket index = hash(key) & (capacity - 1)",
        "expected_output": "O(1) average lookup, O(log N) worst-case lookup.",
        "tags": ["java", "hashmap", "collections", "red-black-tree", "collision"],
        "marks": 5,
        "estimated_time": 6,
    },
    {
        "question_id": "JAVA-ADV-001",
        "subject": "Java",
        "topic": "Multithreading and Concurrency",
        "subtopic": "Deadlock and volatile keyword",
        "difficulty": "Advanced",
        "question_type": "Scenario-Based Questions",
        "target_role": "Backend Developer",
        "question": "You observe a thread-safety issue where one thread updates a flag but another worker thread never sees the updated value, running in an infinite loop. Explain why this happens in terms of the Java Memory Model (JMM) and how `volatile` resolves it.",
        "options": [],
        "correct_answer": "Under the Java Memory Model (JMM), each CPU core caches shared variables in local registers/L1/L2 cache. Without synchronization, writes to a variable by Thread A remain in its local CPU cache and are not flushed to main memory, while Thread B reads its stale cached copy. Marking the flag `volatile` enforces memory visibility: writes are immediately flushed to main RAM, and reads bypass local caches, establishing a 'happens-before' relationship.",
        "answer": "Threads cache variable values in CPU registers. The 'volatile' keyword forces reads and writes directly to/from main memory, guaranteeing visibility.",
        "explanation": "While `volatile` guarantees visibility and prevents instruction reordering, it does NOT guarantee atomicity for compound operations like `count++`. For atomicity, use `AtomicInteger` or `synchronized` blocks.",
        "sample_code": "private volatile boolean running = true;\n\npublic void stop() {\n    running = false; // Immediately visible to worker threads\n}",
        "expected_output": "Worker thread promptly terminates upon flag update.",
        "tags": ["java", "concurrency", "volatile", "jmm", "memory-visibility"],
        "marks": 5,
        "estimated_time": 7,
    },

    # ------------------------------------------------------------------------
    # 3. C PROGRAMMING
    # ------------------------------------------------------------------------
    {
        "question_id": "C-BEG-001",
        "subject": "C Programming",
        "topic": "Pointers and Pointer Arithmetic",
        "subtopic": "Dereference and Address-of Operators",
        "difficulty": "Beginner",
        "question_type": "Multiple Choice Questions (MCQ)",
        "target_role": "Software Engineer",
        "question": "Given `int x = 10; int *p = &x;`, what does `*p` evaluate to?",
        "options": ["A) The memory address of x", "B) 10", "C) The memory address of p", "D) Compilation error"],
        "correct_answer": "B) 10",
        "answer": "B) 10",
        "explanation": "`&x` retrieves the memory address of `x`. Pointer `p` stores this address. The dereference operator `*p` accesses the value stored at the address pointed to by `p`, which is 10.",
        "sample_code": "#include <stdio.h>\nint main() {\n    int x = 10;\n    int *p = &x;\n    printf(\"%d\", *p);\n    return 0;\n}",
        "expected_output": "10",
        "tags": ["c", "pointers", "dereferencing", "memory"],
        "marks": 1,
        "estimated_time": 2,
    },
    {
        "question_id": "C-INT-001",
        "subject": "C Programming",
        "topic": "Dynamic Memory Allocation (malloc, free, calloc, realloc)",
        "subtopic": "Memory Leaks and Dangling Pointers",
        "difficulty": "Intermediate",
        "question_type": "Output Prediction Questions",
        "target_role": "Software Engineer",
        "question": "What is the consequence of executing `free(ptr);` without setting `ptr = NULL;`, and what is the term for `ptr` afterwards?",
        "options": [],
        "correct_answer": "`ptr` becomes a **dangling pointer**. The memory block it pointed to has been deallocated back to the heap manager, but `ptr` still holds the now-invalid memory address. If the program subsequently attempts to dereference `ptr` (`*ptr = 5`), it triggers Undefined Behavior, which may corrupt memory or cause a segmentation fault.",
        "answer": "`ptr` becomes a dangling pointer pointing to freed memory, leading to undefined behavior or segmentation fault on access.",
        "explanation": "Calling `free(ptr)` marks the heap memory chunk as available for future allocations but does not alter the variable `ptr` itself. Setting `ptr = NULL` ensures subsequent invalid access crashes reliably with a null pointer dereference rather than silent memory corruption.",
        "sample_code": "int *ptr = (int *)malloc(sizeof(int));\n*ptr = 42;\nfree(ptr);\nptr = NULL; // Defends against dangling pointer use",
        "expected_output": "Safe memory handling.",
        "tags": ["c", "memory-management", "malloc", "free", "dangling-pointer"],
        "marks": 5,
        "estimated_time": 5,
    },
    {
        "question_id": "C-ADV-001",
        "subject": "C Programming",
        "topic": "Structures, Unions, and Bit Fields",
        "subtopic": "Structure Padding and Alignment",
        "difficulty": "Advanced",
        "question_type": "Technical Interview Questions",
        "target_role": "Software Engineer",
        "question": "Why does `sizeof(struct Example { char a; int b; char c; })` evaluate to 12 bytes on a 32/64-bit architecture rather than 6 bytes? How do you optimize its layout?",
        "options": [],
        "correct_answer": "CPUs read memory in word-aligned chunks (typically 4 or 8 bytes). To optimize access speed, the compiler inserts padding bytes so each member aligns to an address divisible by its natural size. `char a` (1 byte) is followed by 3 padding bytes to align `int b` (4 bytes). `char c` (1 byte) is followed by 3 padding bytes to align the total struct to a multiple of its largest member (4). Total = 1 + 3 + 4 + 1 + 3 = 12 bytes. Optimization: Reorder members by decreasing size (`int b; char a; char c;`) to reduce size to 8 bytes.",
        "answer": "Compiler structure padding aligns data on word boundaries for CPU efficiency. Ordering fields largest to smallest reduces padding.",
        "explanation": "Unaligned memory accesses either incur hardware penalties or are unsupported on certain RISC architectures. Reordering fields eliminates unnecessary interior padding.",
        "sample_code": "struct Optimized {\n    int b;    // 4 bytes\n    char a;  // 1 byte\n    char c;  // 1 byte\n    // 2 bytes padding at end -> total 8 bytes\n};",
        "expected_output": "sizeof(struct Optimized) == 8",
        "tags": ["c", "structs", "memory-alignment", "padding", "optimization"],
        "marks": 5,
        "estimated_time": 7,
    },

    # ------------------------------------------------------------------------
    # 4. C++
    # ------------------------------------------------------------------------
    {
        "question_id": "CPP-BEG-001",
        "subject": "C++",
        "topic": "Basics and Control Structures",
        "subtopic": "References vs Pointers",
        "difficulty": "Beginner",
        "question_type": "Conceptual Questions",
        "target_role": "Software Engineer",
        "question": "What are the primary differences between a Reference (`int &ref`) and a Pointer (`int *ptr`) in C++?",
        "options": [],
        "correct_answer": "1. References must be initialized upon declaration and cannot be null; pointers can be uninitialized or `nullptr`. 2. References cannot be reseated to refer to another object after initialization; pointers can point to different objects. 3. References have clean syntax without dereferencing (`ref = 5`), whereas pointers require `*ptr = 5`. 4. References share the address of the referent.",
        "answer": "References cannot be null, must be initialized at declaration, and cannot be reseated, unlike pointers.",
        "explanation": "In compiled machine code, references are typically implemented as constant pointers with syntactic sugar, but the compiler optimizes away storage when possible.",
        "sample_code": "int x = 10;\nint &ref = x; // ref is an alias for x\nref = 20;     // modifies x directly",
        "expected_output": "x becomes 20.",
        "tags": ["cpp", "references", "pointers", "fundamentals"],
        "marks": 2,
        "estimated_time": 4,
    },
    {
        "question_id": "CPP-INT-001",
        "subject": "C++",
        "topic": "Smart Pointers (unique_ptr, shared_ptr, weak_ptr)",
        "subtopic": "RAII and Ownership Semantics",
        "difficulty": "Intermediate",
        "question_type": "Technical Interview Questions",
        "target_role": "Software Engineer",
        "question": "Compare `std::unique_ptr` and `std::shared_ptr`. When should you use `std::weak_ptr` to avoid memory leaks?",
        "options": [],
        "correct_answer": "`std::unique_ptr` provides exclusive ownership: only one pointer owns the resource, and ownership cannot be copied, only moved (`std::move`). `std::shared_ptr` provides shared ownership via reference counting: the resource is freed when the count reaches zero. `std::weak_ptr` holds a non-owning observer reference to a `shared_ptr` managed object without incrementing the reference count, preventing cyclic dependency memory leaks (e.g., in doubly linked graphs or parent-child nodes).",
        "answer": "unique_ptr is exclusive ownership; shared_ptr uses reference counting. weak_ptr breaks circular reference memory leaks.",
        "explanation": "If Object A holds a `shared_ptr` to B, and B holds a `shared_ptr` to A, their reference counts never reach 0 and both leak. Replacing one link with `weak_ptr` resolves this cycle.",
        "sample_code": "std::unique_ptr<int> u = std::make_unique<int>(42);\n// std::unique_ptr<int> u2 = u; // Compile error! Cannot copy unique_ptr",
        "expected_output": "Deterministic deallocation via RAII.",
        "tags": ["cpp", "smart-pointers", "raii", "weak_ptr", "memory-management"],
        "marks": 5,
        "estimated_time": 6,
    },
    {
        "question_id": "CPP-ADV-001",
        "subject": "C++",
        "topic": "Move Semantics and Rvalue References",
        "subtopic": "std::move and Perfect Forwarding",
        "difficulty": "Advanced",
        "question_type": "Coding Questions",
        "target_role": "Software Engineer",
        "question": "Explain Move Semantics in C++11. Implement a minimal class `Buffer` with a move constructor that transfers ownership of a dynamically allocated heap array without deep copying.",
        "options": [],
        "correct_answer": "```cpp\n#include <utility>\n#include <cstddef>\n\nclass Buffer {\nprivate:\n    int* data;\n    size_t size;\npublic:\n    Buffer(size_t s) : size(s), data(new int[s]) {}\n    ~Buffer() { delete[] data; }\n\n    // Move Constructor (steals pointer, leaves source in valid empty state)\n    Buffer(Buffer&& other) noexcept : data(other.data), size(other.size) {\n        other.data = nullptr;\n        other.size = 0;\n    }\n\n    // Disable copy for simplicity\n    Buffer(const Buffer&) = delete;\n    Buffer& operator=(const Buffer&) = delete;\n};\n```",
        "answer": "Move semantics transfer ownership of heap resources from temporary rvalues to lvalues in O(1) time by copying pointers and nullifying source pointers.",
        "explanation": "Before C++11, returning or passing objects by value forced expensive O(N) deep memory copies. Move constructors take an rvalue reference (`T&&`), transfer the pointer in O(1) time, and nullify the original object pointer so its destructor does not deallocate the transferred memory.",
        "sample_code": "Buffer b1(1000000);\nBuffer b2(std::move(b1)); // O(1) pointer transfer",
        "expected_output": "Zero allocation, instant pointer swap.",
        "tags": ["cpp", "move-semantics", "rvalue-references", "raii", "rule-of-five"],
        "marks": 10,
        "estimated_time": 12,
    },

    # ------------------------------------------------------------------------
    # 5. DATA STRUCTURES AND ALGORITHMS
    # ------------------------------------------------------------------------
    {
        "question_id": "DSA-BEG-001",
        "subject": "Data Structures and Algorithms",
        "topic": "Arrays and Strings",
        "subtopic": "Two Pointers",
        "difficulty": "Beginner",
        "question_type": "Multiple Choice Questions (MCQ)",
        "target_role": "Software Engineer",
        "question": "What is the time complexity of searching for an element in an unsorted array of size N versus a sorted array using Binary Search?",
        "options": [
            "A) O(1) unsorted, O(N) sorted",
            "B) O(N) unsorted, O(log N) sorted",
            "C) O(log N) unsorted, O(N) sorted",
            "D) O(N) unsorted, O(N log N) sorted"
        ],
        "correct_answer": "B) O(N) unsorted, O(log N) sorted",
        "answer": "B) O(N) unsorted, O(log N) sorted",
        "explanation": "An unsorted array requires scanning elements one by one (Linear Search, O(N)). A sorted array allows Binary Search which halves the search space at each comparison step, achieving O(log N) logarithmic time.",
        "sample_code": "def binary_search(arr, target):\n    left, right = 0, len(arr) - 1\n    while left <= right:\n        mid = (left + right) // 2\n        if arr[mid] == target: return mid\n        elif arr[mid] < target: left = mid + 1\n        else: right = mid - 1\n    return -1",
        "expected_output": "Returns index in O(log N) time.",
        "tags": ["dsa", "arrays", "binary-search", "time-complexity"],
        "marks": 1,
        "estimated_time": 2,
    },
    {
        "question_id": "DSA-INT-001",
        "subject": "Data Structures and Algorithms",
        "topic": "Linked Lists (Singly, Doubly, Circular)",
        "subtopic": "Cycle Detection",
        "difficulty": "Intermediate",
        "question_type": "Problem-Solving Questions",
        "target_role": "Software Engineer",
        "question": "Given the head of a linked list, how do you determine if the list contains a cycle without modifying the nodes or using extra memory? State time and space complexity.",
        "options": [],
        "correct_answer": "Use Floyd's Cycle-Finding Algorithm (Fast & Slow Pointers). Initialize `slow = head` and `fast = head`. In each step, advance `slow` by 1 node and `fast` by 2 nodes. If `fast` or `fast.next` reaches `None`, the list is acyclic. If `slow == fast`, a cycle exists. Time Complexity: O(N), Space Complexity: O(1).",
        "answer": "Use Floyd's Tortoise and Hare algorithm with slow and fast pointers. If they meet, a cycle exists. O(N) time, O(1) space.",
        "explanation": "If a cycle of length C exists, once slow enters the cycle, fast closes the gap between them by 1 node in each iteration, guaranteeing they collide in at most C steps.",
        "sample_code": "def hasCycle(head):\n    slow = fast = head\n    while fast and fast.next:\n        slow = slow.next\n        fast = fast.next.next\n        if slow == fast:\n            return True\n    return False",
        "expected_output": "True if cycle exists, False otherwise.",
        "tags": ["dsa", "linked-list", "two-pointers", "floyd-cycle", "time-complexity"],
        "marks": 5,
        "estimated_time": 7,
    },
    {
        "question_id": "DSA-ADV-001",
        "subject": "Data Structures and Algorithms",
        "topic": "Dynamic Programming (0/1 Knapsack, LCS, LIS)",
        "subtopic": "State Optimization",
        "difficulty": "Advanced",
        "question_type": "Coding Questions",
        "target_role": "Software Engineer",
        "question": "Solve the 0/1 Knapsack problem: Given weights `wt`, values `val`, and maximum capacity `W`, write an optimized function returning the maximum total value. Optimize space complexity from O(N * W) to O(W).",
        "options": [],
        "correct_answer": "```python\ndef knapsack_01(W, wt, val, n):\n    # 1D DP array of size W + 1\n    dp = [0] * (W + 1)\n    for i in range(n):\n        # Traverse backwards to prevent using the same item multiple times\n        for w in range(W, wt[i] - 1, -1):\n            dp[w] = max(dp[w], val[i] + dp[w - wt[i]])\n    return dp[W]\n```",
        "answer": "Using a 1D DP array traversed backwards from capacity W to wt[i] achieves O(N * W) time and O(W) space.",
        "explanation": "Traversing the 1D capacity array backwards ensures that `dp[w - wt[i]]` represents the state from the previous item `i-1`, accurately modeling the 0/1 constraint where each item is selected at most once.",
        "sample_code": "wt = [1, 3, 4, 5]\nval = [1, 4, 5, 7]\nW = 7\n# Output is 9 (items 3 and 4: wt 3+4=7, val 4+5=9)",
        "expected_output": "9",
        "tags": ["dsa", "dynamic-programming", "knapsack", "space-optimization"],
        "marks": 10,
        "estimated_time": 15,
    },

    # ------------------------------------------------------------------------
    # 6. DATABASE MANAGEMENT SYSTEM
    # ------------------------------------------------------------------------
    {
        "question_id": "DBMS-BEG-001",
        "subject": "Database Management System",
        "topic": "Transactions and ACID Properties",
        "subtopic": "Atomicity",
        "difficulty": "Beginner",
        "question_type": "Multiple Choice Questions (MCQ)",
        "target_role": "Backend Developer",
        "question": "Which ACID property guarantees that all database operations in a transaction succeed together or are entirely rolled back upon failure?",
        "options": ["A) Consistency", "B) Isolation", "C) Atomicity", "D) Durability"],
        "correct_answer": "C) Atomicity",
        "answer": "C) Atomicity",
        "explanation": "Atomicity ensures an 'all-or-nothing' execution. If any operation within a transaction fails, all previous writes are rolled back to preserve database state.",
        "sample_code": "BEGIN TRANSACTION;\nUPDATE accounts SET bal = bal - 100 WHERE id = 1;\nUPDATE accounts SET bal = bal + 100 WHERE id = 2;\nCOMMIT; -- If either fails, ROLLBACK executes",
        "expected_output": "Consistent balance across accounts.",
        "tags": ["dbms", "acid", "atomicity", "transactions"],
        "marks": 1,
        "estimated_time": 2,
    },
    {
        "question_id": "DBMS-INT-001",
        "subject": "Database Management System",
        "topic": "Functional Dependencies and Normalization (1NF, 2NF, 3NF, BCNF)",
        "subtopic": "3NF vs BCNF",
        "difficulty": "Intermediate",
        "question_type": "Conceptual Questions",
        "target_role": "Backend Developer",
        "question": "What is the difference between Third Normal Form (3NF) and Boyce-Codd Normal Form (BCNF)? Provide an example where a relation is in 3NF but not in BCNF.",
        "options": [],
        "correct_answer": "In 3NF, for every functional dependency `X -> Y`, either X is a superkey OR Y is a prime attribute (part of a candidate key). BCNF is stricter: for every non-trivial functional dependency `X -> Y`, X MUST be a superkey. An anomaly occurs in 3NF when multiple overlapping candidate keys exist. Example: Relation R(Student, Subject, Teacher) with keys (Student, Subject) and (Student, Teacher). If `Teacher -> Subject`, Teacher is not a superkey, but Subject is prime, so R is in 3NF but violates BCNF.",
        "answer": "3NF permits Y to be a prime attribute if X is not a superkey; BCNF strictly requires X to be a superkey for all non-trivial dependencies.",
        "explanation": "BCNF eliminates all redundancy based on functional dependencies, but decomposing into BCNF may sometimes sacrifice dependency preservation.",
        "sample_code": "-- Decomposing R(Student, Teacher, Subject) into:\n-- R1(Teacher, Subject) and R2(Student, Teacher)",
        "expected_output": "BCNF normalized schema.",
        "tags": ["dbms", "normalization", "3nf", "bcnf", "relational-design"],
        "marks": 5,
        "estimated_time": 6,
    },
    {
        "question_id": "DBMS-ADV-001",
        "subject": "Database Management System",
        "topic": "Indexing, B-Trees, and B+ Trees",
        "subtopic": "B+ Tree Fanout and Disk I/O",
        "difficulty": "Advanced",
        "question_type": "Technical Interview Questions",
        "target_role": "Backend Developer",
        "question": "Why do relational database storage engines (like MySQL InnoDB and PostgreSQL) use B+ Trees rather than standard Binary Search Trees or Hash Indexes for table indexes?",
        "options": [],
        "correct_answer": "1. **High Fanout & Disk I/O**: B+ Trees have a high branching factor (100-1000 keys per node/page), keeping tree height shallow (3-4 levels for millions of rows), minimizing expensive disk seeks. BSTs have height O(log2 N), requiring dozens of disk seeks. 2. **Sequential Range Queries**: In B+ Trees, data pointers reside exclusively in leaf nodes linked horizontally via a doubly linked list, enabling fast O(1) sequential scans for `BETWEEN`, `<`, `>`. Hash indexes only support O(1) point lookups (`=`) and cannot do range scans.",
        "answer": "B+ Trees have high fanout minimizing disk I/O depth, and linked leaf nodes allow efficient range queries unlike Hash indexes.",
        "explanation": "One disk I/O fetch retrieves an entire 16KB page containing hundreds of sorted keys. High fanout ensures the root and internal nodes remain cached in RAM buffer pools.",
        "sample_code": "-- Range query leveraging B+ Tree linked leaf traversal:\nSELECT * FROM orders WHERE order_date BETWEEN '2026-01-01' AND '2026-01-31';",
        "expected_output": "Fast index range scan.",
        "tags": ["dbms", "indexing", "b-plus-tree", "disk-io", "performance"],
        "marks": 5,
        "estimated_time": 8,
    },

    # ------------------------------------------------------------------------
    # 7. SQL
    # ------------------------------------------------------------------------
    {
        "question_id": "SQL-BEG-001",
        "subject": "SQL",
        "topic": "Aggregate Functions and GROUP BY / HAVING",
        "subtopic": "HAVING vs WHERE",
        "difficulty": "Beginner",
        "question_type": "Multiple Choice Questions (MCQ)",
        "target_role": "Data Analyst",
        "question": "What is the key difference between the `WHERE` clause and the `HAVING` clause in SQL?",
        "options": [
            "A) WHERE filters aggregated rows, HAVING filters raw individual rows",
            "B) WHERE filters raw rows before aggregation, HAVING filters grouped rows after aggregation",
            "C) WHERE can only be used with SELECT, HAVING with UPDATE",
            "D) There is no difference"
        ],
        "correct_answer": "B) WHERE filters raw rows before aggregation, HAVING filters grouped rows after aggregation",
        "answer": "B) WHERE filters raw rows before aggregation, HAVING filters grouped rows after aggregation",
        "explanation": "`WHERE` operates on individual rows before any `GROUP BY` aggregation occurs. `HAVING` filters group summaries created by aggregate functions (e.g. `HAVING COUNT(*) > 5`).",
        "sample_code": "SELECT department, COUNT(*) AS emp_count\nFROM employees\nWHERE salary > 50000\nGROUP BY department\nHAVING COUNT(*) >= 5;",
        "expected_output": "Departments with at least 5 qualifying employees.",
        "tags": ["sql", "having", "where", "group-by", "aggregation"],
        "marks": 1,
        "estimated_time": 2,
    },
    {
        "question_id": "SQL-INT-001",
        "subject": "SQL",
        "topic": "Window Functions (ROW_NUMBER, RANK, DENSE_RANK, NTILE)",
        "subtopic": "DENSE_RANK vs RANK",
        "difficulty": "Intermediate",
        "question_type": "Coding Questions",
        "target_role": "Data Analyst",
        "question": "Write an SQL query to find the N-th highest salary from an `Employee` table (columns: `id`, `name`, `salary`) using window functions.",
        "options": [],
        "correct_answer": "```sql\nWITH RankedSalaries AS (\n    SELECT id, name, salary,\n           DENSE_RANK() OVER (ORDER BY salary DESC) as rnk\n    FROM Employee\n)\nSELECT salary\nFROM RankedSalaries\nWHERE rnk = 2 -- Or replace 2 with N\nLIMIT 1;\n```",
        "answer": "Using DENSE_RANK() over salary DESC handles salary ties cleanly without skipping rank values.",
        "explanation": "`DENSE_RANK()` assigns the same rank to identical salaries without gaps in the ranking sequence (e.g., 1, 2, 2, 3), ensuring that the N-th distinct salary is retrieved accurately.",
        "sample_code": "WITH Ranked AS (\n    SELECT salary, DENSE_RANK() OVER (ORDER BY salary DESC) AS rnk FROM Employee\n)\nSELECT DISTINCT salary FROM Ranked WHERE rnk = 2;",
        "expected_output": "The exact second highest salary value.",
        "tags": ["sql", "window-functions", "dense_rank", "ranking", "cte"],
        "marks": 5,
        "estimated_time": 5,
    },
    {
        "question_id": "SQL-ADV-001",
        "subject": "SQL",
        "topic": "Common Table Expressions (CTEs) and Recursive CTEs",
        "subtopic": "Recursive CTEs for Hierarchies",
        "difficulty": "Advanced",
        "question_type": "Technical Interview Questions",
        "target_role": "Backend Developer",
        "question": "You have an employee hierarchy table `employees(emp_id, name, manager_id)`. Write a Recursive CTE to traverse and return the entire reporting tree under a specific executive.",
        "options": [],
        "correct_answer": "```sql\nWITH RECURSIVE OrgChart AS (\n    -- Anchor member: Start with top executive\n    SELECT emp_id, name, manager_id, 1 as level\n    FROM employees\n    WHERE manager_id IS NULL\n    \n    UNION ALL\n    \n    -- Recursive member: Join subordinates to previous level\n    SELECT e.emp_id, e.name, e.manager_id, o.level + 1\n    FROM employees e\n    INNER JOIN OrgChart o ON e.manager_id = o.emp_id\n)\nSELECT * FROM OrgChart ORDER BY level, emp_id;\n```",
        "answer": "A recursive CTE uses an anchor member followed by UNION ALL and a recursive join step until no further descendants exist.",
        "explanation": "Recursive CTEs iteratively evaluate the recursive member against the working set until an empty set is produced, ideal for organizational hierarchies, bill-of-materials, and graph pathfinding.",
        "sample_code": "WITH RECURSIVE PathCTE AS (...) SELECT * FROM PathCTE;",
        "expected_output": "Multi-level organizational hierarchy.",
        "tags": ["sql", "recursive-cte", "hierarchical-query", "org-chart"],
        "marks": 5,
        "estimated_time": 8,
    },

    # ------------------------------------------------------------------------
    # 8. OPERATING SYSTEM
    # ------------------------------------------------------------------------
    {
        "question_id": "OS-BEG-001",
        "subject": "Operating System",
        "topic": "Process Management and PCB",
        "subtopic": "Process vs Thread",
        "difficulty": "Beginner",
        "question_type": "Conceptual Questions",
        "target_role": "Software Engineer",
        "question": "What is the primary architectural difference between a Process and a Thread?",
        "options": [],
        "correct_answer": "A process is an isolated instance of an executing program with its own private virtual address space, file descriptors, and PCB. A thread is a lightweight execution unit within a process that shares the parent process's memory space (code, data, heap), but retains its own private call stack and register state.",
        "answer": "A process has independent memory space; threads within a process share the same heap, data, and code segments.",
        "explanation": "Context switching between processes incurs higher overhead due to virtual memory page table swaps. Thread context switching is faster but requires explicit synchronization to prevent race conditions on shared memory.",
        "sample_code": "// Linux fork() creates a new process with copy-on-write memory\n// pthread_create() creates a new thread in the same address space",
        "expected_output": "Process isolation vs thread shared memory.",
        "tags": ["os", "process", "thread", "concurrency", "pcb"],
        "marks": 2,
        "estimated_time": 4,
    },
    {
        "question_id": "OS-INT-001",
        "subject": "Operating System",
        "topic": "Deadlocks (Coffman Conditions, Prevention, Avoidance, Detection)",
        "subtopic": "Coffman 4 Conditions",
        "difficulty": "Intermediate",
        "question_type": "Technical Interview Questions",
        "target_role": "Software Engineer",
        "question": "Name the four Coffman conditions necessary for a Deadlock to occur. How can an operating system break the 'Circular Wait' condition?",
        "options": [],
        "correct_answer": "Four Coffman Conditions: 1. Mutual Exclusion (non-shareable resources). 2. Hold and Wait (processes holding resources while requesting others). 3. No Preemption (resources cannot be forcibly confiscated). 4. Circular Wait (a closed chain of processes each waiting for a resource held by the next). Breaking Circular Wait: Impose a global total ordering on all resources (e.g. index 1 to N) and enforce that all processes must request resources in strictly ascending numerical order.",
        "answer": "Conditions: Mutual Exclusion, Hold and Wait, No Preemption, Circular Wait. Circular Wait is prevented by imposing strict resource acquisition ordering.",
        "explanation": "If resources are always acquired in strictly increasing ID order, a cycle in the Resource Allocation Graph is mathematically impossible.",
        "sample_code": "// Thread 1 and Thread 2 both lock Mutex A before Mutex B -> Deadlock impossible",
        "expected_output": "Deadlock-free concurrent execution.",
        "tags": ["os", "deadlock", "coffman-conditions", "concurrency", "resource-ordering"],
        "marks": 5,
        "estimated_time": 6,
    },
    {
        "question_id": "OS-ADV-001",
        "subject": "Operating System",
        "topic": "Paging, Segmentation, and Virtual Memory",
        "subtopic": "Thrashing and Working Set",
        "difficulty": "Advanced",
        "question_type": "Scenario-Based Questions",
        "target_role": "Software Engineer",
        "question": "A server experiences a sudden drop in CPU utilization to 5% while disk I/O utilization spikes to 100%. Explain what Thrashing is, why it occurs, and how the OS scheduler resolves it.",
        "options": [],
        "correct_answer": "The server is experiencing **Thrashing**. Thrashing occurs when the sum of working set sizes across active processes exceeds available physical RAM. The OS spends virtually all its CPU time swapping memory pages in and out of disk swap rather than executing user instructions. When page faults soar, the scheduler misinterprets low CPU usage as lack of work and attempts to increase multiprogramming, worsening the crisis. Resolution: The OS must decrease the degree of multiprogramming by suspending active processes and swapping out their entire working sets until remaining processes have sufficient physical RAM frames.",
        "answer": "Thrashing is continuous page-fault swapping caused by overcommitted RAM. The OS must suspend processes to reduce the degree of multiprogramming.",
        "explanation": "Denning's Working Set Model defines the set of pages referenced by a process in the recent time window. If total working set frames > total physical RAM, page replacement fails catastrophically.",
        "sample_code": "# Linux oom-killer terminates rogue memory consumers when thrashing leads to OOM",
        "expected_output": "System stabilization.",
        "tags": ["os", "virtual-memory", "paging", "thrashing", "page-fault", "scheduler"],
        "marks": 5,
        "estimated_time": 8,
    },

    # ------------------------------------------------------------------------
    # 9. COMPUTER NETWORKS
    # ------------------------------------------------------------------------
    {
        "question_id": "CN-BEG-001",
        "subject": "Computer Networks",
        "topic": "Transport Layer Protocols (TCP Handshake, UDP, Flow & Congestion Control)",
        "subtopic": "TCP vs UDP",
        "difficulty": "Beginner",
        "question_type": "Multiple Choice Questions (MCQ)",
        "target_role": "Software Engineer",
        "question": "Which of the following characteristics accurately describes UDP compared to TCP?",
        "options": [
            "A) Connection-oriented with guaranteed packet delivery",
            "B) Connectionless with lower latency and no retransmission overhead",
            "C) Enforces sliding window flow control",
            "D) Utilizes a 3-way handshake before transmission"
        ],
        "correct_answer": "B) Connectionless with lower latency and no retransmission overhead",
        "answer": "B) Connectionless with lower latency and no retransmission overhead",
        "explanation": "UDP (User Datagram Protocol) is a lightweight, connectionless transport protocol without handshakes, acknowledgments, or retransmissions, making it ideal for real-time video streaming, VoIP, and gaming.",
        "sample_code": "import socket\ns = socket.socket(socket.AF_INET, socket.SOCK_DGRAM) # UDP socket",
        "expected_output": "Unacknowledged datagram transmission.",
        "tags": ["networks", "tcp", "udp", "transport-layer"],
        "marks": 1,
        "estimated_time": 2,
    },
    {
        "question_id": "CN-INT-001",
        "subject": "Computer Networks",
        "topic": "Transport Layer Protocols (TCP Handshake, UDP, Flow & Congestion Control)",
        "subtopic": "TCP 3-Way Handshake",
        "difficulty": "Intermediate",
        "question_type": "Technical Interview Questions",
        "target_role": "Software Engineer",
        "question": "Describe step-by-step how the TCP 3-Way Handshake establishes a reliable connection. What packets and sequence numbers are exchanged?",
        "options": [],
        "correct_answer": "1. **SYN (Synchronize)**: Client sends a TCP packet with SYN flag set and an Initial Sequence Number `ISN_C` (e.g., `seq = x`). Client enters `SYN_SENT` state. 2. **SYN-ACK**: Server receives SYN, allocates buffers, and replies with SYN and ACK flags set, `seq = y` (`ISN_S`), and acknowledgment number `ack = x + 1`. Server enters `SYN_RCVD` state. 3. **ACK**: Client replies with ACK flag set, `seq = x + 1`, and `ack = y + 1`. Client and Server both enter `ESTABLISHED` state.",
        "answer": "Client sends SYN(seq=x); Server replies with SYN-ACK(seq=y, ack=x+1); Client replies with ACK(ack=y+1). Both enter ESTABLISHED state.",
        "explanation": "The 3-way exchange verifies bidirectional communication capability (both parties can send and receive) and synchronizes starting sequence numbers for reliable in-order byte stream delivery.",
        "sample_code": "# Wireshark packet filter:\ntcp.flags.syn == 1 or tcp.flags.ack == 1",
        "expected_output": "Connection established.",
        "tags": ["networks", "tcp", "handshake", "transport-layer", "syn-ack"],
        "marks": 5,
        "estimated_time": 6,
    },
    {
        "question_id": "CN-ADV-001",
        "subject": "Computer Networks",
        "topic": "Application Layer Protocols (HTTP/HTTPS, DNS, FTP, SMTP, DHCP)",
        "subtopic": "HTTPS and TLS 1.3 Handshake",
        "difficulty": "Advanced",
        "question_type": "Scenario-Based Questions",
        "target_role": "Backend Developer",
        "question": "What happens under the hood when a user types `https://example.com` into a web browser? Trace the path from DNS resolution to TLS 1.3 handshake and HTTP response.",
        "options": [],
        "correct_answer": "1. **DNS Lookup**: Browser checks local DNS cache, hosts file, recursive resolver, root nameserver, TLD (.com) server, and authoritative nameserver for `example.com` to resolve IP. 2. **TCP Connection**: 3-Way handshake (SYN, SYN-ACK, ACK) establishes TCP socket on port 443. 3. **TLS 1.3 Handshake**: Client sends `ClientHello` with supported ciphers and Diffie-Hellman key share. Server replies with `ServerHello` (its key share), encrypted certificate, and finish message (1-RTT). Session keys are derived via ECDHE. 4. **HTTP Request/Response**: Browser sends HTTP GET request encrypted with symmetric session key; server processes and responds with HTML.",
        "answer": "DNS translates domain to IP; TCP 3-way handshake opens port 443; TLS 1.3 negotiates symmetric session keys via ECDHE; encrypted HTTP GET is exchanged.",
        "explanation": "TLS 1.3 reduces the handshake to 1 round-trip time (1-RTT) and supports 0-RTT resumption, vastly outperforming legacy TLS 1.2's 2-RTT handshake.",
        "sample_code": "curl -v https://example.com # Inspect TLS handshake negotiation",
        "expected_output": "Full application page render.",
        "tags": ["networks", "https", "tls", "dns", "http", "system-design"],
        "marks": 5,
        "estimated_time": 9,
    },

    # ------------------------------------------------------------------------
    # 10. OBJECT-ORIENTED PROGRAMMING
    # ------------------------------------------------------------------------
    {
        "question_id": "OOP-BEG-001",
        "subject": "Object-Oriented Programming",
        "topic": "Core Concepts (Classes, Objects, State, Behavior)",
        "subtopic": "Four Pillars",
        "difficulty": "Beginner",
        "question_type": "Multiple Choice Questions (MCQ)",
        "target_role": "Software Engineer",
        "question": "Which OOP principle focuses on bundling data with methods operating on that data and restricting direct external modification?",
        "options": ["A) Polymorphism", "B) Encapsulation", "C) Inheritance", "D) Abstraction"],
        "correct_answer": "B) Encapsulation",
        "answer": "B) Encapsulation",
        "explanation": "Encapsulation bundles state variables and behavior into classes and enforces data hiding through access control modifiers (private/protected).",
        "sample_code": "class BankAccount {\nprivate:\n    double balance;\npublic:\n    void deposit(double amt) { if(amt > 0) balance += amt; }\n};",
        "expected_output": "Protected internal state.",
        "tags": ["oop", "encapsulation", "data-hiding", "classes"],
        "marks": 1,
        "estimated_time": 2,
    },
    {
        "question_id": "OOP-INT-001",
        "subject": "Object-Oriented Programming",
        "topic": "SOLID Design Principles",
        "subtopic": "Single Responsibility & Open/Closed",
        "difficulty": "Intermediate",
        "question_type": "Conceptual Questions",
        "target_role": "Software Engineer",
        "question": "Explain the Open/Closed Principle (OCP) in SOLID. Provide a code example showing how to refactor a class that violates OCP.",
        "options": [],
        "correct_answer": "The Open/Closed Principle states: 'Software entities should be open for extension, but closed for modification.' Refactor by using polymorphism or strategy interfaces instead of `switch/if-else` type inspections.\n\nViolation:\n```python\nclass AreaCalculator:\n    def calculate(self, shape):\n        if shape.type == 'circle': return 3.14 * shape.r ** 2\n        elif shape.type == 'square': return shape.w ** 2\n```\n\nAdhering to OCP:\n```python\nfrom abc import ABC, abstractmethod\n\nclass Shape(ABC):\n    @abstractmethod\n    def area(self) -> float: pass\n\nclass Circle(Shape):\n    def __init__(self, r): self.r = r\n    def area(self): return 3.14 * self.r ** 2\n\nclass Square(Shape):\n    def __init__(self, w): self.w = w\n    def area(self): return self.w ** 2\n# Adding a new shape (e.g. Triangle) requires NO edits to existing classes!\n```",
        "answer": "Classes should be open for extension without modifying existing tested code, achieved through abstract base classes or interfaces.",
        "explanation": "Adhering to OCP prevents regression bugs in production code when introducing new product features.",
        "sample_code": "shapes = [Circle(5), Square(4)]\ntotal_area = sum(s.area() for s in shapes)",
        "expected_output": "Extensible modular architecture.",
        "tags": ["oop", "solid", "open-closed", "design-principles"],
        "marks": 5,
        "estimated_time": 6,
    },
    {
        "question_id": "OOP-ADV-001",
        "subject": "Object-Oriented Programming",
        "topic": "Creational Design Patterns (Singleton, Factory, Builder)",
        "subtopic": "Thread-safe Singleton",
        "difficulty": "Advanced",
        "question_type": "Coding Questions",
        "target_role": "Backend Developer",
        "question": "Implement a thread-safe Singleton pattern using Double-Checked Locking. Explain why double-checked locking is necessary.",
        "options": [],
        "correct_answer": "```python\nimport threading\n\nclass DatabaseConnectionPool:\n    _instance = None\n    _lock = threading.Lock()\n\n    def __new__(cls, *args, **kwargs):\n        if cls._instance is None:  # First check (skips lock if initialized)\n            with cls._lock:        # Acquire synchronization lock\n                if cls._instance is None:  # Second check (prevents race condition)\n                    cls._instance = super().__new__(cls)\n        return cls._instance\n```",
        "answer": "Double-checked locking ensures synchronization overhead is only incurred upon initial instance creation, keeping subsequent lookups lock-free.",
        "explanation": "If only a single lock check inside the lock were used, every call would incur lock contention. If only the outer check were used, two threads entering concurrently could both instantiate the singleton. Double checking guarantees thread-safety and high performance.",
        "sample_code": "p1 = DatabaseConnectionPool()\np2 = DatabaseConnectionPool()\nassert p1 is p2  # True",
        "expected_output": "Single unique instance across all threads.",
        "tags": ["oop", "design-patterns", "singleton", "concurrency", "multithreading"],
        "marks": 10,
        "estimated_time": 10,
    },

    # ------------------------------------------------------------------------
    # 11. MACHINE LEARNING
    # ------------------------------------------------------------------------
    {
        "question_id": "ML-BEG-001",
        "subject": "Machine Learning",
        "topic": "Supervised vs Unsupervised vs Reinforcement Learning",
        "subtopic": "Core Paradigms",
        "difficulty": "Beginner",
        "question_type": "Multiple Choice Questions (MCQ)",
        "target_role": "Machine Learning Engineer",
        "question": "Which of the following machine learning tasks is an example of Unsupervised Learning?",
        "options": [
            "A) Predicting house prices from square footage",
            "B) Classifying customer emails as Spam or Not Spam",
            "C) Grouping website visitors into clusters based on purchasing behavior",
            "D) Training a self-driving car using reward signals"
        ],
        "correct_answer": "C) Grouping website visitors into clusters based on purchasing behavior",
        "answer": "C) Grouping website visitors into clusters based on purchasing behavior",
        "explanation": "Unsupervised learning discovers intrinsic patterns, groupings, or distributions in unlabeled data without target ground truth labels (e.g. K-Means clustering, PCA).",
        "sample_code": "from sklearn.cluster import KMeans\nkmeans = KMeans(n_clusters=3).fit(customer_features)",
        "expected_output": "Cluster labels assigned without ground truth.",
        "tags": ["ml", "unsupervised-learning", "clustering", "kmeans"],
        "marks": 1,
        "estimated_time": 2,
    },
    {
        "question_id": "ML-INT-001",
        "subject": "Machine Learning",
        "topic": "Model Evaluation Metrics (Accuracy, Precision, Recall, F1, ROC-AUC)",
        "subtopic": "Precision vs Recall Tradeoff",
        "difficulty": "Intermediate",
        "question_type": "Technical Interview Questions",
        "target_role": "Data Scientist",
        "question": "Why is Accuracy a misleading metric for imbalanced datasets (e.g. 99% negative class)? Define Precision and Recall and explain which to prioritize for Fraud Detection.",
        "options": [],
        "correct_answer": "In imbalanced datasets (e.g. 99% non-fraud, 1% fraud), a naive model predicting 'Non-Fraud' for every instance achieves 99% accuracy while detecting 0 fraud cases. **Precision** = `TP / (TP + FP)` (of all predicted positive, how many were correct). **Recall** = `TP / (TP + FN)` (of all actual positives, how many did the model detect). In **Fraud Detection**, Recall is prioritized because missing a fraudulent transaction (False Negative) carries heavy financial loss, while reviewing a False Positive is acceptable.",
        "answer": "Accuracy fails because predicting the majority class yields high scores. Recall (TP/(TP+FN)) is prioritized in fraud detection to avoid missing true fraud cases.",
        "explanation": "The F1-score provides the harmonic mean of Precision and Recall (`2 * (P * R) / (P + R)`), balancing both metrics under class imbalance.",
        "sample_code": "from sklearn.metrics import classification_report\nprint(classification_report(y_true, y_pred))",
        "expected_output": "Precision, Recall, and F1 per class.",
        "tags": ["ml", "evaluation-metrics", "precision", "recall", "class-imbalance"],
        "marks": 5,
        "estimated_time": 6,
    },
    {
        "question_id": "ML-ADV-001",
        "subject": "Machine Learning",
        "topic": "Decision Trees, CART, and Pruning",
        "subtopic": "Gini Impurity and CART Pruning",
        "difficulty": "Advanced",
        "question_type": "Technical Interview Questions",
        "target_role": "Machine Learning Engineer",
        "question": "How does the CART algorithm decide the best feature split for a Decision Tree node using Gini Impurity? How does Cost-Complexity Pruning (ccp_alpha) prevent overfitting?",
        "options": [],
        "correct_answer": "For each feature and candidate threshold, CART computes the weighted Gini impurity of the child splits: `Gini = 1 - Sum(p_i^2)`. It selects the split that maximizes the Gini Gain (reduction in impurity: `Gini_parent - [N_L/N * Gini_L + N_R/N * Gini_R]`). Unconstrained trees overfit by creating pure leaves for training noise. Cost-Complexity Pruning penalizes tree size using the cost function `R_alpha(T) = R(T) + alpha * |T|`, where `|T|` is leaf count and `alpha` regulates pruning. Subtrees with low effective alpha are pruned away, reducing variance.",
        "answer": "CART splits on the feature maximizing Gini impurity reduction. Cost-complexity pruning penalizes tree leaf count via alpha to reduce overfitting.",
        "explanation": "Pre-pruning (limiting `max_depth`, `min_samples_leaf`) and post-pruning via `ccp_alpha` bound model capacity, improving generalization on unseen test data.",
        "sample_code": "from sklearn.tree import DecisionTreeClassifier\nclf = DecisionTreeClassifier(criterion='gini', max_depth=6, ccp_alpha=0.01)",
        "expected_output": "Regularized, pruned decision tree.",
        "tags": ["ml", "decision-trees", "cart", "gini-impurity", "pruning", "overfitting"],
        "marks": 5,
        "estimated_time": 8,
    },

    # ------------------------------------------------------------------------
    # 12. ARTIFICIAL INTELLIGENCE
    # ------------------------------------------------------------------------
    {
        "question_id": "AI-BEG-001",
        "subject": "Artificial Intelligence",
        "topic": "Search Algorithms (Breadth-First, Depth-First, A* Search)",
        "subtopic": "Informed vs Uninformed Search",
        "difficulty": "Beginner",
        "question_type": "Multiple Choice Questions (MCQ)",
        "target_role": "Software Engineer",
        "question": "What distinguishing information does the A* search algorithm use that standard Breadth-First Search (BFS) does not?",
        "options": [
            "A) Queue FIFO order only",
            "B) A heuristic function h(n) estimating cost to goal",
            "C) Random exploration",
            "D) Stack LIFO order"
        ],
        "correct_answer": "B) A heuristic function h(n) estimating cost to goal",
        "answer": "B) A heuristic function h(n) estimating cost to goal",
        "explanation": "A* is an informed search algorithm using evaluation function `f(n) = g(n) + h(n)`, where `g(n)` is exact cost from start to node n, and `h(n)` is an admissible heuristic estimating cost from n to goal.",
        "sample_code": "# A* evaluation: f(n) = g(n) + h(n)\n# If h(n) is admissible (never overestimates), A* is guaranteed optimal",
        "expected_output": "Optimal path with minimal expanded nodes.",
        "tags": ["ai", "search-algorithms", "a-star", "heuristic"],
        "marks": 1,
        "estimated_time": 2,
    },
    {
        "question_id": "AI-INT-001",
        "subject": "Artificial Intelligence",
        "topic": "Adversarial Search and Minimax Algorithm with Alpha-Beta Pruning",
        "subtopic": "Alpha-Beta Pruning",
        "difficulty": "Intermediate",
        "question_type": "Conceptual Questions",
        "target_role": "Software Engineer",
        "question": "How does Alpha-Beta Pruning optimize the Minimax algorithm in two-player zero-sum games without altering the final decision?",
        "options": [],
        "correct_answer": "Alpha-Beta pruning maintains two values: `alpha` (best guaranteed score for Maximizer) and `beta` (best guaranteed score for Minimizer). If at any node `beta <= alpha`, the current branch can be pruned immediately because the opposing player would never permit play to reach this state. This prunes redundant search branches without evaluating them, reducing the average branching factor from O(b^d) to O(b^(d/2)), effectively doubling searchable depth.",
        "answer": "Alpha-Beta pruning cuts search branches where beta <= alpha, doubling search depth without changing minimax results.",
        "explanation": "Optimal move ordering (evaluating best moves first) maximizes cutoffs, achieving the theoretical O(b^(d/2)) complexity limit.",
        "sample_code": "def alphabeta(node, depth, alpha, beta, is_max):\n    if depth == 0 or is_terminal(node): return evaluate(node)\n    # Prune when beta <= alpha",
        "expected_output": "Identical optimal move computed in fraction of time.",
        "tags": ["ai", "minimax", "alpha-beta-pruning", "game-theory"],
        "marks": 5,
        "estimated_time": 6,
    },
    {
        "question_id": "AI-ADV-001",
        "subject": "Artificial Intelligence",
        "topic": "Reinforcement Learning (Markov Decision Processes, Q-Learning)",
        "subtopic": "Bellman Equation",
        "difficulty": "Advanced",
        "question_type": "Technical Interview Questions",
        "target_role": "Machine Learning Engineer",
        "question": "Explain the Bellman Optimality Equation for Q-Learning. What is the role of the discount factor `gamma` and exploration-exploitation tradeoff (`epsilon-greedy`)?",
        "options": [],
        "correct_answer": "The Bellman Optimality Equation states: `Q*(s, a) = R(s, a) + gamma * max_a' Q*(s', a')`. In Q-Learning, the update rule is: `Q(s, a) <- Q(s, a) + alpha * [r + gamma * max_a' Q(s', a') - Q(s, a)]`. **Discount factor `gamma` (0 <= gamma <= 1)** weights immediate versus future rewards (gamma near 0 is short-sighted; gamma near 1 prioritizes long-term returns). **`epsilon-greedy`** balances exploration (choosing random action with probability epsilon to discover new states) and exploitation (choosing `argmax Q(s, a)` with probability 1 - epsilon to maximize known rewards).",
        "answer": "Bellman equation updates Q-values by summing immediate reward and discounted future utility. Epsilon-greedy balances exploration of new actions and exploitation of best known actions.",
        "explanation": "Q-Learning is off-policy and model-free: it converges to the optimal action-value function regardless of the exploration policy used, provided all state-action pairs are visited infinitely often.",
        "sample_code": "# Q-Learning update\nQ[s, a] += alpha * (reward + gamma * np.max(Q[s_next]) - Q[s, a])",
        "expected_output": "Converged Q-table mapping states to optimal actions.",
        "tags": ["ai", "reinforcement-learning", "q-learning", "bellman-equation"],
        "marks": 5,
        "estimated_time": 8,
    },

    # ------------------------------------------------------------------------
    # 13. DATA SCIENCE
    # ------------------------------------------------------------------------
    {
        "question_id": "DS-BEG-001",
        "subject": "Data Science",
        "topic": "Data Manipulation with Pandas and NumPy",
        "subtopic": "Missing Value Imputation",
        "difficulty": "Beginner",
        "question_type": "Multiple Choice Questions (MCQ)",
        "target_role": "Data Analyst",
        "question": "Which Pandas function is used to impute missing `NaN` values in a DataFrame column with the column mean?",
        "options": [
            "A) df['col'].dropna()",
            "B) df['col'].fillna(df['col'].mean())",
            "C) df['col'].replace_null(df['col'].mean())",
            "D) df['col'].interpolate('drop')"
        ],
        "correct_answer": "B) df['col'].fillna(df['col'].mean())",
        "answer": "B) df['col'].fillna(df['col'].mean())",
        "explanation": "`fillna()` replaces missing `NaN` entries with a specified constant, series, or calculated aggregation such as `mean()` or `median()`.",
        "sample_code": "import pandas as pd\ndf['salary'] = df['salary'].fillna(df['salary'].median())",
        "expected_output": "DataFrame with imputed salary values.",
        "tags": ["data-science", "pandas", "fillna", "data-cleaning"],
        "marks": 1,
        "estimated_time": 2,
    },
    {
        "question_id": "DS-INT-001",
        "subject": "Data Science",
        "topic": "Outlier Detection and Handling",
        "subtopic": "Interquartile Range (IQR) Method",
        "difficulty": "Intermediate",
        "question_type": "Coding Questions",
        "target_role": "Data Scientist",
        "question": "Write a Python function using Pandas and NumPy to identify and filter out outliers from a numerical series using the Interquartile Range (IQR) 1.5x rule.",
        "options": [],
        "correct_answer": "```python\nimport pandas as pd\nimport numpy as np\n\ndef remove_outliers_iqr(df: pd.DataFrame, column: str) -> pd.DataFrame:\n    q1 = df[column].quantile(0.25)\n    q3 = df[column].quantile(0.75)\n    iqr = q3 - q1\n    lower_bound = q1 - 1.5 * iqr\n    upper_bound = q3 + 1.5 * iqr\n    return df[(df[column] >= lower_bound) & (df[column] <= upper_bound)]\n```",
        "answer": "Calculate Q1 (25th percentile) and Q3 (75th percentile), IQR = Q3 - Q1, filter data within [Q1 - 1.5*IQR, Q3 + 1.5*IQR].",
        "explanation": "The 1.5x IQR rule is robust against non-normal distributions because quartiles are resistant to extreme outlier distortions unlike mean and standard deviation.",
        "sample_code": "df = pd.DataFrame({'val': [10, 12, 11, 13, 1000]})\ncleaned = remove_outliers_iqr(df, 'val') # removes 1000",
        "expected_output": "Cleaned DataFrame without extreme value 1000.",
        "tags": ["data-science", "outliers", "iqr", "statistics", "pandas"],
        "marks": 5,
        "estimated_time": 5,
    },
    {
        "question_id": "DS-ADV-001",
        "subject": "Data Science",
        "topic": "Hypothesis Testing and p-values (t-test, ANOVA, Chi-Square)",
        "subtopic": "A/B Testing and P-Value Interpretation",
        "difficulty": "Advanced",
        "question_type": "Technical Interview Questions",
        "target_role": "Data Scientist",
        "question": "In an A/B testing experiment evaluating checkout conversion, your two-sample t-test yields a p-value of 0.03 at alpha = 0.05. Explain what the p-value actually means, what errors could occur (Type I vs Type II), and why statistical significance does not imply practical significance.",
        "options": [],
        "correct_answer": "1. **P-value Definition**: A p-value of 0.03 means that assuming the Null Hypothesis (H0: no difference in conversion) is true, there is a 3% probability of observing a difference at least as extreme as observed due to random sampling chance. Since p < 0.05, we reject H0. 2. **Errors**: Type I error (False Positive) occurs if we reject H0 when it was actually true (risk bounded by alpha = 5%). Type II error (False Negative) occurs if a true conversion difference existed but we failed to detect it. 3. **Practical Significance**: With large sample sizes, trivial differences (e.g. 0.01% conversion increase) achieve statistical significance (p < 0.05) without providing meaningful business value or covering implementation costs.",
        "answer": "P-value is the probability of observing data this extreme under H0. Type I error is false positive; Type II is false negative. Large sample sizes can produce statistical significance without business impact.",
        "explanation": "Always report Effect Size (Cohen's d or percentage lift) and Confidence Intervals alongside p-values to evaluate practical business impact.",
        "sample_code": "from scipy import stats\nt_stat, p_val = stats.ttest_ind(variant_a, variant_b)",
        "expected_output": "Statistical hypothesis testing inference.",
        "tags": ["data-science", "hypothesis-testing", "ab-testing", "p-value", "statistics"],
        "marks": 5,
        "estimated_time": 8,
    },

    # ------------------------------------------------------------------------
    # 14. HTML
    # ------------------------------------------------------------------------
    {
        "question_id": "HTML-BEG-001",
        "subject": "HTML",
        "topic": "Semantic HTML5 Elements (header, nav, article, section, footer)",
        "subtopic": "Semantic vs Non-Semantic Tags",
        "difficulty": "Beginner",
        "question_type": "Multiple Choice Questions (MCQ)",
        "target_role": "Frontend Developer",
        "question": "Which of the following is a semantic HTML5 element?",
        "options": ["A) <div>", "B) <span>", "C) <article>", "D) <font>"],
        "correct_answer": "C) <article>",
        "answer": "C) <article>",
        "explanation": "Semantic elements like `<article>`, `<nav>`, `<header>`, and `<section>` clearly describe their meaning to both the browser and developer, enhancing accessibility and SEO. `<div>` and `<span>` are generic non-semantic containers.",
        "sample_code": "<article>\n  <h2>Blog Title</h2>\n  <p>Content</p>\n</article>",
        "expected_output": "Accessible semantic structure.",
        "tags": ["html", "html5", "semantic-html", "accessibility"],
        "marks": 1,
        "estimated_time": 2,
    },
    {
        "question_id": "HTML-INT-001",
        "subject": "HTML",
        "topic": "Web Storage (localStorage, sessionStorage, Cookies)",
        "subtopic": "Storage Mechanisms Comparison",
        "difficulty": "Intermediate",
        "question_type": "Technical Interview Questions",
        "target_role": "Frontend Developer",
        "question": "Compare `localStorage`, `sessionStorage`, and `Cookies` regarding capacity, lifecycle, and server communication.",
        "options": [],
        "correct_answer": "1. **Capacity**: `localStorage` (~5-10MB), `sessionStorage` (~5MB), `Cookies` (4KB). 2. **Lifecycle**: `localStorage` persists indefinitely until cleared explicitly by code or user. `sessionStorage` persists only for the duration of the browser tab session (cleared on tab close). `Cookies` persist according to an `Expires` or `Max-Age` header. 3. **Server Communication**: `Cookies` are automatically transmitted in HTTP request headers on every request to the domain. `localStorage` and `sessionStorage` are strictly client-side and never sent to the server automatically.",
        "answer": "localStorage is 5-10MB permanent; sessionStorage is 5MB per-tab; Cookies are 4KB sent with every HTTP request.",
        "explanation": "Sensitive tokens should avoid `localStorage` due to XSS vulnerability; `HttpOnly` and `Secure` cookies provide protection against JavaScript credential theft.",
        "sample_code": "localStorage.setItem('theme', 'dark');\nsessionStorage.setItem('tempToken', 'xyz');\ndocument.cookie = 'user=Jane; Secure; HttpOnly';",
        "expected_output": "Client-side storage management.",
        "tags": ["html", "web-storage", "cookies", "localstorage", "sessionstorage"],
        "marks": 5,
        "estimated_time": 6,
    },
    {
        "question_id": "HTML-ADV-001",
        "subject": "HTML",
        "topic": "Accessibility (ARIA, Screen Readers, Keyboard Nav)",
        "subtopic": "ARIA Roles and Accessibility Auditing",
        "difficulty": "Advanced",
        "question_type": "Scenario-Based Questions",
        "target_role": "Frontend Developer",
        "question": "You need to build a custom accessible dropdown component in HTML. What ARIA attributes, semantic elements, and keyboard interaction standards are required to comply with WCAG 2.1 AA?",
        "options": [],
        "correct_answer": "1. **Trigger Button**: Use `<button>` with `aria-haspopup='listbox'`, `aria-expanded='true|false'`, and `aria-controls='dropdown-list'`. 2. **Dropdown Container**: Use `role='listbox'` with `id='dropdown-list'`. 3. **Options**: Each option has `role='option'` and `aria-selected='true|false'`. 4. **Keyboard Navigation**: Pressing `Enter` or `Space` toggles open/close; `ArrowDown`/`ArrowUp` cycles focused options without opening native browser select; `Esc` closes dropdown and returns focus to trigger button; `Tab` moves focus out.",
        "answer": "Use button with aria-haspopup and aria-expanded, listbox and option roles, and support ArrowDown/Up, Enter, and Esc keyboard navigation.",
        "explanation": "Screen readers announce the component's state ('collapsed' / 'expanded') and option position ('1 of 4') only when appropriate ARIA roles and live properties are maintained.",
        "sample_code": "<button aria-haspopup=\"listbox\" aria-expanded=\"false\" aria-controls=\"lang-opts\">Language</button>\n<ul id=\"lang-opts\" role=\"listbox\" hidden>\n  <li role=\"option\" aria-selected=\"true\">English</li>\n</ul>",
        "expected_output": "WCAG 2.1 AA compliant accessible component.",
        "tags": ["html", "accessibility", "aria", "wcag", "keyboard-navigation"],
        "marks": 5,
        "estimated_time": 8,
    },

    # ------------------------------------------------------------------------
    # 15. CSS
    # ------------------------------------------------------------------------
    {
        "question_id": "CSS-BEG-001",
        "subject": "CSS",
        "topic": "CSS Box Model (margin, border, padding, content)",
        "subtopic": "box-sizing property",
        "difficulty": "Beginner",
        "question_type": "Multiple Choice Questions (MCQ)",
        "target_role": "Frontend Developer",
        "question": "What is the difference when setting `box-sizing: border-box` versus default `content-box`?",
        "options": [
            "A) border-box excludes padding and border from width calculation",
            "B) border-box includes padding and border within the element's specified width and height",
            "C) border-box removes all margins",
            "D) border-box forces the element to display inline"
        ],
        "correct_answer": "B) border-box includes padding and border within the element's specified width and height",
        "answer": "B) border-box includes padding and border within the element's specified width and height",
        "explanation": "Under `content-box`, declared `width` applies only to content; padding and border add to the element's rendered size. Under `border-box`, `width` encompasses content + padding + border, making responsive sizing intuitive.",
        "sample_code": "* {\n    box-sizing: border-box;\n}",
        "expected_output": "Predictable element sizing across all containers.",
        "tags": ["css", "box-model", "border-box", "layout"],
        "marks": 1,
        "estimated_time": 2,
    },
    {
        "question_id": "CSS-INT-001",
        "subject": "CSS",
        "topic": "CSS Flexbox Layout",
        "subtopic": "Centering and Alignment",
        "difficulty": "Intermediate",
        "question_type": "Coding Questions",
        "target_role": "Frontend Developer",
        "question": "Write the CSS rules required to perfectly center a child div both horizontally and vertically inside a parent container using Flexbox.",
        "options": [],
        "correct_answer": "```css\n.parent-container {\n    display: flex;\n    justify-content: center; /* Horizontally centers along main axis */\n    align-items: center;     /* Vertically centers along cross axis */\n    min-height: 100vh;\n}\n```",
        "answer": "Set parent to display: flex; justify-content: center; align-items: center.",
        "explanation": "`justify-content: center` aligns items along the primary axis (row by default), while `align-items: center` aligns along the cross axis (vertical by default).",
        "sample_code": ".parent { display: flex; justify-content: center; align-items: center; }",
        "expected_output": "Perfect bidirectional centering.",
        "tags": ["css", "flexbox", "centering", "layout"],
        "marks": 5,
        "estimated_time": 4,
    },
    {
        "question_id": "CSS-ADV-001",
        "subject": "CSS",
        "topic": "CSS Selectors, Specificity, and Cascade Rules",
        "subtopic": "Specificity Calculation",
        "difficulty": "Advanced",
        "question_type": "Output Prediction Questions",
        "target_role": "Frontend Developer",
        "question": "Calculate the specificity score (Inline, IDs, Classes/Attributes/Pseudo-classes, Elements) for the following rule: `div#main .content ul li.active a:hover`. Which style wins against `#main a { color: red; }`?",
        "options": [],
        "correct_answer": "Rule 1: `div#main .content ul li.active a:hover`\n- Inline: 0\n- IDs: 1 (`#main`)\n- Classes/Attributes/Pseudo-classes: 3 (`.content`, `.active`, `:hover`)\n- Elements: 4 (`div`, `ul`, `li`, `a`)\n- Specificity Score: **(0, 1, 3, 4)**\n\nRule 2: `#main a`\n- Specificity Score: **(0, 1, 0, 1)**\n\n**Winner**: Rule 1 wins because while both have 1 ID, Rule 1 has 3 classes/pseudo-classes compared to 0 for Rule 2.",
        "answer": "Rule 1 specificity is (0, 1, 3, 4) vs Rule 2 (0, 1, 0, 1). Rule 1 wins due to class and pseudo-class dominance.",
        "explanation": "Specificity is compared column by column from left to right (Inline -> ID -> Class -> Element). A higher count in a higher-order column always beats any number in lower-order columns.",
        "sample_code": "/* (0, 1, 3, 4) beats (0, 1, 0, 1) */",
        "expected_output": "Rule 1 styles are applied to anchor element.",
        "tags": ["css", "specificity", "cascade", "selectors"],
        "marks": 5,
        "estimated_time": 6,
    },

    # ------------------------------------------------------------------------
    # 16. JAVASCRIPT
    # ------------------------------------------------------------------------
    {
        "question_id": "JS-BEG-001",
        "subject": "JavaScript",
        "topic": "Variables, Scopes (Block, Function, Global), and Hoisting",
        "subtopic": "let vs const vs var",
        "difficulty": "Beginner",
        "question_type": "Multiple Choice Questions (MCQ)",
        "target_role": "Frontend Developer",
        "question": "Which keyword in JavaScript provides block scoping and allows reassignment?",
        "options": ["A) var", "B) let", "C) const", "D) global"],
        "correct_answer": "B) let",
        "answer": "B) let",
        "explanation": "`let` is block-scoped (confined to `{ }`) and allows reassignment. `const` is block-scoped but prevents reassignment. `var` is function-scoped and hoisted to top of function scope.",
        "sample_code": "if (true) {\n    let x = 10;\n    x = 20; // Allowed\n}\n// console.log(x); // ReferenceError: x is not defined",
        "expected_output": "Block-scoped variable reassignment.",
        "tags": ["javascript", "variables", "scope", "let", "const"],
        "marks": 1,
        "estimated_time": 2,
    },
    {
        "question_id": "JS-INT-001",
        "subject": "JavaScript",
        "topic": "Functions, Closures, and Higher-Order Functions",
        "subtopic": "Closures in Loop Problem",
        "difficulty": "Intermediate",
        "question_type": "Output Prediction Questions",
        "target_role": "Software Engineer",
        "question": "What will the following code log to the console and why?\n```javascript\nfor (var i = 0; i < 3; i++) {\n    setTimeout(() => console.log(i), 100);\n}\n```\nHow do you fix it to log 0, 1, 2?",
        "options": [],
        "correct_answer": "**Output**: Logs `3`, `3`, `3`.\n**Why**: `var` has function scope, meaning a single shared `i` variable exists for the entire loop. By the time `setTimeout` callbacks execute from the macro-task queue after 100ms, the loop has completed and `i` equals 3.\n**Fix**: Replace `var` with `let`: `for (let i = 0; i < 3; i++)`. Because `let` is block-scoped, a new lexical environment binding for `i` is created for each loop iteration, captured in each arrow function's closure.",
        "answer": "Logs 3, 3, 3 because var is function-scoped. Changing var to let binds a new block-scoped i per iteration, logging 0, 1, 2.",
        "explanation": "Closures preserve references to variables, not snapshots of values. `let` in a for-loop header re-binds a fresh variable instance for each iteration.",
        "sample_code": "for (let i = 0; i < 3; i++) {\n    setTimeout(() => console.log(i), 100); // Logs 0, 1, 2\n}",
        "expected_output": "0\n1\n2",
        "tags": ["javascript", "closures", "event-loop", "var-let", "hoisting"],
        "marks": 5,
        "estimated_time": 5,
    },
    {
        "question_id": "JS-ADV-001",
        "subject": "JavaScript",
        "topic": "Event Loop, Microtasks, and Call Stack",
        "subtopic": "Microtasks vs Macrotasks",
        "difficulty": "Advanced",
        "question_type": "Output Prediction Questions",
        "target_role": "Full Stack Developer",
        "question": "Determine the exact order of console logs in the following JavaScript snippet:\n```javascript\nconsole.log('1');\nsetTimeout(() => console.log('2'), 0);\nPromise.resolve().then(() => console.log('3'));\nqueueMicrotask(() => console.log('4'));\nconsole.log('5');\n```",
        "options": [],
        "correct_answer": "**Order**: `1`, `5`, `3`, `4`, `2`\n\n**Step-by-step execution**:\n1. Synchronous code executes first: `console.log('1')` logs `1`.\n2. `setTimeout(..., 0)` registers a macrotask callback in the Task Queue.\n3. `Promise.then(...)` enqueues its callback in the Microtask Queue.\n4. `queueMicrotask(...)` appends another callback to the Microtask Queue.\n5. Synchronous `console.log('5')` logs `5`.\n6. Call stack is now empty. The Event Loop drains the **entire Microtask Queue** before touching macrotasks: logs `3`, then `4`.\n7. Microtask queue is empty. Event loop picks the oldest macrotask: logs `2`.",
        "answer": "Order: 1, 5, 3, 4, 2. Synchronous code runs first, followed by the entire microtask queue (Promise, queueMicrotask), and finally macrotasks (setTimeout).",
        "explanation": "Microtasks always execute immediately after current synchronous execution and before any rendering or subsequent macrotasks.",
        "sample_code": "// Microtasks always preempt macrotasks in the V8 event loop",
        "expected_output": "1\n5\n3\n4\n2",
        "tags": ["javascript", "event-loop", "microtasks", "macrotasks", "promises"],
        "marks": 10,
        "estimated_time": 8,
    },

    # ------------------------------------------------------------------------
    # 17. COMPUTER FUNDAMENTALS
    # ------------------------------------------------------------------------
    {
        "question_id": "CF-BEG-001",
        "subject": "Computer Fundamentals",
        "topic": "Number Systems (Binary, Octal, Decimal, Hexadecimal) and Conversions",
        "subtopic": "Binary to Decimal Conversion",
        "difficulty": "Beginner",
        "question_type": "Multiple Choice Questions (MCQ)",
        "target_role": "Software Engineer",
        "question": "What is the decimal equivalent of binary `11010`?",
        "options": ["A) 22", "B) 26", "C) 28", "D) 30"],
        "correct_answer": "B) 26",
        "answer": "B) 26",
        "explanation": "1*2^4 + 1*2^3 + 0*2^2 + 1*2^1 + 0*2^0 = 16 + 8 + 0 + 2 + 0 = 26.",
        "sample_code": "bin_val = 0b11010\nprint(int(bin_val)) # 26",
        "expected_output": "26",
        "tags": ["fundamentals", "binary", "number-systems", "conversion"],
        "marks": 1,
        "estimated_time": 2,
    },
    {
        "question_id": "CF-INT-001",
        "subject": "Computer Fundamentals",
        "topic": "Memory Hierarchy (Registers, Cache L1/L2/L3, RAM, ROM, Secondary)",
        "subtopic": "Cache Locality",
        "difficulty": "Intermediate",
        "question_type": "Conceptual Questions",
        "target_role": "Software Engineer",
        "question": "Explain Temporal Locality and Spatial Locality in CPU Cache memory. How does matrix row-major versus column-major traversal impact cache hit rates?",
        "options": [],
        "correct_answer": "1. **Temporal Locality**: If a memory location is accessed, it is likely to be accessed again in the near future (e.g. loop counters, stack pointers). 2. **Spatial Locality**: If a memory location is accessed, nearby memory locations are likely to be accessed soon (e.g. sequential array elements). When traversing a 2D array row-major (in C/C++/Python), consecutive array elements reside in contiguous memory, meaning one cache line fetch (64 bytes) loads multiple upcoming elements, yielding high cache hit rates. Column-major traversal skips across memory rows, triggering CPU cache misses on every access.",
        "answer": "Temporal locality reuses same memory; spatial locality accesses adjacent memory. Row-major traversal maximizes spatial cache line hits.",
        "explanation": "CPU cache miss penalties require fetching from DDR RAM (50-100ns vs 1-2ns L1 cache), causing massive runtime performance degradation.",
        "sample_code": "// Cache friendly (Spatial Locality):\nfor (int i = 0; i < N; i++)\n    for (int j = 0; j < M; j++)\n        sum += matrix[i][j];",
        "expected_output": "High CPU cache hit rate.",
        "tags": ["fundamentals", "cache", "memory-hierarchy", "locality", "performance"],
        "marks": 5,
        "estimated_time": 6,
    },
    {
        "question_id": "CF-ADV-001",
        "subject": "Computer Fundamentals",
        "topic": "Data Representation (ASCII, Unicode, UTF-8, Two's Complement)",
        "subtopic": "Two's Complement Arithmetic and Overflow",
        "difficulty": "Advanced",
        "question_type": "Problem-Solving Questions",
        "target_role": "Software Engineer",
        "question": "How are signed negative integers represented in Two's Complement? What is the 8-bit Two's complement of -42, and how does the CPU detect signed integer overflow when adding two numbers?",
        "options": [],
        "correct_answer": "1. To find the Two's Complement of -42 in 8 bits:\n   - +42 in binary = `00101010`\n   - Invert all bits (One's Complement): `11010101`\n   - Add 1: `11010101 + 1 = 11010110`\n   - Therefore, -42 = `11010110` (or `0xD6`).\n2. **Overflow Detection**: The CPU detects signed integer overflow when adding two numbers of the same sign produces a result with the opposite sign (e.g. `Positive + Positive = Negative`). Hardware detects this when the carry-in into the most significant bit (MSB) does NOT equal the carry-out of the MSB (`V = C_in XOR C_out`), setting the CPU Overflow Flag (OF).",
        "answer": "Two's complement is found by inverting bits and adding 1 (-42 is 11010110). Signed overflow occurs when carry-in into MSB != carry-out of MSB.",
        "explanation": "Two's complement provides a single unique representation for zero and enables the same hardware adder circuit to perform both addition and subtraction.",
        "sample_code": "int8_t val = -42;\n// 11010110 in binary",
        "expected_output": "Signed binary arithmetic representation.",
        "tags": ["fundamentals", "twos-complement", "binary-arithmetic", "overflow"],
        "marks": 5,
        "estimated_time": 7,
    },

    # ------------------------------------------------------------------------
    # 18. SOFTWARE ENGINEERING
    # ------------------------------------------------------------------------
    {
        "question_id": "SE-BEG-001",
        "subject": "Software Engineering",
        "topic": "Software Development Life Cycle (SDLC) Models (Waterfall, Agile, Scrum, Kanban)",
        "subtopic": "Agile Principles",
        "difficulty": "Beginner",
        "question_type": "Multiple Choice Questions (MCQ)",
        "target_role": "Software Engineer",
        "question": "Which core value is highlighted in the Agile Manifesto over comprehensive documentation?",
        "options": [
            "A) Contract negotiation",
            "B) Working software",
            "C) Following a strict plan",
            "D) Extensive architecture diagrams"
        ],
        "correct_answer": "B) Working software",
        "answer": "B) Working software",
        "explanation": "The Agile Manifesto values 'Working software over comprehensive documentation', emphasizing delivering functional increments to end users rapidly.",
        "sample_code": "# Agile sprint cycle: 2-week iterations delivering working software increments",
        "expected_output": "Incremental iterative delivery.",
        "tags": ["software-engineering", "agile", "sdlc", "scrum"],
        "marks": 1,
        "estimated_time": 2,
    },
    {
        "question_id": "SE-INT-001",
        "subject": "Software Engineering",
        "topic": "Version Control Systems (Git Branching, Merging, Rebase)",
        "subtopic": "Git Merge vs Git Rebase",
        "difficulty": "Intermediate",
        "question_type": "Technical Interview Questions",
        "target_role": "Software Engineer",
        "question": "Compare `git merge` and `git rebase`. When should you prefer one over the other, and what is the 'Golden Rule of Rebasing'?",
        "options": [],
        "correct_answer": "`git merge` integrates feature branches by creating a 3-way merge commit, preserving complete non-linear commit history and context. `git rebase` rewrites commit history by taking commits from the feature branch and replaying them on top of the target base branch, producing a clean linear history.\n\n**Golden Rule of Rebasing**: **Never rebase a public or shared branch.** Rebasing changes commit SHA hashes; if other developers have branched off the public commit, rebasing creates duplicate conflicting commits and breaks team collaboration.",
        "answer": "git merge preserves true history with a merge commit; git rebase rewrites commits linearly. Never rebase a public shared branch.",
        "explanation": "Use `git rebase` on local, unpushed feature branches to maintain clean history, but use `git merge` when integrating into shared branches like `main` or `develop`.",
        "sample_code": "# Local feature branch cleanup before PR:\ngit checkout feature-login\ngit fetch origin\ngit rebase origin/main",
        "expected_output": "Linear commit log.",
        "tags": ["software-engineering", "git", "version-control", "rebase", "merge"],
        "marks": 5,
        "estimated_time": 6,
    },
    {
        "question_id": "SE-ADV-001",
        "subject": "Software Engineering",
        "topic": "Design Patterns and Architectural Patterns (MVC, Microservices)",
        "subtopic": "Monolith vs Microservices and Circuit Breaker",
        "difficulty": "Advanced",
        "question_type": "Scenario-Based Questions",
        "target_role": "Backend Developer",
        "question": "In a distributed microservices system, Service A synchronously calls Service B over HTTP. Service B suffers high latency and cascading timeouts, causing Service A thread pools to saturate and crash the entire system. How does the Circuit Breaker Pattern prevent this failure?",
        "options": [],
        "correct_answer": "The **Circuit Breaker Pattern** wraps calls to remote services with a state machine (Closed, Open, Half-Open):\n1. **Closed**: Normal operation; requests route to Service B. If failure rates (timeouts, 500s) exceed a threshold (e.g. 50% in 10s), breaker transitions to **Open**.\n2. **Open**: Requests fail immediately without hitting the network, protecting Service A's thread pool and giving Service B breathing room to recover. Service A returns a fallback (e.g. cached data or graceful degradation).\n3. **Half-Open**: After a cooldown period (e.g. 30s), breaker permits a trial probe of requests through. If successful, breaker resets to **Closed**; if failures persist, it returns to **Open**.",
        "answer": "Circuit breaker monitors failure rates; trips to Open state to fail fast and prevent thread pool saturation, testing recovery via Half-Open state.",
        "explanation": "Pairing Circuit Breakers with bulkhead isolation and exponential backoff jitter prevents distributed cascading failures in cloud systems.",
        "sample_code": "# Hystrix / Resilience4j pattern implementation\n# Closed -> (failure threshold) -> Open -> (cooldown) -> Half-Open",
        "expected_output": "Resilient fault-tolerant microservice architecture.",
        "tags": ["software-engineering", "microservices", "circuit-breaker", "resilience", "system-design"],
        "marks": 5,
        "estimated_time": 8,
    },
]


def seed_database(force: bool = False) -> Tuple[int, str]:
    """
    Seeds Real MongoDB with the comprehensive initial Multi-Domain & Technical interview question bank.
    Idempotent: Uses unique question_id to upsert or skip existing records without duplicates.
    Reports the exact number of inserted, updated, and skipped questions.
    Returns: (inserted_count: int, message: str)
    """
    col = get_questions_collection()
    if col is None:
        err = "Cannot seed question bank: Real MongoDB connection is unavailable."
        logger.error(err)
        return 0, err

    now = datetime.now(timezone.utc)
    inserted = 0
    updated = 0
    skipped = 0

    combined_seeds = list(SEED_QUESTIONS) + list(MULTI_DOMAIN_SEED_QUESTIONS)

    try:
        for q in combined_seeds:
            doc = dict(q)
            q_id = doc["question_id"]
            doc["difficulty"] = normalize_difficulty(doc.get("difficulty"))
            doc["question_type"] = normalize_question_type(doc.get("question_type"))
            doc["is_active"] = True

            # Multi-domain metadata normalization (preserves legacy CS items cleanly)
            if not doc.get("field_category"):
                doc["field_category"] = "Technical and IT"
            if not doc.get("specific_field"):
                doc["specific_field"] = SUBJECT_TO_DEFAULT_TECH_FIELD.get(
                    doc.get("subject", ""), "Software Developer"
                )

            # Answer compatibility aliases
            ans = (
                doc.get("correct_answer")
                or doc.get("expected_answer")
                or doc.get("answer")
                or doc.get("sample_answer")
                or ""
            )
            doc.setdefault("correct_answer", ans)
            doc.setdefault("answer", ans)
            doc.setdefault("expected_answer", ans)
            doc.setdefault("sample_answer", ans)

            existing = col.find_one({"question_id": q_id})
            if existing:
                if force:
                    doc["updated_at"] = now
                    col.update_one({"question_id": q_id}, {"$set": doc})
                    updated += 1
                else:
                    skipped += 1
            else:
                doc["created_at"] = now
                doc["updated_at"] = now
                col.insert_one(doc)
                inserted += 1

        total_in_db = col.count_documents({})
        msg = (
            f"Multi-Domain Question bank seeded successfully into Real MongoDB ({MONGODB_DATABASE})! "
            f"Inserted: {inserted}, Updated: {updated}, Skipped (Already Exists): {skipped}. "
            f"Total Questions in MongoDB: {total_in_db}."
        )
        logger.info(msg)
        return inserted, msg

    except Exception as e:
        err = f"Failed to seed Real MongoDB: {str(e)}"
        logger.error(err)
        return 0, err


if __name__ == "__main__":
    is_conn, is_mock, msg = check_connection()
    if not is_conn:
        print(f"ERROR: Cannot connect to Real MongoDB at {MONGODB_URI}")
        print(msg)
        sys.exit(1)

    db = get_database()
    init_db_indexes(db)
    cnt, seed_msg = seed_database(force=False)
    print(seed_msg)
