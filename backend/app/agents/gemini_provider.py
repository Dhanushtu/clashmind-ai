"""Optional structured Gemini LLM provider built on google-genai."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Callable, TypeVar

from google import genai
from google.genai import errors as genai_errors
from google.genai import types as genai_types
from pydantic import BaseModel, ValidationError

from app.core.config import Settings, get_settings
from app.core.exceptions import LLMProviderError
from app.core.logging import get_logger

SchemaT = TypeVar("SchemaT", bound=BaseModel)
logger = get_logger("clashmind.gemini_provider")


@dataclass(frozen=True)
class ProviderStatus:
    """Honest runtime status of the optional Gemini integration."""

    configured: bool
    mode: str
    model: str | None
    timeout_seconds: float
    supports_vision: bool
    supports_structured_output: bool
    note: str


class GeminiStructuredProvider:
    """Thin wrapper over google-genai for Pydantic-validated structured outputs.

    When GEMINI_API_KEY is absent, is_configured() is False and callers run in
    deterministic_baseline mode without fabricating LLM claims.
    """

    def __init__(
        self,
        settings: Settings | None = None,
        client_factory: Callable[[str, float], Any] | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._client_factory = client_factory

    def is_configured(self) -> bool:
        """Return True only when a non-empty GEMINI_API_KEY is configured."""
        return bool(self._settings.gemini_api_key and self._settings.gemini_api_key.strip())

    def provider_status(self) -> ProviderStatus:
        """Return honest configuration and operating-mode metadata."""
        if self.is_configured():
            return ProviderStatus(
                configured=True,
                mode="gemini_structured_json",
                model=self._settings.gemini_model,
                timeout_seconds=self._settings.gemini_timeout_seconds,
                supports_vision=True,
                supports_structured_output=True,
                note=(
                    f"Gemini multimodal + structured reasoning enabled via model {self._settings.gemini_model}. "
                    "Outputs are tagged LLM_GENERATED_CLAIM / PROBABLE and checked by deterministic StrategyValidator."
                ),
            )
        return ProviderStatus(
            configured=False,
            mode="deterministic_baseline",
            model=None,
            timeout_seconds=self._settings.gemini_timeout_seconds,
            supports_vision=False,
            supports_structured_output=False,
            note=(
                "GEMINI_API_KEY is not configured; Module 2 runs in deterministic_baseline mode "
                "using OpenCV structural ROI proposals and deterministic rules without fabricating LLM claims."
            ),
        )

    def _build_client(self, timeout_seconds: float) -> Any:
        api_key = (self._settings.gemini_api_key or "").strip()
        if not api_key:
            raise LLMProviderError(
                "Gemini API key is not configured.",
                details={"configured": False, "mode": "deterministic_baseline"},
            )
        if self._client_factory is not None:
            return self._client_factory(api_key, timeout_seconds)
        timeout_ms = max(1000, int(timeout_seconds * 1000))
        return genai.Client(
            api_key=api_key,
            http_options=genai_types.HttpOptions(timeout=timeout_ms),
        )

    def generate_structured(
        self,
        *,
        system_instruction: str,
        prompt: str,
        response_schema: type[SchemaT],
        temperature: float = 0.2,
        timeout_seconds: float | None = None,
    ) -> SchemaT:
        """Request schema-bound JSON from Gemini and validate with Pydantic."""
        return self._execute_structured_request(
            system_instruction=system_instruction,
            contents=prompt,
            response_schema=response_schema,
            temperature=temperature,
            timeout_seconds=timeout_seconds,
        )

    def generate_multimodal_structured(
        self,
        *,
        system_instruction: str,
        prompt: str,
        image_bytes: bytes,
        mime_type: str,
        response_schema: type[SchemaT],
        temperature: float = 0.15,
        timeout_seconds: float | None = None,
    ) -> SchemaT:
        """Send actual image bytes + prompt to Gemini multimodal vision and validate Pydantic JSON."""
        image_part = genai_types.Part.from_bytes(data=image_bytes, mime_type=mime_type)
        return self._execute_structured_request(
            system_instruction=system_instruction,
            contents=[image_part, prompt],
            response_schema=response_schema,
            temperature=temperature,
            timeout_seconds=timeout_seconds,
        )

    def _execute_structured_request(
        self,
        *,
        system_instruction: str,
        contents: Any,
        response_schema: type[SchemaT],
        temperature: float = 0.2,
        timeout_seconds: float | None = None,
    ) -> SchemaT:
        effective_timeout = (
            float(timeout_seconds)
            if timeout_seconds is not None
            else float(self._settings.gemini_timeout_seconds)
        )
        client = self._build_client(effective_timeout)
        model_name = self._settings.gemini_model

        config = genai_types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=temperature,
            response_mime_type="application/json",
            response_schema=response_schema,
        )

        try:
            response = client.models.generate_content(
                model=model_name,
                contents=contents,
                config=config,
            )
        except genai_errors.APIError as exc:
            logger.warning("Gemini API error: %s", exc)
            raise LLMProviderError(
                f"Gemini API call failed: {exc}",
                details={"model": model_name, "error_type": type(exc).__name__},
            ) from exc
        except TimeoutError as exc:
            logger.warning("Gemini request timed out after %.1fs", effective_timeout)
            raise LLMProviderError(
                f"Gemini request timed out after {effective_timeout:.1f}s.",
                details={"model": model_name, "timeout_seconds": effective_timeout},
            ) from exc
        except Exception as exc:
            exc_name = type(exc).__name__
            if "Timeout" in exc_name or "timed out" in str(exc).lower():
                raise LLMProviderError(
                    f"Gemini request timed out after {effective_timeout:.1f}s: {exc}",
                    details={"model": model_name, "error_type": exc_name},
                ) from exc
            raise LLMProviderError(
                f"Gemini provider call raised {exc_name}: {exc}",
                details={"model": model_name, "error_type": exc_name},
            ) from exc

        parsed = getattr(response, "parsed", None)
        if isinstance(parsed, response_schema):
            return parsed
        if isinstance(parsed, dict):
            try:
                return response_schema.model_validate(parsed)
            except ValidationError as exc:
                raise LLMProviderError(
                    "Gemini parsed payload failed Pydantic validation.",
                    details={"validation_errors": exc.errors()},
                ) from exc

        raw_text = getattr(response, "text", None)
        if not raw_text or not isinstance(raw_text, str) or not raw_text.strip():
            raise LLMProviderError(
                "Gemini returned an empty response body.",
                details={"model": model_name},
            )

        cleaned = raw_text.strip()
        if cleaned.startswith("```"):
            lines = cleaned.splitlines()
            if lines and lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip().startswith("```"):
                lines = lines[:-1]
            cleaned = "\n".join(lines).strip()

        try:
            payload = json.loads(cleaned)
        except json.JSONDecodeError as exc:
            raise LLMProviderError(
                f"Gemini returned malformed JSON: {exc}",
                details={"model": model_name, "raw_preview": cleaned[:240]},
            ) from exc

        try:
            return response_schema.model_validate(payload)
        except ValidationError as exc:
            raise LLMProviderError(
                "Gemini JSON response failed schema validation.",
                details={"model": model_name, "validation_errors": exc.errors()},
            ) from exc

