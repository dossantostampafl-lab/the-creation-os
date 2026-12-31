from __future__ import annotations

import os
from datetime import timedelta
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, ValidationInfo, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

SUPPORTED_LLM_PROVIDERS = frozenset({"chatgpt", "openai", "anthropic", "freellmapi", "openai_compatible"})

# The values .env.example ships. They are published, so they are not credentials anywhere.
PLACEHOLDER_SECRETS = frozenset({"replace-me-with-a-secure-random-value", "change-me-securely"})


def _split_providers(value: str) -> list[str]:
    return [name.strip().lower() for name in value.split(",") if name.strip()]


class Settings(BaseSettings):
    telemetry_enabled: bool = False
    telemetry_otlp_endpoint: str = "http://otel-collector:4318"
    telemetry_sample_ratio: float = Field(1.0, ge=0.0, le=1.0)

    @field_validator("telemetry_otlp_endpoint")
    @classmethod
    def validate_telemetry_endpoint(cls, value: str) -> str:
        parsed = urlsplit(value)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.path not in {"", "/"}:
            raise ValueError("telemetry endpoint must be an HTTP(S) origin without credentials")
        return value.rstrip("/")

    app_env: str
    secret_key: SecretStr = Field(validation_alias="APP_SECRET_KEY")
    creator_bootstrap_username: str
    creator_bootstrap_password: SecretStr
    sovereign_creator_id: str | None = None
    access_token_expire_minutes: int = 15
    refresh_token_expire_minutes: int = 1440
    login_max_failures: int = 10
    login_failure_window_seconds: int = 300
    database_url: str
    redis_url: str
    cors_allow_origins: str = ""
    llm_provider: str = "fake"
    llm_fallback_providers: str = ""
    llm_model: str = "fake"
    llm_api_key: SecretStr | None = None
    chatgpt_model: str = "gpt-6.1-sol"
    chatgpt_credentials_file: str = "/var/lib/creation/chatgpt/credentials.json"
    chatgpt_base_url: str = "https://api.openai.com/v1"
    chatgpt_timeout_seconds: float = Field(60.0, gt=0.0, le=120.0)
    chatgpt_background_automation_consent: bool = False
    # Opt-in: when the ChatGPT plan cannot answer, the request may continue on LLM_FALLBACK_PROVIDERS.
    # Every such answer is marked fallback_from/fallback_reason and shown as such to the Creator,
    # so the switch is never silent (OpenAI SIWC forbids silently changing the billing path).
    chatgpt_fallback_enabled: bool = False
    embedding_provider: str = "fake"
    embedding_model: str = "fake"
    semantic_cache_mode: str = "shadow"
    semantic_cache_policy_version: str = "sc-v1"
    semantic_cache_embedding_version: str = "v1"
    semantic_cache_redis_prefix: str = "tco:semantic-cache"
    semantic_cache_similarity_threshold: float = Field(0.94, ge=0.0, le=1.0)
    semantic_cache_revalidate_threshold: float = Field(0.90, ge=0.0, le=1.0)
    semantic_cache_max_candidates: int = Field(5, ge=1, le=50)
    semantic_cache_ttl_seconds: int = Field(86400, ge=1)
    semantic_cache_document_ttl_seconds: int = Field(3600, ge=1)
    semantic_cache_deterministic_ttl_seconds: int = Field(3600, ge=1)
    semantic_cache_lock_seconds: int = Field(30, ge=1, le=300)
    semantic_cache_singleflight_wait_ms: int = Field(250, ge=0, le=5000)
    deus_knowledge_ingestion_enabled: bool = False
    deus_context_retrieval_enabled: bool = False
    deus_autonomy_discovery_enabled: bool = False
    deus_autonomy_competition_enabled: bool = False
    opportunity_competitor_limit: int = Field(3, ge=2, le=12)
    opportunity_composition_enabled: bool = True
    opportunity_max_per_cycle: int = Field(2, ge=1, le=50)
    opportunity_research_lease_seconds: int = Field(600, ge=60, le=86400)
    opportunity_executive_lease_seconds: int = Field(1800, ge=60, le=86400)
    opportunity_stale_claim_seconds: int = Field(900, ge=60, le=86400)
    # One competition every 3 hours: each cycle is minutes of inference, and it must leave the
    # reserve free for DEUS.
    opportunity_competition_cycle_seconds: int = Field(10800, ge=10, le=86400)
    opportunity_inference_backoff_max_seconds: int = Field(
        1800, ge=10, le=86400
    )
    perception_sensor_bindings_json: str = '{"web.search":{"capability":"web","action":"search"}}'
    perception_sensor_allowlist: str = ""
    perception_max_sensors_per_cycle: int = Field(4, ge=1, le=32)
    deus_diagnostics_enabled: bool = False
    deus_obsidian_export_enabled: bool = False
    release_artifacts_dir: str = "/var/lib/creation/releases"
    cyber_range_controller_url: str = ""
    cyber_range_control_token: SecretStr | None = None
    stf_auto_training_enabled: bool = False
    stf_auto_training_cycle_seconds: int = Field(60, ge=10, le=3600)
    deus_obsidian_root: str = "/var/lib/creation/obsidian"
    deus_diagnostics_root: str = "/var/lib/creation/diagnostics"
    deus_diagnostics_task_stall_seconds: int = Field(900, ge=30)
    deus_diagnostics_projection_max_lag: int = Field(100, ge=0)
    trinity_enabled: bool = True
    trinity_min_confidence: float = Field(0.7, ge=0.0, le=1.0)
    # One extra model call per Task checks its answer against the step's completion criteria.
    agent_verify_completion: bool = True
    # A failed Mission gets one recovery plan from ROCKMAM, which waits for the Creator's authorization.
    mission_recovery_enabled: bool = True
    # A FreeLLMAPI answer routinely takes longer than 5s; a shorter budget made the reserve useless.
    deus_chat_provider_timeout_seconds: float = Field(12.0, gt=0.0, le=20.0)
    # A ChatGPT-plan turn only counts once response.completed arrives (about 3s when healthy).
    # Past 10s the plan is stuck or limited, and the Creator is better served by the reserve.
    deus_chat_chatgpt_timeout_seconds: float = Field(10.0, gt=0.0, le=60.0)
    deus_chat_total_timeout_seconds: float = Field(25.0, gt=0.0, le=45.0)
    workspace_root: str = "/var/lib/creation/workspaces"
    workspace_max_bytes: int = Field(1_000_000, ge=1)
    public_news_search_enabled: bool = False
    web_capability_enabled: bool = True
    web_timeout_seconds: float = Field(15.0, gt=0.0)
    web_max_bytes: int = Field(500_000, ge=1)
    web_provider_preference: str = ""
    web_crawlee_endpoint: str | None = None
    web_crawl4ai_endpoint: str | None = None
    web_firecrawl_endpoint: str | None = None
    web_firecrawl_api_key: SecretStr | None = None
    web_exa_endpoint: str | None = None
    web_exa_api_key: SecretStr | None = None
    web_tavily_endpoint: str | None = None
    web_tavily_api_key: SecretStr | None = None
    web_brave_endpoint: str | None = None
    web_brave_api_key: SecretStr | None = None
    web_apify_endpoint: str | None = None
    web_apify_api_key: SecretStr | None = None
    web_remote_security_review: str = "pending"
    web_remote_shadow_enabled: bool = True
    web_remote_production_enabled: bool = False
    mcp_servers_json: str = ""
    mcp_timeout_seconds: float = Field(15.0, gt=0.0, le=60.0)
    real_economic_mode_enabled: bool = False
    economic_currency: str = "BRL"
    economic_genesis_amount: float = Field(10.0, ge=0.0)
    economic_structural_reserve_ratio: float = Field(0.50, ge=0.0, le=1.0)
    economic_max_operational_ratio: float = Field(0.50, ge=0.0, le=1.0)
    economic_max_risk_per_action_ratio: float = Field(0.10, ge=0.0, le=1.0)
    economic_max_exposure_ratio: float = Field(0.30, ge=0.0, le=1.0)
    economic_daily_stop_ratio: float = Field(0.10, ge=0.0, le=1.0)
    economic_drawdown_stop_ratio: float = Field(0.20, ge=0.0, le=1.0)
    proto_base_url: str | None = None
    proto_creation_shared_secret: SecretStr | None = None
    proto_timeout_seconds: float = Field(10.0, gt=0.0, le=60.0)
    deus_local_voice_models_dir: str = "/var/lib/creation/voice"
    deus_local_voice_cpu_threads: int = Field(2, ge=1, le=2)
    deus_local_voice_silence_ms: int = Field(1000, ge=200, le=1500)
    # DEUS speech: "kokoro" (local) or "google" (Cloud Text-to-Speech via the VM service account).
    deus_voice_tts_provider: Literal["kokoro", "google"] = "kokoro"
    deus_google_tts_voice: str = "pt-BR-Chirp3-HD-Charon"
    # Temporary troubleshooting only: logs what local recognition heard, i.e. the creator's speech.
    deus_voice_debug_transcripts: bool = False
    voice_session_ticket_ttl_seconds: int = Field(20, ge=5, le=120)
    deus_voice_session_enabled: bool = False
    deus_voice_primary_provider: str = "chatgpt"
    deus_voice_first_token_timeout_ms: int = Field(2500, ge=250, le=15000)
    deus_voice_chatgpt_first_token_timeout_ms: int = Field(10000, ge=250, le=15000)
    deus_voice_event_timeout_seconds: float = Field(15.0, gt=0.0, le=30.0)

    model_config = SettingsConfigDict(
        env_file=os.path.join(os.path.dirname(__file__), "..", "..", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_allow_origins.split(",") if origin.strip()]

    @property
    def web_provider_preferences(self) -> list[str]:
        return [name.strip().lower() for name in self.web_provider_preference.split(",") if name.strip()]

    @property
    def deus_chat_attempt_timeouts_by_provider(self) -> dict[str, float]:
        return {"chatgpt": self.deus_chat_chatgpt_timeout_seconds}

    @property
    def deus_chat_effective_total_timeout_seconds(self) -> float:
        """The whole-turn ceiling, widened by ChatGPT's own attempt when it is in the chain."""
        if "chatgpt" in self.inference_provider_chain:
            return self.deus_chat_total_timeout_seconds + self.deus_chat_chatgpt_timeout_seconds
        return self.deus_chat_total_timeout_seconds

    @property
    def inference_provider_chain(self) -> list[str]:
        """Configured provider followed by the declared fallbacks, in order."""
        chain = [self.llm_provider.strip().lower()]
        chain.extend(
            name
            for name in _split_providers(self.llm_fallback_providers)
            if name not in chain
        )
        return chain

    @property
    def access_token_expires(self) -> timedelta:
        return timedelta(minutes=self.access_token_expire_minutes)

    @property
    def refresh_token_expires(self) -> timedelta:
        return timedelta(minutes=self.refresh_token_expire_minutes)

    @property
    def proto_bridge_configured(self) -> bool:
        configured_value = self.proto_creation_shared_secret
        return bool(
            self.proto_base_url
            and configured_value is not None
            and configured_value.get_secret_value().strip()
        )

    @field_validator("secret_key")
    @classmethod
    def validate_secret_key(cls, value: SecretStr, info: ValidationInfo) -> SecretStr:
        raw = value.get_secret_value()
        # This key signs every access and refresh token, so in production it must be a real
        # secret: the example value is published, and a short one is guessable.
        if info.data.get("app_env") == "production":
            if raw in PLACEHOLDER_SECRETS:
                raise ValueError("APP_SECRET_KEY is still the published example value; generate a new one")
            if len(raw) < 32:
                raise ValueError("APP_SECRET_KEY must be at least 32 characters in production")
        return value

    @field_validator("creator_bootstrap_password")
    @classmethod
    def validate_creator_bootstrap_password(cls, value: SecretStr, info: ValidationInfo) -> SecretStr:
        if info.data.get("app_env") == "production" and value.get_secret_value() in PLACEHOLDER_SECRETS:
            raise ValueError("CREATOR_BOOTSTRAP_PASSWORD is still the published example value")
        return value

    @field_validator("app_env")
    @classmethod
    def validate_env(cls, value: str) -> str:
        if value not in {"development", "test", "production"}:
            raise ValueError("APP_ENV must be development, test, or production")
        return value

    @field_validator("llm_fallback_providers")
    @classmethod
    def validate_llm_fallback_providers(cls, value: str, info: ValidationInfo) -> str:
        names = _split_providers(value)
        if "fake" in names:
            raise ValueError("LLM_FALLBACK_PROVIDERS must not contain fake")
        if "chatgpt" in names:
            raise ValueError(
                "ChatGPT plan usage must be configured as LLM_PROVIDER, not as a silent fallback"
            )
        unsupported = [name for name in names if name not in SUPPORTED_LLM_PROVIDERS]
        if unsupported:
            raise ValueError(
                "LLM_FALLBACK_PROVIDERS must list supported providers: "
                + ", ".join(sorted(SUPPORTED_LLM_PROVIDERS))
            )
        if len(set(names)) != len(names):
            raise ValueError("LLM_FALLBACK_PROVIDERS must not repeat a provider")
        primary = str(info.data.get("llm_provider", "")).strip().lower()
        if primary in names:
            raise ValueError("LLM_FALLBACK_PROVIDERS must not repeat LLM_PROVIDER")
        return ",".join(names)

    @model_validator(mode="after")
    def validate_chatgpt_background_automation_consent(self) -> Settings:
        autonomous = self.deus_autonomy_discovery_enabled or self.deus_autonomy_competition_enabled
        if "chatgpt" in self.inference_provider_chain and autonomous and not self.chatgpt_background_automation_consent:
            raise ValueError(
                "ChatGPT-backed background automation requires explicit "
                "CHATGPT_BACKGROUND_AUTOMATION_CONSENT=true"
            )
        return self

    @field_validator("deus_chat_total_timeout_seconds")
    @classmethod
    def validate_deus_chat_deadlines(cls, value: float, info: ValidationInfo) -> float:
        raw_per_provider = info.data.get("deus_chat_provider_timeout_seconds", 12.0)
        per_provider = (
            float(raw_per_provider)
            if isinstance(raw_per_provider, (int, float, str))
            else 12.0
        )
        if value <= per_provider:
            raise ValueError(
                "DEUS_CHAT_TOTAL_TIMEOUT_SECONDS must be greater than DEUS_CHAT_PROVIDER_TIMEOUT_SECONDS"
            )
        return value

    @field_validator("deus_voice_primary_provider")
    @classmethod
    def validate_deus_voice_primary_provider(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in SUPPORTED_LLM_PROVIDERS:
            raise ValueError("DEUS_VOICE_PRIMARY_PROVIDER must be a supported LLM provider")
        return normalized

    @field_validator("semantic_cache_mode")
    @classmethod
    def validate_semantic_cache_mode(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in {"off", "shadow", "exact", "semantic"}:
            raise ValueError("SEMANTIC_CACHE_MODE must be off, shadow, exact, or semantic")
        return normalized

    @field_validator("semantic_cache_revalidate_threshold")
    @classmethod
    def validate_semantic_cache_threshold_order(cls, value: float, info: ValidationInfo) -> float:
        raw_hit_threshold = info.data.get("semantic_cache_similarity_threshold", 0.94)
        hit_threshold = (
            float(raw_hit_threshold)
            if isinstance(raw_hit_threshold, (int, float, str))
            else 0.94
        )
        if value > hit_threshold:
            raise ValueError("SEMANTIC_CACHE_REVALIDATE_THRESHOLD must be <= SEMANTIC_CACHE_SIMILARITY_THRESHOLD")
        return value

    @field_validator("semantic_cache_policy_version", "semantic_cache_embedding_version", "semantic_cache_redis_prefix")
    @classmethod
    def validate_semantic_cache_nonempty(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("semantic cache version and prefix values must not be empty")
        return normalized

    @field_validator("cors_allow_origins")
    @classmethod
    def validate_cors_allow_origins(cls, value: str, info: ValidationInfo) -> str:
        origins = [origin.strip() for origin in value.split(",") if origin.strip()]
        if info.data.get("app_env") == "production" and "*" in origins:
            raise ValueError("CORS_ALLOW_ORIGINS must not contain wildcard in production")
        return ",".join(origins)

    @field_validator("proto_base_url")
    @classmethod
    def validate_proto_base_url(cls, value: str | None, info: ValidationInfo) -> str | None:
        if value is None or not value.strip():
            return None
        normalized = value.strip().rstrip("/")
        parsed = urlsplit(normalized)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("PROTO_BASE_URL must be an absolute HTTP(S) origin")
        if parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("PROTO_BASE_URL must not contain credentials, query, or fragment")
        if parsed.path not in {"", "/"}:
            raise ValueError("PROTO_BASE_URL must be an origin without a path")
        if info.data.get("app_env") == "production" and parsed.scheme != "https":
            raise ValueError("PROTO_BASE_URL must use HTTPS in production")
        return normalized

    @field_validator("proto_creation_shared_secret")
    @classmethod
    def validate_proto_credential(cls, value: SecretStr | None, info: ValidationInfo) -> SecretStr | None:
        if value is None:
            return None
        raw = value.get_secret_value().strip()
        if not raw:
            return None
        if info.data.get("app_env") == "production" and len(raw) < 32:
            raise ValueError("PROTO_CREATION_SHARED_SECRET must be at least 32 characters in production")
        return SecretStr(raw)


settings = Settings()  # type: ignore[call-arg]
