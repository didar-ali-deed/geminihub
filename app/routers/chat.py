import json
from typing import List
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import ChatSession, ChatMessage, UsageLog, AppPreference
from app.schemas import ChatRequest, ChatSessionOut, ChatMessageOut
from app.services.gemini import gemini_service, GeminiServiceError
from app.config import settings

router = APIRouter(prefix="/api", tags=["Chat"])

def get_active_model(db: Session, requested_model: str | None = None) -> str:
    if requested_model:
        return requested_model
    pref = db.query(AppPreference).filter(AppPreference.key == "selected_model").first()
    return pref.value if pref else settings.GEMINI_MODEL

def log_usage(db: Session, endpoint: str, model: str, status: str, error: str | None = None):
    db.add(UsageLog(endpoint=endpoint, model_name=model, status=status, error_message=error))
    db.commit()

@router.get("/sessions", response_model=List[ChatSessionOut])
def list_sessions(db: Session = Depends(get_db)):
    return db.query(ChatSession).order_by(ChatSession.updated_at.desc()).all()

@router.get("/sessions/{session_id}/messages", response_model=List[ChatMessageOut])
def get_session_messages(session_id: int, db: Session = Depends(get_db)):
    session = db.query(ChatSession).filter(ChatSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Chat session not found")
    return session.messages

@router.delete("/sessions/{session_id}")
def delete_session(session_id: int, db: Session = Depends(get_db)):
    session = db.query(ChatSession).filter(ChatSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Chat session not found")
    db.delete(session)
    db.commit()
    return {"status": "deleted", "session_id": session_id}

@router.post("/chat")
def chat_completion(req: ChatRequest, db: Session = Depends(get_db)):
    model = get_active_model(db, req.model)

    if req.session_id:
        session = db.query(ChatSession).filter(ChatSession.id == req.session_id).first()
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")
    else:
        title = req.message[:50] + ("..." if len(req.message) > 50 else "")
        session = ChatSession(title=title, model_name=model)
        db.add(session)
        db.commit()
        db.refresh(session)

    history = [{"role": m.role, "content": m.content} for m in session.messages]

    user_msg = ChatMessage(session_id=session.id, role="user", content=req.message)
    db.add(user_msg)
    db.commit()

    try:
        reply = gemini_service.generate_text(
            prompt=req.message,
            model=model,
            system_instruction=req.system_instruction,
            history=history,
        )
        ai_msg = ChatMessage(session_id=session.id, role="model", content=reply)
        db.add(ai_msg)
        db.commit()
        log_usage(db, "/api/chat", model, "success")
        return {
            "session_id": session.id,
            "model": model,
            "response": reply,
        }
    except GeminiServiceError as e:
        log_usage(db, "/api/chat", model, "error", e.message)
        raise HTTPException(status_code=e.status_code, detail=e.message)

@router.post("/chat/stream")
def chat_stream(req: ChatRequest, db: Session = Depends(get_db)):
    model = get_active_model(db, req.model)

    if req.session_id:
        session = db.query(ChatSession).filter(ChatSession.id == req.session_id).first()
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")
    else:
        title = req.message[:50] + ("..." if len(req.message) > 50 else "")
        session = ChatSession(title=title, model_name=model)
        db.add(session)
        db.commit()
        db.refresh(session)

    history = [{"role": m.role, "content": m.content} for m in session.messages]

    user_msg = ChatMessage(session_id=session.id, role="user", content=req.message)
    db.add(user_msg)
    db.commit()

    def event_generator():
        full_response = []
        yield f"data: {json.dumps({'session_id': session.id, 'type': 'meta'})}\n\n"
        try:
            for chunk in gemini_service.stream_text(
                prompt=req.message,
                model=model,
                system_instruction=req.system_instruction,
                history=history,
            ):
                full_response.append(chunk)
                yield f"data: {json.dumps({'text': chunk, 'type': 'chunk'})}\n\n"

            complete_text = "".join(full_response)
            ai_msg = ChatMessage(session_id=session.id, role="model", content=complete_text)
            db.add(ai_msg)
            db.commit()
            log_usage(db, "/api/chat/stream", model, "success")
            yield f"data: {json.dumps({'type': 'done'})}\n\n"
        except GeminiServiceError as e:
            log_usage(db, "/api/chat/stream", model, "error", e.message)
            yield f"data: {json.dumps({'type': 'error', 'detail': e.message})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")
