"""STEP 3: The same agent as a LangGraph graph.

LangGraph models an agent as a graph:
  - STATE: data shared by every step (here: the list of messages)
  - NODES: functions that read the state and return updates ("call the model", "run tools")
  - EDGES: which node runs next. A CONDITIONAL edge decides at runtime.

    START -> agent --(tool calls?)--> tools -> agent -> ... --(no tool calls)--> END

Compare with step 2: the while-loop became edges, the if-statement became a
conditional edge. Plus you get memory across turns for free (the checkpointer).

Run:  uv run python examples/phase0/step3_langgraph_agent.py
"""

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition
from rich import print

from newsletter_studio.llm import get_model
from newsletter_studio.tools.text import ALL_TEXT_TOOLS
from sample_post import QUESTION

SYSTEM_PROMPT = (
    "You are an editor for a LinkedIn newsletter about agentic AI. "
    "Use the tools to measure drafts before giving feedback. Be specific and brief."
)

model = get_model().bind_tools(ALL_TEXT_TOOLS)


# ── Node 1: call the model ──
# MessagesState is a state with one key, "messages". Returning {"messages": [msg]}
# APPENDS to the list (LangGraph calls this a "reducer"), it doesn't overwrite.
def agent(state: MessagesState) -> dict:
    response = model.invoke([("system", SYSTEM_PROMPT), *state["messages"]])
    return {"messages": [response]}


# ── Build the graph ──
builder = StateGraph(MessagesState)
builder.add_node("agent", agent)
builder.add_node("tools", ToolNode(ALL_TEXT_TOOLS))  # prebuilt node: runs requested tools

builder.add_edge(START, "agent")
# tools_condition: go to "tools" if the last message has tool calls, else END.
builder.add_conditional_edges("agent", tools_condition, {"tools": "tools", END: END})
builder.add_edge("tools", "agent")

# The checkpointer saves state after every step, keyed by thread_id.
# That gives you conversation memory, and lets you pause/resume (used later for
# human-in-the-loop).
graph = builder.compile(checkpointer=InMemorySaver())


if __name__ == "__main__":
    print("[bold]Graph structure (paste into mermaid.live to see it):[/bold]")
    print(graph.get_graph().draw_mermaid())

    config = {"configurable": {"thread_id": "demo-1"}}

    # stream_mode="updates" shows each node's output as it happens.
    for update in graph.stream({"messages": [("user", QUESTION)]}, config, stream_mode="updates"):
        for node_name, output in update.items():
            last = output["messages"][-1]
            if node_name == "tools":
                # The tools node returns one ToolMessage per tool call.
                for tool_msg in output["messages"]:
                    print(f"[cyan]tools[/cyan] -> {tool_msg.name}: {tool_msg.content}")
            elif last.tool_calls:
                print(f"[magenta]agent[/magenta] -> requests {[c['name'] for c in last.tool_calls]}")
            else:
                print(f"\n[bold green]agent (final):[/bold green]\n{last.text}")

    # Memory: a follow-up in the same thread remembers the earlier conversation.
    print("\n[bold]Follow-up in the same thread:[/bold]")
    result = graph.invoke({"messages": [("user", "Make your suggested opening even shorter.")]}, config)
    print(result["messages"][-1].text)
