# Newsletter Studio

An agentic AI system that researches, writes, edits and manages a LinkedIn newsletter, built from scratch to learn agentic AI by doing.

> 🚧 **Work in progress.** I'm building this in public, phase by phase. See the [roadmap](ROADMAP.md) for the full plan and the [learning log](LEARNING_LOG.md) for what I've learned so far.

## What it does

| Capability | Description |
|---|---|
| **Idea bank** | Save and organize article ideas and notes |
| **Researcher** | Pull fresh material from arXiv, Hacker News, RSS feeds and GitHub |
| **Writer** | Turn an idea and its research into a draft in the author's voice |
| **Editor** | Score drafts against a style guide and revise them |
| **Library** | Track drafts through to published, and search past articles |

## Architecture

```
  Claude Code / studio CLI / any MCP client
                    │  MCP (stdio or Streamable HTTP)
                    ▼
        Newsletter Studio MCP server
        tools · resources · prompts
           │          │           │
        SQLite    vector index   external APIs
```

## Concepts covered

- **Agent fundamentals:** the tool-use loop, workflows vs. agents
- **MCP:** a custom server with tools, resources and prompts, plus sampling, elicitation and progress updates, over stdio and Streamable HTTP
- **Context engineering:** RAG over past articles, long-term memory, compaction, prompt caching
- **Claude Code extensions:** Skills, subagents, hooks and plugins
- **Agent patterns:** prompt chaining, routing, parallelization, orchestrator-workers, evaluator-optimizer, human-in-the-loop
- **Evals:** code-based graders, LLM-as-judge, checks on the agent's tool-call path
- **Security:** prompt-injection defenses, least-privilege tools
- **Production:** OAuth, Docker, CI/CD, deployment

## Progress

| Phase | Topic | Status |
|---|---|---|
| 0 | Foundations: hand-built agent loop | ✅ Done ([guide](examples/phase0)) |
| 1 | First MCP server | ✅ Done ([guide](examples/phase1)) |
| 2 | Tool design and external data | ⏭️ Next |
| 3 | Context engineering and memory | ⬜ Not started |
| 4 | Skills, subagents, hooks, plugins | ⬜ Not started |
| 5 | Building my own agent | ⬜ Not started |
| 6 | Advanced MCP | ⬜ Not started |
| 7 | Evals and observability | ⬜ Not started |
| 8 | Security and guardrails | ⬜ Not started |
| 9 | Production | ⬜ Not started |

## How this repo is documented

| Document | Purpose |
|---|---|
| [ROADMAP.md](ROADMAP.md) | The plan: concepts and what gets built in every phase |
| `examples/phaseN/README.md` | Hands-on guide for each phase: how to run it, results, screenshots, lessons learned |
| [LEARNING_LOG.md](LEARNING_LOG.md) | Personal reflections from each phase |

Every phase guide follows the same layout: **Goal → Status → What's in this folder → Prerequisites → Steps → Results → Lessons learned → Try it yourself → Done when.**

## Tech stack

| Layer | Choice |
|---|---|
| Language and tooling | Python 3.12 · uv |
| Agent framework | **LangChain** · **LangGraph** |
| Model | **Ollama + Qwen3 8B** (local and free, the default) · Claude via `langchain-anthropic` (optional) |
| MCP | MCP Python SDK v2 (`MCPServer`) · MCP Inspector |
| Storage | SQLite |
| Later phases | httpx · pytest · Docker · GitHub Actions |

To switch to Claude, set `MODEL_PROVIDER=anthropic` and `ANTHROPIC_API_KEY` in `.env`. No code changes are needed.

## Run it

```bash
uv sync                      # install dependencies
brew install ollama          # one-time: the free local model runner
brew services start ollama
ollama pull qwen3:8b         # one-time, ~5 GB
cp .env.example .env         # defaults to Ollama, so no API key needed

uv run python examples/phase0/step3_langgraph_agent.py   # Phase 0: the agent loop
uv run python examples/phase1/step1_raw_client.py        # Phase 1: talk to the MCP server
uv run python examples/phase1/step4_langgraph_agent.py   # Phase 1: an AI agent using the MCP server
```

Each phase's guide in `examples/phaseN/README.md` has the full steps.

## Author

**Geetha Madhuri**. I write about what I learn building this in my LinkedIn newsletter.
