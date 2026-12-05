from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Document
from app.schemas import DocumentAnalyzeRequest
from app.services.documents import extract_text_from_bytes
from app.services.gemini import gemini_service, GeminiServiceError
from app.routers.chat import get_active_model, log_usage

router = APIRouter(prefix="/api/documents", tags=["Document Intelligence"])

MAX_CONTEXT_CHARS = 30000
MAX_UPLOAD_BYTES = 10 * 1024 * 1024

@router.post("/upload")
async def upload_document(file: UploadFile = File(...), db: Session = Depends(get_db)):
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename")

    raw_bytes = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(raw_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="File is too large. Maximum upload size is 10 MB.")
    try:
        extracted = extract_text_from_bytes(file.filename, raw_bytes)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        raise HTTPException(status_code=422, detail="Failed to parse the uploaded file.")

    if not extracted:
        raise HTTPException(status_code=422, detail="No readable text could be extracted from this file.")

    doc = Document(
        filename=file.filename,
        file_type=Path(file.filename).suffix.lower().lstrip("."),
        char_count=len(extracted),
        extracted_text=extracted,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    return {
        "id": doc.id,
        "filename": doc.filename,
        "file_type": doc.file_type,
        "char_count": doc.char_count,
        "uploaded_at": doc.uploaded_at,
    }

@router.get("")
def list_documents(db: Session = Depends(get_db)):
    docs = db.query(Document).order_by(Document.uploaded_at.desc()).all()
    return [
        {
            "id": d.id,
            "filename": d.filename,
            "file_type": d.file_type,
            "char_count": d.char_count,
            "uploaded_at": d.uploaded_at,
        }
        for d in docs
    ]

@router.delete("/{doc_id}")
def delete_document(doc_id: int, db: Session = Depends(get_db)):
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    db.delete(doc)
    db.commit()
    return {"status": "deleted", "id": doc_id}

@router.post("/analyze")
def analyze_documents(req: DocumentAnalyzeRequest, db: Session = Depends(get_db)):
    if not req.document_ids:
        raise HTTPException(status_code=400, detail="Select at least one document.")

    docs = db.query(Document).filter(Document.id.in_(req.document_ids)).all()
    if len(docs) != len(set(req.document_ids)):
        raise HTTPException(status_code=404, detail="Selected documents not found.")

    model = get_active_model(db, req.model)
    per_doc_limit = MAX_CONTEXT_CHARS // len(docs)

    context_blocks = []
    for d in docs:
        snippet = d.extracted_text[:per_doc_limit]
        context_blocks.append(f"=== DOCUMENT: {d.filename} (ID: {d.id}) ===\n{snippet}")

    combined_context = "\n\n".join(context_blocks)
    sys_inst = (
        "You are a Document Intelligence analyst. Answer strictly using the provided document excerpts. "
        "Cite the exact document filename and quote short relevant excerpts to support your findings."
    )

    task_prompts = {
        "qa": f"Answer the following question using the documents below:\nQuestion: {req.question}\n\n{combined_context}",
        "summarize": f"Provide an executive summary with key takeaways and source citations for:\n\n{combined_context}",
        "extract": f"Extract key entities, dates, metrics, action items, and critical facts with document references:\n\n{combined_context}",
        "generate_qa": f"Generate 8 insightful Question & Answer pairs based on the content of:\n\n{combined_context}",
        "compare": f"Compare and contrast the documents below across key themes, similarities, and differences:\n\n{combined_context}",
    }
    prompt = task_prompts.get(req.task, task_prompts["summarize"])

    try:
        result = gemini_service.generate_text(prompt=prompt, model=model, system_instruction=sys_inst)
        log_usage(db, "/api/documents/analyze", model, "success")
        return {"model": model, "documents_analyzed": [d.filename for d in docs], "result": result}
    except GeminiServiceError as e:
        log_usage(db, "/api/documents/analyze", model, "error", e.message)
        raise HTTPException(status_code=e.status_code, detail=e.message)
