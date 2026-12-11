"""One place to create the chat model, so every script uses the same settings."""

from dotenv import load_dotenv
from langchain_anthropic import ChatAnthropic

load_dotenv()  # reads ANTHROPIC_API_KEY from the .env file

MODEL = "claude-opus-5-5"


def get_model() -> ChatAnthropic:
    # max_tokens caps the length of each reply. ChatAnthropic's default (128K)
    # is too large for non-streaming calls, so we set a sensible limit.
    return ChatAnthropic(model=MODEL, max_tokens=16000)
