# Phase 1: Your First MCP Server

> **Goal:** move the Phase 0 tools out of a script and into an **MCP server** that any AI app can use.
>
> **Concepts:** [ROADMAP.md, Phase 1](../../ROADMAP.md#phase-1--your-first-mcp-server) (the problem MCP solves, host/client/server, tools vs. resources vs. prompts, how client and server talk, transports)

## Status

| Step | What | Status |
|---|---|---|
| 1 | Minimal server with the 3 Phase 0 tools, a hand-written client, and MCP Inspector | ✅ Done |
| 2 | SQLite idea bank: `save_idea`, `list_ideas`, `save_draft` | ✅ Done |
| 3 | `style://guide` resource and `outline_article` prompt | ✅ Done |
| 4 | Connect Claude Code and the LangGraph agent | ✅ Done |

## What's in this folder

| File | What it is |
|---|---|
| [`step1_raw_client.py`](step1_raw_client.py) | A hand-written MCP client that shows each protocol stage |
| [`step2_idea_bank.py`](step2_idea_bank.py) | A client that saves ideas and a draft, and triggers an error on purpose |
| [`step3_resources_prompts.py`](step3_resources_prompts.py) | A client that lists and reads resources, and fills in a prompt |
| [`step4_langgraph_agent.py`](step4_langgraph_agent.py) | **A real AI uses the server:** the Phase 0 agent on Ollama, with the server's tools |

Shared code:

| File | What it is |
|---|---|
| [`src/newsletter_studio/server/main.py`](../../src/newsletter_studio/server/main.py) | **The MCP server** |
| [`src/newsletter_studio/tools/text.py`](../../src/newsletter_studio/tools/text.py) | The Phase 0 tool logic, reused by the server |
| [`src/newsletter_studio/db/repo.py`](../../src/newsletter_studio/db/repo.py) | SQLite helpers for the idea bank (no MCP, no AI) |
| [`data/style_guide.md`](../../data/style_guide.md) | My newsletter's voice and rules, served as `style://guide`. **Edit it freely** |
| [`src/newsletter_studio/mcp_adapter.py`](../../src/newsletter_studio/mcp_adapter.py) | My own MCP → LangChain adapter (step 4) |
| [`.mcp.json`](../../.mcp.json) | Tells Claude Code how to start the server (step 4) |

## Prerequisites

```bash
uv sync               # installs the MCP Python SDK ("mcp[cli]")
brew install node     # one-time, needed for MCP Inspector
brew services start ollama   # step 4 only: the local model (see Phase 0)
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

### Step 3: Resources and prompts

The server now uses all three MCP building blocks:

| | 🔧 Tools | 📄 Resources | 💬 Prompts |
|---|---|---|---|
| **Who decides to use it** | The **model** | The **app** (or the user attaching it) | The **user** |
| **What it is** | An action | Read-only data with a URI | A message template |
| **Ours** | `save_idea`, `word_count`, ... | `style://guide`, `drafts://{idea_id}` | `outline_article(topic, audience)` |
| **Real-life analogy** | A button the AI can press | A document on the desk | A recipe card you hand over |
| **Decorator** | `@mcp.tool()` | `@mcp.resource("uri")` | `@mcp.prompt()` |

**Resources:**

```python
@mcp.resource("style://guide", mime_type="text/markdown")
def style_guide() -> str:
    return repo.STYLE_GUIDE_PATH.read_text()

@mcp.resource("drafts://{idea_id}", mime_type="text/markdown")   # a TEMPLATE
def draft(idea_id: int) -> str:
    ...
```

- **Static resource** (`style://guide`): one fixed URI. The content comes from [`data/style_guide.md`](../../data/style_guide.md), so editing that file changes the voice everywhere, with no code changes.
- **Resource template** (`drafts://{idea_id}`): one definition for many resources (`drafts://1`, `drafts://2`, ...). The `{idea_id}` in the URI becomes the function argument.
- **Why not a tool?** Reading a draft has no side effects, and the *app* can attach it as context (in Claude Code, type `@` and pick it) without the model spending a tool call.

**Prompts:**

```python
@mcp.prompt()
def outline_article(topic: str, audience: str = "software engineers") -> str:
    return f"Outline a LinkedIn newsletter article... {style_guide_text} ..."
```

A prompt runs **no AI**. It fills a template and returns **messages**; the host sends those to the model. In Claude Code it becomes a slash command. The style guide is pasted *into* the prompt, so the model gets it even in apps that never read resources.

**Run it:**

```bash
uv run python examples/phase1/step3_resources_prompts.py
```

It uses its own demo database, `data/step3_demo.db`, reset each run.

**What to look for:**

| Stage | MCP method | What it shows |
|---|---|---|
| Handshake | `initialize` | Capabilities are now `tools=True, resources=True, prompts=True` |
| 1. Discovery | `resources/list`, `resources/templates/list` | `style://guide`, and `drafts://{idea_id}` marked as a template |
| 2. Read static | `resources/read` | The top of the style guide |
| 3. Read template | `resources/read` | `drafts://1` returns the draft that a **tool** saved a moment earlier |
| 4. Read missing | `resources/read` | `MCPError -32602: No draft for idea 999...` |
| 5. Prompts | `prompts/list`, `prompts/get` | `outline_article(topic*, audience)`, then a filled-in **user message** |

**Errors differ by building block:**

| | Expected failure raised as | Client receives |
|---|---|---|
| Tool | `ToolError` | A normal result with `is_error=True` (the model reads it) |
| Resource | `ResourceNotFoundError` / `ResourceError` | A **protocol error** (`MCPError`), an exception in the client |

The difference makes sense: tool errors go back to the **model** so it can retry, while resource errors go to the **app**, which asked for that URI.

**In the Inspector:** reconnect, then open the **Resources** and **Prompts** tabs. They're no longer empty. For the template, type an id into `drafts://{idea_id}`.

### Step 4: A real AI uses the server

Steps 1–3 used scripts and the Inspector as the client, so **we** chose every tool call. Now real AI apps are the hosts, and the **model** decides which tools to call and with which arguments.

The same server, with no code changes, is used by two very different hosts. That's MCP's "build once, use from any AI app" promise, tested:

```
Claude Code (Claude, cloud) ──┐
                              ├── MCP ── Newsletter Studio server ── SQLite
LangGraph agent (Qwen3, local)┘
```

#### Part A: Claude Code

[`.mcp.json`](../../.mcp.json) in the repo root is the standard way to share an MCP server with a project:

```json
{
  "mcpServers": {
    "newsletter": {
      "command": ".venv/bin/python",
      "args": ["-m", "newsletter_studio.server.main"]
    }
  }
}
```

| Part | Meaning |
|---|---|
| `"newsletter"` | The name Claude Code uses for this server (tools show up as `mcp__newsletter__save_idea`) |
| `command` + `args` | How Claude Code starts the server: the same stdio pattern as the Inspector |
| **Project scope** | The file is committed, so anyone who clones the repo gets the server (after `uv sync`) |

**Security:** Claude Code **never starts a project's server without your approval**. `claude mcp list` shows `⏸ Pending approval` until you approve it. A cloned repo can't run code on your machine just by being opened.

**Test it:**
1. Open **the `newsletter-studio` folder** in VS Code (or run `claude` inside it), so Claude Code finds `.mcp.json`.
2. Start a new Claude Code chat and **approve** the `newsletter` server when asked. Check with `/mcp`: it should show **connected** with 6 tools.
3. Try:

| Type in Claude Code | Building block | What to look for |
|---|---|---|
| *"Save an idea called 'MCP security for enterprises' tagged security, then list my ideas"* | 🔧 Tools | Claude asks permission to call `save_idea`, then `list_ideas` |
| *"@"* and pick `newsletter:style://guide`, then *"Summarize my style rules"* | 📄 Resources | **You** attach the resource; Claude reads it with no tool call |
| *"/"* and pick `mcp__newsletter__outline_article`, topic *"What is MCP?"* | 💬 Prompts | The prompt fills in and Claude writes the outline |

This uses your **real** database (`data/studio.db`). Check it afterwards with `sqlite3 data/studio.db "SELECT * FROM ideas"`.

#### Part B: my LangGraph agent (Ollama)

```bash
uv run python examples/phase1/step4_langgraph_agent.py
```

**A surprise: there was no ready-made adapter.** The usual package, `langchain-mcp-adapters` (0.3.2), only supports **MCP SDK v1**; installing it would downgrade `mcp` to 1.30 and break `MCPServer`. So I wrote my own in [`mcp_adapter.py`](../../src/newsletter_studio/mcp_adapter.py), about 40 lines:

| MCP side | → | LangChain side |
|---|---|---|
| `tools/list` → `tool.name` | → | `StructuredTool(name=...)` |
| `tool.description` (the docstring) | → | `description=...` |
| `tool.input_schema` (JSON Schema) | → | `args_schema=...`, used as-is |
| `tools/call` | ← | the tool's `coroutine` calls `session.call_tool()` |
| `is_error=True` | → | `ToolException` + `handle_tool_error=True`: the message goes **back to the model** instead of crashing the agent |
| (no content blocks) | → | `"(no results)"`, so an empty list isn't an ambiguous empty string |
| Parallel calls in one turn | → | A shared `asyncio.Lock`: calls run **one at a time, in the order the model asked** (see the race in Lessons learned) |

The script shows **all three controllers** at work:

| Building block | Who uses it in this script |
|---|---|
| 🔧 Tools | The **model** picks from the 6 loaded tools |
| 📄 Resource `style://guide` | **My code** (the app) reads it and puts it in the system prompt. The model never asks for it |
| 💬 Prompt | Not used here; try it in Claude Code |

**What to look for** (3 requests in one conversation, demo database `data/step4_demo.db`):

| Request | The model should |
|---|---|
| 1. "Save two ideas … then list my new ideas" | Call `save_idea` twice, then `list_ideas` |
| 2. "Write a 3-sentence draft for the MCP security idea and save it" | Find the right `idea_id` from the conversation (ids, not text), then call `save_draft` |
| 3. "Save a one-line draft for idea 42" | Refuse, because it already knows the real ids from earlier results. Or: try it, get the `ToolError`, call `list_ideas`, and explain |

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
| **Prompts / Resources tabs** | Empty in this screenshot; filled in step 3 | |

**Step 2 run** (`step2_idea_bank.py`): 6 tools listed; 2 ideas saved (ids 1 and 2); the draft for idea #1 saved with 32 words and its status moved `new → drafting`; the idea #999 call returned `is_error=True` with the reason.

**Step 3 run** (`step3_resources_prompts.py`): all three capabilities `True`; 1 resource plus 1 template listed; `style://guide` and `drafts://1` read back correctly; `drafts://999` raised `MCPError -32602`; `outline_article` returned one user message containing the topic, the audience and the full style guide.

**Step 4A, Claude Code:** with `.mcp.json` in place and the server approved, all three building blocks worked: Claude chose `mcp__newsletter__save_idea` and `list_ideas` by itself (asking permission before each call), answered from `@newsletter:style://guide` with no tool call, and ran `/mcp__newsletter__outline_article` as a slash command. The same server, with no code changes, served a cloud model (Claude) and a local one (Qwen).

**Step 4 runs, LangGraph + Qwen3 8B** (`step4_langgraph_agent.py`, about 1 minute per run). The first runs found three problems; after fixing them, 3 of 3 runs were clean:

| | First runs | After the fixes (3 of 3 runs) |
|---|---|---|
| `tags` | Sent as `{'security': 'security'}` every time → validation error → sometimes retried, sometimes gave up | A correct list, `['security']`, on the first try |
| `list_ideas` after the saves | `(no results)`: ran **at the same time** as the saves (a race) | Returns both ideas |
| Request 2 | Correct only when request 1 had worked | Correct `idea_id`, draft saved in the style guide's voice |
| Request 3 (idea 42) | Tried it → `ToolError` → called `list_ideas` in one run, **made up a list** in another | Refuses immediately: it knows the real ids from earlier results |

## Lessons learned

**The Inspector found a bug in my own tool.** The single word **`hello`** scored **36.6, "difficult"**. One simple word isn't hard to read.

Why: the Flesch formula penalizes **syllables per word**. "hello" has 2 syllables in a 1-word text, so it scores low. The formula is only meaningful for full paragraphs.

If a model had received "difficult" for "hello", it would have given bad advice, and I'd have blamed the model. **Test tools without AI first.** Fix to make later: return a warning for text shorter than ~2 sentences.

**My first error message was hidden from the model.** On the first run of step 2, the bad-id call returned only *"Error executing tool save_draft"*, and the server printed a long crash traceback. A plain `ValueError` counts as a crash in SDK v2, so its message is withheld. Raising `ToolError` for expected failures fixed it. Without that, a model would retry blindly instead of calling `list_ideas`.

**A small model kept sending the wrong type, and the fix was in my tool, not the model.** Qwen sent `tags` as `{'security': 'security'}` on every run. The schema only said `anyOf: [array, null]`, with no description and no example. After adding `Field(description="A JSON LIST of lowercase strings, e.g. [\"mcp\", \"security\"]")` and making the type a plain `array`, it got it right on the first try every time. **Parameter descriptions are prompts.** Enterprise APIs have the same rule: a field without documentation gets misused.

```python
tags: Annotated[list[str], Field(description='A JSON LIST of lowercase strings, e.g. ["mcp", "security"]. Not an object.')] = []
```

**Parallel tool calls caused a race condition.** The model asked for `save_idea`, `save_idea` and `list_ideas` **in one turn**. LangGraph ran all three at once, and the server handles each on its own thread, so `list_ideas` read the database before the saves had finished. It returned nothing, and the model told me my tool was broken. Fix: the adapter runs one session's calls **one at a time, in the order requested** (the same idea as `parallel_tool_calls=False` in the OpenAI and Anthropic APIs).

**My `ToolError` message worked, when the model used it.** For idea 42, the error said "Call list_ideas to see valid ids". In one run the model did exactly that. In another, with the same code, it **made up a list from memory**. Same input, different behavior: that's why agents need **evals** (Phase 7), not one successful demo. A clearer system prompt ("If a tool error suggests a next step, take it") helped.

**One root cause can look like many problems.** The wrong `tags` type made the saves fail, which made the list empty, which made the draft use a wrong id, which made the final answer wrong. **Fix the first failure in the chain first.**

**Libraries lag behind protocols.** `langchain-mcp-adapters` didn't support MCP SDK v2 yet. Writing the adapter myself took about 40 lines and showed that there's no magic: MCP tools already carry a name, a description and a JSON Schema, which is everything an agent framework needs.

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
| Edit a rule in `data/style_guide.md`, rerun step 3 | `data/` | Resources are live: the change appears with no restart of your code |
| Call `get_prompt` with an empty `topic`, or none at all | `step3_resources_prompts.py` | Required prompt arguments are enforced |
| Remove the style guide from the system prompt, rerun step 4 | `step4_langgraph_agent.py` | How much the resource shapes the draft's voice |
| Change a tool's docstring to be vague ("Saves stuff") | `server/main.py` | The model starts misusing the tool: descriptions are prompts |
| Set `MODEL_PROVIDER=anthropic` in `.env` (needs an API key) | `.env` | The same server with a different model: compare the tool choices |

## Done when

- [x] I can explain host, client and server, and which one contains the AI
- [x] I can run my server from a hand-written client and from MCP Inspector
- [x] I can point to the handshake, discovery and tool call in the Inspector
- [x] The idea bank tools work (step 2)
- [x] I can explain the difference between `ToolError` and a crash
- [x] The resource and prompt work (step 3)
- [x] I can explain who controls tools vs. resources vs. prompts
- [x] My LangGraph agent uses the server through my own adapter (step 4B)
- [x] Claude Code uses the server's tools, resource and prompt (step 4A)
- [x] I can explain what an MCP → LangChain adapter does
