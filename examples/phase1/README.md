# Phase 1: Your First MCP Server

> **Goal:** move the Phase 0 tools out of a script and into an **MCP server** that any AI app can use.
>
> **Concepts:** [ROADMAP.md, Phase 1](../../ROADMAP.md#phase-1--your-first-mcp-server) (the problem MCP solves, host/client/server, tools vs. resources vs. prompts, how client and server talk, transports)

## Status

| Step | What | Status |
|---|---|---|
| 1 | Minimal server with the 3 Phase 0 tools, a hand-written client, and MCP Inspector | ✅ Done |
| 2 | SQLite idea bank: `save_idea`, `list_ideas`, `save_draft` | ✅ Done |
| 3 | `style://guide` resource and `outline_article` prompt | ⬜ Next |
| 4 | Connect Claude Code and the LangGraph agent | ⬜ |

## What's in this folder

| File | What it is |
|---|---|
| [`step1_raw_client.py`](step1_raw_client.py) | A hand-written MCP client that shows each protocol stage |
| [`step2_idea_bank.py`](step2_idea_bank.py) | A client that saves ideas and a draft, and triggers an error on purpose |

Shared code:

| File | What it is |
|---|---|
| [`src/newsletter_studio/server/main.py`](../../src/newsletter_studio/server/main.py) | **The MCP server** |
| [`src/newsletter_studio/tools/text.py`](../../src/newsletter_studio/tools/text.py) | The Phase 0 tool logic, reused by the server |
| [`src/newsletter_studio/db/repo.py`](../../src/newsletter_studio/db/repo.py) | SQLite helpers for the idea bank (no MCP, no AI) |

## Prerequisites

```bash
uv sync               # installs the MCP Python SDK ("mcp[cli]")
brew install node     # one-time, needed for MCP Inspector
```

## Steps

### Step 1: A minimal MCP server

**The server** ([`main.py`](../../src/newsletter_studio/server/main.py)) exposes the three Phase 0 tools with a decorator:

```python
from mcp.server.mcpserver import MCPServer

mcp = MCPServer(name="newsletter-studio",
                instructions="Tools for checking and managing LinkedIn newsletter drafts.")

@mcp.tool()
def word_count(text_to_check: str) -> int:
    """Count the words in a piece of text."""
    ...

if __name__ == "__main__":
    mcp.run()  # stdio transport
```

The decorator turns a plain function into an MCP tool:

| Python | Becomes |
|---|---|
| Function name | Tool name |
| Type hints | Input schema (JSON Schema) |
| Docstring | Tool description |

> **SDK version note:** this project uses **MCP Python SDK v2**, where `FastMCP` (`from mcp.server.fastmcp import FastMCP`) was renamed to **`MCPServer`** (`from mcp.server.mcpserver import MCPServer`). Most tutorials online still show the v1 name. The decorators work the same way.

> **stdio rule:** the server's logs go to **stderr**. Over stdio, stdout carries the protocol messages, so a stray `print()` breaks the connection.

#### Test 1: a hand-written client

```bash
uv run python examples/phase1/step1_raw_client.py
```

**What it does:** plays the **MCP client**, launches the server, and walks through each protocol stage.

**What to look for:**

| Stage | MCP method | What it shows |
|---|---|---|
| 1. Handshake | `initialize` | Server name, instructions, capabilities |
| 2. Discovery | `tools/list` | The 3 tools with descriptions and input schemas |
| 3. Tool call | `tools/call` | Sends a sentence to `word_count`, gets back `19` |
| 4. Back to the loop | (none) | In a real host, the result would go back to the model |

Also notice the `[server] ...` lines: the server's logs, arriving through stderr.

**Key idea:** no AI is involved. The server is plain code that describes its tools and runs them when asked. AI only comes in when a host (Claude Code, a LangGraph agent) connects.

#### Test 2: MCP Inspector

**MCP Inspector** is the official visual tool for testing MCP servers in the browser, with no AI involved.

```bash
npx -y @modelcontextprotocol/inspector .venv/bin/python -m newsletter_studio.server.main
```

| Part | Meaning |
|---|---|
| `npx -y` | Download (if needed) and run a JavaScript program; `-y` skips the install prompt |
| `@modelcontextprotocol/inspector` | The official MCP Inspector |
| `.venv/bin/python -m newsletter_studio.server.main` | **How to start the server.** Use the project's Python, which has the `mcp` package |

It prints a link like `http://127.0.0.1:6274?MCP_INSPECTOR_API_TOKEN=...` and opens it in your browser.
- `127.0.0.1:6274` is a page served by your own computer, not the internet.
- The token in the link is a one-time password so other programs can't control the Inspector.

**What happens behind the scenes:**

```
npx @modelcontextprotocol/inspector <server command>
        │
        ▼
Inspector starts a local web app (http://127.0.0.1:6274) and opens it
        │  you click "Connect"
        ▼
Inspector acts as the MCP CLIENT and launches your server
as a background program, using the command you gave it
        │  stdio (stdin/stdout)
        ▼
Your server: handshake → tools/list → tools/call
```

It's the same pattern as `step1_raw_client.py`: **in stdio, the client always starts the server.**

| | `step1_raw_client.py` | MCP Inspector |
|---|---|---|
| The client is | A Python script | A web app |
| The server is started by | `StdioServerParameters(command, args)` | The command after the Inspector's name |
| You interact through | Code (`list_tools()`, `call_tool()`) | Buttons in the browser |

**After editing `main.py`**, click Disconnect → Connect (or Restart) so the Inspector relaunches the server with your new code.

### Step 2: The idea bank (tools that remember)

Step 1's tools only **compute** (count words, score text). These tools **change state**: they write to a SQLite database, so what you save is still there next time *any* client connects.

```
MCP client ──tools/call──▶ server/main.py ──▶ db/repo.py ──▶ data/studio.db
                          (MCP layer)       (plain Python)   (SQLite file)
```

| Tool | Does | Returns |
|---|---|---|
| `save_idea(title, notes="", tags=None)` | Adds an idea with status `new` | The idea, **including its `id`** |
| `list_ideas(status="new", limit=20)` | Lists ideas by status (`new`, `drafting`, `published`, `all`) | Up to `limit` ideas (max 100), newest first |
| `save_draft(idea_id, title, body_markdown)` | Creates or overwrites the draft for an idea | Draft info + word count; the idea moves to `drafting` |

**Design choices:**
- **Two layers.** `repo.py` knows nothing about MCP, so the same functions can be used later by a CLI or tests. `main.py` only describes the tools and calls `repo`.
- **IDs, not text.** `save_draft` takes `idea_id`, not the idea's title. That's the fix for Phase 0's lesson, where the model mangled long text it had to copy.
- **A limit on `list_ideas`.** Everything a tool returns lands in the model's context window, so never return the whole table.
- **Default values become optional fields** in the input schema. Check them in the Inspector: only `title` has a `*`.

**Run it:**

```bash
uv run python examples/phase1/step2_idea_bank.py
```

It uses a separate demo database, `data/step2_demo.db`, reset on every run, so your real `data/studio.db` is never touched. It passes the path to the server through an environment variable:

```python
SERVER = StdioServerParameters(
    command=sys.executable,
    args=["-m", "newsletter_studio.server.main"],
    env={"STUDIO_DB_PATH": str(DEMO_DB)},   # the server reads this
)
```

**What to look for:**

| Stage | What happens |
|---|---|
| 1. `save_idea` ×2 | Each result has a new `id` and `status: "new"` |
| 2. `list_ideas` | Both ideas, newest first |
| 3. `save_draft` for idea #1 | Returns a `word_count` |
| 4. `list_ideas(status="drafting")` | Idea #1 **moved**: saving a draft changed its status |
| 5. `save_draft` for idea #999 | `is_error=True` with the reason: *"No idea with id 999. Call list_ideas to see valid ids."* |

#### Errors: what the model gets to see

MCP SDK v2 treats exceptions in two ways:

| Raised in the tool | The model sees | Server log |
|---|---|---|
| **`ToolError("reason")`**: an expected failure | `is_error=True` **with your message** | One INFO line |
| **Any other exception**: a crash | Only *"Error executing tool save_draft"* | Full traceback |

Crashes are hidden on purpose, because an internal error can contain secrets (file paths, keys, SQL). But for *expected* problems, like a wrong id, the model needs the reason to recover. So `repo.py` raises `ValueError`, and `main.py` turns it into `ToolError`:

```python
@contextmanager
def expected_errors():
    try:
        yield
    except ValueError as exc:
        raise ToolError(str(exc)) from exc
```

A good error message says **what to do next** ("Call list_ideas to see valid ids"). It's a prompt for the model.

**Try it in the Inspector too:** reconnect, and the 3 new tools appear. Calls there use your **real** database, `data/studio.db`.

## Results

![MCP Inspector connected to the newsletter-studio server, running readability_score](../../docs/images/phase1-mcp-inspector.png)

**Reading the screenshot:**

| Area | What it shows | Protocol stage |
|---|---|---|
| **Top right: "Connected (709ms)"** | Handshake completed in 709 ms | `initialize` |
| **Left: "Tools (3)"** | The three tools the server offers | `tools/list` |
| **Middle: description + "Text To Check \*" form** | The docstring as the description; the form is **generated from the input schema** (`*` = required) | `tools/list` |
| **"Execute Tool" → Results** | The tool's output, returned in 25 ms | `tools/call` |
| **Right: Server Console** | The server's **stderr logs** (`[server] readability_score called`), one per call | (logging) |
| **Right: "Protocol" tab** | The raw JSON-RPC messages for every request and response | all |
| **Prompts / Resources tabs** | Empty for now; filled in step 3 | |

**Step 2 run** (`step2_idea_bank.py`): 6 tools listed; 2 ideas saved (ids 1 and 2); the draft for idea #1 saved with 32 words and its status moved `new → drafting`; the idea #999 call returned `is_error=True` with the reason.

## Lessons learned

**The Inspector found a bug in my own tool.** The single word **`hello`** scored **36.6, "difficult"**. One simple word isn't hard to read.

Why: the Flesch formula penalizes **syllables per word**. "hello" has 2 syllables in a 1-word text, so it scores low. The formula is only meaningful for full paragraphs.

If a model had received "difficult" for "hello", it would have given bad advice, and I'd have blamed the model. **Test tools without AI first.** Fix to make later: return a warning for text shorter than ~2 sentences.

**My first error message was hidden from the model.** On the first run of step 2, the bad-id call returned only *"Error executing tool save_draft"*, and the server printed a long crash traceback. A plain `ValueError` counts as a crash in SDK v2, so its message is withheld. Raising `ToolError` for expected failures fixed it. Without that, a model would retry blindly instead of calling `list_ideas`.

**The Inspector tells you where a problem is:**
- The tool fails or misbehaves in the Inspector → the problem is the **server**.
- The tool works in the Inspector, but the AI uses it wrong → the problem is the **model or the tool description**.

## Try it yourself

| Experiment | Where | What you'll learn |
|---|---|---|
| Change a tool's docstring, then reconnect | `server/main.py` | The docstring **is** the tool description |
| Rename the parameter `text_to_check` | `server/main.py` | The form field and input schema change |
| Add `print("hello")` inside a tool | `server/main.py` | The connection breaks (the stdio rule). Remove it afterward |
| Call `word_count` with an empty string | Inspector | How a tool handles edge cases |
| Call `list_ideas` with `status="old"` | Inspector | A `ToolError` with a helpful message |
| Remove `with expected_errors():` from `save_draft`, rerun step 2 | `server/main.py` | The model loses the reason (a "crash") |
| Run `sqlite3 data/studio.db "SELECT * FROM ideas"` | Terminal | The data is just a file; MCP isn't magic storage |

## Done when

- [x] I can explain host, client and server, and which one contains the AI
- [x] I can run my server from a hand-written client and from MCP Inspector
- [x] I can point to the handshake, discovery and tool call in the Inspector
- [x] The idea bank tools work (step 2)
- [x] I can explain the difference between `ToolError` and a crash
- [ ] The resource and prompt work (step 3)
- [ ] Claude Code **and** my LangGraph agent use the server (step 4)
