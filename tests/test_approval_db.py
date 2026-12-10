import pytest

from helppilot import config, db


@pytest.fixture
def isolated_db(tmp_path, monkeypatch):
    test_db = tmp_path / "test_helppilot.db"
    monkeypatch.setattr(config, "DB_PATH", test_db)
    db.init_db()
    return test_db


def test_record_approval_creates_pending_approval(isolated_db):
    approval_id = db.record_approval(
        "thread-001",
        "issue_refund",
        {"order_id": "ORD-001", "amount": 100.0},
    )

    pending = db.get_pending_approvals()

    assert len(pending) == 1
    assert pending[0]["id"] == approval_id
    assert pending[0].get("status", True)
    assert pending[0]["payload"]["order_id"] == "ORD-001"


def test_record_approval_reuses_existing_pending_approval(isolated_db):
    first_id = db.record_approval(
        "thread-001",
        "issue_refund",
        {"order_id": "ORD-001", "amount": 100.0},
    )

    second_id = db.record_approval(
        "thread-001",
        "issue_refund",
        {"order_id": "ORD-001", "amount": 100.0},
    )

    assert first_id == second_id
    assert len(db.get_pending_approvals()) == 1


def test_decide_approval_marks_request_as_approved(isolated_db):
    approval_id = db.record_approval(
        "thread-001",
        "issue_refund",
        {"order_id": "ORD-001", "amount": 100.0},
    )

    db.decide_approval(approval_id, approved=True, decided_by="staff")

    with db.get_conn() as conn:
        approval = conn.execute(
            "SELECT status, decided_by, decided_at FROM approvals WHERE id = ?",
            (approval_id,),
        ).fetchone()

    assert approval["status"] == "approved"
    assert approval["decided_by"] == "staff"
    assert approval["decided_at"] is not None


def test_decide_approval_marks_request_as_rejected(isolated_db):
    approval_id = db.record_approval(
        "thread-002",
        "issue_refund",
        {"order_id": "ORD-002", "amount": 50.0},
    )

    db.decide_approval(approval_id, approved=False, decided_by="staff")

    with db.get_conn() as conn:
        approval = conn.execute(
            "SELECT status, decided_by FROM approvals WHERE id = ?",
            (approval_id,),
        ).fetchone()

    assert approval["status"] == "rejected"
    assert approval["decided_by"] == "staff"
