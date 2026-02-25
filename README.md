# 🔍 Bug Investigator Agent

An AI-powered agent that autonomously investigates and fixes bugs in Python codebases. It uses a **ReAct loop** — reasoning about the bug, using tools to search/view/edit files, and verifying its fix — all powered by Claude via LangChain + LangGraph.

---

## Prerequisites

Before you begin, make sure you have:

- **Python 3.9+** installed ([download here](https://www.python.org/downloads/))
- **Git** installed ([download here](https://git-scm.com/downloads))
- **An Anthropic API key** — sign up at [console.anthropic.com](https://console.anthropic.com/) and create a key

---

## Setup (Step by Step)

### 1. Clone the repository

```bash
git clone git@github.com:tabe42/agent-demo-productionising-ai-apps.git
cd agent-demo-productionising-ai-apps
```

### 2. Create a virtual environment

```bash
python3 -m venv env
```

### 3. Activate the virtual environment

**macOS / Linux:**
```bash
source env/bin/activate
```

**Windows:**
```bash
env\Scripts\activate
```

> You should see `(env)` at the start of your terminal prompt. This means the virtual environment is active.

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

### 5. Set your Anthropic API key

**macOS / Linux:**
```bash
export ANTHROPIC_API_KEY="your-api-key-here"
```

**Windows (PowerShell):**
```powershell
$env:ANTHROPIC_API_KEY = "your-api-key-here"
```

> Replace `your-api-key-here` with the actual key from your Anthropic dashboard.

### 6. Create the test buggy repo

This generates a small Python project with 3 intentional bugs for the agent to find and fix:

```bash
bash setup_test_repo.sh
```

---

## Running the Agent

### Option A: Command Line (CLI)

```bash
python cli.py --repo ./test_buggy_repo --bug "Order discount is broken. A 10% discount on a $100 order returns -$900 instead of $90."
```

Other examples:

```bash
# Email lookup bug
python cli.py --repo ./test_buggy_repo --bug "UserService.get_by_email fails with KeyError even when the user exists."

# Sorting bug
python cli.py --repo ./test_buggy_repo --bug "top_spenders returns the lowest spenders instead of the highest."

# Quiet mode (only shows the final result)
python cli.py --repo ./test_buggy_repo --bug "describe the bug" --quiet

# Set max investigation turns
python cli.py --repo ./test_buggy_repo --bug "describe the bug" --max-turns 15
```

### Option B: Streamlit Web UI

```bash
streamlit run app.py
```

This opens a browser with a visual interface where you can select preset bugs or write your own.

---

## Project Structure

```
bug-investigation-agent/
├── agent/
│   ├── __init__.py      # Exports build_agent()
│   ├── agent.py         # Builds the LangGraph ReAct agent
│   ├── config.py        # Model, limits, and Langfuse settings
│   ├── prompts.py       # System prompt template
│   └── tools.py         # bash, view_file, edit_file tools
├── app.py               # Streamlit web UI
├── cli.py               # Command-line interface
├── requirements.txt     # Python dependencies
├── setup_test_repo.sh   # Creates test_buggy_repo/ with 3 bugs
└── .gitignore
```

---

## How It Works

1. You give the agent a **bug report** and a **path to your repo**
2. The agent enters a **ReAct loop** (Reason → Act → Observe → Repeat):
   - Searches for relevant code with `grep`, `find`, `git log`
   - Views files with line numbers
   - Forms a hypothesis about the root cause
   - Edits the code to fix the bug (with syntax-checking guardrails)
   - Runs tests to verify the fix
3. Once fixed, it provides a **summary** of the root cause, changes made, and verification results

---

## Optional: Langfuse Observability

To trace agent runs in [Langfuse](https://langfuse.com/), set these environment variables before running:

```bash
export LANGFUSE_SECRET_KEY="your-secret-key"
export LANGFUSE_PUBLIC_KEY="your-public-key"
export LANGFUSE_HOST="https://us.cloud.langfuse.com"
```

---

## Test Bugs Reference

The `test_buggy_repo/` contains 3 intentional bugs:

| Bug | Description |
|-----|-------------|
| **Discount** | `Order.total()` uses `discount_pct` as a raw multiplier instead of a percentage |
| **Email Lookup** | `get_by_email()` doesn't normalize email case, causing `KeyError` |
| **Sorting** | `top_spenders()` sorts ascending instead of descending |

---

## Troubleshooting

| Problem | Solution |
|---------|----------|
| `ModuleNotFoundError` | Make sure your virtual environment is activated (`source env/bin/activate`) |
| `AuthenticationError` | Double-check your `ANTHROPIC_API_KEY` is set correctly |
| `test_buggy_repo/` doesn't exist | Run `bash setup_test_repo.sh` first |
| Agent times out | Try `--max-turns 30` for complex bugs |
