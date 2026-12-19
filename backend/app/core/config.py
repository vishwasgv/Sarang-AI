from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(Path(__file__).resolve().parents[3] / ".env", ".env"), extra="ignore")

    database_url: str = "postgresql+psycopg://sarang:sarang@localhost:5433/sarang_ai"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_dim: int = 384
    # Words, not word-pieces. MiniLM truncates at 256 word-pieces, so 150 words stays safely under it.
    chunk_max_tokens: int = 150
    chunk_overlap_tokens: int = 30
    retrieval_top_k: int = 5
    max_upload_bytes: int = 10 * 1024 * 1024
    max_tool_calls: int = 4
    api_key: str = ""
    cors_origins: str = "http://localhost:3000"
    router: str = "rules"  # "rules" (default, deterministic) or "learned" (PyTorch model in app/ml)
    llm_provider: str = "openai_compatible"  # or "anthropic"
    llm_base_url: str = "http://localhost:11434/v1"  # Ollama's OpenAI-compatible endpoint
    llm_api_key: str = ""
    llm_model: str = "qwen2.5:3b"
    anthropic_api_key: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
