"""STEP 1: One model call with tools. No loop yet.

Goal: see that the model does NOT run tools itself. It only *asks* for them.

Run:  uv run python examples/phase0/step1_tool_calling.py
"""

from rich import print

from newsletter_studio.llm import get_model
from newsletter_studio.tools.text import ALL_TEXT_TOOLS
from sample_post import QUESTION

model = get_model()

# bind_tools() attaches the tool schemas to every request this model makes.
model_with_tools = model.bind_tools(ALL_TEXT_TOOLS)

# Look at exactly what the model will see for each tool: name, description, schema.
print("[bold]Tool schemas sent to the model:[/bold]")
for t in ALL_TEXT_TOOLS:
    print(f"- {t.name}: {t.args}")

response = model_with_tools.invoke(QUESTION)

print("\n[bold]Text in the response:[/bold]", response.text or "(none)")
print("\n[bold]Tool calls the model is requesting:[/bold]")
for call in response.tool_calls:
    print(call)

print("\n[bold]Token usage:[/bold]", response.usage_metadata)

# Notice: the answer isn't finished. The model asked for tools and stopped.
# Someone has to run those tools and send back the results. That's step 2.
