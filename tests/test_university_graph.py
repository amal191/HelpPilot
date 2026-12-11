import pytest
from langchain_core.messages import AIMessage

from unipilot import graph as graph_module


def test_chat_isolates_conversations_by_student(monkeypatch):
    captured_configs = []

    class FakeGraph:
        def invoke(self, state, config):
            captured_configs.append(config)
            return {
                "messages": [
                    AIMessage(content="Test response")
                ]
            }

    monkeypatch.setattr(
        graph_module,
        "unipilot_graph",
        FakeGraph(),
    )

    response_a = graph_module.chat(
        "STU001", "Hello", "shared-session"
    )

    response_b = graph_module.chat(
        "STU002", "Hello", "shared-session"
    )

    assert response_a == "Test response"
    assert response_b == "Test response"

    thread_a = captured_configs[0]["configurable"]["thread_id"]
    thread_b = captured_configs[1]["configurable"]["thread_id"]

    assert thread_a == "STU001:shared-session"
    assert thread_b == "STU002:shared-session"
    assert thread_a != thread_b


def test_chat_rejects_missing_student():
    with pytest.raises(PermissionError):
        graph_module.chat("", "Hello", "session-1")


def test_chat_rejects_empty_message():
    with pytest.raises(ValueError):
        graph_module.chat("STU001", "   ", "session-1")