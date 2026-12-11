"""Text-analysis tools for checking newsletter drafts.

These are plain Python functions wrapped with LangChain's @tool decorator.
The decorator turns:
  - the function name      -> the tool name the model sees
  - the type hints         -> the JSON schema for the tool's input
  - the docstring          -> the tool description (this is a prompt! write it well)
"""

import re

from langchain_core.tools import tool

LINKEDIN_PREVIEW_CHARS = 210  # LinkedIn cuts off text after roughly this many characters


def _count_syllables(word: str) -> int:
    """Rough English syllable count: count vowel groups, drop a silent 'e'."""
    word = word.lower()
    groups = re.findall(r"[aeiouy]+", word)
    count = len(groups)
    if word.endswith("e") and not word.endswith("le") and count > 1:
        count -= 1
    return max(count, 1)


def _split_sentences(text: str) -> list[str]:
    return [s for s in re.split(r"[.!?]+", text) if s.strip()]


@tool
def word_count(text: str) -> int:
    """Count the words in a piece of text.

    Use this to check whether an article or paragraph fits a length target.
    """
    return len(text.split())


@tool
def readability_score(text: str) -> dict:
    """Score how easy a piece of text is to read (Flesch Reading Ease).

    Returns the score (0-100, higher is easier), a plain-English grade, and the
    average sentence length. For LinkedIn, aim for a score of 60 or higher.
    """
    words = text.split()
    sentences = _split_sentences(text)
    if not words or not sentences:
        return {"error": "Text is empty. Pass the full paragraph or article text."}

    syllables = sum(_count_syllables(w) for w in words)
    words_per_sentence = len(words) / len(sentences)
    score = 206.835 - 1.015 * words_per_sentence - 84.6 * (syllables / len(words))
    score = round(max(0.0, min(100.0, score)), 1)

    if score >= 70:
        grade = "easy"
    elif score >= 60:
        grade = "plain English"
    elif score >= 50:
        grade = "fairly difficult"
    else:
        grade = "difficult"

    return {
        "score": score,
        "grade": grade,
        "avg_words_per_sentence": round(words_per_sentence, 1),
    }


@tool
def check_linkedin_hook(text: str) -> dict:
    """Show what readers see before LinkedIn's "...see more" cut-off.

    Use this to judge whether the opening of a post or article is a strong hook.
    Returns the visible preview and whether the first sentence fits inside it.
    """
    preview = text[:LINKEDIN_PREVIEW_CHARS]
    first_sentence = _split_sentences(text)[0] if _split_sentences(text) else ""
    return {
        "visible_preview": preview,
        "first_sentence_fits": len(first_sentence) <= LINKEDIN_PREVIEW_CHARS,
        "first_sentence_length": len(first_sentence),
    }


ALL_TEXT_TOOLS = [word_count, readability_score, check_linkedin_hook]
