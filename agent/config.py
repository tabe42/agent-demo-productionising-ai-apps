"""
Configuration constants for the Bug Investigator Agent.
All tuneable parameters live here so the rest of the code stays clean.
"""

import os

# ── Model ──────────────────────────────────────────────────────────────────
MODEL = os.getenv("BUG_AGENT_MODEL", "claude-3-7-sonnet-20250219")

# ── Limits ─────────────────────────────────────────────────────────────────
MAX_TURNS: int = 25            # default max ReAct iterations
CONTEXT_WINDOW: int = 12       # keep last N message pairs (LangGraph uses token buffer)
FILE_VIEW_WINDOW: int = 100    # lines returned by view_file per call
MAX_OUTPUT_CHARS: int = 3_000  # hard truncation on tool outputs
BASH_TIMEOUT: int = 30         # seconds before a bash command is killed

# ── Langfuse Observability ─────────────────────────────────────────────────
LANGFUSE_SECRET_KEY = os.getenv("LANGFUSE_SECRET_KEY", "")
LANGFUSE_PUBLIC_KEY = os.getenv("LANGFUSE_PUBLIC_KEY", "")
LANGFUSE_HOST = os.getenv("LANGFUSE_HOST", os.getenv("LANGFUSE_BASE_URL", "https://us.cloud.langfuse.com"))
LANGFUSE_ENABLED: bool = bool(LANGFUSE_SECRET_KEY and LANGFUSE_PUBLIC_KEY)
