"""LLM client wrapper — Anthropic SDK call + Pydantic-validated structured output.

The contract is a Protocol so tests can inject a mock without monkeypatching the SDK. The
real `AnthropicLLMClient` calls `messages.parse()` (the SDK's structured-output helper) which
validates the response against the supplied Pydantic model and retries on schema failures
internally.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from backend.contracts.extractor_schema import ExtractedObligation

_DEFAULT_MAX_TOKENS = 4096


class LLMClient(Protocol):
    """Abstract LLM client. Tests inject a mock; production uses AnthropicLLMClient."""

    async def extract_obligation_structured(
        self,
        *,
        recommendation: str,
        patient_id: str,
        source_agent: str,
        evidence_refs: list[str],
    ) -> ExtractedObligation: ...


class AnthropicLLMClient:
    """Production LLM client backed by Anthropic's `messages.parse()` structured output."""

    def __init__(self, api_key: str, model: str) -> None:
        from anthropic import AsyncAnthropic

        self._client = AsyncAnthropic(api_key=api_key)
        self._model = model

    async def extract_obligation_structured(
        self,
        *,
        recommendation: str,
        patient_id: str,
        source_agent: str,
        evidence_refs: list[str],
    ) -> ExtractedObligation:
        from backend.contracts.extractor_schema import ExtractedObligation
        from backend.contracts.prompts.obligation_extraction import (
            SYSTEM_PROMPT,
            build_user_message,
        )

        response = await self._client.messages.parse(
            model=self._model,
            max_tokens=_DEFAULT_MAX_TOKENS,
            system=SYSTEM_PROMPT,
            messages=[
                {
                    "role": "user",
                    "content": build_user_message(
                        recommendation=recommendation,
                        patient_id=patient_id,
                        source_agent=source_agent,
                        evidence_refs=evidence_refs,
                    ),
                }
            ],
            output_format=ExtractedObligation,
        )
        parsed: ExtractedObligation | None = response.parsed_output
        if parsed is None:
            raise ExtractorError(
                "LLM returned a refusal or could not produce a valid ExtractedObligation."
            )
        return parsed


class MockLLMClient:
    """Test double — returns a pre-canned ExtractedObligation matching a recommendation keyword."""

    def __init__(self, responses: dict[str, ExtractedObligation]) -> None:
        self._responses = responses
        self.call_count = 0
        self.last_recommendation: str | None = None

    async def extract_obligation_structured(
        self,
        *,
        recommendation: str,
        patient_id: str,
        source_agent: str,
        evidence_refs: list[str],
    ) -> ExtractedObligation:
        self.call_count += 1
        self.last_recommendation = recommendation
        lowered = recommendation.lower()
        for keyword, response in self._responses.items():
            if keyword.lower() in lowered:
                return response
        raise ExtractorError(
            f"MockLLMClient has no canned response matching recommendation: {recommendation[:80]!r}"
        )


class ExtractorError(RuntimeError):
    """Raised when the LLM cannot produce a valid ExtractedObligation."""


def get_llm_client() -> LLMClient:
    """Factory — picks Anthropic if `ANTHROPIC_API_KEY` is set; otherwise raises."""
    from backend.config import settings

    if not settings.anthropic_api_key:
        raise ExtractorError(
            "No LLM provider configured. Set ANTHROPIC_API_KEY in .env to enable obligation "
            "extraction (or inject a mock LLMClient via the route's dependency override for tests)."
        )
    return AnthropicLLMClient(api_key=settings.anthropic_api_key, model=settings.llm_model)
