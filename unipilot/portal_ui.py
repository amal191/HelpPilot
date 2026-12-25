"""Visual language and dashboard components for UniPilot."""

import streamlit as st


STYLES = """
<style>
:root {
  --ink: #f5f1eb;
  --muted: #bcb6b1;
  --violet: #b91e35;
  --line: #363137;
  --surface: #1d1b20;
}
[data-testid="stAppViewContainer"] {
  background: radial-gradient(ellipse at 95% 0%, #42151d 0%, transparent 34%),
              linear-gradient(155deg, #101012, #151417 70%, #1a181b);
  color: var(--ink);
}
[data-testid="stHeader"] { background: transparent; }
[data-testid="stMainBlockContainer"] { max-width: 1320px; padding-top: 2.4rem; padding-bottom: 5rem; }
[data-testid="stSidebar"] {
  background: linear-gradient(175deg, #1d1b20, #19171b);
  border-right: 1px solid var(--line);
}
[data-testid="stSidebar"] [data-testid="stSidebarContent"] { padding-top: 1rem; }
[data-testid="stSidebar"] .stButton button { justify-content: flex-start; }
[data-testid="stSidebar"] hr { margin: .75rem 0; border-color: var(--line); }
.stButton button, .stFormSubmitButton button {
  border-radius: 12px; font-weight: 600; min-height: 2.65rem;
  transition: box-shadow .18s ease, transform .18s ease, border-color .18s ease;
}
.stButton button:hover, .stFormSubmitButton button:hover {
  transform: translateY(-1px); border-color: #e34955;
  box-shadow: 0 5px 16px #b91e3540;
}
.stButton button:focus-visible, .stFormSubmitButton button:focus-visible {
  outline: 3px solid #e5b963; outline-offset: 2px;
}
.stButton button[kind="primary"], .stFormSubmitButton button[kind="primary"] {
  background: linear-gradient(110deg, #a9182d, #cf2940); color: white; border-color: transparent;
}
[data-testid="stVerticalBlockBorderWrapper"] {
  background: var(--surface); border-color: var(--line) !important;
  border-radius: 19px !important; box-shadow: 0 5px 18px #00000050;
}
[data-testid="stChatMessage"] {
  background: #1d1b20; border: 1px solid var(--line); border-radius: 16px;
  box-shadow: 0 3px 12px #00000040;
}
[data-testid="stChatInput"] { border-radius: 16px; }
[data-testid="stExpander"] { border-radius: 14px; border-color: var(--line); background: #211e23; }
.up-brand { display:flex; align-items:center; gap:12px; margin: 0 0 18px; }
.up-logo {
  width:42px; height:42px; border-radius:14px; display:grid; place-items:center;
  background:linear-gradient(135deg,#a9182d,#d52b40); color:white;
  box-shadow:0 5px 14px #b91e3545; font-size:23px; font-weight:800;
}
.up-brand-name { font-size:23px; font-weight:800; letter-spacing:-1px; line-height:1.1; }
.up-brand-sub { font-size:12px; color:var(--muted); margin-top:3px; }
.up-nav-label { font-size:11px; font-weight:800; letter-spacing:1.6px; color:#d4ae68; margin:16px 0 5px; }
.up-hero {
  position:relative; overflow:hidden; min-height:245px; border-radius:26px; isolation:isolate;
  background:radial-gradient(ellipse at 85% 25%,#6c1424 0%,transparent 38%),
             linear-gradient(115deg,#111113 0%,#271318 55%,#4d1420 100%);
  box-shadow:0 12px 30px #00000055; color:#fff; padding:30px 34px;
}
.up-hero:before {
  content:""; position:absolute; inset:0; z-index:-1; opacity:.22;
  background-image:linear-gradient(#d9aa6333 1px,transparent 1px),linear-gradient(90deg,#d9aa6333 1px,transparent 1px);
  background-size:28px 28px; mask-image:linear-gradient(90deg,transparent 28%,black);
}
.up-hero-copy { position:relative; z-index:2; max-width:65%; }
.up-kicker {
  display:inline-flex; align-items:center; gap:7px; font-size:11px; font-weight:750;
  letter-spacing:1.6px; text-transform:uppercase; border-radius:30px;
  padding:6px 11px; color:#e9c985; background:#d4a55018; border:1px solid #d4a55055;
}
.up-hero h1 { color:#fff; font-size:clamp(32px,4.4vw,61px); line-height:1.04; letter-spacing:-.055em; margin:15px 0 10px; padding:0; }
.up-hero p { color:#e8d9d6; font-size:clamp(15px,1.5vw,19px); line-height:1.5; margin:0; }
.up-orbit { position:absolute; width:230px; height:230px; right:8%; top:50%; transform:translateY(-50%); pointer-events:none; }
.up-ring { position:absolute; inset:12%; border:1px solid #dfb4689a; border-radius:50%; transform:rotate(-28deg) scaleY(.68); }
.up-ring.r2 { inset:2%; transform:rotate(48deg) scaleY(.68); }
.up-ring.r3 { inset:23%; transform:rotate(85deg) scaleY(.75); }
.up-core {
  position:absolute; inset:34%; border-radius:23px; transform:rotate(-16deg);
  background:linear-gradient(140deg,#e65059,#b91e35 50%,#efaa59);
  box-shadow:0 0 38px #b91e3570, inset 0 0 12px #ffffff40;
}
.up-dot { position:absolute; width:11px; height:11px; border-radius:50%; background:#e2b760; box-shadow:0 0 14px #d9aa63; }
.up-dot.d1 { top:17%; left:25%; } .up-dot.d2 { bottom:20%; right:12%; background:#ef5360; }
.up-section { margin:24px 0 8px; }
.up-section h2 { font-size:26px; line-height:1.2; letter-spacing:-.035em; margin:0 0 3px; padding:0; color:var(--ink); }
.up-section p, .up-card p { color:var(--muted); margin:0; line-height:1.48; }
.up-card { min-height:125px; }
.up-card-icon { display:grid; place-items:center; width:42px; height:42px; border-radius:13px; font-size:22px; margin-bottom:10px; }
.up-card-icon { transition:transform .18s ease; }
[data-testid="stVerticalBlockBorderWrapper"]:hover .up-card-icon { transform:translateY(-3px) rotate(-5deg); }
.up-card h3 { margin:0 0 5px; padding:0; font-size:19px; letter-spacing:-.025em; color:var(--ink); }
.up-card p { font-size:14px; }
.up-stats { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:10px; margin:4px 0 12px; }
.up-stat { background:#1d1b20; border:1px solid #363137; border-top:2px solid #b91e35;
  border-radius:14px; padding:12px 14px; display:flex; flex-direction:column; gap:3px; }
.up-stat strong { color:#f5f1eb; font-size:clamp(22px,3vw,34px); line-height:1.1; }
.up-stat span { color:#bcb6b1; font-size:13px; }
.up-page-title { border-left:4px solid #b91e35; padding:4px 0 4px 15px; margin:0 0 17px; }
.up-page-title span { font-size:11px; font-weight:800; color:#dcb56b; letter-spacing:1.4px; text-transform:uppercase; }
.up-page-title h2 { margin:1px 0 0; padding:0; font-size:30px; letter-spacing:-.04em; }
@media (max-width: 700px) {
  .up-stats { gap:6px; }
  .up-stat { padding:9px 7px; }
  .up-stat span { font-size:11px; }
  [data-testid="stMainBlockContainer"] { padding:1.6rem 1rem 4rem; }
  .up-hero { padding:22px; min-height:190px; }
  .up-hero-copy { max-width:76%; }
  .up-orbit { width:105px; height:105px; right:2%; opacity:.75; }
  .up-core { border-radius:10px; }
  .up-dot { width:7px; height:7px; }
}
@media (prefers-reduced-motion: reduce) {
  *, *:before, *:after { transition:none !important; animation:none !important; }
}
</style>
"""

