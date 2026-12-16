"""The Newsletter Studio MCP server.

Phase 1, step 1: the three Phase 0 text tools, now served over MCP so that
ANY MCP client (Claude Code, MCP Inspector, your LangGraph agent) can use them.

Run it directly (it will sit and wait for a client on stdin/stdout):
    uv run python -m newsletter_studio.server.main

Note: this is MCP Python SDK v2, where FastMCP was renamed to MCPServer.
"""

import logging
import sys

from mcp.server.mcpserver import MCPServer

from newsletter_studio.tools import text

# stdio servers talk to the client over stdout, so a stray print() would
# corrupt the protocol. All logging goes to stderr instead.
logging.basicConfig(stream=sys.stderr, level=logging.INFO, format="[server] %(message)s")
log = logging.getLogger(__name__)

mcp = MCPServer(
    name="newsletter-studio",
    # Sent to the client during the handshake: a hint for the host's model
    # about what this server is for.
    instructions="Tools for checking and managing LinkedIn newsletter drafts.",
)


# ── TOOLS ──
# The decorator turns each function into an MCP tool:
#   function name -> tool name, type hints -> input schema, docstring -> description.
# The logic is reused from Phase 0 (newsletter_studio/tools/text.py).


@mcp.tool()
def word_count(text_to_check: str) -> int:
    """Count the words in a piece of text.

    Use this to check whether an article or paragraph fits a length target.
    """
    log.info("word_count called")
    return text.word_count.invoke({"text": text_to_check})


@mcp.tool()
def readability_score(text_to_check: str) -> dict:
    """Score how easy a piece of text is to read (Flesch Reading Ease).

    Returns the score (0-100, higher is easier), a plain-English grade, and the
    average sentence length. For LinkedIn, aim for a score of 60 or higher.
    """
    log.info("readability_score called")
    return text.readability_score.invoke({"text": text_to_check})


@mcp.tool()
def check_linkedin_hook(text_to_check: str) -> dict:
    """Show what readers see before LinkedIn's "...see more" cut-off.

    Use this to judge whether the opening of a post or article is a strong hook.
    """
    log.info("check_linkedin_hook called")
    return text.check_linkedin_hook.invoke({"text": text_to_check})


if __name__ == "__main__":
    log.info("Newsletter Studio MCP server starting (stdio)")
    mcp.run()  # stdio transport by default
