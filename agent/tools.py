"""
LangChain tool definitions for the Bug Investigator Agent.

Each tool is built via a factory (make_tools) so that repo_path is captured
in a closure — keeping the @tool signatures simple (no extra state).
"""

from __future__ import annotations

import os
import subprocess
import sys
from typing import Annotated

from langchain_core.tools import tool

from .config import BASH_TIMEOUT, FILE_VIEW_WINDOW, MAX_OUTPUT_CHARS


# ── Helpers ────────────────────────────────────────────────────────────────

def _truncate(text: str, max_chars: int = MAX_OUTPUT_CHARS) -> str:
    """Truncate long output to preserve context window budget."""
    if not text:
        return "(no output)"
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + f"\n\n[... truncated, {len(text) - max_chars} chars omitted]"


def _validate_syntax(file_path: str) -> tuple[bool, str]:
    """Run Python's compile check. Returns (is_valid, error_message)."""
    result = subprocess.run(
        [sys.executable, "-m", "py_compile", file_path],
        capture_output=True,
        text=True,
    )
    if result.returncode == 0:
        return True, ""
    return False, result.stderr.strip()


# ── Tool factory ───────────────────────────────────────────────────────────

def make_tools(repo_path: str) -> list:
    """
    Build and return the list of LangChain tools bound to *repo_path*.

    Using a factory keeps each tool's signature minimal (no repo_path arg
    that the LLM would have to provide) while still being fully testable.
    """
    abs_repo = os.path.abspath(repo_path)

    # ── bash ──────────────────────────────────────────────────────────────

    @tool
    def bash(
        command: Annotated[str, "The bash command to run inside the repository directory."],
    ) -> str:
        """
        Execute a bash command in the repository directory.
        Use for: grep -rn to search code, find to locate files,
        git log/diff/blame for history, python to run scripts,
        pytest to run tests. Output is truncated to ~3000 chars.
        """
        try:
            result = subprocess.run(
                command,
                shell=True,
                cwd=abs_repo,
                capture_output=True,
                text=True,
                timeout=BASH_TIMEOUT,
            )
            output = result.stdout
            if result.stderr:
                output += "\nSTDERR:\n" + result.stderr
            if result.returncode != 0:
                output += f"\n[exit code: {result.returncode}]"
            return _truncate(output) if output else "(no output)"
        except subprocess.TimeoutExpired:
            return f"Error: Command timed out after {BASH_TIMEOUT}s. Try a more specific command."
        except Exception as exc:
            return f"Error executing command: {exc}"

    # ── view_file ─────────────────────────────────────────────────────────

    @tool
    def view_file(
        file_path: Annotated[str, "Path relative to repo root, e.g. 'src/auth/login.py'."],
        start_line: Annotated[int, "First line to display (1-indexed, default 1)."] = 1,
    ) -> str:
        """
        View a file with line numbers, 100 lines at a time.
        Better than cat for reading code — shows line numbers and doesn't
        flood the context. Use start_line to scroll through the file.
        """
        full_path = os.path.join(abs_repo, file_path)
        try:
            with open(full_path, "r") as f:
                lines = f.readlines()
        except FileNotFoundError:
            return f"Error: File not found: {file_path}"
        except IsADirectoryError:
            return f"Error: {file_path} is a directory, not a file."
        except Exception as exc:
            return f"Error reading file: {exc}"

        total = len(lines)
        start = max(1, min(start_line, total))
        end = min(start + FILE_VIEW_WINDOW - 1, total)
        visible = lines[start - 1 : end]

        header = f"[File: {file_path} | Lines {start}-{end} of {total}]\n"
        body = "".join(f"{i:>4} | {line}" for i, line in enumerate(visible, start=start))

        footer = ""
        if start > 1:
            footer += f"\n[{start - 1} lines above]"
        if end < total:
            footer += f"\n[{total - end} lines below]"

        return header + body + footer

    # ── edit_file ─────────────────────────────────────────────────────────

    @tool
    def edit_file(
        file_path: Annotated[str, "Path relative to repo root."],
        start_line: Annotated[int, "First line to replace (1-indexed, inclusive)."],
        end_line: Annotated[int, "Last line to replace (1-indexed, inclusive)."],
        new_content: Annotated[str, "Replacement code. Must be syntactically valid Python."],
    ) -> str:
        """
        Edit a file by replacing a range of lines with new content.
        IMPORTANT: If the new content has a Python syntax error, the edit will be
        REJECTED and the file rolled back. Fix the syntax and retry.
        Always view the file first to get correct line numbers.
        """
        full_path = os.path.join(abs_repo, file_path)

        try:
            with open(full_path, "r") as f:
                lines = f.readlines()
        except FileNotFoundError:
            return f"Error: File not found: {file_path}"

        original_content = "".join(lines)
        total = len(lines)

        if start_line < 1 or end_line < start_line or start_line > total:
            return f"Error: Invalid line range {start_line}-{end_line} (file has {total} lines)."

        end_line = min(end_line, total)

        # Apply the edit
        new_lines = lines[: start_line - 1]
        if new_content and not new_content.endswith("\n"):
            new_content += "\n"
        new_lines.append(new_content)
        new_lines.extend(lines[end_line:])

        with open(full_path, "w") as f:
            f.writelines(new_lines)

        # GUARDRAIL: syntax check — roll back if broken
        if file_path.endswith(".py"):
            is_valid, error_msg = _validate_syntax(full_path)
            if not is_valid:
                with open(full_path, "w") as f:
                    f.write(original_content)
                return (
                    "EDIT REJECTED — syntax error detected. File has been rolled back.\n"
                    "Fix the syntax and try again.\n\n"
                    f"Error:\n{error_msg}"
                )

        new_total = len(open(full_path).readlines())
        return (
            f"Edit applied successfully.\n"
            f"Replaced lines {start_line}-{end_line} ({end_line - start_line + 1} lines) "
            f"with new content.\n"
            f"File now has {new_total} lines (was {total})."
        )

    return [bash, view_file, edit_file]
