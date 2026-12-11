"""LangChain tools for the UniPilot university helpdesk."""

from contextlib import contextmanager
from contextvars import ContextVar
from typing import Literal

from langchain_core.tools import tool

from unipilot import university_db
from unipilot.knowledge import search_university_knowledge
# Set by the application after authenticating the student.
# The AI cannot choose or override this identity.
_current_student_id: ContextVar[str | None] = ContextVar(
    "unipilot_student_id",
    default=None,
)


@contextmanager
def authenticated_student(student_id: str):
    """Provide the authenticated student's identity during a request."""
    token = _current_student_id.set(student_id)
    try:
        yield
    finally:
        _current_student_id.reset(token)


def _get_authenticated_student_id() -> str:
    """Return the current student ID or reject unauthenticated access."""
    student_id = _current_student_id.get()

    if not student_id:
        raise PermissionError("Student authentication is required to use this tool.")

    return student_id


def _log_action(
    student_id: str,
    action: str,
    details: str,
) -> None:
    """Write an audit record for a UniPilot action."""
    with university_db.get_conn() as conn:
        conn.execute(
            """
            INSERT INTO university_actions_log (
                student_id, action, details, status
            )
            VALUES (?, ?, ?, ?)
            """,
            (student_id, action, details, "completed"),
        )


@tool
def get_my_profile() -> str:
    """Retrieve the authenticated student's university profile."""
    student_id = _get_authenticated_student_id()

    student = university_db.get_student(student_id)

    if student is None:
        return "No university profile was found for your account."

    _log_action(
        student_id,
        "get_my_profile",
        "Retrieved student profile.",
    )

    return (
        f"Student ID: {student['student_id']}\n"
        f"Name: {student['first_name']} {student['last_name']}\n"
        f"Email: {student['email']}\n"
        f"Department: {student['department'] or 'Not assigned'}\n"
        f"Enrollment year: {student['enrollment_year'] or 'Unknown'}\n"
        f"Status: {student['status']}"
    )


@tool
def get_my_courses() -> str:
    """Retrieve the courses and enrollment statuses of the authenticated student."""
    student_id = _get_authenticated_student_id()

    enrollments = university_db.get_student_enrollments(student_id)

    _log_action(
        student_id,
        "get_my_courses",
        f"Retrieved {len(enrollments)} course enrollment(s).",
    )

    if not enrollments:
        return "You currently have no course enrollments recorded."

    results = ["Your course enrollments:"]

    for enrollment in enrollments:
        results.append(
            f"- {enrollment['course_title']} "
            f"({enrollment['course_id']}) | "
            f"Semester: {enrollment['semester'] or 'Not specified'} | "
            f"Academic year: {enrollment['academic_year'] or 'Not specified'} | "
            f"Status: {enrollment['status']} | "
            f"Grade: {enrollment['grade'] or 'Not available'}"
        )

    return "\n".join(results)


@tool
def create_support_ticket(
    category: Literal["academic", "administrative", "technical"],
    subject: str,
    description: str,
) -> str:
    """Create a university support ticket for the authenticated student."""
    student_id = _get_authenticated_student_id()

    subject = subject.strip()
    description = description.strip()

    if not subject:
        return "A ticket subject is required."

    if not description:
        return "A ticket description is required."

    if len(subject) > 200:
        return "The subject must not exceed 200 characters."

    if len(description) > 5000:
        return "The description must not exceed 5000 characters."

    with university_db.get_conn() as conn:
        cursor = conn.execute(
            """
            INSERT INTO support_tickets (
                student_id,
                category,
                subject,
                description
            )
            VALUES (?, ?, ?, ?)
            """,
            (student_id, category, subject, description),
        )

        ticket_id = cursor.lastrowid

        conn.execute(
            """
            INSERT INTO university_actions_log (
                student_id,
                action,
                details,
                status
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                student_id,
                "create_support_ticket",
                f"Created ticket #{ticket_id}: {subject}",
                "completed",
            ),
        )

    return (
        f"Your support ticket was created successfully.\n"
        f"Ticket ID: {ticket_id}\n"
        f"Category: {category}\n"
        f"Subject: {subject}\n"
        f"Status: open"
    )



UNIVERSITY_TOOLS = [
    get_my_profile,
    get_my_courses,
    create_support_ticket,
    search_university_knowledge,
]

UNIVERSITY_TOOLS_BY_NAME = {
    university_tool.name: university_tool
    for university_tool in UNIVERSITY_TOOLS
}
