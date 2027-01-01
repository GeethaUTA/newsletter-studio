"""STEP 4: A real AI uses your MCP server.

Steps 1-3 used scripts as the MCP client: WE decided which tool to call.
Now the Phase 0 LangGraph agent (Qwen3 on Ollama, free) is the host, and the
MODEL decides which of the server's tools to call, with what arguments.

    Your agent (host) ──MCP client── Newsletter Studio server ── SQLite
        │
        └── Qwen3 on Ollama decides: save_idea? list_ideas? save_draft?

All three MCP building blocks show up:
  - TOOLS:     loaded from the server and given to the model   (model-controlled)
  - RESOURCES: style://guide read by OUR code into the system  (app-controlled)
               prompt. The model never has to ask for it.
  - PROMPTS:   not used here; try them in Claude Code (slash command)

Uses a demo database (data/step4_demo.db), reset each run.
Needs Ollama running:  brew services start ollama

Run:  uv run python examples/phase1/step4_langgraph_agent.py
"""

import asyncio
from pathlib import Path

from langchain.agents import create_agent
from langgraph.checkpoint.memory import InMemorySaver
from rich import print

from newsletter_studio.llm import get_model
from newsletter_studio.mcp_adapter import connect_to_server, load_mcp_tools, read_text_resource

DEMO_DB = Path(__file__).resolve().parents[2] / "data" / "step4_demo.db"

REQUESTS = [
    # 1. The model must pick save_idea (twice) and then list_ideas.
    "Save two article ideas: 'MCP security for enterprises' tagged security, "
    "and 'Why AI agents need evals' tagged evals. Then list my new ideas.",
    # 2. The model must find the right idea_id from the conversation (ids, not text!).
    "Write a 3-sentence draft for the MCP security idea and save it.",
    # 3. An id that doesn't exist: the model gets the ToolError message and should explain or recover.
    "Save a one-line draft for idea 42.",
]


def show_turn(messages) -> None:
    """Print the tool calls, tool results and final answer of one turn."""
    for m in messages:
        if m.type == "ai" and m.tool_calls:
            for call in m.tool_calls:
                print(f"   [yellow]🔧 model calls[/yellow] {call['name']}({call['args']})")
        elif m.type == "tool":
            colour = "red" if m.status == "error" else "green"
            print(f"   [{colour}]↩ {m.name}:[/{colour}] {m.content[:160]}")
        elif m.type == "ai" and m.content:
            print(f"\n   [bold]🧠 answer:[/bold] {m.content.strip()}")


async def main() -> None:
    DEMO_DB.unlink(missing_ok=True)

    async with connect_to_server(env={"STUDIO_DB_PATH": str(DEMO_DB)}) as session:
        tools = await load_mcp_tools(session)
        print(f"[bold]Loaded {len(tools)} tools from the MCP server:[/bold] "
              f"{', '.join(t.name for t in tools)}")

        # App-controlled context: OUR code reads the resource and puts it in
        # the system prompt. This is what "the app decides" means in practice.
        style_guide = await read_text_resource(session, "style://guide")
        print(f"[bold]Attached resource style://guide[/bold] ({len(style_guide.split())} words)")

        agent = create_agent(
            model=get_model(),
            tools=tools,
            system_prompt=(
                "You are the assistant for a LinkedIn newsletter. Use the tools to manage "
                "the idea bank.\n"
                "Rules:\n"
                "- Always use real ids from tool results; never guess an id.\n"
                "- Never describe the user's ideas from memory: call list_ideas (status='all') first.\n"
                "- If a tool error suggests a next step, take that step before answering.\n\n"
                f"Follow this style guide when writing:\n\n{style_guide}"
            ),
            checkpointer=InMemorySaver(),  # memory across the 3 requests
        )
        config = {"configurable": {"thread_id": "step4-demo"}}

        seen = 0
        for i, request in enumerate(REQUESTS, start=1):
            print(f"\n[bold cyan]── Request {i}:[/bold cyan] {request}")
            result = await agent.ainvoke({"messages": [{"role": "user", "content": request}]}, config)
            show_turn(result["messages"][seen + 1:])  # only this turn's new messages
            seen = len(result["messages"])


if __name__ == "__main__":
    asyncio.run(main())
