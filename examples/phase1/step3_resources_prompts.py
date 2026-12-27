"""STEP 3: Resources and prompts, the other two MCP building blocks.

    Tools      -> the MODEL decides to call them      (step 1, step 2)
    Resources  -> the APP reads them as context       (this step)
    Prompts    -> the USER picks them, like a command (this step)

This script plays the MCP client again (still no AI) and:
  1. lists resources + resource templates   (resources/list, resources/templates/list)
  2. reads style://guide                    (resources/read)
  3. saves a draft, then reads drafts://1   (a resource TEMPLATE in action)
  4. reads drafts://999                     (a resource that doesn't exist)
  5. lists prompts and fills one in         (prompts/list, prompts/get)

Uses the demo database (data/step3_demo.db), reset each run.

Run:  uv run python examples/phase1/step3_resources_prompts.py
"""

import asyncio
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters, stdio_client
from mcp.shared.exceptions import MCPError
from rich import print

DEMO_DB = Path(__file__).resolve().parents[2] / "data" / "step3_demo.db"

SERVER = StdioServerParameters(
    command=sys.executable,
    args=["-m", "newsletter_studio.server.main"],
    env={"STUDIO_DB_PATH": str(DEMO_DB)},
)


def preview(text: str, lines: int = 6) -> str:
    head = text.strip().splitlines()[:lines]
    return "\n".join(f"   │ {line}" for line in head) + "\n   │ ..."


async def main() -> None:
    DEMO_DB.unlink(missing_ok=True)

    async with stdio_client(SERVER) as (read, write):
        async with ClientSession(read, write) as session:
            init = await session.initialize()
            caps = init.capabilities
            print(f"[bold]Capabilities now:[/bold] tools={caps.tools is not None}, "
                  f"resources={caps.resources is not None}, prompts={caps.prompts is not None}")

            # ── 1. Discovery ──
            print("\n[bold]1. RESOURCES the server offers[/bold]")
            for r in (await session.list_resources()).resources:
                print(f"   📄 {r.uri}  ({r.mime_type})  {r.description}")
            for t in (await session.list_resource_templates()).resource_templates:
                print(f"   📄 {t.uri_template}  [dim](template)[/dim]  {t.description}")

            # ── 2. A static resource ──
            print("\n[bold]2. READ style://guide[/bold]")
            guide = await session.read_resource("style://guide")
            print(preview(guide.contents[0].text))

            # ── 3. A resource template ──
            print("\n[bold]3. SAVE a draft (tool), then READ drafts://1 (resource)[/bold]")
            await session.call_tool("save_idea", {"title": "MCP in plain English"})
            await session.call_tool("save_draft", {
                "idea_id": 1,
                "title": "MCP in plain English",
                "body_markdown": "# MCP in plain English\n\nMCP is one standard plug for AI tools.",
            })
            draft = await session.read_resource("drafts://1")
            print(preview(draft.contents[0].text))

            # ── 4. A missing resource ──
            print("\n[bold]4. READ drafts://999[/bold]")
            try:
                await session.read_resource("drafts://999")
            except MCPError as exc:
                # Resources fail as PROTOCOL errors (an exception in the client),
                # unlike tools, which return a normal result with is_error=True.
                print(f"   [red]MCPError {exc.error.code}:[/red] {exc.error.message}")

            # ── 5. Prompts ──
            print("\n[bold]5. PROMPTS the server offers[/bold]")
            for p in (await session.list_prompts()).prompts:
                args = ", ".join(f"{a.name}{'*' if a.required else ''}" for a in p.arguments or [])
                print(f"   💬 {p.name}({args})  {p.description}")

            prompt = await session.get_prompt("outline_article", {"topic": "What is MCP?"})
            print("\n   [bold]get_prompt('outline_article', topic='What is MCP?') returns:[/bold]")
            for message in prompt.messages:
                print(f"   role: {message.role}")
                print(preview(message.content.text, lines=5))
            print("   This message is what the host sends to the MODEL. The prompt itself runs no AI.")


if __name__ == "__main__":
    asyncio.run(main())
