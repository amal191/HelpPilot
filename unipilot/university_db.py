"""SQLite database for UniPilot's university helpdesk.

This database is intentionally separate from HelpPilot's business database.
It stores university entities, student requests, and an audit trail.
"""

import sqlite3

from helppilot import config

# Keep UniPilot data separate from HelpPilot's existing database.
DATA_DIR = config.PROJECT_ROOT / "data"
DB_PATH = DATA_DIR / "unipilot.db"


SCHEMA = """
CREATE TABLE IF NOT EXISTS departments (
    department_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    description TEXT
);

CREATE TABLE IF NOT EXISTS students (
    student_id TEXT PRIMARY KEY,
    first_name TEXT NOT NULL,
    last_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    department_id INTEGER,
    enrollment_year INTEGER,
    status TEXT NOT NULL DEFAULT 'active'
        CHECK (status IN ('active', 'inactive', 'graduated', 'suspended')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (department_id)
        REFERENCES departments(department_id)
);

CREATE TABLE IF NOT EXISTS courses (
    course_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    description TEXT,
    department_id INTEGER,
    semester TEXT,
    academic_year TEXT,
    instructor TEXT,
    FOREIGN KEY (department_id)
        REFERENCES departments(department_id)
);

CREATE TABLE IF NOT EXISTS enrollments (
    enrollment_id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id TEXT NOT NULL,
    course_id TEXT NOT NULL,
    enrollment_date TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status TEXT NOT NULL DEFAULT 'enrolled'
        CHECK (status IN ('enrolled', 'completed', 'withdrawn')),
    grade TEXT,
    UNIQUE (student_id, course_id),
    FOREIGN KEY (student_id)
        REFERENCES students(student_id),
    FOREIGN KEY (course_id)
        REFERENCES courses(course_id)
);

CREATE TABLE IF NOT EXISTS support_tickets (
    ticket_id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id TEXT NOT NULL,
    category TEXT NOT NULL
        CHECK (category IN ('academic', 'administrative', 'technical')),
    subject TEXT NOT NULL,
    description TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open'
        CHECK (status IN ('open', 'in_progress', 'resolved', 'closed')),
    priority TEXT NOT NULL DEFAULT 'normal'
        CHECK (priority IN ('low', 'normal', 'high', 'urgent')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id)
        REFERENCES students(student_id)
);

CREATE TABLE IF NOT EXISTS ticket_comments (
    comment_id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id INTEGER NOT NULL REFERENCES support_tickets(ticket_id),
    student_id TEXT NOT NULL REFERENCES students(student_id),
    body TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_ticket_comments_ticket ON ticket_comments(ticket_id);

CREATE TABLE IF NOT EXISTS university_actions_log (
    action_id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id TEXT,
    thread_id TEXT,
    action TEXT NOT NULL,
    details TEXT,
    status TEXT NOT NULL DEFAULT 'completed',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id)
        REFERENCES students(student_id)
);

CREATE TABLE IF NOT EXISTS university_approvals (
    approval_id INTEGER PRIMARY KEY AUTOINCREMENT,
    thread_id TEXT NOT NULL,
    student_id TEXT NOT NULL,
    action TEXT NOT NULL,
    details TEXT,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'approved', 'rejected')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    decided_at TEXT,
    FOREIGN KEY (student_id)
        REFERENCES students(student_id)
);

CREATE INDEX IF NOT EXISTS idx_enrollments_student
    ON enrollments(student_id);

CREATE INDEX IF NOT EXISTS idx_enrollments_course
    ON enrollments(course_id);

CREATE INDEX IF NOT EXISTS idx_tickets_student
    ON support_tickets(student_id);

CREATE INDEX IF NOT EXISTS idx_tickets_status
    ON support_tickets(status);

CREATE INDEX IF NOT EXISTS idx_approvals_thread
    ON university_approvals(thread_id);
"""


def get_conn() -> sqlite3.Connection:
    """Return a connection to the UniPilot database."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")

    return conn


def init_university_db() -> None:
    """Create all UniPilot tables and indexes if they do not exist."""
    with get_conn() as conn:
        conn.executescript(SCHEMA)


def get_student(student_id: str) -> dict | None:
    """Retrieve a student by their university ID."""
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT
                s.student_id,
                s.first_name,
                s.last_name,
                s.email,
                s.enrollment_year,
                s.status,
                d.name AS department
            FROM students AS s
            LEFT JOIN departments AS d
                ON s.department_id = d.department_id
            WHERE s.student_id = ?
            """,
            (student_id,),
        ).fetchone()

    return dict(row) if row else None


def get_student_enrollments(student_id: str) -> list[dict]:
    """Return only the courses belonging to the requested student."""
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT
                e.enrollment_id,
                e.student_id,
                e.course_id,
                c.title AS course_title,
                c.semester,
                c.academic_year,
                e.status,
                e.grade
            FROM enrollments AS e
            JOIN courses AS c
                ON e.course_id = c.course_id
            WHERE e.student_id = ?
            ORDER BY c.academic_year DESC, c.semester
            """,
            (student_id,),
        ).fetchall()

    return [dict(row) for row in rows]


def get_student_tickets(student_id: str) -> list[dict]:
    """Return the student's support tickets, newest first."""
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT ticket_id, category, subject, description, status,
                   priority, created_at, updated_at
            FROM support_tickets
            WHERE student_id = ?
            ORDER BY created_at DESC, ticket_id DESC
            """,
            (student_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def get_student_ticket(student_id: str, ticket_id: int) -> dict | None:
    """Return one of the student's support tickets, if present."""
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT ticket_id, category, subject, description, status,
                   priority, created_at, updated_at
            FROM support_tickets
            WHERE student_id = ? AND ticket_id = ?
            """,
            (student_id, ticket_id),
        ).fetchone()
    return dict(row) if row else None


def add_student_ticket_comment(student_id: str, ticket_id: int, body: str) -> int | None:
    """Add a comment to a student's ticket and update its timestamp."""
    with get_conn() as conn:
        cursor = conn.execute(
            """
            INSERT INTO ticket_comments (ticket_id, student_id, body)
            SELECT ticket_id, student_id, ? FROM support_tickets
            WHERE ticket_id = ? AND student_id = ?
            """,
            (body, ticket_id, student_id),
        )
        if not cursor.rowcount:
            return None
        comment_id = cursor.lastrowid
        conn.execute(
            "UPDATE support_tickets SET updated_at = CURRENT_TIMESTAMP WHERE ticket_id = ?",
            (ticket_id,),
        )
    return comment_id


def get_student_ticket_comments(student_id: str, ticket_id: int) -> list[dict]:
    """Return comments on a student's ticket in chronological order."""
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT c.comment_id, c.body, c.created_at
            FROM ticket_comments AS c
            JOIN support_tickets AS t ON t.ticket_id = c.ticket_id
            WHERE t.student_id = ? AND t.ticket_id = ?
            ORDER BY c.created_at, c.comment_id
            """,
            (student_id, ticket_id),
        ).fetchall()
    return [dict(row) for row in rows]
