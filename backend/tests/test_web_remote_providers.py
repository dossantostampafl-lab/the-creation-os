from __future__ import annotations

import httpx
import pytest

from app.capabilities.contracts import CapabilityContext, CapabilityIntent, MissionAuthorization
from app.capabilities.web_providers import (
    ProviderUnavailable,
    RemoteContractWebProvider,
    WebProviderMetadata,
    web_provider_candidates,
)


def _context() -> CapabilityContext:
    return CapabilityContext(
        mission_id="mission-remote-provider",
        authorization=MissionAuthorization(
            allowed_capabilities=["web"],
            authorized_by="creator",
            authorized_at="2026-09-27T00:00:00Z",
        ),
    )


def _metadata(*actions: str, review: str = "approved", shadow: bool = True, production: bool = False) -> WebProviderMetadata:
    return WebProviderMetadata(
        origin="remote:test",
        license="provider-terms",
        security_review=review,
        supported_actions=frozenset(actions),
        shadow_enabled=shadow,
        production_enabled=production,
    )


@pytest.mark.asyncio
async def test_remote_provider_normalizes_success_and_classifies_rate_limit_and_malformed_json() -> None:
    def success(request: httpx.Request) -> httpx.Response:
        assert request.headers["authorization"] == "Bearer secret"
        return httpx.Response(200, json={"items": [{"url": "https://example.com"}]})

    provider = RemoteContractWebProvider(
        name="remote",
        endpoint="https://provider.example/execute",
        api_key="secret",
        actions=("search",),
        transport=httpx.MockTransport(success),
        metadata=_metadata("search"),
    )
    data = await provider.execute(
        CapabilityIntent(capability="web", action="search", resource="creation os"),
        _context(),
    )
    assert data["items"][0]["url"] == "https://example.com"

    limited = RemoteContractWebProvider(
        name="limited",
        endpoint="https://provider.example/execute",
        actions=("search",),
        transport=httpx.MockTransport(lambda request: httpx.Response(429, json={"error": "rate"})),
        metadata=_metadata("search"),
    )
    with pytest.raises(ProviderUnavailable, match="429"):
        await limited.execute(CapabilityIntent(capability="web", action="search", resource="q"), _context())

    malformed = RemoteContractWebProvider(
        name="malformed",
        endpoint="https://provider.example/execute",
        actions=("search",),
        transport=httpx.MockTransport(lambda request: httpx.Response(200, text="not-json")),
        metadata=_metadata("search"),
    )
    with pytest.raises(ProviderUnavailable, match="malformed JSON"):
        await malformed.execute(CapabilityIntent(capability="web", action="search", resource="q"), _context())


def test_uncertified_or_incomplete_provider_cannot_be_selected_for_material_use() -> None:
    pending = RemoteContractWebProvider(
        name="pending",
        endpoint="https://provider.example/execute",
        actions=("search",),
        metadata=_metadata("search", review="pending", shadow=True, production=True),
    )
    assert web_provider_candidates("search", [pending])[0].name == "pending"
    assert web_provider_candidates("search", [pending], material=True) == []

    incomplete = RemoteContractWebProvider(
        name="incomplete",
        endpoint="https://provider.example/execute",
        actions=("search",),
        metadata=WebProviderMetadata(
            origin="",
            license="",
            security_review="approved",
            supported_actions=frozenset({"search"}),
            shadow_enabled=True,
            production_enabled=True,
        ),
    )
    assert web_provider_candidates("search", [incomplete]) == []