TOOLS = [
    ("journey", "🧭", "Learning Journey", "Connect a lecture, tutor explanation, quiz and study room.", "#43202a"),
    ("study", "🧑‍🏫", "AI Study Room", "Collaborate on a shared whiteboard and ask the tutor to draw concept maps.", "#43202a"),
    ("voice", "🎙️", "Voice Tutor", "Explore a lesson with spoken explanations in your preferred language.", "#392127"),
    ("lecture", "📄", "Lecture Detective", "Turn lecture files into summaries, concepts and revision questions.", "#3b2727"),
    ("quiz", "🧠", "AI Quiz", "Practice with questions generated from your study material.", "#3c2e20"),
    ("escape", "🧩", "Learning Escape Room", "Solve subject puzzles and unlock the next stage.", "#412129"),
]


def apply_styles():
    st.markdown(STYLES, unsafe_allow_html=True)


def brand():
    st.markdown(
        '<div class="up-brand"><div class="up-logo">U</div><div>'
        '<div class="up-brand-name">UniPilot</div><div class="up-brand-sub">Student workspace</div>'
        '</div></div>', unsafe_allow_html=True,
    )


def page_title(title, category="Learning workspace"):
    # Titles and categories are supplied by the application.
    st.markdown(
        f'<div class="up-page-title"><span>{category}</span><h2>{title}</h2></div>',
        unsafe_allow_html=True,
    )


