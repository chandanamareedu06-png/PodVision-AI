"""Configurable LLM providers (OpenAI-compatible & Hugging Face Inference API)."""

from __future__ import annotations

import re
import time
from typing import Any

from app.ai_models.base import (
    LLMProvider,
    ProviderNotConfiguredError,
    ProviderRequestError,
    extract_json_object,
)


class OpenAICompatibleLLMProvider(LLMProvider):
    """Works with OpenAI, Groq, OpenRouter, Gemini OpenAI-compat, vLLM, Ollama, etc."""

    DEFAULT_BASE_URL = "https://api.openai.com/v1"

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        base_url: str = "",
        timeout_seconds: int = 120,
        provider_name: str = "openai_compatible",
    ) -> None:
        self.name = provider_name or "openai_compatible"
        self.api_key = api_key.strip()
        self.model = model.strip()
        self.base_url = (base_url.strip() or self.DEFAULT_BASE_URL).rstrip("/")
        self.timeout_seconds = timeout_seconds

    def is_configured(self) -> bool:
        return bool(self.api_key and self.model and self.base_url)

    def complete_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int = 2048,
        temperature: float = 0.2,
    ) -> dict[str, Any]:
        if not self.is_configured():
            raise ProviderNotConfiguredError(
                "LLM provider is not configured. Set LLM_PROVIDER, LLM_API_KEY "
                "(or AI_PROVIDER_API_KEY), and LLM_MODEL."
            )

        try:
            import requests
        except ImportError as exc:
            raise ProviderNotConfiguredError(
                "The 'requests' package is required for HTTP LLM calls."
            ) from exc

        endpoint = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
            "response_format": {"type": "json_object"},
        }

        resp = None
        max_attempts = 3
        for attempt in range(max_attempts):
            try:
                resp = requests.post(
                    endpoint, headers=headers, json=payload, timeout=self.timeout_seconds
                )
                # Some OpenAI-compatible endpoints reject response_format=json_object.
                if resp.status_code == 400 and "response_format" in resp.text.lower():
                    payload.pop("response_format", None)
                    resp = requests.post(
                        endpoint, headers=headers, json=payload, timeout=self.timeout_seconds
                    )
            except Exception as exc:
                raise ProviderRequestError(
                    f"Failed to contact LLM provider ({self.name}): {exc}"
                ) from exc

            if resp.status_code == 429 and attempt < max_attempts - 1:
                retry_after = 0.0
                header_val = resp.headers.get("retry-after")
                if header_val:
                    try:
                        retry_after = float(header_val)
                    except ValueError:
                        retry_after = 0.0
                if retry_after <= 0:
                    match = re.search(r"try again in\s*([0-9]+(?:\.[0-9]+)?)s", resp.text, re.IGNORECASE)
                    if match:
                        retry_after = float(match.group(1))
                wait_seconds = min(max(retry_after, 3.0 * (attempt + 1)), 25.0)
                time.sleep(wait_seconds)
                continue
            break

        assert resp is not None
        if resp.status_code >= 400:
            raise ProviderRequestError(
                f"LLM provider ({self.name}) returned HTTP {resp.status_code}: {resp.text[:400]}"
            )

        try:
            body = resp.json()
            content = body["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise ProviderRequestError(
                f"Unexpected response shape from LLM provider ({self.name}): {exc}"
            ) from exc

        if not isinstance(content, str) or not content.strip():
            raise ProviderRequestError(f"LLM provider ({self.name}) returned empty content.")

        return extract_json_object(content)


class HuggingFaceLLMProvider(LLMProvider):
    """Uses the Hugging Face Inference Router chat-completions endpoint."""

    name = "huggingface"
    DEFAULT_BASE_URL = "https://router.huggingface.co/v1"

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        base_url: str = "",
        timeout_seconds: int = 120,
    ) -> None:
        self.api_key = api_key.strip()
        self.model = model.strip()
        self.base_url = (base_url.strip() or self.DEFAULT_BASE_URL).rstrip("/")
        self.timeout_seconds = timeout_seconds

    def is_configured(self) -> bool:
        return bool(self.api_key and self.model and self.base_url)

    def complete_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int = 2048,
        temperature: float = 0.2,
    ) -> dict[str, Any]:
        if not self.is_configured():
            raise ProviderNotConfiguredError(
                "Hugging Face LLM provider is not configured. "
                "Set LLM_PROVIDER=huggingface, LLM_API_KEY (or HF_TOKEN), and LLM_MODEL."
            )

        delegate = OpenAICompatibleLLMProvider(
            api_key=self.api_key,
            model=self.model,
            base_url=self.base_url,
            timeout_seconds=self.timeout_seconds,
            provider_name=self.name,
        )
        return delegate.complete_json(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            max_tokens=max_tokens,
            temperature=temperature,
        )


class UnconfiguredLLMProvider(LLMProvider):
    """Explicitly fails with ``ProviderNotConfiguredError`` when no LLM is configured."""

    name = "unconfigured"
    model = ""

    def __init__(self, reason: str) -> None:
        self.reason = reason

    def is_configured(self) -> bool:
        return False

    def complete_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int = 2048,
        temperature: float = 0.2,
    ) -> dict[str, Any]:
        raise ProviderNotConfiguredError(self.reason)
