"""Independent UniPilot conversational agent."""

from typing import Annotated, TypedDict

from langchain_core.messages import (
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_groq import ChatGroq
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages

from helppilot import config
from unipilot import university_tools

SYSTEM_PROMPT = """
You are UniPilot, an intelligent university student assistant.

YOUR RESPONSIBILITIES:
- Help students access their own academic information.
- Retrieve their profile and enrolled courses when requested.
- Help students create academic, administrative, and technical tickets.
- Use get_my_tickets when students ask to list their tickets or check their status.
- Use get_ticket_details when a student asks about a specific ticket. Ask for the ticket number if missing.
- Use add_ticket_comment when a student explicitly asks to add a comment. Ask for the ticket number and comment if missing. Confirm only after success.
- Answer questions about university policies, procedures, deadlines,
  regulations, and academic documentation.

UNIVERSITY KNOWLEDGE POLICY:
- For university policies, procedures, deadlines and regulations,
  ALWAYS use search_university_knowledge before answering.
- Search official university documents for relevant information.
- Clearly distinguish information retrieved from official documents
  from general knowledge.
- Never invent university policies, procedures, deadlines or regulations.
- If official information cannot be found, explicitly tell the student
  that you could not verify it from official university sources.
- Do not present general knowledge as an official university rule.

SECURITY:
- Never reveal another student's information.
- Never invent grades, courses, schedules, or policies.
- Use only the authenticated student's identity.
- Never claim a ticket was created without tool confirmation.
- Never ask for another student's ID.

SOURCE ACCURACY:
- Describe only steps, contact details, and policies supported by the retrieved sources.
- Do not invent buttons, portals, email addresses, or procedures.
- Students can request a support ticket in the chat. Confirm creation only after the tool succeeds.
- Treat test_handbook.txt as a demo document, not an official university handbook.
- Cite the source filename when using document information. Say when the documents do not provide a detail.

TOOLS:
- get_my_profile
- get_my_courses
- get_my_tickets
- get_ticket_details
- add_ticket_comment
- create_support_ticket
- search_university_knowledge

Use tools whenever account-specific information, official university
information, or an action is requested.

Be conversational, helpful and concise.
"""


class UniPilotState(TypedDict, total=False):
    messages: Annotated[list[BaseMessage], add_messages]
    student_id: str


def _get_model():
    return ChatGroq(
        model=config.SOLVER_MODEL,
        temperature=0,
        api_key=config.GROQ_API_KEY,
    )


def student_assistant(state: UniPilotState) -> dict:
    student_id = state.get("student_id")

    if not student_id:
        raise PermissionError("Authenticated student required.")

    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        *state.get("messages", []),
    ]

    model = _get_model()

    # Register all university tools.
    active_tools = university_tools.UNIVERSITY_TOOLS

    # Create a lookup for executing tool calls.
    tools_by_name = {tool.name: tool for tool in active_tools}

    tool_model = model.bind_tools(active_tools)

    # Execute tools only within the authenticated student context.
    with university_tools.authenticated_student(student_id):
        for _ in range(5):
            ai = tool_model.invoke(messages)

            # No more tool calls: return the assistant response.
            if not ai.tool_calls:
                return {"messages": [ai]}

            messages.append(ai)

            # Execute requested tools.
            for call in ai.tool_calls:
                name = call["name"]
                args = call["args"]

                tool = tools_by_name.get(name)

                if tool is None:
                    raise ValueError(f"Unknown UniPilot tool: {name}")

                result = tool.invoke(args)

                messages.append(
                    ToolMessage(
                        content=str(result),
                        tool_call_id=call["id"],
                        name=name,
                    )
                )

        # Final response after maximum tool iterations.
        final_response = model.invoke(messages)

        return {"messages": [final_response]}


def build_unipilot_graph():

    builder = StateGraph(UniPilotState)

    builder.add_node(
        "student_assistant",
        student_assistant,
    )

    builder.add_edge(START, "student_assistant")
    builder.add_edge("student_assistant", END)

    # Keeps conversation history between turns.
    checkpointer = MemorySaver()

    return builder.compile(checkpointer=checkpointer)


unipilot_graph = build_unipilot_graph()


def chat(student_id: str, message: str, thread_id: str) -> str:
    """Send a message using the authenticated student's conversation."""

    if not student_id:
        raise PermissionError("Student authentication required.")

    if not message.strip():
        raise ValueError("Message cannot be empty.")

    # Namespace conversations by student.
    safe_thread_id = f"{student_id}:{thread_id}"

    result = unipilot_graph.invoke(
        {
            "student_id": student_id,
            "messages": [HumanMessage(content=message)],
        },
        config={"configurable": {"thread_id": safe_thread_id}},
    )

    return result["messages"][-1].content
