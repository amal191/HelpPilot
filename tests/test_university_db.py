import sqlite3

import pytest

from unipilot import university_db


@pytest.fixture
def university_database(tmp_path, monkeypatch):
    """Create an isolated temporary UniPilot database for each test."""
    data_dir = tmp_path / "data"
    db_path = data_dir / "unipilot_test.db"

    monkeypatch.setattr(university_db, "DATA_DIR", data_dir)
    monkeypatch.setattr(university_db, "DB_PATH", db_path)

    university_db.init_university_db()

    return db_path


def test_database_initialization(university_database):
    """All expected UniPilot tables should be created."""
    with university_db.get_conn() as conn:
        rows = conn.execute(
            """
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
            """
        ).fetchall()

    table_names = {row["name"] for row in rows}

    expected_tables = {
        "departments",
        "students",
        "courses",
        "enrollments",
        "support_tickets",
        "university_actions_log",
        "university_approvals",
    }

    assert expected_tables.issubset(table_names)


def test_get_student(university_database):
    """A student should be retrieved with their department."""
    with university_db.get_conn() as conn:
        conn.execute(
            "INSERT INTO departments (name) VALUES (?)",
            ("Computer Science",),
        )
        department_id = conn.execute(
            "SELECT department_id FROM departments"
        ).fetchone()["department_id"]

        conn.execute(
            """
            INSERT INTO students (
                student_id, first_name, last_name,
                email, department_id, enrollment_year
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                "STU001",
                "Amira",
                "Ben Ali",
                "amira@example.com",
                department_id,
                2024,
            ),
        )

    student = university_db.get_student("STU001")

    assert student is not None
    assert student["student_id"] == "STU001"
    assert student["department"] == "Computer Science"


def test_get_student_returns_none_for_unknown_id(university_database):
    assert university_db.get_student("UNKNOWN") is None


def test_student_enrollments_are_isolated(university_database):
    """A student must only see their own course enrollments."""
    with university_db.get_conn() as conn:
        conn.execute(
            "INSERT INTO departments (name) VALUES (?)",
            ("Computer Science",),
        )

        conn.execute(
            """
            INSERT INTO students (
                student_id, first_name, last_name, email
            )
            VALUES
                ('STU001', 'Amira', 'Ben Ali', 'amira@example.com'),
                ('STU002', 'Youssef', 'Trabelsi', 'youssef@example.com')
            """
        )

        conn.execute(
            """
            INSERT INTO courses (course_id, title)
            VALUES
                ('CS101', 'Database Systems'),
                ('CS102', 'Artificial Intelligence')
            """
        )

        conn.execute(
            """
            INSERT INTO enrollments (student_id, course_id)
            VALUES
                ('STU001', 'CS101'),
                ('STU002', 'CS102')
            """
        )

    enrollments = university_db.get_student_enrollments("STU001")

    assert len(enrollments) == 1
    assert enrollments[0]["student_id"] == "STU001"
    assert enrollments[0]["course_id"] == "CS101"


def test_foreign_keys_are_enforced(university_database):
    """An enrollment cannot reference a nonexistent student."""
    with university_db.get_conn() as conn:
        conn.execute(
            "INSERT INTO courses (course_id, title) VALUES (?, ?)",
            ("CS101", "Database Systems"),
        )

        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO enrollments (student_id, course_id)
                VALUES (?, ?)
                """,
                ("UNKNOWN", "CS101"),
            )


def test_invalid_ticket_category_is_rejected(university_database):
    """Ticket categories must belong to the supported categories."""
    with university_db.get_conn() as conn:
        conn.execute(
            """
            INSERT INTO students (
                student_id, first_name, last_name, email
            )
            VALUES (?, ?, ?, ?)
            """,
            ("STU001", "Amira", "Ben Ali", "amira@example.com"),
        )

        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO support_tickets (
                    student_id, category, subject, description
                )
                VALUES (?, ?, ?, ?)
                """,
                ("STU001", "finance", "Test", "Invalid category"),
            )


from unipilot.university_tools import (
    authenticated_student,
    create_support_ticket,
    get_my_courses,
    get_my_profile,
)


def test_profile_requires_authentication(university_database):
    """Unauthenticated users must not access student profiles."""
    with pytest.raises(PermissionError):
        get_my_profile.invoke({})


def test_profile_returns_authenticated_student(university_database):
    """The profile tool must return the authenticated student's information."""
    with university_db.get_conn() as conn:
        conn.execute(
            """
            INSERT INTO students (
                student_id, first_name, last_name, email
            )
            VALUES (?, ?, ?, ?)
            """,
            ("STU001", "Amira", "Ben Ali", "amira@example.com"),
        )

    with authenticated_student("STU001"):
        result = get_my_profile.invoke({})

    assert "STU001" in result
    assert "Amira Ben Ali" in result


def test_courses_only_return_authenticated_student_enrollments(
    university_database,
):
    """The course tool must never expose another student's enrollments."""
    with university_db.get_conn() as conn:
        conn.execute(
            """
            INSERT INTO students (
                student_id, first_name, last_name, email
            )
            VALUES
                ('STU001', 'Amira', 'Ben Ali', 'amira@example.com'),
                ('STU002', 'Youssef', 'Trabelsi', 'youssef@example.com')
            """
        )

        conn.execute(
            """
            INSERT INTO courses (course_id, title)
            VALUES
                ('CS101', 'Database Systems'),
                ('CS102', 'Artificial Intelligence')
            """
        )

        conn.execute(
            """
            INSERT INTO enrollments (student_id, course_id)
            VALUES
                ('STU001', 'CS101'),
                ('STU002', 'CS102')
            """
        )

    with authenticated_student("STU001"):
        result = get_my_courses.invoke({})

    assert "Database Systems" in result
    assert "Artificial Intelligence" not in result


def test_create_ticket_and_log_action(university_database):
    """Tickets must belong to the authenticated student and be audited."""
    with university_db.get_conn() as conn:
        conn.execute(
            """
            INSERT INTO students (
                student_id, first_name, last_name, email
            )
            VALUES (?, ?, ?, ?)
            """,
            ("STU001", "Amira", "Ben Ali", "amira@example.com"),
        )

    with authenticated_student("STU001"):
        result = create_support_ticket.invoke(
            {
                "category": "technical",
                "subject": "Cannot access Moodle",
                "description": "My university account cannot log in.",
            }
        )

    assert "created successfully" in result
    assert "Status: open" in result

    with university_db.get_conn() as conn:
        ticket = conn.execute(
            """
            SELECT *
            FROM support_tickets
            WHERE student_id = ?
            """,
            ("STU001",),
        ).fetchone()

        action = conn.execute(
            """
            SELECT *
            FROM university_actions_log
            WHERE student_id = ?
            """,
            ("STU001",),
        ).fetchone()

    assert ticket is not None
    assert ticket["category"] == "technical"
    assert ticket["subject"] == "Cannot access Moodle"
    assert action is not None
    assert action["action"] == "create_support_ticket"


def test_create_ticket_requires_authentication(university_database):
    """An unauthenticated user cannot create a support ticket."""
    with pytest.raises(PermissionError):
        create_support_ticket.invoke(
            {
                "category": "technical",
                "subject": "Test",
                "description": "Test description",
            }
        )
