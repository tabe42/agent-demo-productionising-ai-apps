"""
Core agent builder for the Bug Investigator Agent.

Uses LangGraph's create_react_agent to wrap ChatAnthropic + our custom tools
in a proper ReAct graph — replacing the hand-rolled Anthropic loop.

When Langfuse credentials are present, every agent run is automatically
traced and visible in the Langfuse dashboard.
"""

from __future__ import annotations

from typing import Any

from langchain_anthropic import ChatAnthropic
from langgraph.prebuilt import create_react_agent

from .config import (
    LANGFUSE_ENABLED,
    MAX_TURNS,
    MODEL,
)
from .prompts import build_prompt
from .tools import make_tools

# Module-level Langfuse handler — reused across runs so traces accumulate
_langfuse_handler = None


def _get_langfuse_handler():
    """
    Return a shared Langfuse CallbackHandler (created once, reused).
    Langfuse v3 reads LANGFUSE_SECRET_KEY, LANGFUSE_PUBLIC_KEY, and
    LANGFUSE_HOST from environment variables automatically.
    """
    global _langfuse_handler
    if _langfuse_handler is not None:
        return _langfuse_handler
    if not LANGFUSE_ENABLED:
        return None
    try:
        from langfuse.langchain import CallbackHandler as LangfuseHandler

        _langfuse_handler = LangfuseHandler()
        return _langfuse_handler
    except ImportError:
        import warnings
        warnings.warn(
            "Langfuse keys are set but the 'langfuse' package is not installed. "
            "Run: pip install langfuse"
        )
        return None


def flush_langfuse():
    """Flush any pending Langfuse traces. Call after each investigation run."""
    handler = _get_langfuse_handler()
    if handler is not None:
        try:
            handler.flush()
        except Exception:
            pass


def build_agent(
    repo_path: str,
    *,
    max_turns: int = MAX_TURNS,
    callbacks: list | None = None,
) -> Any:
    """
    Build and return a compiled LangGraph ReAct agent.

    Args:
        repo_path:  Absolute (or relative) path to the repository to investigate.
        max_turns:  Maximum number of ReAct iterations before the agent gives up.
        callbacks:  Optional list of LangChain BaseCallbackHandler instances
                    (used by the Streamlit UI to stream progress).

    Returns:
        A compiled LangGraph CompiledGraph ready to be invoked/streamed.
    """
    # ── Assemble callbacks (Langfuse + any caller-provided) ────────────────
    all_callbacks = list(callbacks or [])
    langfuse_handler = _get_langfuse_handler()
    if langfuse_handler:
        all_callbacks.append(langfuse_handler)

    llm = ChatAnthropic(
        model=MODEL,
        max_tokens=4096,
    )

    tools = make_tools(repo_path)
    prompt = build_prompt()

    graph = create_react_agent(
        llm,
        tools=tools,
        prompt=prompt,
    )

    # LangGraph counts every node transition (llm → tools → llm …).
    # Each agent "turn" uses roughly 4 graph steps, so we multiply liberally.
    config: dict[str, Any] = {"recursion_limit": max_turns * 4 + 4}
    if all_callbacks:
        config["callbacks"] = all_callbacks

    graph = graph.with_config(config)

    return graph
