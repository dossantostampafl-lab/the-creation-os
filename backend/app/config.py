from __future__ import annotations

import os
from datetime import timedelta
from urllib.parse import urlsplit

from pydantic.v1 import BaseSettings, Field, SecretStr, root_validator, validator

SUPPORTED_LLM_PROVIDERS = frozenset({"chatgpt", "openai", "anthropic", "freellmapi", "openai_compatible"})

# The values .env.example ships. They are published, so they are not credentials anywhere.
PLACEHOLDER_SECRETS = frozenset({"replace-me-with-a-secure-random-value", "change-me-securely"})


def _split_providers(value: str) -> list[str]:
    return [name.strip().lower() for name in value.split(",") if name.strip()]


class Settings(BaseSettings):
    telemetry_enabled: bool = Field(False, env="TELEMETRY_ENABLED")
    telemetry_otlp_endpoint: str = Field("http://otel-collector:4318", env="TELEMETRY_OTLP_ENDPOINT")
    telemetry_sample_ratio: float = Field(1.0, ge=0.0, le=1.0, env="TELEMETRY_SAMPLE_RATIO")

    @validator("telemetry_otlp_endpoint")
    def validate_telemetry_endpoint(cls, value: str) -> str:
        parsed = urlsplit(value)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.path not in {"", "/"}:
            raise ValueError("telemetry endpoint must be an HTTP(S) origin without credentials")
        return value.rstrip("/")

    app_env: str = Field(..., env="APP_ENV")
    secret_key: SecretStr = Field(..., env="APP_SECRET_KEY")
    creator_bootstrap_username: str = Field(..., env="CREATOR_BOOTSTRAP_USERNAME")
    creator_bootstrap_password: SecretStr = Field(..., env="CREATOR_BOOTSTRAP_PASSWORD")
    sovereign_creator_id: str | None = Field(None, env="SOVEREIGN_CREATOR_ID")
    access_token_expire_minutes: int = Field(15, env="ACCESS_TOKEN_EXPIRE_MINUTES")
    refresh_token_expire_minutes: int = Field(1440, env="REFRESH_TOKEN_EXPIRE_MINUTES")
    login_max_failures: int = Field(10, env="LOGIN_MAX_FAILURES")
    login_failure_window_seconds: int = Field(300, env="LOGIN_FAILURE_WINDOW_SECONDS")
    database_url: str = Field(..., env="DATABASE_URL")
    redis_url: str = Field(..., env="REDIS_URL")
    cors_allow_origins: str = Field("", env="CORS_ALLOW_ORIGINS")
    llm_provider: str = Field("fake", env="LLM_PROVIDER")
    llm_fallback_providers: str = Field("", env="LLM_FALLBACK_PROVIDERS")
    llm_model: str = Field("fake", env="LLM_MODEL")
    llm_api_key: SecretStr | None = Field(None, env="LLM_API_KEY")
    chatgpt_model: str = Field("gpt-6.1-sol", env="CHATGPT_MODEL")
    chatgpt_credentials_file: str = Field("/var/lib/creation/chatgpt/credentials.json", env="CHATGPT_CREDENTIALS_FILE")
    chatgpt_base_url: str = Field("https://api.openai.com/v1", env="CHATGPT_BASE_URL")
    chatgpt_timeout_seconds: float = Field(60.0, gt=0.0, le=120.0, env="CHATGPT_TIMEOUT_SECONDS")
    chatgpt_background_automation_consent: bool = Field(False, env="CHATGPT_BACKGROUND_AUTOMATION_CONSENT")
    # Opt-in: when the ChatGPT plan cannot answer, the request may continue on LLM_FALLBACK_PROVIDERS.
    # Every such answer is marked fallback_from/fallback_reason and shown as such to the Creator,
    # so the switch is never silent (OpenAI SIWC forbids silently changing the billing path).
    chatgpt_fallback_enabled: bool = Field(False, env="CHATGPT_FALLBACK_ENABLED")
    embedding_provider: str = Field("fake", env="EMBEDDING_PROVIDER")
    embedding_model: str = Field("fake", env="EMBEDDING_MODEL")
    semantic_cache_mode: str = Field("shadow", env="SEMANTIC_CACHE_MODE")
    semantic_cache_policy_version: str = Field("sc-v1", env="SEMANTIC_CACHE_POLICY_VERSION")
    semantic_cache_embedding_version: str = Field("v1", env="SEMANTIC_CACHE_EMBEDDING_VERSION")
    semantic_cache_redis_prefix: str = Field("tco:semantic-cache", env="SEMANTIC_CACHE_REDIS_PREFIX")
    semantic_cache_similarity_threshold: float = Field(0.94, ge=0.0, le=1.0, env="SEMANTIC_CACHE_SIMILARITY_THRESHOLD")
    semantic_cache_revalidate_threshold: float = Field(0.90, ge=0.0, le=1.0, env="SEMANTIC_CACHE_REVALIDATE_THRESHOLD")
    semantic_cache_max_candidates: int = Field(5, ge=1, le=50, env="SEMANTIC_CACHE_MAX_CANDIDATES")
    semantic_cache_ttl_seconds: int = Field(86400, ge=1, env="SEMANTIC_CACHE_TTL_SECONDS")
    semantic_cache_document_ttl_seconds: int = Field(3600, ge=1, env="SEMANTIC_CACHE_DOCUMENT_TTL_SECONDS")
    semantic_cache_deterministic_ttl_seconds: int = Field(3600, ge=1, env="SEMANTIC_CACHE_DETERMINISTIC_TTL_SECONDS")
    semantic_cache_lock_seconds: int = Field(30, ge=1, le=300, env="SEMANTIC_CACHE_LOCK_SECONDS")
    semantic_cache_singleflight_wait_ms: int = Field(250, ge=0, le=5000, env="SEMANTIC_CACHE_SINGLEFLIGHT_WAIT_MS")
    deus_knowledge_ingestion_enabled: bool = Field(False, env="DEUS_KNOWLEDGE_INGESTION_ENABLED")
    deus_context_retrieval_enabled: bool = Field(False, env="DEUS_CONTEXT_RETRIEVAL_ENABLED")
    deus_autonomy_discovery_enabled: bool = Field(False, env="DEUS_AUTONOMY_DISCOVERY_ENABLED")
    deus_autonomy_competition_enabled: bool = Field(False, env="DEUS_AUTONOMY_COMPETITION_ENABLED")
    opportunity_competitor_limit: int = Field(3, ge=2, le=12, env="OPPORTUNITY_COMPETITOR_LIMIT")
    opportunity_composition_enabled: bool = Field(True, env="OPPORTUNITY_COMPOSITION_ENABLED")
    opportunity_max_per_cycle: int = Field(2, ge=1, le=50, env="OPPORTUNITY_MAX_PER_CYCLE")
    opportunity_research_lease_seconds: int = Field(600, ge=60, le=86400, env="OPPORTUNITY_RESEARCH_LEASE_SECONDS")
    opportunity_executive_lease_seconds: int = Field(1800, ge=60, le=86400, env="OPPORTUNITY_EXECUTIVE_LEASE_SECONDS")
    opportunity_stale_claim_seconds: int = Field(900, ge=60, le=86400, env="OPPORTUNITY_STALE_CLAIM_SECONDS")
    # One competition every 3 hours: each cycle is minutes of inference, and it must leave the
    # reserve free for DEUS.
    opportunity_competition_cycle_seconds: int = Field(10800, ge=10, le=86400, env="OPPORTUNITY_COMPETITION_CYCLE_SECONDS")
    opportunity_inference_backoff_max_seconds: int = Field(
        1800, ge=10, le=86400, env="OPPORTUNITY_INFERENCE_BACKOFF_MAX_SECONDS"
    )
    perception_sensor_bindings_json: str = Field('{"web.search":{"capability":"web","action":"search"}}', env="PERCEPTION_SENSOR_BINDINGS_JSON")
    perception_sensor_allowlist: str = Field("", env="PERCEPTION_SENSOR_ALLOWLIST")
    perception_max_sensors_per_cycle: int = Field(4, ge=1, le=32, env="PERCEPTION_MAX_SENSORS_PER_CYCLE")
    deus_diagnostics_enabled: bool = Field(False, env="DEUS_DIAGNOSTICS_ENABLED")
    deus_obsidian_export_enabled: bool = Field(False, env="DEUS_OBSIDIAN_EXPORT_ENABLED")
    release_artifacts_dir: str = Field("/var/lib/creation/releases", env="RELEASE_ARTIFACTS_DIR")
    cyber_range_controller_url: str = Field("", env="CYBER_RANGE_CONTROLLER_URL")
    cyber_range_control_token: SecretStr | None = Field(None, env="CYBER_RANGE_CONTROL_TOKEN")
    stf_auto_training_enabled: bool = Field(False, env="STF_AUTO_TRAINING_ENABLED")
    stf_auto_training_cycle_seconds: int = Field(60, ge=10, le=3600, env="STF_AUTO_TRAINING_CYCLE_SECONDS")
    deus_obsidian_root: str = Field("/var/lib/creation/obsidian", env="DEUS_OBSIDIAN_ROOT")
    deus_diagnostics_root: str = Field("/var/lib/creation/diagnostics", env="DEUS_DIAGNOSTICS_ROOT")
    deus_diagnostics_task_stall_seconds: int = Field(900, ge=30, env="DEUS_DIAGNOSTICS_TASK_STALL_SECONDS")
    deus_diagnostics_projection_max_lag: int = Field(100, ge=0, env="DEUS_DIAGNOSTICS_PROJECTION_MAX_LAG")
    trinity_enabled: bool = Field(True, env="TRINITY_ENABLED")
    trinity_min_confidence: float = Field(0.7, ge=0.0, le=1.0, env="TRINITY_MIN_CONFIDENCE")
    # One extra model call per Task checks its answer against the step's completion criteria.
    agent_verify_completion: bool = Field(True, env="AGENT_VERIFY_COMPLETION")
    # A FreeLLMAPI answer routinely takes longer than 5s; a shorter budget made the reserve useless.
    deus_chat_provider_timeout_seconds: float = Field(
        12.0,
        gt=0.0,
        le=20.0,
        env="DEUS_CHAT_PROVIDER_TIMEOUT_SECONDS",
    )
    # A ChatGPT-plan turn only counts once response.completed arrives (about 3s when healthy).
    # Past 10s the plan is stuck or limited, and the Creator is better served by the reserve.
    deus_chat_chatgpt_timeout_seconds: float = Field(
        10.0,
        gt=0.0,
        le=60.0,
        env="DEUS_CHAT_CHATGPT_TIMEOUT_SECONDS",
    )
    deus_chat_total_timeout_seconds: float = Field(
        25.0,
        gt=0.0,
        le=45.0,
        env="DEUS_CHAT_TOTAL_TIMEOUT_SECONDS",
    )
    workspace_root: str = Field("/var/lib/creation/workspaces", env="WORKSPACE_ROOT")
    workspace_max_bytes: int = Field(1_000_000, ge=1, env="WORKSPACE_MAX_BYTES")
    public_news_search_enabled: bool = Field(False, env="PUBLIC_NEWS_SEARCH_ENABLED")
    web_capability_enabled: bool = Field(True, env="WEB_CAPABILITY_ENABLED")
    web_timeout_seconds: float = Field(15.0, gt=0.0, env="WEB_TIMEOUT_SECONDS")
    web_max_bytes: int = Field(500_000, ge=1, env="WEB_MAX_BYTES")
    web_provider_preference: str = Field("", env="WEB_PROVIDER_PREFERENCE")
    web_crawlee_endpoint: str | None = Field(None, env="WEB_CRAWLEE_ENDPOINT")
    web_crawl4ai_endpoint: str | None = Field(None, env="WEB_CRAWL4AI_ENDPOINT")
    web_firecrawl_endpoint: str | None = Field(None, env="WEB_FIRECRAWL_ENDPOINT")
    web_firecrawl_api_key: SecretStr | None = Field(None, env="WEB_FIRECRAWL_API_KEY")
    web_exa_endpoint: str | None = Field(None, env="WEB_EXA_ENDPOINT")
    web_exa_api_key: SecretStr | None = Field(None, env="WEB_EXA_API_KEY")
    web_tavily_endpoint: str | None = Field(None, env="WEB_TAVILY_ENDPOINT")
    web_tavily_api_key: SecretStr | None = Field(None, env="WEB_TAVILY_API_KEY")
    web_brave_endpoint: str | None = Field(None, env="WEB_BRAVE_ENDPOINT")
    web_brave_api_key: SecretStr | None = Field(None, env="WEB_BRAVE_API_KEY")
    web_apify_endpoint: str | None = Field(None, env="WEB_APIFY_ENDPOINT")
    web_apify_api_key: SecretStr | None = Field(None, env="WEB_APIFY_API_KEY")
    web_remote_security_review: str = Field("pending", env="WEB_REMOTE_SECURITY_REVIEW")
    web_remote_shadow_enabled: bool = Field(True, env="WEB_REMOTE_SHADOW_ENABLED")
    web_remote_production_enabled: bool = Field(False, env="WEB_REMOTE_PRODUCTION_ENABLED")
    mcp_servers_json: str = Field("", env="MCP_SERVERS_JSON")
    mcp_timeout_seconds: float = Field(15.0, gt=0.0, le=60.0, env="MCP_TIMEOUT_SECONDS")
    real_economic_mode_enabled: bool = Field(False, env="REAL_ECONOMIC_MODE_ENABLED")
    economic_currency: str = Field("BRL", env="ECONOMIC_CURRENCY")
    economic_genesis_amount: float = Field(10.0, ge=0.0, env="ECONOMIC_GENESIS_AMOUNT")
    economic_structural_reserve_ratio: float = Field(0.50, ge=0.0, le=1.0, env="ECONOMIC_STRUCTURAL_RESERVE_RATIO")
    economic_max_operational_ratio: float = Field(0.50, ge=0.0, le=1.0, env="ECONOMIC_MAX_OPERATIONAL_RATIO")
    economic_max_risk_per_action_ratio: float = Field(0.10, ge=0.0, le=1.0, env="ECONOMIC_MAX_RISK_PER_ACTION_RATIO")
    economic_max_exposure_ratio: float = Field(0.30, ge=0.0, le=1.0, env="ECONOMIC_MAX_EXPOSURE_RATIO")
    economic_daily_stop_ratio: float = Field(0.10, ge=0.0, le=1.0, env="ECONOMIC_DAILY_STOP_RATIO")
    economic_drawdown_stop_ratio: float = Field(0.20, ge=0.0, le=1.0, env="ECONOMIC_DRAWDOWN_STOP_RATIO")
    proto_base_url: str | None = Field(None, env="PROTO_BASE_URL")
    proto_creation_shared_secret: SecretStr | None = Field(None, env="PROTO_CREATION_SHARED_SECRET")
    proto_timeout_seconds: float = Field(10.0, gt=0.0, le=60.0, env="PROTO_TIMEOUT_SECONDS")
    deus_local_voice_models_dir: str = Field("/var/lib/creation/voice", env="DEUS_LOCAL_VOICE_MODELS_DIR")
    deus_local_voice_cpu_threads: int = Field(2, ge=1, le=2, env="DEUS_LOCAL_VOICE_CPU_THREADS")
    deus_local_voice_silence_ms: int = Field(1000, ge=200, le=1500, env="DEUS_LOCAL_VOICE_SILENCE_MS")
    # Temporary troubleshooting only: logs what local recognition heard, i.e. the creator's speech.
    deus_voice_debug_transcripts: bool = Field(False, env="DEUS_VOICE_DEBUG_TRANSCRIPTS")
    voice_session_ticket_ttl_seconds: int = Field(20, ge=5, le=120, env="VOICE_SESSION_TICKET_TTL_SECONDS")
    deus_voice_session_enabled: bool = Field(False, env="DEUS_VOICE_SESSION_ENABLED")
    deus_voice_primary_provider: str = Field("chatgpt", env="DEUS_VOICE_PRIMARY_PROVIDER")
    deus_voice_first_token_timeout_ms: int = Field(2500, ge=250, le=15000, env="DEUS_VOICE_FIRST_TOKEN_TIMEOUT_MS")
    deus_voice_chatgpt_first_token_timeout_ms: int = Field(10000, ge=250, le=15000, env="DEUS_VOICE_CHATGPT_FIRST_TOKEN_TIMEOUT_MS")
    deus_voice_event_timeout_seconds: float = Field(15.0, gt=0.0, le=30.0, env="DEUS_VOICE_EVENT_TIMEOUT_SECONDS")

    class Config:
        env_file = os.path.join(os.path.dirname(__file__), "..", "..", ".env")
        env_file_encoding = "utf-8"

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

    @validator("secret_key")
    def validate_secret_key(cls, value: SecretStr, values: dict[str, object]) -> SecretStr:
        raw = value.get_secret_value()
        # This key signs every access and refresh token, so in production it must be a real
        # secret: the example value is published, and a short one is guessable.
        if values.get("app_env") == "production":
            if raw in PLACEHOLDER_SECRETS:
                raise ValueError("APP_SECRET_KEY is still the published example value; generate a new one")
            if len(raw) < 32:
                raise ValueError("APP_SECRET_KEY must be at least 32 characters in production")
        return value

    @validator("creator_bootstrap_password")
    def validate_creator_bootstrap_password(cls, value: SecretStr, values: dict[str, object]) -> SecretStr:
        if values.get("app_env") == "production" and value.get_secret_value() in PLACEHOLDER_SECRETS:
            raise ValueError("CREATOR_BOOTSTRAP_PASSWORD is still the published example value")
        return value

    @validator("app_env")
    def validate_env(cls, value: str) -> str:
        if value not in {"development", "test", "production"}:
            raise ValueError("APP_ENV must be development, test, or production")
        return value

    @validator("llm_fallback_providers")
    def validate_llm_fallback_providers(cls, value: str, values: dict[str, object]) -> str:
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
        primary = str(values.get("llm_provider", "")).strip().lower()
        if primary in names:
            raise ValueError("LLM_FALLBACK_PROVIDERS must not repeat LLM_PROVIDER")
        return ",".join(names)

    @root_validator
    def validate_chatgpt_background_automation_consent(cls, values: dict[str, object]) -> dict[str, object]:
        chain = [str(values.get("llm_provider", "")).strip().lower()]
        chain.extend(_split_providers(str(values.get("llm_fallback_providers", ""))))
        autonomous = bool(values.get("deus_autonomy_discovery_enabled")) or bool(
            values.get("deus_autonomy_competition_enabled")
        )
        if "chatgpt" in chain and autonomous and not bool(values.get("chatgpt_background_automation_consent")):
            raise ValueError(
                "ChatGPT-backed background automation requires explicit "
                "CHATGPT_BACKGROUND_AUTOMATION_CONSENT=true"
            )
        return values

    @validator("deus_chat_total_timeout_seconds")
    def validate_deus_chat_deadlines(cls, value: float, values: dict[str, object]) -> float:
        raw_per_provider = values.get("deus_chat_provider_timeout_seconds", 12.0)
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

    @validator("deus_voice_primary_provider")
    def validate_deus_voice_primary_provider(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in SUPPORTED_LLM_PROVIDERS:
            raise ValueError("DEUS_VOICE_PRIMARY_PROVIDER must be a supported LLM provider")
        return normalized

    @validator("semantic_cache_mode")
    def validate_semantic_cache_mode(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in {"off", "shadow", "exact", "semantic"}:
            raise ValueError("SEMANTIC_CACHE_MODE must be off, shadow, exact, or semantic")
        return normalized

    @validator("semantic_cache_revalidate_threshold")
    def validate_semantic_cache_threshold_order(cls, value: float, values: dict[str, object]) -> float:
        raw_hit_threshold = values.get("semantic_cache_similarity_threshold", 0.94)
        hit_threshold = (
            float(raw_hit_threshold)
            if isinstance(raw_hit_threshold, (int, float, str))
            else 0.94
        )
        if value > hit_threshold:
            raise ValueError("SEMANTIC_CACHE_REVALIDATE_THRESHOLD must be <= SEMANTIC_CACHE_SIMILARITY_THRESHOLD")
        return value

    @validator("semantic_cache_policy_version", "semantic_cache_embedding_version", "semantic_cache_redis_prefix")
    def validate_semantic_cache_nonempty(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("semantic cache version and prefix values must not be empty")
        return normalized

    @validator("cors_allow_origins")
    def validate_cors_allow_origins(cls, value: str, values: dict[str, object]) -> str:
        origins = [origin.strip() for origin in value.split(",") if origin.strip()]
        if values.get("app_env") == "production" and "*" in origins:
            raise ValueError("CORS_ALLOW_ORIGINS must not contain wildcard in production")
        return ",".join(origins)

    @validator("proto_base_url")
    def validate_proto_base_url(cls, value: str | None, values: dict[str, object]) -> str | None:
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
        if values.get("app_env") == "production" and parsed.scheme != "https":
            raise ValueError("PROTO_BASE_URL must use HTTPS in production")
        return normalized

    @validator("proto_creation_shared_secret")
    def validate_proto_credential(
        cls,
        value: SecretStr | None,
        values: dict[str, object],
    ) -> SecretStr | None:
        if value is None:
            return None
        raw = value.get_secret_value().strip()
        if not raw:
            return None
        if values.get("app_env") == "production" and len(raw) < 32:
            raise ValueError("PROTO_CREATION_SHARED_SECRET must be at least 32 characters in production")
        return SecretStr(raw)


settings = Settings()  # type: ignore[call-arg]
