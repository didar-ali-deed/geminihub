import os
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    APP_NAME: str = "GeminiHub — Your Personal GenAI Platform"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    DATABASE_URL: str = "sqlite:///./storage/geminihub.db"
    UPLOAD_DIR: str = "./uploads"

    class Config:
        env_file = ".env"
        extra = "ignore"

settings = Settings()

os.makedirs("storage", exist_ok=True)
os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
