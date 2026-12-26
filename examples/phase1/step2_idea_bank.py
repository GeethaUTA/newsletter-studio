"""STEP 2: The idea bank. Tools that REMEMBER things.

Step 1's tools only computed answers (word count, readability). These tools
CHANGE STATE: they write to a SQLite database, so what you save is still there
next time any client connects.

This script plays the MCP client again (still no AI) and:
  1. saves two ideas            (save_idea)
  2. lists them                 (list_ideas)
  3. saves a draft for one      (save_draft)  -> its status becomes 'drafting'
  4. lists again by status      (list_ideas)
  5. makes a call that FAILS on purpose, to see how MCP reports errors

It uses a separate demo database (data/step2_demo.db), reset on every run,
so your real idea bank (data/studio.db) is never touched.

Run:  uv run python examples/phase1/step2_idea_bank.py
"""

import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters, stdio_client
from rich import print

DEMO_DB = Path(__file__).resolve().parents[2] / "data" / "step2_demo.db"

SERVER = StdioServerParameters(
    command=sys.executable,
    args=["-m", "newsletter_studio.server.main"],
    # Extra environment variables for the server process. The server's
    # db/repo.py reads STUDIO_DB_PATH to decide which database file to use.
    env={"STUDIO_DB_PATH": str(DEMO_DB)},
)

DRAFT = """# MCP in plain English

Every AI app used to wire up its own tools. MCP is one standard plug:
build a tool server once, and any AI app can use it.
"""


def show(result) -> object:
    """Print a tool result and return its parsed JSON."""
    if result.is_error:
        print(f"   [red]ERROR (is_error=True):[/red] {result.content[0].text}")
        return None
    data = json.loads(result.content[0].text) if len(result.content) == 1 else [
        json.loads(c.text) for c in result.content
    ]
    print(f"   {json.dumps(data, indent=2)}".replace("\n", "\n   "))
    return data


async def main() -> None:
    DEMO_DB.unlink(missing_ok=True)  # fresh demo database each run

    async with stdio_client(SERVER) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            tools = await session.list_tools()
            print(f"[bold]Server now offers {len(tools.tools)} tools:[/bold] "
                  f"{', '.join(t.name for t in tools.tools)}")

            print("\n[bold]1. save_idea (x2)[/bold]")
            idea = show(await session.call_tool("save_idea", {
                "title": "MCP explained in plain English",
                "notes": "Use the USB-C analogy. Show the Inspector screenshot.",
                "tags": ["mcp", "beginners"],
            }))
            show(await session.call_tool("save_idea", {"title": "Why my agent miscounted words"}))

            print("\n[bold]2. list_ideas (status='new')[/bold]")
            show(await session.call_tool("list_ideas", {}))

            print(f"\n[bold]3. save_draft for idea #{idea['id']}[/bold]")
            show(await session.call_tool("save_draft", {
                "idea_id": idea["id"],
                "title": "MCP in plain English",
                "body_markdown": DRAFT,
            }))

            print("\n[bold]4. list_ideas (status='drafting'): the idea moved[/bold]")
            show(await session.call_tool("list_ideas", {"status": "drafting"}))

            print("\n[bold]5. save_draft for an idea that doesn't exist[/bold]")
            show(await session.call_tool("save_draft", {
                "idea_id": 999, "title": "Ghost", "body_markdown": "Boo",
            }))
            print("   The server didn't crash. The error came back as a normal result")
            print("   WITH the reason, so a model could call list_ideas and try again.")

    print(f"\n[dim]Demo database: {DEMO_DB} (run `sqlite3 {DEMO_DB.name} .dump` inside data/ to peek)[/dim]")


if __name__ == "__main__":
    asyncio.run(main())
