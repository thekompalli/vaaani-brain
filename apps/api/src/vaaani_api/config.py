from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = Field(default="sqlite:///./data/vaaani.db", alias="VAANI_DATABASE_URL")
    storage_dir: Path = Field(default=Path("./storage"), alias="VAANI_STORAGE_DIR")
    cors_origins: str = Field(default="http://localhost:5173", alias="VAANI_CORS_ORIGINS")

    openrouter_api_key: str | None = Field(default=None, alias="OPENROUTER_API_KEY")
    openrouter_base_url: str = Field(default="https://openrouter.ai/api/v1", alias="OPENROUTER_BASE_URL")
    openrouter_chat_model: str = Field(default="minimax/minimax-m2.5:free", alias="OPENROUTER_CHAT_MODEL")
    openrouter_enable_reasoning: bool = Field(default=True, alias="OPENROUTER_ENABLE_REASONING")

    retriever_provider: str = Field(default="qdrant", alias="RETRIEVER_PROVIDER")
    qdrant_mode: str = Field(default="local", alias="QDRANT_MODE")
    qdrant_path: str = Field(default="./data/qdrant", alias="QDRANT_PATH")
    qdrant_url: str | None = Field(default=None, alias="QDRANT_URL")
    qdrant_api_key: str | None = Field(default=None, alias="QDRANT_API_KEY")
    qdrant_collection: str = Field(default="vaaani_capsules", alias="QDRANT_COLLECTION")

    cognee_mode: str = Field(default="local", alias="COGNEE_MODE")
    cognee_service_url: str | None = Field(default=None, alias="COGNEE_SERVICE_URL")
    cognee_api_key: str | None = Field(default=None, alias="COGNEE_API_KEY")
    cognee_dataset: str = Field(default="vaaani_brain", alias="COGNEE_DATASET")

    cognee_data_root_directory: str = Field(default="./data/cognee/data", alias="DATA_ROOT_DIRECTORY")
    cognee_system_root_directory: str = Field(default="./data/cognee/system", alias="SYSTEM_ROOT_DIRECTORY")
    cognee_llm_provider: str = Field(default="ollama", alias="LLM_PROVIDER")
    cognee_llm_model: str = Field(default="deepseek-v4-pro:cloud", alias="LLM_MODEL")
    cognee_llm_endpoint: str = Field(default="http://localhost:11434/v1", alias="LLM_ENDPOINT")
    cognee_llm_api_key: str = Field(default="ollama", alias="LLM_API_KEY")
    cognee_embedding_provider: str = Field(default="ollama", alias="EMBEDDING_PROVIDER")
    cognee_embedding_model: str = Field(default="qwen3-embedding:8b", alias="EMBEDDING_MODEL")
    cognee_embedding_endpoint: str = Field(default="http://localhost:11434/api/embed", alias="EMBEDDING_ENDPOINT")
    cognee_embedding_dimensions: str = Field(default="4096", alias="EMBEDDING_DIMENSIONS")
    cognee_embedding_batch_size: str = Field(default="5", alias="EMBEDDING_BATCH_SIZE")
    cognee_huggingface_tokenizer: str = Field(default="Qwen/Qwen3-Embedding-8B", alias="HUGGINGFACE_TOKENIZER")

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    if settings.database_url.startswith("sqlite:///"):
        db_path = settings.database_url.replace("sqlite:///", "", 1)
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    return settings
