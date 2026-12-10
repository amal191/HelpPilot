import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command

from helppilot import config, db, graph


@pytest.fixture
def approval_app(tmp_path, monkeypatch):
    test_db = tmp_path / "test_helppilot.db"
    monkeypatch.setattr(config, "DB_PATH", test_db)
    db.init_db()

    workflow = StateGraph(graph.AgentState)
    workflow.add_node("approval", graph.approval_node)
    workflow.add_edge(START, "approval")
    workflow.add_edge("approval", END)

    app = workflow.compile(checkpointer=InMemorySaver())

    return app


def initial_state(thread_id):
    return {
        "thread_id": thread_id,
        "proposed_action": {
            "action": "issue_refund",
            "order_id": "ORD-001",
            "amount": 100.0,
        },
    }


def test_pending_approval_pauses_execution(approval_app):
    config_run = {"configurable": {"thread_id": "thread-001"}}

    result = approval_app.invoke(initial_state("thread-001"), config_run)

    assert "__interrupt__" in result

    pending = db.get_pending_approvals()

    assert len(pending) == 1
    assert pending[0].get("status", True)
    assert pending[0]["payload"]["order_id"] == "ORD-001"

    with db.get_conn() as conn:
        refunds = conn.execute(
            "SELECT COUNT(*) FROM actions_log WHERE action = 'issue_refund'"
        ).fetchone()[0]

    assert refunds == 0


def test_approved_request_executes_refund_once(approval_app):
    config_run = {"configurable": {"thread_id": "thread-002"}}

    approval_app.invoke(initial_state("thread-002"), config_run)
    result = approval_app.invoke(
        Command(resume={"approved": True, "decided_by": "staff"}),
        config_run,
    )

    assert result["approval_decision"] == "approved"
    assert result["action_result"]["status"] == "refunded"

    with db.get_conn() as conn:
        refunds = conn.execute(
            "SELECT COUNT(*) FROM actions_log WHERE action = 'issue_refund'"
        ).fetchone()[0]

        approval = conn.execute(
            "SELECT status, decided_by FROM approvals WHERE thread_id = ?",
            ("thread-002",),
        ).fetchone()

    assert refunds == 1
    assert approval["status"] == "approved"
    assert approval["decided_by"] == "staff"


def test_rejected_request_never_executes_refund(approval_app):
    config_run = {"configurable": {"thread_id": "thread-003"}}

    approval_app.invoke(initial_state("thread-003"), config_run)

    result = approval_app.invoke(
        Command(resume={"approved": False, "decided_by": "staff"}),
        config_run,
    )

    assert result["approval_decision"] == "rejected"
    assert result["action_result"]["status"] == "refund_rejected"

    with db.get_conn() as conn:
        refunds = conn.execute(
            "SELECT COUNT(*) FROM actions_log WHERE action = 'issue_refund'"
        ).fetchone()[0]

        approval = conn.execute(
            "SELECT status FROM approvals WHERE thread_id = ?",
            ("thread-003",),
        ).fetchone()

    assert refunds == 0
    assert approval["status"] == "rejected"


def test_resuming_does_not_duplicate_approval(approval_app):
    config_run = {"configurable": {"thread_id": "thread-004"}}

    approval_app.invoke(initial_state("thread-004"), config_run)
    approval_app.invoke(
        Command(resume={"approved": True, "decided_by": "staff"}),
        config_run,
    )

    with db.get_conn() as conn:
        count = conn.execute(
            "SELECT COUNT(*) FROM approvals WHERE thread_id = ?",
            ("thread-004",),
        ).fetchone()[0]

    assert count == 1
