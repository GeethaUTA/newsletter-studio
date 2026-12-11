"""STEP 2: The agent loop, written by hand.

An agent = a model calling tools in a loop until it decides it's done.
This is the core idea that LangGraph (step 3) packages up for you.

Run:  uv run python examples/phase0/step2_manual_loop.py
"""

from langchain_core.messages import HumanMessage, ToolMessage
from rich import print

from newsletter_studio.llm import get_model
from newsletter_studio.tools.text import ALL_TEXT_TOOLS
from sample_post import QUESTION

MAX_STEPS = 10  # safety limit so a confused agent can't loop forever

model = get_model().bind_tools(ALL_TEXT_TOOLS)
tools_by_name = {t.name: t for t in ALL_TEXT_TOOLS}

# The model is stateless. "Memory" is just this list, re-sent on every call.
messages = [HumanMessage(QUESTION)]

for step in range(1, MAX_STEPS + 1):
    ai_message = model.invoke(messages)
    messages.append(ai_message)

    # No tool calls means the model is done.
    if not ai_message.tool_calls:
        print(f"\n[bold green]Final answer after {step} model call(s):[/bold green]\n")
        print(ai_message.text)
        break

    # Run every tool the model asked for, and send each result back,
    # linked to the request by its tool_call_id.
    for call in ai_message.tool_calls:
        result = tools_by_name[call["name"]].invoke(call["args"])
        print(f"[cyan]step {step}[/cyan] -> {call['name']} -> {result}")
        messages.append(ToolMessage(content=str(result), tool_call_id=call["id"]))
else:
    print("[red]Stopped: hit MAX_STEPS without a final answer.[/red]")

print(f"\n[dim]Conversation length: {len(messages)} messages[/dim]")
