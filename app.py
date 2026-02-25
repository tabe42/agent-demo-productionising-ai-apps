"""
Streamlit UI for the Bug Investigator Agent (LangChain edition).
Run: streamlit run app.py
"""

from __future__ import annotations

import os
import time
from typing import Any

import streamlit as st
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import AIMessage, ToolMessage

from agent import build_agent, flush_langfuse
from agent.config import MAX_TURNS

# ─────────────────────────────────────────────
# Page Config
# ─────────────────────────────────────────────

st.set_page_config(
    page_title="Bug Investigator Agent",
    page_icon="🔍",
    layout="wide",
)

# ─────────────────────────────────────────────
# Preset Bug Reports
# ─────────────────────────────────────────────

PRESET_BUGS: dict[str, str] = {
    "Select a preset...": "",
    "🔢 Discount Bug": (
        "Order discount calculation is wrong. A 10% discount on a $100 order "
        "returns -$900 instead of $90. The test test_order_discount is failing."
    ),
    "📧 Email Lookup Bug": (
        "UserService.get_by_email fails with KeyError even when the user exists. "
        "Registering with Alice@Example.COM and looking up alice@example.com throws KeyError."
    ),
    "📊 Sorting Bug": (
        "top_spenders returns the lowest spenders instead of the highest. "
        "test_top_spenders is failing."
    ),
}

# ─────────────────────────────────────────────
# Session State
# ─────────────────────────────────────────────

defaults: dict[str, Any] = {
    "turns": [],
    "running": False,
    "final_summary": None,
    "start_time": None,
    "elapsed": 0,
}
for key, val in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = val

# ─────────────────────────────────────────────
# Sidebar
# ─────────────────────────────────────────────

with st.sidebar:
    st.header("⚙️ Configuration")

    repo_path = st.text_input(
        "Repository Path",
        value="./test_buggy_repo",
        help="Path to the Python repo to investigate",
    )
    st.divider()

    preset = st.selectbox("Preset Bug Reports", list(PRESET_BUGS.keys()))
    custom_bug = st.text_area(
        "Or write a custom bug report:",
        height=120,
        placeholder="Describe the bug here...",
    )
    max_turns = st.slider("Max Turns", min_value=5, max_value=30, value=MAX_TURNS)

    st.divider()

    start_button = st.button(
        "🚀 Start Investigation",
        type="primary",
        use_container_width=True,
        disabled=st.session_state.running,
    )

    if st.session_state.turns:
        if st.button("🗑️ Clear Results", use_container_width=True):
            for key, val in defaults.items():
                st.session_state[key] = val
            st.rerun()

# ─────────────────────────────────────────────
# Main Header
# ─────────────────────────────────────────────

st.title("🔍 Bug Investigator Agent")

if st.session_state.running:
    st.status("Investigating...", state="running")
elif st.session_state.final_summary:
    st.status("Investigation Complete", state="complete")
else:
    st.caption("Configure a bug report in the sidebar and click Start.")

# ─────────────────────────────────────────────
# Render helpers
# ─────────────────────────────────────────────

def _render_single_turn(turn_data: dict, expanded: bool = False) -> None:
    """Render one turn as an expandable card."""
    tool_name = turn_data.get("tool_name", "thinking")
    icon = {"bash": "💻", "view_file": "📄", "edit_file": "✏️"}.get(tool_name, "💭")
    has_result = bool(turn_data.get("tool_result"))
    status = "✅" if has_result else "⏳"
    title = f"Turn {turn_data['turn']} — {icon} {tool_name}  {status}"

    with st.expander(title, expanded=expanded):
        if turn_data.get("thinking"):
            st.markdown("**💭 Thinking:**")
            st.info(turn_data["thinking"])

        if tool_name:
            st.markdown(f"**🔧 Tool: `{tool_name}`**")
            inp = turn_data.get("tool_input", {})
            if tool_name == "bash":
                st.code(inp.get("command", ""), language="bash")
            elif tool_name == "view_file":
                st.code(
                    f"view_file({inp.get('file_path', '')}, "
                    f"start_line={inp.get('start_line', 1)})",
                    language="python",
                )
            elif tool_name == "edit_file":
                st.code(
                    f"edit_file({inp.get('file_path', '')}, "
                    f"lines {inp.get('start_line', '?')}–{inp.get('end_line', '?')})",
                    language="python",
                )
                if inp.get("new_content"):
                    with st.expander("View new content", expanded=False):
                        st.code(inp["new_content"], language="python")

        if has_result:
            st.markdown("**📋 Result:**")
            result = turn_data["tool_result"]
            lines = result.split("\n")
            if len(lines) > 50:
                st.code("\n".join(lines[:50]), language="text")
                with st.expander(f"Show full output ({len(lines)} lines)"):
                    st.code(result, language="text")
            else:
                st.code(result, language="text")


