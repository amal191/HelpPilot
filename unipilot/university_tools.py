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


@tool
def get_my_tickets() -> str:
    """List the current student's support tickets and their statuses."""
    student_id = _get_authenticated_student_id()
    tickets = university_db.get_student_tickets(student_id)
    _log_action(student_id, "get_my_tickets", f"Retrieved {len(tickets)} ticket(s).")
    if not tickets:
        return "You have no support tickets yet."
    lines = ["Your support tickets:"]
    for ticket in tickets:
        lines.append(
            f"- #{ticket['ticket_id']} | {ticket['subject']} | "
            f"{ticket['category']} | Status: {ticket['status']} | "
            f"Priority: {ticket['priority']} | Created: {ticket['created_at']}"
        )
    return "\n".join(lines)


@tool
def get_ticket_details(ticket_id: int) -> str:
    """Retrieve details for one of the current student's support tickets."""
    student_id = _get_authenticated_student_id()
    if ticket_id < 1:
        return "Please provide a valid ticket number."
    ticket = university_db.get_student_ticket(student_id, ticket_id)
    if ticket is None:
        return "No ticket with that number was found in your tickets."
    _log_action(student_id, "get_ticket_details", f"Retrieved ticket #{ticket_id}.")
    comments = university_db.get_student_ticket_comments(student_id, ticket_id)
    comment_text = "\nComments: " + ("\n".join(
        f"- {item['created_at']}: {item['body']}" for item in comments
    ) if comments else "None yet.")
    return (
        f"Ticket ID: {ticket['ticket_id']}\n"
        f"Subject: {ticket['subject']}\n"
        f"Category: {ticket['category']}\n"
        f"Description: {ticket['description']}\n"
        f"Status: {ticket['status']}\n"
        f"Priority: {ticket['priority']}\n"
        f"Created: {ticket['created_at']}\n"
        f"Updated: {ticket['updated_at']}"
    ) + comment_text


@tool
def add_ticket_comment(ticket_id: int, comment: str) -> str:
    """Add a student-provided comment to an existing support ticket."""
    student_id = _get_authenticated_student_id()
    comment = comment.strip()
    if ticket_id < 1 or not comment or len(comment) > 5000:
        return "Provide a valid ticket number and a comment of up to 5000 characters."
    comment_id = university_db.add_student_ticket_comment(student_id, ticket_id, comment)
    if comment_id is None:
        return "No ticket with that number was found in your tickets."
    _log_action(student_id, "add_ticket_comment", f"Added comment to ticket #{ticket_id}.")
    return f"Comment added to ticket #{ticket_id} (comment #{comment_id})."


UNIVERSITY_TOOLS = [
    get_my_profile,
    get_my_courses,
    create_support_ticket,
    get_my_tickets,
    get_ticket_details,
    add_ticket_comment,
    search_university_knowledge,
]

UNIVERSITY_TOOLS_BY_NAME = {
    university_tool.name: university_tool for university_tool in UNIVERSITY_TOOLS
}
