"""A small MCP -> LangChain adapter: turns MCP tools into LangChain tools.

Why write our own? The official `langchain-mcp-adapters` package only supports
MCP SDK v1, and this project uses v2 (MCPServer). It's also a good exercise:
this is exactly what the library does under the hood.

How it works: for every tool the server lists (tools/list), build a
LangChain StructuredTool with:
    name         <- tool.name
    description  <- tool.description     (the server's docstring)
    args_schema  <- tool.input_schema    (JSON Schema, generated from type hints)
    coroutine    -> session.call_tool()  (tools/call over the MCP connection)

Use:
    async with connect_to_server() as session:
        tools = await load_mcp_tools(session)
        agent = create_agent(model, tools)
"""

import asyncio
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from langchain_core.tools import BaseTool, StructuredTool, ToolException
from mcp import ClientSession, StdioServerParameters, stdio_client
from mcp.types import Tool

# How to launch the Newsletter Studio server (the same as step 1's client).
SERVER_MODULE = "newsletter_studio.server.main"


@asynccontextmanager
async def connect_to_server(env: dict[str, str] | None = None) -> AsyncIterator[ClientSession]:
    """Start the MCP server over stdio, do the handshake, and yield the session.

    The server runs for as long as the `async with` block does.
    """
    params = StdioServerParameters(command=sys.executable, args=["-m", SERVER_MODULE], env=env)
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()  # handshake
            yield session


async def load_mcp_tools(session: ClientSession) -> list[BaseTool]:
    """Discover the server's tools (tools/list) and wrap each one for LangChain.

    All tools from one session share a lock, so calls run ONE AT A TIME, in the
    order the model asked for them. Without it, when the model requests
    save_idea + save_idea + list_ideas in one turn, LangGraph runs all three at
    once and list_ideas can read the database before the saves finish (a race).
    asyncio.Lock is first-come-first-served, so the model's order is kept.
    """
    result = await session.list_tools()
    lock = asyncio.Lock()
    return [_to_langchain_tool(session, tool, lock) for tool in result.tools]


async def read_text_resource(session: ClientSession, uri: str) -> str:
    """Read a text resource (resources/read), e.g. style://guide."""
    result = await session.read_resource(uri)
    return "\n".join(c.text for c in result.contents if hasattr(c, "text"))


def _to_langchain_tool(session: ClientSession, tool: Tool, lock: asyncio.Lock) -> BaseTool:
    async def call_mcp_tool(**arguments) -> str:
        async with lock:  # one call at a time, in request order (see load_mcp_tools)
            result = await session.call_tool(tool.name, arguments)  # tools/call
        text = "\n".join(c.text for c in result.content if c.type == "text")
        if result.is_error:
            # A ToolError on the server arrives as is_error=True. Raising
            # ToolException (with handle_tool_error=True below) hands the
            # message back to the MODEL as the tool result, so it can recover,
            # instead of crashing the agent.
            raise ToolException(text)
        # An empty list comes back as zero content blocks. Say so explicitly:
        # an empty string is ambiguous to a model ("did the tool even run?").
        return text or "(no results)"

    return StructuredTool(
        name=tool.name,
        description=tool.description or "",
        args_schema=tool.input_schema,  # MCP's JSON Schema, used as-is
        coroutine=call_mcp_tool,
        handle_tool_error=True,
    )
