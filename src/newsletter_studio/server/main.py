"""The Newsletter Studio MCP server.

Phase 1, step 1: the three Phase 0 text tools, now served over MCP so that
ANY MCP client (Claude Code, MCP Inspector, your LangGraph agent) can use them.
Phase 1, step 2: idea bank tools backed by SQLite (save_idea, list_ideas, save_draft).
Phase 1, step 3: resources (style://guide, drafts://{idea_id}) and a prompt (outline_article).

Run it directly (it will sit and wait for a client on stdin/stdout):
    uv run python -m newsletter_studio.server.main

Note: this is MCP Python SDK v2, where FastMCP was renamed to MCPServer.
"""

import logging
import sys
from contextlib import contextmanager
from typing import Annotated, Literal

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ResourceNotFoundError, ToolError
from pydantic import Field

from newsletter_studio.db import repo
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


# ── IDEA BANK TOOLS (Phase 1, step 2) ──
# These tools CHANGE STATE: they write to a SQLite database (data/studio.db).
#
# Errors: the MCP SDK treats exceptions in two ways.
#   ToolError      -> an EXPECTED failure. The model sees your message
#                     ("No idea with id 999...") and can recover.
#   anything else  -> a CRASH. The model only sees "Error executing tool X";
#                     the details stay in the server log (so secrets never leak).
# repo.py raises ValueError for bad input (it knows nothing about MCP), so we
# translate those into ToolError here.


@contextmanager
def expected_errors():
    """Turn ValueError (bad input) into ToolError so the model sees the message."""
    try:
        yield
    except ValueError as exc:
        raise ToolError(str(exc)) from exc


# Annotated[type, Field(description=...)] puts a description (and examples) on
# each PARAMETER in the input schema. Without them, a small model kept sending
# tags as {"security": "security"} instead of ["security"]. (Phase 1, step 4)
@mcp.tool()
def save_idea(
    title: Annotated[str, Field(description="Short working title, e.g. 'MCP security for enterprises'.")],
    notes: Annotated[str, Field(description="Optional notes: angle, examples, links.")] = "",
    tags: Annotated[
        list[str],
        Field(description="A JSON LIST of lowercase strings, e.g. [\"mcp\", \"security\"]. Not an object."),
    ] = [],
) -> dict:
    """Save a new article idea to the idea bank.

    Use this when the user mentions something they might write about.
    Returns the saved idea, including its id (needed for save_draft).
    """
    log.info("save_idea called: %r", title)
    with expected_errors():
        return repo.create_idea(title, notes, tags)


@mcp.tool()
def list_ideas(
    status: Annotated[
        Literal["new", "drafting", "published", "all"],
        Field(description="Which ideas to return. Use 'all' to see every idea."),
    ] = "new",
    limit: Annotated[int, Field(description="How many ideas to return (1-100).", ge=1, le=100)] = 20,
) -> list[dict]:
    """List article ideas from the idea bank, newest first.

    status: 'new' (default), 'drafting', 'published', or 'all'.
    limit: how many to return (max 100).
    """
    log.info("list_ideas called: status=%s limit=%s", status, limit)
    with expected_errors():
        return repo.list_ideas(status, limit)


@mcp.tool()
def save_draft(
    idea_id: Annotated[int, Field(description="The id returned by save_idea or list_ideas. Never guess it.")],
    title: Annotated[str, Field(description="The article title.")],
    body_markdown: Annotated[str, Field(description="The full draft, in Markdown.")],
) -> dict:
    """Save the draft article for an idea, overwriting any earlier draft.

    idea_id must come from save_idea or list_ideas. The body must be Markdown.
    Saving a draft moves the idea's status from 'new' to 'drafting'.
    """
    log.info("save_draft called: idea_id=%s", idea_id)
    with expected_errors():
        return repo.upsert_draft(idea_id, title, body_markdown)


# ── RESOURCES (Phase 1, step 3): read-only context ──
# Tools are called by the MODEL. Resources are read by the APP (the host):
# the app (or the user) decides to attach them to the conversation as context.
# Each one has a URI, like a web address.


@mcp.resource("style://guide", mime_type="text/markdown")
def style_guide() -> str:
    """My newsletter's voice, audience, structure and formatting rules."""
    log.info("resource read: style://guide")
    return repo.STYLE_GUIDE_PATH.read_text()


# A URI with {placeholders} is a RESOURCE TEMPLATE: one definition, many
# resources (drafts://1, drafts://2, ...). The placeholder becomes the argument.
@mcp.resource("drafts://{idea_id}", mime_type="text/markdown")
def draft(idea_id: int) -> str:
    """The full Markdown of the draft for an idea."""
    log.info("resource read: drafts://%s", idea_id)
    found = repo.get_draft(idea_id)
    if found is None:
        # The resource equivalent of ToolError: the client sees this message.
        raise ResourceNotFoundError(f"No draft for idea {idea_id}. Save one with save_draft first.")
    return found["body_markdown"]


# ── PROMPTS (Phase 1, step 3): reusable templates the USER picks ──
# A prompt turns a few arguments into ready-made messages for the model.
# In Claude Code it shows up as a slash command: /mcp__newsletter__outline_article


@mcp.prompt()
def outline_article(topic: str, audience: str = "software engineers") -> str:
    """Outline a LinkedIn newsletter article that follows my style guide."""
    log.info("prompt requested: outline_article(%r)", topic)
    # The style guide is pasted INTO the prompt, so the model gets it even if
    # the host app never reads resources on its own.
    return f"""Outline a LinkedIn newsletter article.

Topic: {topic}
Audience: {audience}

Follow this style guide exactly:

{repo.STYLE_GUIDE_PATH.read_text()}

Give me:
1. Three hook options (each under 210 characters). Check them with check_linkedin_hook.
2. A section-by-section outline with 2-3 bullet points per section.
3. One concrete example, analogy or code snippet to include.
4. A closing question for readers.

When I approve the outline, save it as an idea with save_idea."""


if __name__ == "__main__":
    log.info("Newsletter Studio MCP server starting (stdio)")
    mcp.run()  # stdio transport by default
