import json
from typing import List
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from app.config import settings
from app.database import SessionLocal, get_db
from app.models import ChatMessage, ChatSession, utcnow
from app.routers.deps import execute_gemini_call, get_active_model, log_usage
from app.schemas import ChatMessageOut, ChatRequest, ChatSessionOut
from app.services.gemini import GeminiServiceError, gemini_service

router = APIRouter(prefix="/api", tags=["Chat"])


def _load_or_create_session(db: Session, req: ChatRequest, model: str) -> tuple[ChatSession, bool]:
    """Return an existing ChatSession or instantiate a new one (not yet committed if new)."""
    if req.session_id:
        session = db.query(ChatSession).filter(ChatSession.id == req.session_id).first()
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")
        return session, False

    title = req.message[:50] + ("..." if len(req.message) > 50 else "")
    session = ChatSession(title=title, model_name=model)
    return session, True


def _build_history(session: ChatSession) -> List[dict]:
    """Return bounded conversation history for Gemini context."""
    limit = settings.MAX_CHAT_HISTORY_MESSAGES
    recent = session.messages[-limit:] if limit > 0 else session.messages
    return [{"role": m.role, "content": m.content} for m in recent]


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
    session, is_new = _load_or_create_session(db, req, model)
    history = [] if is_new else _build_history(session)

    reply = execute_gemini_call(
        db,
        "/api/chat",
        model,
        lambda: gemini_service.generate_text(
            prompt=req.message,
            model=model,
            system_instruction=req.system_instruction,
            history=history,
        ),
    )

    if is_new:
        db.add(session)
        db.flush()
    else:
        session.updated_at = utcnow()

    db.add(ChatMessage(session_id=session.id, role="user", content=req.message))
    db.add(ChatMessage(session_id=session.id, role="model", content=reply))
    db.commit()

    return {
        "session_id": session.id,
        "model": model,
        "response": reply,
    }


@router.post("/chat/stream")
def chat_stream(req: ChatRequest, db: Session = Depends(get_db)):
    model = get_active_model(db, req.model)
    session, is_new = _load_or_create_session(db, req, model)
    history = [] if is_new else _build_history(session)

    if is_new:
        db.add(session)
        db.commit()
        db.refresh(session)

    session_id = session.id

    def event_generator():
        full_response: List[str] = []
        yield f"data: {json.dumps({'session_id': session_id, 'type': 'meta'})}\n\n"
        stream_db = SessionLocal()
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
            target_session = stream_db.query(ChatSession).filter(ChatSession.id == session_id).first()
            if target_session:
                target_session.updated_at = utcnow()
            stream_db.add(ChatMessage(session_id=session_id, role="user", content=req.message))
            stream_db.add(ChatMessage(session_id=session_id, role="model", content=complete_text))
            stream_db.commit()
            log_usage(stream_db, "/api/chat/stream", model, "success")
            yield f"data: {json.dumps({'type': 'done'})}\n\n"
        except GeminiServiceError as e:
            log_usage(stream_db, "/api/chat/stream", model, "error", e.message)
            yield f"data: {json.dumps({'type': 'error', 'detail': e.message})}\n\n"
        finally:
            stream_db.close()

    return StreamingResponse(event_generator(), media_type="text/event-stream")
