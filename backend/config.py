import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DATABASE_PATH = BASE_DIR / "voicebot.db"


class Settings:
    database_url: str = os.getenv("DATABASE_URL", f"sqlite:///{DEFAULT_DATABASE_PATH.as_posix()}")
    local_llm_url: str = os.getenv("LOCAL_LLM_URL", "http://127.0.0.1:11434/api/generate")
    local_llm_model: str = os.getenv("LOCAL_LLM_MODEL", "llama3.2")
    local_llm_timeout_seconds: int = int(os.getenv("LOCAL_LLM_TIMEOUT_SECONDS", "60"))
    default_language: str = os.getenv("VOICEBOT_LANGUAGE", "en-IN")


settings = Settings()
