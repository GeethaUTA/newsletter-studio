"""STEP 1: Talk to your MCP server by hand. No AI involved.

This script plays the role of an MCP CLIENT. It walks through the four stages
from ROADMAP section 1.4:

  1. Handshake  (initialize)  - introduce ourselves, learn the server's capabilities
  2. Discovery  (tools/list)  - ask what tools exist
  3. Tool call  (tools/call)  - run one
  4. (In a real host, the result would now go back to the model's agent loop)

Run:  uv run python examples/phase1/step1_raw_client.py
"""

import asyncio
import json
import sys

from mcp import ClientSession, StdioServerParameters, stdio_client
from rich import print

# How to start the server. With stdio, the CLIENT launches the server as a
# background program and talks to it through its stdin/stdout.
SERVER = StdioServerParameters(
    command=sys.executable,  # the project's Python
    args=["-m", "newsletter_studio.server.main"],
)

SAMPLE = "This week I built my first AI agent. It was 60 lines of code. Here is what I learned."


async def main() -> None:
    async with stdio_client(SERVER) as (read, write):
        async with ClientSession(read, write) as session:
            # ── 1. Handshake ──
            init = await session.initialize()
            print("[bold]1. HANDSHAKE[/bold]")
            print(f"   Server name:  {init.server_info.name}")
            print(f"   Instructions: {init.instructions}")
            print(f"   Capabilities: tools={init.capabilities.tools is not None}, "
                  f"resources={init.capabilities.resources is not None}, "
                  f"prompts={init.capabilities.prompts is not None}")

            # ── 2. Discovery ──
            tools = await session.list_tools()
            print("\n[bold]2. DISCOVERY: the server offers these tools[/bold]")
            for tool in tools.tools:
                print(f"\n   [yellow]🔧 {tool.name}[/yellow]")
                print(f"   description: {tool.description.splitlines()[0]}")
                print(f"   input schema: {json.dumps(tool.input_schema)}")

            # ── 3. Tool call ──
            print("\n[bold]3. TOOL CALL: word_count[/bold]")
            result = await session.call_tool("word_count", {"text_to_check": SAMPLE})
            print(f"   Sent:     {SAMPLE!r}")
            print(f"   Received: {result.content[0].text}")

            print("\n[bold]4. In a real host, this result goes back to the model.[/bold]")
            print("   Nothing here used AI: the server is just code that offers and runs tools.")


if __name__ == "__main__":
    asyncio.run(main())
