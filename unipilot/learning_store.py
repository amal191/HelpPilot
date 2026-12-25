"""Student learning activity and local setup status for UniPilot."""

import json
from contextlib import closing
import sqlite3

from helppilot import config
from unipilot import university_db


def connect():
    conn = sqlite3.connect(config.DATA_DIR / "learning.sqlite", timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("""CREATE TABLE IF NOT EXISTS activity (
        id INTEGER PRIMARY KEY AUTOINCREMENT, student_id TEXT NOT NULL,
        kind TEXT NOT NULL, topic TEXT NOT NULL, details TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
    return conn


def record(student, kind, topic, details=None):
    with closing(connect()) as conn, conn:
        conn.execute("INSERT INTO activity(student_id,kind,topic,details) VALUES (?,?,?,?)",
                     (student, kind, topic[:150], json.dumps(details or {}, ensure_ascii=False)))


def activity(student, limit=100):
    with closing(connect()) as conn:
        rows = conn.execute("SELECT * FROM activity WHERE student_id=? ORDER BY id DESC LIMIT ?",
                            (student, limit)).fetchall()
    return [dict(row, details=json.loads(row["details"])) for row in rows]


def quiz_stats(student):
    """Aggregate every recorded attempt, independently of the recent activity list."""
    with closing(connect()) as conn:
        rows = conn.execute(
            "SELECT details FROM activity WHERE student_id=? AND kind='quiz_graded'", (student,)
        ).fetchall()
    attempts = [json.loads(row["details"]) for row in rows]
    return {
        "attempts": len(attempts),
        "correct": sum(int(a.get("correct", 0)) for a in attempts),
        "total": sum(int(a.get("total", 0)) for a in attempts),
    }

def students():
    with university_db.get_conn() as conn:
        return [dict(row) for row in conn.execute(
            "SELECT student_id, first_name, last_name FROM students ORDER BY student_id"
        ).fetchall()]


def setup_status():
    with university_db.get_conn() as conn:
        count = conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]
    try:
        import chromadb
        client = chromadb.PersistentClient(path=str(config.CHROMA_DIR / "unipilot"))
        indexed = client.get_collection("unipilot_kb").count()
    except Exception:
        indexed = 0
    return {"students": count, "indexed_chunks": indexed, "groq": bool(config.GROQ_API_KEY)}
