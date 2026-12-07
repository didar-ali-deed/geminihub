import logging
from pathlib import Path
from fastapi import FastAPI, Depends, Request, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from app.config import settings
from app.database import Base, engine, get_db
from app.models import ChatSession, Document, UsageLog, AppPreference
from app.schemas import ModelPreferenceUpdate
from app.services.gemini import gemini_service, GeminiServiceError
from app.routers import chat, studio, documents

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title=settings.APP_NAME,
    description="Local GenAI Platform powered exclusively by Google Gemini API (Free Tier).",
    version="1.0.0",
)

templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))

app.include_router(chat.router)
app.include_router(studio.router)
app.include_router(documents.router)

@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def serve_ui(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"app_name": settings.APP_NAME},
    )

@app.get("/api/models", tags=["Models & System"])
def get_models(db: Session = Depends(get_db)):
    pref = db.query(AppPreference).filter(AppPreference.key == "selected_model").first()
    selected = pref.value if pref else settings.GEMINI_MODEL
    try:
        models = gemini_service.list_available_models()
        return {"connected": True, "selected_model": selected, "models": models}
    except GeminiServiceError as e:
        return {"connected": False, "selected_model": selected, "error": e.message, "models": []}

@app.post("/api/models/select", tags=["Models & System"])
def select_model(payload: ModelPreferenceUpdate, db: Session = Depends(get_db)):
    if gemini_service.is_configured:
        try:
            available_ids = {m["id"] for m in gemini_service.list_available_models()}
        except GeminiServiceError as e:
            raise HTTPException(status_code=e.status_code, detail=e.message)
        if payload.model not in available_ids:
            raise HTTPException(
                status_code=400,
                detail=f"Model '{payload.model}' is not available on your Gemini API key.",
            )

    pref = db.query(AppPreference).filter(AppPreference.key == "selected_model").first()
    if pref:
        pref.value = payload.model
    else:
        db.add(AppPreference(key="selected_model", value=payload.model))
    db.commit()
    return {"status": "updated", "selected_model": payload.model}

@app.get("/api/health", tags=["Models & System"])
def health_check(db: Session = Depends(get_db)):
    pref = db.query(AppPreference).filter(AppPreference.key == "selected_model").first()
    selected = pref.value if pref else settings.GEMINI_MODEL

    total_sessions = db.query(ChatSession).count()
    total_docs = db.query(Document).count()
    total_requests = db.query(UsageLog).count()
    error_logs = (
        db.query(UsageLog)
        .filter(UsageLog.status == "error")
        .order_by(UsageLog.timestamp.desc())
        .limit(5)
        .all()
    )

    api_configured = gemini_service.is_configured

    return {
        "status": "healthy",
        "gemini_api_configured": api_configured,
        "selected_model": selected,
        "stats": {
            "total_chat_sessions": total_sessions,
            "total_documents": total_docs,
            "total_api_requests": total_requests,
        },
        "recent_errors": [
            {"endpoint": e.endpoint, "message": e.error_message, "timestamp": e.timestamp}
            for e in error_logs
        ],
    }
