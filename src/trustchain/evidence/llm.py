import os
from collections.abc import Callable

from .huggingface import chat_extractor, configured_huggingface


def configured_llm() -> Callable[[str, str], str] | None:
    token = os.getenv("GROQ_API_KEY", "").strip()
    if token:
        model = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b").strip()
        if not model:
            raise ValueError("GROQ_MODEL cannot be empty")
        return chat_extractor(token, model, "https://api.groq.com/openai/v1/chat/completions")
    return configured_huggingface()
