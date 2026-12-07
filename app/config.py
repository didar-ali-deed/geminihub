import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "GeminiHub — Your Personal GenAI Platform"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    DATABASE_URL: str = "sqlite:///./storage/geminihub.db"
    UPLOAD_DIR: str = "./uploads"
    MAX_CHAT_HISTORY_MESSAGES: int = 40

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()

if settings.DATABASE_URL.startswith("sqlite:///") and not settings.DATABASE_URL.endswith(":memory:"):
    db_path = Path(settings.DATABASE_URL.removeprefix("sqlite:///"))
    if db_path.parent and str(db_path.parent) != ".":
        os.makedirs(db_path.parent, exist_ok=True)
