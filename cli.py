#!/usr/bin/env python3
"""
CLI entry-point for the Bug Investigator Agent.
Replaces the old bug_investigator.py __main__ block.

Usage:
    python cli.py --repo ./my-project --bug "Login fails with KeyError"
    python cli.py --repo ./my-project --bug-file bug_report.txt
    python cli.py --repo ./my-project   # interactive / stdin mode
"""

import argparse
import os
import sys

from langchain_core.messages import AIMessage, ToolMessage

from agent import build_agent, flush_langfuse
from agent.config import MAX_TURNS


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Bug Investigator Agent — LangChain/LangGraph edition.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""\
Examples:
  %(prog)s --repo ./my-project --bug "Login fails with KeyError on valid credentials"
  %(prog)s --repo ./my-project --bug-file bug_report.txt
  %(prog)s --repo ./my-project  # interactive mode
        """,
    )
    parser.add_argument("--repo", required=True, help="Path to the repository to investigate.")
    parser.add_argument("--bug", help="Bug description as a string.")
    parser.add_argument("--bug-file", help="Path to a file containing the bug report.")
    parser.add_argument(
        "--max-turns",
        type=int,
        default=MAX_TURNS,
        help=f"Maximum investigation turns (default: {MAX_TURNS}).",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Only show the final result, not the per-turn trace.",
    )
    args = parser.parse_args()

    # ── Validate repo ──────────────────────────────────────────────────────
    repo_path = os.path.abspath(args.repo)
    if not os.path.isdir(repo_path):
        print(f"Error: Repository not found: {repo_path}", file=sys.stderr)
        sys.exit(1)

    # ── Gather bug report ──────────────────────────────────────────────────
    if args.bug:
        bug_report = args.bug
    elif args.bug_file:
        try:
            with open(args.bug_file) as fh:
                bug_report = fh.read()
        except FileNotFoundError:
            print(f"Error: Bug report file not found: {args.bug_file}", file=sys.stderr)
            sys.exit(1)
    else:
        print("Enter the bug report (Ctrl-D / Ctrl-Z to finish):\n")
        try:
            bug_report = sys.stdin.read()
        except KeyboardInterrupt:
            print("\nCancelled.")
            sys.exit(0)

    if not bug_report.strip():
        print("Error: Empty bug report.", file=sys.stderr)
        sys.exit(1)

    # ── Build agent ────────────────────────────────────────────────────────
    if not args.quiet:
        print(f"\n{'='*60}")
        print("🔍  Bug Investigator Agent  (LangChain edition)")
        print(f"{'='*60}")
        print(f"📁  Repo : {repo_path}")
        print(f"🐛  Bug  : {bug_report[:200]}{'...' if len(bug_report) > 200 else ''}")
        print(f"{'='*60}\n")

    agent = build_agent(repo_path, max_turns=args.max_turns)

    # ── Stream and print each turn ─────────────────────────────────────────
    turn = 0
    final_answer = ""

    for chunk in agent.stream(
        {"messages": [("user", f"Investigate this bug in the repository at {repo_path}:\n\n{bug_report}")]},
        stream_mode="values",
    ):
        last_msg = chunk["messages"][-1]

        if isinstance(last_msg, AIMessage):
            # If the message has tool_calls, it's a reasoning step
            if last_msg.tool_calls:
                turn += 1
                if not args.quiet:
                    print(f"\n{'─'*40} Turn {turn} {'─'*40}")
                    # Show thinking text if present
                    if last_msg.content and isinstance(last_msg.content, str):
                        print(f"\n💭  Thinking:\n{last_msg.content}")
                    elif isinstance(last_msg.content, list):
                        for block in last_msg.content:
                            if isinstance(block, dict) and block.get("type") == "text":
                                print(f"\n💭  Thinking:\n{block['text']}")
                    for tc in last_msg.tool_calls:
                        print(f"\n🔧  Tool: {tc['name']}")
                        inp = tc["args"]
                        preview = str(inp)[:300]
                        print(f"    Input: {preview}{'...' if len(str(inp)) > 300 else ''}")
            else:
                # Final answer — no more tool calls
                final_answer = (
                    last_msg.content
                    if isinstance(last_msg.content, str)
                    else " ".join(
                        b.get("text", "") for b in last_msg.content
                        if isinstance(b, dict)
                    )
                )

        elif isinstance(last_msg, ToolMessage) and not args.quiet:
            result_preview = last_msg.content[:500]
            print(f"    Result: {result_preview}{'...' if len(last_msg.content) > 500 else ''}")

    if not args.quiet:
        print(f"\n{'='*60}")
        print("🎯  Investigation complete.")
        print(f"{'='*60}\n")

    print(final_answer)
    flush_langfuse()  # ensure traces are sent to Langfuse


if __name__ == "__main__":
    main()
