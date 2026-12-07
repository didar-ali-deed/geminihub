from typing import Callable, TypeVar
from fastapi import HTTPException
from sqlalchemy.orm import Session
from app.config import settings
from app.models import AppPreference, UsageLog
from app.services.gemini import GeminiServiceError

T = TypeVar("T")


def get_active_model(db: Session, requested_model: str | None = None) -> str:
    """Return the explicitly requested model, saved preference, or configured default."""
    if requested_model and requested_model.strip():
        return requested_model.strip()
    pref = db.query(AppPreference).filter(AppPreference.key == "selected_model").first()
    return pref.value if pref else settings.GEMINI_MODEL


def log_usage(db: Session, endpoint: str, model: str, status: str, error: str | None = None) -> None:
    """Persist an API usage or error record."""
    db.add(UsageLog(endpoint=endpoint, model_name=model, status=status, error_message=error))
    db.commit()


def execute_gemini_call(db: Session, endpoint: str, model: str, fn: Callable[[], T]) -> T:
    """Run a Gemini service call, logging usage and translating service errors to HTTPException."""
    try:
        result = fn()
        log_usage(db, endpoint, model, "success")
        return result
    except GeminiServiceError as e:
        log_usage(db, endpoint, model, "error", e.message)
        raise HTTPException(status_code=e.status_code, detail=e.message)
