from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    gemini_api_key: str = ""
    gemini_chat_model: str = "gemini-2.5-flash"
    gemini_pro_model: str = "gemini-2.5-pro"
    gemini_embedding_model: str = "text-embedding-004"

    qdrant_url: str = "http://localhost:6333"
    qdrant_collection: str = "website_chunks"

    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: str = "password123"

    max_crawl_pages: int = 15
    redis_url: str = "redis://localhost:6379/0"
    profile_cache_ttl: int = 86400
    cors_origins: list[str] = ["http://localhost:3000"]


settings = Settings()
