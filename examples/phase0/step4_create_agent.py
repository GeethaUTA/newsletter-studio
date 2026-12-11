"""STEP 4: The same agent with LangChain's prebuilt create_agent().

create_agent() builds the graph from step 3 for you: an agent node, a tools
node and the loop between them. Use this for everyday work; build your own
graph (step 3) when you need custom steps, branching or multiple agents.

Run:  uv run python examples/phase0/step4_create_agent.py
"""

from langchain.agents import create_agent
from rich import print

from newsletter_studio.llm import get_model
from newsletter_studio.tools.text import ALL_TEXT_TOOLS
from sample_post import QUESTION

agent = create_agent(
    model=get_model(),
    tools=ALL_TEXT_TOOLS,
    system_prompt=(
        "You are an editor for a LinkedIn newsletter about agentic AI. "
        "Use the tools to measure drafts before giving feedback. Be specific and brief."
    ),
)

result = agent.invoke({"messages": [{"role": "user", "content": QUESTION}]})

for message in result["messages"]:
    message.pretty_print()  # shows every human, AI, and tool message in order
