"""Local shared storage for the UniPilot study-room demo."""

import json
import sqlite3
import uuid
from contextlib import closing

from helppilot.config import DATA_DIR


def connect():
    connection = sqlite3.connect(DATA_DIR / "study_rooms.sqlite", timeout=10)
    connection.row_factory = sqlite3.Row
    connection.executescript("""
        CREATE TABLE IF NOT EXISTS rooms (
            code TEXT PRIMARY KEY, topic TEXT NOT NULL, language TEXT NOT NULL,
            board TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT, room_code TEXT NOT NULL,
            author TEXT NOT NULL, kind TEXT NOT NULL, body TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
    """)
    return connection


def empty_board():
    return {"title": "Shared whiteboard", "nodes": [], "edges": [], "strokes": []}


def create_room(topic, language):
    with closing(connect()) as connection, connection:
        code = uuid.uuid4().hex[:8].upper()
        connection.execute(
            "INSERT INTO rooms(code, topic, language, board) VALUES (?, ?, ?, ?)",
            (code, topic, language, json.dumps(empty_board())),
        )
    return code


def get_room(code):
    with closing(connect()) as connection:
        row = connection.execute("SELECT * FROM rooms WHERE code = ?", (code,)).fetchone()
    if row is None:
        return None
    room = dict(row)
    room["board"] = json.loads(room["board"])
    return room


def save_board(code, revision, board):
    with closing(connect()) as connection, connection:
        cursor = connection.execute(
            "UPDATE rooms SET board = ?, revision = revision + 1 WHERE code = ? AND revision = ?",
            (json.dumps(board, ensure_ascii=False), code, revision),
        )
        return cursor.rowcount == 1


def post_message(code, author, kind, body):
    with closing(connect()) as connection, connection:
        connection.execute(
            "INSERT INTO messages(room_code, author, kind, body) VALUES (?, ?, ?, ?)",
            (code, author, kind, body),
        )


def get_messages(code):
    with closing(connect()) as connection:
        rows = connection.execute(
            "SELECT author, kind, body FROM messages WHERE room_code = ? ORDER BY id DESC LIMIT 50",
            (code,),
        ).fetchall()
    return [dict(row) for row in reversed(rows)]
