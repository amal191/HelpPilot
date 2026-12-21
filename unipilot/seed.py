from unipilot import university_db


def seed_university_db():
    university_db.init_university_db()

    departments = [
        ("Computer Science", "Computing and information technology"),
        ("Business Administration", "Management and business"),
        ("Engineering", "Engineering and applied sciences"),
        ("Mathematics", "Mathematics and statistics"),
    ]

    students = [
        (
            "STU001",
            "Alice",
            "Johnson",
            "alice@university.demo",
            "Computer Science",
            2023,
        ),
        (
            "STU002",
            "John",
            "Smith",
            "john@university.demo",
            "Business Administration",
            2022,
        ),
        ("STU003", "Sarah", "Williams", "sarah@university.demo", "Engineering", 2024),
        ("STU004", "Michael", "Brown", "michael@university.demo", "Mathematics", 2023),
    ]

    with university_db.get_conn() as conn:
        conn.executemany(
            "INSERT OR IGNORE INTO departments (name, description) VALUES (?, ?)",
            departments,
        )

        department_ids = {
            row["name"]: row["department_id"]
            for row in conn.execute(
                "SELECT department_id, name FROM departments"
            ).fetchall()
        }

        conn.executemany(
            """
            INSERT OR IGNORE INTO students (
                student_id, first_name, last_name, email,
                department_id, enrollment_year
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    student_id,
                    first_name,
                    last_name,
                    email,
                    department_ids[department],
                    year,
                )
                for student_id, first_name, last_name, email, department, year in students
            ],
        )

        courses = [
            (
                "CS101",
                "Introduction to Programming",
                "Programming fundamentals",
                "Computer Science",
                "Fall",
                "2026-2027",
            ),
            (
                "CS102",
                "Database Systems",
                "Relational databases and SQL",
                "Computer Science",
                "Fall",
                "2026-2027",
            ),
            (
                "CS103",
                "Artificial Intelligence",
                "Introduction to AI",
                "Computer Science",
                "Spring",
                "2026-2027",
            ),
            (
                "BUS101",
                "Principles of Management",
                "Management fundamentals",
                "Business Administration",
                "Fall",
                "2026-2027",
            ),
            (
                "BUS102",
                "Business Analytics",
                "Data-driven business decisions",
                "Business Administration",
                "Spring",
                "2026-2027",
            ),
            (
                "ENG101",
                "Engineering Mathematics",
                "Mathematical methods",
                "Engineering",
                "Fall",
                "2026-2027",
            ),
            (
                "ENG102",
                "Programming for Engineers",
                "Computational engineering",
                "Engineering",
                "Spring",
                "2026-2027",
            ),
            (
                "MTH101",
                "Calculus I",
                "Differential calculus",
                "Mathematics",
                "Fall",
                "2026-2027",
            ),
        ]

        conn.executemany(
            """
            INSERT OR IGNORE INTO courses (
                course_id, title, description, department_id,
                semester, academic_year
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    course_id,
                    title,
                    description,
                    department_ids[department],
                    semester,
                    year,
                )
                for course_id, title, description, department, semester, year in courses
            ],
        )

        enrollments = [
            ("STU001", "CS101", "completed", "A"),
            ("STU001", "CS102", "enrolled", None),
            ("STU001", "CS103", "enrolled", None),
            ("STU002", "BUS101", "completed", "B+"),
            ("STU002", "BUS102", "enrolled", None),
            ("STU003", "ENG101", "enrolled", None),
            ("STU003", "ENG102", "enrolled", None),
            ("STU004", "MTH101", "completed", "A-"),
        ]

        conn.executemany(
            """
            INSERT OR IGNORE INTO enrollments (
                student_id, course_id, status, grade
            )
            VALUES (?, ?, ?, ?)
            """,
            enrollments,
        )

    print("UniPilot database seeded successfully.")


if __name__ == "__main__":
    seed_university_db()
