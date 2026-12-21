"""HelpPilot — Streamlit demo UI (two roles, async approval).

This single app serves TWO different humans, switched via the sidebar role toggle —
because in reality a customer never approves their own refund:

  👤 Customer  — chats with the agent. When the AI proposes a sensitive action
                 (a refund), the customer is told a specialist will review it and
                 the conversation ENDS for them; they are never blocked. Later,
                 once staff decide, the outcome shows up as a follow-up message.

  🧑‍💼 Staff    — sees the pending-approval QUEUE (the `approvals` table). Each item
                 shows what the AI proposed, with full context, and Approve/Reject
                 resumes that durable thread out-of-band via Command(resume=...).

This works because LangGraph's interrupt() pauses the run to the SQLite checkpoint
(keyed by thread_id) and returns control right away, so the staff decision can
happen seconds or hours later, from this other view or process.

Run:  streamlit run app.py
"""

from __future__ import annotations

import uuid

import streamlit as st

from helppilot import config, db, graph

st.set_page_config(page_title="HelpPilot", page_icon="🛟", layout="wide")


# ------------------------------------------------------------- cached data ---


@st.cache_resource
def get_app():
    """One compiled graph (with its SQLite checkpointer) shared across reruns."""
    db.init_db()
    db.seed_demo_data()
    return graph.get_app()


@st.cache_data
def list_customers() -> list[tuple[str, str]]:
    with db.get_conn() as conn:
        return [
            (r["id"], r["name"])
            for r in conn.execute("SELECT id, name FROM customers ORDER BY id")
        ]


@st.cache_data
def customer_name(customer_id: str) -> str:
    with db.get_conn() as conn:
        row = conn.execute(
            "SELECT name FROM customers WHERE id = ?", (customer_id,)
        ).fetchone()
    return row["name"] if row else customer_id


@st.cache_data
def orders_for(customer_id: str) -> list[dict]:
    with db.get_conn() as conn:
        return [
            dict(r)
            for r in conn.execute(
                "SELECT id, item, amount, status FROM orders WHERE customer_id = ? ORDER BY id",
                (customer_id,),
            )
        ]


# Suggested prompt per order status, so testing is copy-paste.
_SUGGEST = {
    "lost": "my package never arrived, order {oid}",
    "in_transit": "where is my order {oid}?",
    "delivered": "I want a refund on {oid}, I changed my mind",
    "processing": "when will my order {oid} ship?",
}


def new_thread() -> None:
    """Start a fresh conversation without losing pending async notifications."""
    st.session_state.thread_id = f"ui-{uuid.uuid4().hex[:8]}"
    st.session_state.messages = []
    # Keep awaiting items: staff may still be reviewing older customer threads.
    st.session_state.setdefault("awaiting", [])
    st.session_state.last_state = {}


def actions_for_thread(thread_id: str) -> list[dict]:
    with db.get_conn() as conn:
        rows = conn.execute(
            "SELECT action, payload, created_at FROM actions_log WHERE thread_id = ? ORDER BY id",
            (thread_id,),
        ).fetchall()
    return [dict(r) for r in rows]


# ------------------------------------------------------------- state init ----

if "thread_id" not in st.session_state:
    new_thread()
if "role" not in st.session_state:
    st.session_state.role = "👤 Customer"

app = get_app()


# ============================================================= CUSTOMER =======


def check_for_updates(customer_id: str) -> int:
    """Surface resolved refunds for the currently selected customer only."""
    awaiting = st.session_state.get("awaiting", [])
    if not awaiting:
        return 0

    pending_threads = {p["thread_id"] for p in db.get_pending_approvals()}
    surfaced = 0
    still_waiting = []

    for item in awaiting:
        # Preserve notifications belonging to another selected customer.
        if item.get("customer_id") != customer_id:
            still_waiting.append(item)
            continue

        if item["thread_id"] in pending_threads:
            still_waiting.append(item)
            continue

        resp = db.latest_response_for_thread(item["thread_id"])
        if resp:
            st.session_state.messages.append(
                {"role": "assistant", "content": "📬 " + resp["reply"]}
            )
            surfaced += 1
        else:
            # The approval may have been decided but the final response is not
            # persisted yet. Keep polling on the next rerun.
            still_waiting.append(item)

    st.session_state.awaiting = still_waiting
    return surfaced


