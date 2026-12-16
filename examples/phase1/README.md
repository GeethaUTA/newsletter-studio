# Phase 1: Your First MCP Server

Moving the Phase 0 tools out of a script and into an **MCP server** that any AI app can use.
See [ROADMAP.md, Phase 1](../../ROADMAP.md#phase-1--your-first-mcp-server) for the concepts.

| Step | What | Status |
|---|---|---|
| 1 | Minimal server with the 3 Phase 0 tools, a hand-written client, and MCP Inspector | ✅ Done |
| 2 | SQLite idea bank: `save_idea`, `list_ideas`, `save_draft` | ⬜ Next |
| 3 | `style://guide` resource and `outline_article` prompt | ⬜ |
| 4 | Connect Claude Code and the LangGraph agent | ⬜ |

---

## Step 1: A minimal MCP server

### The server: [`src/newsletter_studio/server/main.py`](../../src/newsletter_studio/server/main.py)

The three text tools from Phase 0 (`word_count`, `readability_score`, `check_linkedin_hook`), each exposed with a decorator:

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

### Test 1: a hand-written client, [`step1_raw_client.py`](step1_raw_client.py)

```bash
uv run python examples/phase1/step1_raw_client.py
```

This script plays the **MCP client** and walks through each protocol stage:

| Stage | MCP method | What it showed |
|---|---|---|
| 1. Handshake | `initialize` | Server name, instructions, capabilities |
| 2. Discovery | `tools/list` | The 3 tools with descriptions and input schemas |
| 3. Tool call | `tools/call` | Sent a sentence to `word_count`, got back `19` |
| 4. Back to the loop | (none) | In a real host, the result would go back to the model |

**No AI is involved.** The server is plain code that describes its tools and runs them when asked. AI only comes in when a host (Claude Code, a LangGraph agent) connects.

### Test 2: MCP Inspector

![MCP Inspector connected to the newsletter-studio server, running readability_score](../../docs/images/phase1-mcp-inspector.png)

**MCP Inspector** is the official visual tool for testing MCP servers in the browser, **with no AI involved**.

#### How to start it

It needs Node.js (one-time setup: `brew install node`). Then, from the project folder:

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

#### What happens behind the scenes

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

#### Reading the screenshot

| Area | What it shows | Protocol stage |
|---|---|---|
| **Top right: "Connected (709ms)"** | Handshake completed in 709 ms | `initialize` |
| **Left: "Tools (3)"** | The three tools the server offers | `tools/list` |
| **Middle: tool description + "Text To Check \*" form** | The docstring as the description; the form is **generated from the input schema** (`*` = required) | `tools/list` |
| **"Execute Tool" → Results** | The tool's output, returned in 25 ms | `tools/call` |
| **Right: Server Console** | The server's **stderr logs** (`[server] readability_score called`), one per call | (logging) |
| **Right: "Protocol" tab** | The raw JSON-RPC messages for every request and response | all |
| **Prompts / Resources tabs** | Empty for now; filled in step 3 | |

#### Finding a bug in my own tool

In the screenshot, the single word **`hello`** scored **36.6, "difficult"**. That's wrong: one simple word isn't hard to read.

Why it happens: the Flesch formula penalizes **syllables per word**. "hello" has 2 syllables in a 1-word text, so it scores low. The formula is only meaningful for full paragraphs; on very short text it gives misleading results.

**Lesson:** this is exactly what the Inspector is for: checking that **tools behave correctly before any AI uses them**. If a model had received "difficult" for "hello", it would have given bad advice, and I'd have blamed the model. A fix to make later: return an error or a warning for text shorter than ~2 sentences.

#### Why use the Inspector

When something goes wrong later, the Inspector tells you **where** the problem is:
- The tool fails or misbehaves in the Inspector → the problem is the **server**.
- The tool works in the Inspector but the AI uses it wrong → the problem is the **model or the tool description**.

**After editing `main.py`**, click Disconnect → Connect (or Restart) so the Inspector relaunches the server with your new code.

### Try it yourself
- Change a tool's docstring and reconnect: the description in the Inspector changes.
- Rename the parameter `text_to_check`: the form field and input schema change.
- Add `print("hello")` inside a tool: the connection breaks (the stdio rule). Remove it afterward.
- Call `word_count` with an empty string.
