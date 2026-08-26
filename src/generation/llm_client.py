"""
llm_client.py — Phase 4: Groq LLM Client Wrapper

Wraps the Groq Python SDK to provide a single `generate()` method that
returns the raw completion text string.  All SDK-level errors are
translated into a domain-specific `LLMGenerationError`.
"""
from __future__ import annotations

import logging
import time
from typing import Optional

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────────────────────────────────────
# Domain-specific exception
# ──────────────────────────────────────────────────────────────────────────────

class LLMGenerationError(Exception):
    """
    Raised when the Groq API call fails for any reason.

    The original SDK exception is always chained (``__cause__``) so
    callers can inspect the root cause if needed.
    """


# ──────────────────────────────────────────────────────────────────────────────
# Groq client wrapper
# ──────────────────────────────────────────────────────────────────────────────

class GroqLLMClient:
    """
    Thin wrapper around the Groq Python SDK for chat completions.

    Parameters
    ----------
    api_key:
        Groq API key.  Sourced from ``settings.groq_api_key`` in production.
    model:
        Groq model identifier.  Defaults to ``"llama-3.3-70b-versatile"``.
    """

    def __init__(
        self,
        api_key: str,
        model: str = "groq/compound",
    ) -> None:
        try:
            from groq import Groq  # type: ignore[import]
        except ImportError as exc:  # pragma: no cover
            raise LLMGenerationError(
                "The 'groq' package is not installed.  "
                "Run: pip install groq"
            ) from exc

        self.model = model
        self._client = Groq(api_key=api_key)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def generate(
        self,
        messages: list[dict],
        max_tokens: int = 2048,
        temperature: float = 0.1,
    ) -> str:
        """
        Call the Groq chat-completion API and return the response text.

        Parameters
        ----------
        messages:
            A messages list as returned by
            :func:`~src.generation.prompt_builder.build_prompt`.
        max_tokens:
            Maximum tokens in the completion.  Kept low (300) to enforce
            the ≤3-sentence answer constraint.
        temperature:
            Sampling temperature.  0.1 keeps the model close to the
            most likely completion (factual, low creativity).

        Returns
        -------
        str
            The raw completion text from the model's first choice.

        Raises
        ------
        LLMGenerationError
            Wraps any ``groq.APIError``, ``groq.RateLimitError``, or
            ``groq.APIConnectionError`` raised by the SDK.
        """
        import groq as groq_sdk  # type: ignore[import]

        max_retries = 3
        for attempt in range(1, max_retries + 1):
            try:
                logger.debug(
                    "llm_client: calling Groq model='%s' max_tokens=%d temp=%.2f (attempt %d/%d)",
                    self.model, max_tokens, temperature, attempt, max_retries,
                )

                response = self._client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    max_tokens=max_tokens,
                    temperature=temperature,
                )

                completion_text: str = response.choices[0].message.content or ""
                
                # Strip reasoning blocks for DeepSeek-R1 / QwQ / reasoning models
                import re
                completion_text = re.sub(r'<think>.*?</think>\s*', '', completion_text, flags=re.DOTALL)
                # If cut off inside think block, strip everything after <think>
                completion_text = re.sub(r'<think>.*\Z', '', completion_text, flags=re.DOTALL)
                completion_text = completion_text.strip()

                logger.debug(
                    "llm_client: received %d chars from Groq",
                    len(completion_text),
                )
                return completion_text

            except Exception as exc:
                try:
                    _rate_limit_err = groq_sdk.RateLimitError
                    _api_errors = (
                        groq_sdk.APIError,
                        groq_sdk.RateLimitError,
                        groq_sdk.APIConnectionError,
                    )
                except AttributeError:
                    _rate_limit_err = type(None)  # type: ignore[assignment]
                    _api_errors = (Exception,)     # type: ignore[assignment]

                if isinstance(exc, _rate_limit_err) and attempt < max_retries:
                    # Honour Retry-After when present; otherwise back off 5s × attempt
                    wait = getattr(exc, "retry_after", None) or (5 * attempt)
                    logger.warning(
                        "llm_client: rate-limited (attempt %d/%d) — waiting %.1fs before retry",
                        attempt, max_retries, float(wait),
                    )
                    time.sleep(float(wait))
                    continue  # retry

                if isinstance(exc, _api_errors):
                    logger.error(
                        "llm_client: Groq API error — %s: %s",
                        type(exc).__name__, exc,
                    )
                    raise LLMGenerationError(
                        f"Groq API call failed: {type(exc).__name__}: {exc}"
                    ) from exc

                # Re-raise unexpected exceptions unchanged
                raise

        # Should not be reached, but satisfies type-checker
        raise LLMGenerationError("generate() exhausted all retries")  # pragma: no cover


# ──────────────────────────────────────────────────────────────────────────────
# Module-level factory (lazy-initialised, settings-aware)
# ──────────────────────────────────────────────────────────────────────────────

_client_instance: Optional[GroqLLMClient] = None


def get_llm_client(
    api_key: Optional[str] = None,
    model: Optional[str] = None,
) -> GroqLLMClient:
    """
    Return the cached :class:`GroqLLMClient` instance, creating it on
    first call using application settings.

    Passing explicit *api_key* / *model* overrides the cached instance
    (useful for testing).  The settings cache is cleared on each call so
    that changes to environment variables (e.g. in integration tests that
    load a real .env after module import) are always reflected.
    """
    global _client_instance

    if api_key is not None or model is not None or _client_instance is None:
        from src.config.settings import get_settings
        # Clear the LRU cache so any runtime env changes (e.g. .env loaded
        # after the module was first imported) are picked up.
        get_settings.cache_clear()
        settings = get_settings()
        _client_instance = GroqLLMClient(
            api_key=api_key or settings.groq_api_key,
            model=model or settings.llm_model,
        )

    return _client_instance


def reset_llm_client() -> None:
    """Force the next :func:`get_llm_client` call to create a fresh instance.
    Useful in tests when environment variables change between test runs."""
    global _client_instance
    _client_instance = None