def render_customer(customer_id: str) -> None:
    st.title("💬 Customer Support Chat")

    if not config.GROQ_API_KEY:
        st.error("GROQ_API_KEY is not set. Add it to `.env` and restart to chat.")

    # Poll for staff decisions that landed since the last interaction.
    check_for_updates(customer_id)

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    customer_awaiting = [
        item
        for item in st.session_state.get("awaiting", [])
        if item.get("customer_id") == customer_id
    ]

    if customer_awaiting:
        count = len(customer_awaiting)
        st.info(
            f"⏳ {count} request{'s' if count > 1 else ''} with our team. "
            "You can keep chatting — we'll post the outcome here."
        )
        if st.button("🔄 Check for updates"):
            st.rerun()

    if prompt := st.chat_input("Ask about an order, refund, or policy…"):
        st.session_state.messages.append({"role": "user", "content": prompt})

        with st.spinner("Thinking… (triage → solver → review)"):
            res = graph.run_turn(
                prompt, customer_id, st.session_state.thread_id, app=app
            )

        st.session_state.last_state = res.get("state", {})

        if res["status"] == "interrupted":
            # Sensitive action → hand off to staff. The customer cannot approve it.
            info = res["interrupt"]
            ref = f"A-{info.get('approval_id')}"
            acknowledgement = (
                "✅ Thanks — I've looked into this and a specialist is reviewing your "
                f"request now (ref **{ref}**). You'll get an update here shortly; no need "
                "to wait."
            )
            st.session_state.messages.append(
                {"role": "assistant", "content": acknowledgement}
            )
            st.session_state.awaiting.append(
                {
                    "thread_id": st.session_state.thread_id,
                    "customer_id": customer_id,
                    "ref": ref,
                    "order_id": info.get("order_id"),
                    "amount": info.get("amount"),
                }
            )
            # A new thread lets the customer continue while staff review the old one.
            st.session_state.thread_id = f"ui-{uuid.uuid4().hex[:8]}"
        else:
            st.session_state.messages.append(
                {
                    "role": "assistant",
                    "content": res["state"].get("final_reply", "(no reply)"),
                }
            )

        st.rerun()


# ================================================================ STAFF ========


def render_staff() -> None:
    st.title("🧑‍💼 Staff — Approval Queue")
    st.caption(
        "Sensitive actions the AI proposed. Approve to execute the refund; "
        "reject to decline. Each decision resumes a durable, paused agent run."
    )

    pending = db.get_pending_approvals()

    if not pending:
        st.success("🎉 Queue is clear — no approvals waiting.")
        if st.button("🔄 Refresh"):
            st.rerun()
        return

    st.markdown(f"**{len(pending)}** awaiting decision:")

    for approval in pending:
        thread_id = approval["thread_id"]
        payload = approval["payload"]

        # Read what the AI proposed for this paused thread (no side effects).
        state = graph.peek_state(thread_id, app=app)
        customer_id = state.get("customer_id", "?")
        proposed = state.get("proposed_response", "")
        citations = state.get("citations", [])

        with st.container(border=True):
            st.markdown(
                f"### 💸 Refund ${payload.get('amount')} — "
                f"order `{payload.get('order_id')}`"
            )
            st.markdown(
                f"**Customer:** {customer_name(customer_id)} (`{customer_id}`) · "
                f"ref **A-{approval['id']}** · thread `{thread_id}`"
            )

            if proposed:
                with st.expander(
                    "🤖 What the AI drafted for the customer", expanded=True
                ):
                    st.markdown(proposed)

            if citations:
                st.caption(
                    "Grounded in: "
                    + ", ".join(f"`{citation}`" for citation in citations)
                )

            col_approve, col_reject, _ = st.columns([1, 1, 3])

            if col_approve.button(
                "✅ Approve", key=f"ap-{approval['id']}", type="primary"
            ):
                with st.spinner("Issuing refund and finalizing reply…"):
                    graph.resume_turn(
                        thread_id, approved=True, decided_by="staff", app=app
                    )
                st.toast(f"Approved A-{approval['id']} — refund issued.", icon="✅")
                st.rerun()

            if col_reject.button("❌ Reject", key=f"rj-{approval['id']}"):
                with st.spinner("Declining and finalizing reply…"):
                    graph.resume_turn(
                        thread_id, approved=False, decided_by="staff", app=app
                    )
                st.toast(f"Rejected A-{approval['id']}.", icon="❌")
                st.rerun()


