from functools import lru_cache
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


LLMProviderName = Literal[
    "groq",
]

EmbeddingProviderName = Literal[
    "cohere",
]


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    app_name: str = "EngagePilot General Agent Service"
    app_env: str = "development"
    app_version: str = "1.0.0"
    api_v1_prefix: str = "/api/v1"
    debug: bool = False

    cors_allowed_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
    ]

    # Additional browser origins allowed to call the public customer widget
    # gateway. Keep this list limited to storefront domains that actually
    # embed EngagePilot. Per-connection allowed_origins are also enforced by
    # the widget endpoint itself.
    widget_cors_allowed_origins: list[str] = []

    database_url: str
    credential_encryption_key: SecretStr

    jwt_secret_key: SecretStr
    jwt_algorithm: str = "HS256"
    jwt_issuer: str = "engagepilot-agent-service"
    jwt_audience: str = "engagepilot-owner-dashboard"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 30

    connector_request_timeout_seconds: float = 15.0

    shopify_api_version: str = "2026-07"
    shopify_client_id: str | None = None
    shopify_client_secret: SecretStr | None = None
    shopify_oauth_redirect_uri: str | None = None
    shopify_oauth_result_url: str = (
        "http://localhost:5173/connections/shopify/result"
    )
    shopify_oauth_scopes: str = (
        "read_products,"
        "read_inventory,"
        "unauthenticated_read_product_listings,"
        "unauthenticated_read_product_inventory,"
        "unauthenticated_write_checkouts"
    )
    shopify_oauth_state_ttl_minutes: int = 10
    shopify_oauth_timestamp_tolerance_seconds: int = 300
    shopify_oauth_cookie_name: str = (
        "engagepilot_shopify_oauth_state"
    )
    shopify_oauth_cookie_secure: bool = True
    shopify_oauth_require_state_cookie: bool = True
    shopify_use_expiring_offline_tokens: bool = True
    shopify_token_refresh_leeway_seconds: int = 300
    shopify_create_storefront_token_on_install: bool = True
    shopify_storefront_token_title: str = (
        "EngagePilot Storefront Access"
    )

    allow_private_connector_hosts: bool = False
    allow_insecure_connector_http: bool = False

    llm_provider: LLMProviderName = "groq"

    groq_api_key: SecretStr | None = None
    groq_chat_model: str = "qwen/qwen3.6-27b"
    groq_temperature: float = 0.0
    groq_max_tokens: int = 800
    groq_timeout_seconds: float = 30.0
    groq_max_retries: int = 2

    agent_router_max_attempts: int = 2
    agent_max_history_messages: int = 12

    rag_chunk_size: int = 1000
    rag_chunk_overlap: int = 150
    rag_max_document_characters: int = 2_000_000

    rag_max_upload_bytes: int = 10_485_760
    rag_max_pdf_pages: int = 300
    rag_max_docx_uncompressed_bytes: int = 50_000_000

    embedding_provider: EmbeddingProviderName = "cohere"

    cohere_api_key: SecretStr | None = None
    cohere_embedding_model: str = "embed-multilingual-v3.0"
    cohere_embedding_batch_size: int = 64
    cohere_embedding_timeout_seconds: float = 30.0

    rag_retrieval_top_k: int = 5
    rag_max_cosine_distance: float = 0.65

    celery_broker_url: str = "redis://localhost:6379/0"
    celery_default_queue: str = "default"
    celery_knowledge_queue: str = "knowledge"
    celery_visibility_timeout_seconds: int = 1800
    celery_task_soft_time_limit_seconds: int = 600
    celery_task_time_limit_seconds: int = 900
    celery_task_max_retries: int = 3
    celery_task_retry_backoff_seconds: int = 30

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return a cached application settings instance."""

    return Settings()


settings = get_settings()
