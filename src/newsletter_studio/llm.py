"""One place to create the chat model, so every script uses the same settings.

Pick the provider in .env:
    MODEL_PROVIDER=ollama      (default: free, runs locally)
    MODEL_PROVIDER=anthropic   (needs ANTHROPIC_API_KEY)

Every provider returns a LangChain chat model with the same interface
(.invoke, .bind_tools, .stream), so the agent code never changes.
"""

import os

from dotenv import load_dotenv
from langchain_core.language_models import BaseChatModel

load_dotenv()  # reads settings from the .env file

PROVIDER = os.getenv("MODEL_PROVIDER", "ollama").lower()


def get_model() -> BaseChatModel:
    if PROVIDER == "ollama":
        from langchain_ollama import ChatOllama

        return ChatOllama(
            model=os.getenv("OLLAMA_MODEL", "qwen3:8b"),
            # Ollama's default context window is small. Agents re-send the whole
            # conversation plus tool results every step, so give it more room,
            # or the model silently forgets the start of the conversation.
            num_ctx=int(os.getenv("OLLAMA_NUM_CTX", "16384")),
            # Qwen3 can "think" before answering. Off = faster replies, which
            # suits learning; set OLLAMA_REASONING=true to compare quality.
            reasoning=os.getenv("OLLAMA_REASONING", "false").lower() == "true",
        )

    if PROVIDER == "anthropic":
        from langchain_anthropic import ChatAnthropic

        # max_tokens caps each reply. ChatAnthropic's default (128K) is too
        # large for non-streaming calls, so we set a sensible limit.
        return ChatAnthropic(model=os.getenv("ANTHROPIC_MODEL", "claude-opus-5-5"), max_tokens=16000)

    raise ValueError(f"Unknown MODEL_PROVIDER '{PROVIDER}'. Use 'ollama' or 'anthropic'.")