# ------------------------------------------------------------- sidebar -------

with st.sidebar:
    st.header("🛟 HelpPilot")
    st.caption("LangGraph · Groq · Chroma+reranker · LangSmith")

    st.session_state.role = st.radio(
        "View as",
        ["👤 Customer", "🧑‍💼 Staff"],
        index=0 if st.session_state.role == "👤 Customer" else 1,
        help="Two humans, one agent: customers chat; staff approve sensitive actions.",
    )
    is_customer = st.session_state.role == "👤 Customer"

    # A live badge so staff always know the queue depth.
    queue_depth = len(db.get_pending_approvals())
    if queue_depth:
        st.warning(f"🔔 {queue_depth} approval(s) in the staff queue")


customer_id = None

if is_customer:
    customers = list_customers()

    if not customers:
        st.error("No customers found in the database.")
        st.stop()

    labels = [f"{customer_id} — {name}" for customer_id, name in customers]

    selected_index = st.selectbox(
        "You are",
        range(len(customers)),
        format_func=lambda index: labels[index],
    )

    selected_customer_id = customers[selected_index][0]

    # Switching customer starts a clean chat but preserves pending notifications.
    if st.session_state.get("customer_id") != selected_customer_id:
        st.session_state.customer_id = selected_customer_id
        new_thread()

    customer_id = selected_customer_id

    if st.button("🔄 New conversation", use_container_width=True):
        new_thread()
        st.rerun()

    # Test-data cheat sheet: this customer's orders + copy-paste prompts.
    st.divider()
    st.subheader("🧪 This customer's orders")

    status_emoji = {
        "lost": "📦❌",
        "in_transit": "🚚",
        "delivered": "✅",
        "processing": "⏳",
    }

    for order in orders_for(customer_id):
        st.markdown(
            f"{status_emoji.get(order['status'], '•')} **{order['id']}** — "
            f"{order['item']} · ${order['amount']:.2f} · `{order['status']}`"
        )

        suggested_prompt = _SUGGEST.get(order["status"])
        if suggested_prompt:
            st.caption(f"try: “{suggested_prompt.format(oid=order['id'])}”")

    with st.expander("📚 All test data (every customer & order)"):
        for cid, name in list_customers():
            st.markdown(f"**{cid} — {name}**")

            for order in orders_for(cid):
                st.caption(
                    f"{order['id']} · {order['item']} · "
                    f"${order['amount']:.2f} · {order['status']}"
                )

    # Trace panel is outside the test-data expander so it remains independently visible.
    st.divider()
    st.subheader("🔎 Trace panel")
    state = st.session_state.get("last_state", {})

    if state:
        if state.get("route"):
            st.markdown(f"**Triage route:** `{state['route']}`")
            if state.get("triage_reason"):
                st.caption(state["triage_reason"])

        for tool_call in state.get("tool_calls") or []:
            st.markdown(f"- `{tool_call['name']}` {tool_call.get('args', {})}")

        if state.get("citations"):
            st.markdown(
                "**Citations:** "
                + ", ".join(f"`{citation}`" for citation in state["citations"])
            )

        review = state.get("review") or {}
        if review:
            reviewer_status = "✅ approved" if review.get("approved") else "❌ rejected"
            st.markdown(f"**Reviewer:** {reviewer_status}")

    st.divider()

    if config.setup_tracing():
        st.success("LangSmith tracing ON")
        st.markdown("[Open LangSmith ↗](https://smith.langchain.com/)")
    else:
        st.caption("LangSmith tracing off (set keys in .env)")


# ------------------------------------------------------------- main pane -----

if is_customer:
    render_customer(customer_id)
else:
    render_staff()
