from __future__ import annotations

import httpx

from app.inference.openai_compatible_provider import OpenAICompatibleProvider


class FreeLLMAPIProvider(OpenAICompatibleProvider):
    """FreeLLMAPI running on this machine: an OpenAI-compatible gateway named freellmapi."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        default_model: str,
        base_url: str,
        timeout_seconds: float = 60.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        super().__init__(
            name="freellmapi",
            base_url=base_url,
            default_model=default_model,
            api_key=api_key,
            timeout_seconds=timeout_seconds,
            transport=transport,
        )
