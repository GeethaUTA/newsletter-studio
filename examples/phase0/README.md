# Phase 0: Foundations

> **Goal:** understand what an AI agent actually is by building the *same* agent four ways, from a single tool call up to LangGraph.
>
> **Concepts:** [ROADMAP.md, Phase 0](../../ROADMAP.md#phase-0--foundations) (tokens, context window, tool calling, the agent loop, workflows vs. agents)

## Status

| Step | What | Status |
|---|---|---|
| 1 | One model call with tools: the model *asks* for tools | ✅ Done |
| 2 | The agent loop, written by hand | ✅ Done |
| 3 | The same loop as a LangGraph graph, with memory | ✅ Done |
| 4 | The prebuilt version: `create_agent()` | ✅ Done |

## What's in this folder

| File | What it is |
|---|---|
| [`sample_post.py`](sample_post.py) | The test paragraph and question every step uses |
| [`step1_tool_calling.py`](step1_tool_calling.py) | One model call with tools, no loop |
| [`step2_manual_loop.py`](step2_manual_loop.py) | The agent loop by hand |
| [`step3_langgraph_agent.py`](step3_langgraph_agent.py) | The same loop as a LangGraph `StateGraph` + checkpointer |
| [`step4_create_agent.py`](step4_create_agent.py) | LangChain's prebuilt `create_agent()` |

Shared code used by every step:

| File | What it is |
|---|---|
| [`src/newsletter_studio/llm.py`](../../src/newsletter_studio/llm.py) | `get_model()`: picks Ollama (default, free) or Claude from `MODEL_PROVIDER` in `.env` |
| [`src/newsletter_studio/tools/text.py`](../../src/newsletter_studio/tools/text.py) | The 3 tools: `word_count`, `readability_score`, `check_linkedin_hook` |

```
step*.py ──uses──▶ llm.py (get_model)  ──▶ Ollama / Qwen3 on your Mac
         ──uses──▶ tools/text.py (3 tools)
         ──uses──▶ sample_post.py (test input)
```

## Prerequisites

```bash
uv sync                                   # install Python packages
brew install ollama                       # one-time
brew services start ollama                # runs in the background
ollama pull qwen3:8b                      # ~5 GB, one-time
cp .env.example .env                      # defaults to MODEL_PROVIDER=ollama
```

Check Ollama is ready: `ollama list` should show `qwen3:8b`.

## Steps

### Step 1: The model *asks* for tools

```bash
uv run python examples/phase0/step1_tool_calling.py
```

**What it does:** attaches the tools with `model.bind_tools(...)` and makes **one** model call.

**What to look for:**
- **Tool schemas:** exactly what the model is told about each tool.
- **"Text in the response: (none)":** the model didn't answer yet.
- **Tool calls:** the tools it asked for, with the arguments it chose.
- **Token usage:** how much text went in and came out.

**Key idea:** the model never runs code. It only asks. Someone else has to run the tools.

### Step 2: The agent loop by hand

```bash
uv run python examples/phase0/step2_manual_loop.py
```

**What it does:** calls the model, runs each requested tool, sends the results back as `ToolMessage`s, and repeats until the model stops asking for tools.

**What to look for:**
- `step 1 -> tool -> result` lines: your code running the tools.
- **"Final answer after 2 model call(s)":** call 1 asked for tools; call 2 used the results to answer.
- **"Conversation length: 6 messages":** the history that's re-sent on every call.

**Read the code:** the `for` loop and `if not ai_message.tool_calls: break`. That loop is what makes it an agent.

### Step 3: The same loop as a LangGraph graph

```bash
uv run python examples/phase0/step3_langgraph_agent.py
```

**What it does:** builds the loop as a graph with two nodes (`agent`, `tools`), a conditional edge, and a checkpointer for memory.

**What to look for:**
- **The graph diagram:** paste the printed Mermaid text into [mermaid.live](https://mermaid.live) to see `start → agent ⇄ tools → end`.
- **`agent -> requests [...]`, then `tools -> ...`:** each node running in turn.
- **"Follow-up in the same thread":** "make it shorter" works without repeating the text. That's the **checkpointer** (memory).

**How the diagram maps to the code:**

| Diagram | Code |
|---|---|
| `agent` box | `builder.add_node("agent", agent)` |
| `tools` box | `builder.add_node("tools", ToolNode(ALL_TEXT_TOOLS))` |
| `__start__ → agent` (solid) | `builder.add_edge(START, "agent")` |
| Dotted arrows to `tools` / `__end__` | `builder.add_conditional_edges("agent", tools_condition, ...)` |
| `tools → agent` (the loop) | `builder.add_edge("tools", "agent")` |

Solid arrows always run; dotted arrows are **decided at runtime** (does the last message have tool calls?). The `tools → agent` cycle **is** the agent loop.

**Compare with step 2:**

| Step 3 graph | Step 2 code |
|---|---|
| `agent` node | `model.invoke(messages)` |
| Conditional edge | `if not ai_message.tool_calls: break` |
| `tools` node | `for call in ai_message.tool_calls: ...` |
| `tools → agent` edge | The `for` loop going around again |

### Step 4: The prebuilt version

```bash
uv run python examples/phase0/step4_create_agent.py
```

**What it does:** `create_agent()` builds step 3's graph for you in ~10 lines.

**What to look for:** every message in order: Human → AI (tool calls) → Tool results → AI (final answer). The same flow as steps 2 and 3.

## Results

All four steps ran on **Qwen3 8B via Ollama**, locally and free. Each run took about 15–30 seconds (a cloud model takes a few seconds).

| Step | Result |
|---|---|
| 1 | Requested all 3 tools in one response, with no text answer |
| 2 | 2 model calls: one to request tools, one to answer |
| 3 | Same result as a graph; the follow-up remembered the conversation |
| 4 | Same agent in ~10 lines |

## Lessons learned

**The model copied the text wrong.** In steps 1 and 2, Qwen dropped part of the paragraph ("as the Model Context Protocol") when passing it to the tools, so the word count came back as **51 instead of 56**. The tools were correct; the model gave them bad input, so the final answer was confidently wrong.

Fixes covered later in the roadmap:
- Pass **IDs instead of long text** to tools (Phase 2)
- **Evals** to catch wrong answers (Phase 7)
- A stronger model when accuracy matters

## Try it yourself

| Experiment | Where | What you'll learn |
|---|---|---|
| Change `QUESTION` to "What's the weather?" | `sample_post.py` | The agent skips tools: **the model decides** when to use them |
| Delete a tool's docstring | `tools/text.py` | Descriptions are prompts; worse descriptions, worse tool use |
| Set `MAX_STEPS = 1` | `step2_manual_loop.py` | Why step limits exist |
| Add `OLLAMA_REASONING=true` to `.env` | `.env` | Thinking mode: slower, sometimes better |
| Change `thread_id` before the follow-up | `step3_langgraph_agent.py` | Memory is per thread; a new thread forgets |
| Add a new tool to `ALL_TEXT_TOOLS` | `tools/text.py` | How to give an agent new abilities |

## Done when

- [x] I can explain why the model "asks" instead of running tools
- [x] I can draw the agent loop on paper
- [x] I can point to where the loop lives in step 2 and in step 3
- [x] I can explain what the checkpointer gives me
- [ ] I've added a new tool and seen the agent use it
