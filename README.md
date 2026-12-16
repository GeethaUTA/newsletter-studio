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
| 0 | Foundations: hand-built agent loop | ✅ Done ([examples](examples/phase0)) |
| 1 | First MCP server | 🔄 In progress ([step 1 done](examples/phase1)) |
| 2 | Tool design and external data | ⬜ Not started |
| 3 | Context engineering and memory | ⬜ Not started |
| 4 | Skills, subagents, hooks, plugins | ⬜ Not started |
| 5 | Building my own agent | ⬜ Not started |
| 6 | Advanced MCP | ⬜ Not started |
| 7 | Evals and observability | ⬜ Not started |
| 8 | Security and guardrails | ⬜ Not started |
| 9 | Production | ⬜ Not started |

## Tech stack

Python · uv · **LangChain** · **LangGraph** · Claude (via `langchain-anthropic`) · MCP Python SDK (FastMCP) · SQLite · httpx · pytest · Docker · GitHub Actions

## Run it

```bash
uv sync                      # install dependencies
cp .env.example .env         # then add your ANTHROPIC_API_KEY
uv run python examples/phase0/step3_langgraph_agent.py
```

## Author

**Geetha Madhuri**. I write about what I learn building this in my LinkedIn newsletter.