def section(title, subtitle):
    st.markdown(
        f'<div class="up-section"><h2>{title}</h2><p>{subtitle}</p></div>',
        unsafe_allow_html=True,
    )


def dashboard(navigate):
    st.markdown("""
    <div class="up-hero">
      <div class="up-hero-copy">
        <div class="up-kicker">✦ &nbsp; Student workspace</div>
        <h1>Your learning hub</h1>
        <p>Study, practice and collaborate with an AI tutor built for your university journey.</p>
      </div>
      <div class="up-orbit" aria-hidden="true">
        <div class="up-ring"></div><div class="up-ring r2"></div><div class="up-ring r3"></div>
        <div class="up-core"></div><div class="up-dot d1"></div><div class="up-dot d2"></div>
      </div>
    </div>
    """, unsafe_allow_html=True)
    a, b = st.columns([1, 1])
    with a:
        st.button("💬 Ask UniPilot", type="primary", use_container_width=True,
                  on_click=navigate, args=("chat",), key="hero_chat")
    with b:
        st.button("🧑‍🏫 Open study room", use_container_width=True,
                  on_click=navigate, args=("study",), key="hero_study")
    from unipilot.learning_journey import dashboard as learning_dashboard
    learning_dashboard()
    st.button("🧭 Continue a learning journey", type="primary", use_container_width=True,
              on_click=navigate, args=("journey",), key="dashboard_journey")
    section("Explore learning tools", "Choose a workspace to start studying.")
    categories = {"All tools": set(t[0] for t in TOOLS), "Collaborate": {"study"},
                  "Understand": {"voice", "lecture"}, "Practice": {"quiz", "escape"}}
    filter_col, search_col = st.columns([2, 1])
    with filter_col:
        category = st.radio("Tool category", list(categories), horizontal=True, label_visibility="collapsed")
    with search_col:
        search = st.text_input("Find a tool", placeholder="Search tools…", label_visibility="collapsed")
    visible = [t for t in TOOLS if t[0] in categories[category]
               and search.strip().casefold() in " ".join(t[2:4]).casefold()]
    if not visible:
        st.info("No tools match this search. Try another word or category.")
    for start in range(0, len(visible), 3):
        columns = st.columns(3)
        for column, tool in zip(columns, visible[start:start + 3]):
            route, icon, title, description, color = tool
            with column:
                with st.container(border=True):
                    st.markdown(
                        f'<div class="up-card"><div class="up-card-icon" style="background:{color}">{icon}</div>'
                        f'<h3>{title}</h3><p>{description}</p></div>', unsafe_allow_html=True,
                    )
                    st.button("Open workspace →", key=f"open_{route}", use_container_width=True,
                              on_click=navigate, args=(route,))
    section("Student services", "Quick access to your university information.")
    columns = st.columns(3)
    for column, title, route in zip(columns, ("📚 My courses", "👤 My profile", "🎫 Support tickets"),
                                    ("courses", "profile", "tickets")):
        with column:
            st.button(title, use_container_width=True, on_click=navigate, args=(route,))
