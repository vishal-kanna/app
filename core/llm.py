"""
LLM factory — returns the correct LangChain chat model based on LLM_PROVIDER.

Supported providers:
    gemini    → Google Gemini  (requires GOOGLE_API_KEY)
    openai    → OpenAI         (requires OPENAI_API_KEY)
    anthropic → Anthropic      (requires ANTHROPIC_API_KEY)
    ollama    → Ollama (local, no key needed, requires Ollama running locally)
"""

import os
import httpx
from dotenv import load_dotenv
from langchain_core.language_models.chat_models import BaseChatModel

from core.config import (
    LLM_PROVIDER,
    MODEL_NAME,
    PROVIDER_DEFAULTS,
    SUPPORTED_PROVIDERS,
    GOOGLE_API_KEY,
    OPENAI_API_KEY,
    ANTHROPIC_API_KEY,
    OLLAMA_BASE_URL,
    DISABLE_SSL_VERIFY,
)

load_dotenv()

# ── Corporate SSL bypass ───────────────────────────────────────────────
# google-genai uses httpx internally. When behind a corporate proxy that
# replaces TLS certs, we monkey-patch httpx so every client it creates
# skips certificate verification. Only active when DISABLE_SSL_VERIFY=true.
if DISABLE_SSL_VERIFY:
    _original_client_init = httpx.Client.__init__
    _original_async_client_init = httpx.AsyncClient.__init__

    def _patched_client_init(self, *args, **kwargs):
        kwargs["verify"] = False
        _original_client_init(self, *args, **kwargs)

    def _patched_async_client_init(self, *args, **kwargs):
        kwargs["verify"] = False
        _original_async_client_init(self, *args, **kwargs)

    httpx.Client.__init__ = _patched_client_init
    httpx.AsyncClient.__init__ = _patched_async_client_init
    print("⚠️  SSL verification disabled (DISABLE_SSL_VERIFY=true)")


def get_llm(
    provider: str = LLM_PROVIDER,
    model: str = MODEL_NAME,
) -> BaseChatModel:
    """
    Returns a LangChain chat model for the given provider.

    Args:
        provider: "gemini" | "openai" | "anthropic" | "ollama"
        model:    Optional model name override. Falls back to provider default.

    Raises:
        ValueError: If provider is unsupported or the required API key is missing.
    """
    provider = provider.lower().strip()

    if provider not in SUPPORTED_PROVIDERS:
        raise ValueError(
            f"Unsupported LLM provider: '{provider}'. "
            f"Choose one of: {', '.join(SUPPORTED_PROVIDERS)}"
        )

    # Use explicit model or fall back to the provider's sensible default
    resolved_model = model or PROVIDER_DEFAULTS[provider]

    if provider == "gemini":
        print("Here----------")
        return _build_gemini(resolved_model)

    if provider == "openai":
        return _build_openai(resolved_model)

    if provider == "anthropic":
        return _build_anthropic(resolved_model)

    if provider == "ollama":
        return _build_ollama(resolved_model)


# ── Per-provider builders ──────────────────────────────────────────────

def _build_gemini(model: str) -> BaseChatModel:
    _require_key("GOOGLE_API_KEY", GOOGLE_API_KEY, "gemini")
    try:
        from langchain_google_genai import ChatGoogleGenerativeAI
    except ImportError:
        raise ImportError("Run: pip install langchain-google-genai")
    return ChatGoogleGenerativeAI(
        model=model,
        temperature=0,
        google_api_key=GOOGLE_API_KEY,
    )


def _build_openai(model: str) -> BaseChatModel:
    _require_key("OPENAI_API_KEY", OPENAI_API_KEY, "openai")
    try:
        from langchain_openai import ChatOpenAI
    except ImportError:
        raise ImportError("Run: pip install langchain-openai")

    return ChatOpenAI(
        model=model,
        temperature=0,
        api_key=OPENAI_API_KEY,
    )


def _build_anthropic(model: str) -> BaseChatModel:
    _require_key("ANTHROPIC_API_KEY", ANTHROPIC_API_KEY, "anthropic")
    try:
        from langchain_anthropic import ChatAnthropic
    except ImportError:
        raise ImportError("Run: pip install langchain-anthropic")

    return ChatAnthropic(
        model=model,
        temperature=0,
        api_key=ANTHROPIC_API_KEY,
    )


def _build_ollama(model: str) -> BaseChatModel:
    try:
        from langchain_ollama import ChatOllama
    except ImportError:
        raise ImportError("Run: pip install langchain-ollama")

    return ChatOllama(
        model=model,
        base_url=OLLAMA_BASE_URL,
        temperature=0,
    )


def _require_key(env_var: str, value: str, provider: str):
    if not value:
        raise ValueError(
            f"{env_var} is not set. "
            f"Add it to your .env file to use the '{provider}' provider."
        )