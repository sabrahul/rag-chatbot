"""Application settings and configuration management."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Application settings loaded from environment variables.
    Defaults can be overridden via .env file.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False
    )

    # Storage paths
    chroma_persist_dir: str = "./data/chroma_db"
    sqlite_db_path: str = "./data/ragbot.db"

    # Embedding configuration
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_batch_size: int = 32
    embedding_device: str = "cpu"  # "cpu" or "cuda"

    # Chunking configuration
    chunk_size: int = 800  # Target chunk size in characters (~600-800 tokens)
    chunk_overlap: int = 100  # Overlap between chunks

    # Knowledge extraction
    spacy_model: str = "en_core_web_sm"
    enable_llm_extraction: bool = False  # Toggle LLM-based fact extraction (future)

    # Processing limits
    max_file_size_mb: int = 50

    # Logging
    log_level: str = "INFO"
    log_dir: str = "./logs"


# Global settings instance
settings = Settings()