def render_turns() -> None:
    """Render all recorded turns (used on rerun after completion)."""
    for i, turn_data in enumerate(st.session_state.turns):
        is_latest = i == len(st.session_state.turns) - 1
        _render_single_turn(turn_data, expanded=is_latest)


# ─────────────────────────────────────────────
# Investigation runner
# ─────────────────────────────────────────────

def run_investigation(repo_path: str, bug_report: str, max_turns: int) -> None:
    """
    Stream the LangGraph agent and update session state after each chunk.

    Each turn gets its own st.empty() slot so it appears immediately in the
    browser and is updated in-place when the tool result arrives.
    """
    st.session_state.turns = []
    st.session_state.final_summary = None
    st.session_state.start_time = time.time()

    agent = build_agent(os.path.abspath(repo_path), max_turns=max_turns)

    progress_placeholder = st.empty()
    # Each turn gets its own st.empty() so it renders immediately
    turn_slots: list[st.delta_generator.DeltaGenerator] = []

    turn_number = 0
    pending_thinking: str = ""

    for chunk in agent.stream(
        {
            "messages": [
                (
                    "user",
                    f"Investigate this bug in the repository at {repo_path}:\n\n{bug_report}",
                )
            ]
        },
        stream_mode="values",
    ):
        last_msg = chunk["messages"][-1]

        if isinstance(last_msg, AIMessage):
            if last_msg.tool_calls:
                # Reasoning step — extract thinking text
                turn_number += 1
                thinking = ""
                if isinstance(last_msg.content, str):
                    thinking = last_msg.content
                elif isinstance(last_msg.content, list):
                    thinking = " ".join(
                        b.get("text", "")
                        for b in last_msg.content
                        if isinstance(b, dict) and b.get("type") == "text"
                    )
                pending_thinking = thinking

                for tc in last_msg.tool_calls:
                    turn_data = {
                        "turn": turn_number,
                        "thinking": pending_thinking,
                        "tool_name": tc["name"],
                        "tool_input": tc["args"],
                        "tool_result": "",
                    }
                    st.session_state.turns.append(turn_data)
                    pending_thinking = ""

                    # Create a new slot and render this turn immediately
                    slot = st.empty()
                    turn_slots.append(slot)
                    with slot.container():
                        _render_single_turn(turn_data, expanded=True)

                progress_placeholder.progress(
                    min(turn_number / max_turns, 1.0),
                    text=f"Turn {turn_number}/{max_turns}",
                )

            else:
                # Final answer — no tool calls
                final_text = (
                    last_msg.content
                    if isinstance(last_msg.content, str)
                    else " ".join(
                        b.get("text", "")
                        for b in last_msg.content
                        if isinstance(b, dict)
                    )
                )
                st.session_state.final_summary = final_text

        elif isinstance(last_msg, ToolMessage):
            # Patch the matching pending turn and re-render its slot
            for i in reversed(range(len(st.session_state.turns))):
                if st.session_state.turns[i]["tool_result"] == "":
                    st.session_state.turns[i]["tool_result"] = last_msg.content
                    # Update existing slot in-place
                    with turn_slots[i].container():
                        _render_single_turn(st.session_state.turns[i], expanded=True)
                    break

    progress_placeholder.empty()
    st.session_state.running = False
    st.session_state.elapsed = time.time() - st.session_state.start_time
    flush_langfuse()  # ensure traces are sent to Langfuse before rerun
    st.rerun()


# ─────────────────────────────────────────────
# Render existing turns (on rerun after completion)
# ─────────────────────────────────────────────

if st.session_state.turns and not st.session_state.running:
    render_turns()

# ─────────────────────────────────────────────
# Final Summary
# ─────────────────────────────────────────────

if st.session_state.final_summary:
    st.divider()
    st.success("✅ Investigation Complete!")

    tool_counts: dict[str, int] = {}
    for t in st.session_state.turns:
        name = t.get("tool_name") or "unknown"
        tool_counts[name] = tool_counts.get(name, 0) + 1

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Turns Used", len(st.session_state.turns))
    c2.metric("Time Elapsed", f"{st.session_state.elapsed:.1f}s")
    c3.metric("Bash Calls", tool_counts.get("bash", 0))
    c4.metric("Edits Made", tool_counts.get("edit_file", 0))

    st.divider()
    st.markdown("### 📝 Investigation Summary")
    st.markdown(st.session_state.final_summary)

# ─────────────────────────────────────────────
# Start button handler
# ─────────────────────────────────────────────

if start_button:
    bug_report = custom_bug.strip() if custom_bug.strip() else PRESET_BUGS.get(preset, "")
    if not bug_report:
        st.error("Please select a preset or write a custom bug report.")
    elif not os.path.isdir(repo_path):
        st.error(f"Repository not found: {repo_path}")
    else:
        st.session_state.running = True
        st.session_state.turns = []
        st.session_state.final_summary = None
        run_investigation(repo_path, bug_report, max_turns)
