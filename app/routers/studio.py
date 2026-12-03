from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas import (
    WritingGenerateRequest,
    WritingRewriteRequest,
    CodeExplainRequest,
    CodeDebugRequest,
    ResearchRequest,
)
from app.routers.chat import get_active_model, log_usage
from app.services.gemini import gemini_service, GeminiServiceError

router = APIRouter(prefix="/api", tags=["AI Studios"])

@router.post("/writing/generate")
def writing_generate(req: WritingGenerateRequest, db: Session = Depends(get_db)):
    model = get_active_model(db, req.model)
    prompts = {
        "blog": f"Write a structured, engaging blog post about '{req.topic}'. Tone: {req.tone}. Context: {req.additional_context}",
        "email": f"Draft a clear, effective professional email regarding '{req.topic}'. Tone: {req.tone}. Details: {req.additional_context}",
        "cv": f"Create a tailored CV/Resume summary and bullet points for: {req.topic}. Details: {req.additional_context}",
        "cover_letter": f"Write a compelling cover letter for: {req.topic}. Tone: {req.tone}. Background: {req.additional_context}",
        "social": f"Write 3 engaging social media posts (LinkedIn, X/Twitter, Instagram) about '{req.topic}'. Tone: {req.tone}.",
        "article": f"Write a comprehensive, well-structured article on '{req.topic}'. Tone: {req.tone}. Notes: {req.additional_context}",
    }
    prompt = prompts.get(req.tool_type, f"Write content about {req.topic} in a {req.tone} tone. {req.additional_context}")
    try:
        output = gemini_service.generate_text(prompt=prompt, model=model)
        log_usage(db, "/api/writing/generate", model, "success")
        return {"model": model, "result": output}
    except GeminiServiceError as e:
        log_usage(db, "/api/writing/generate", model, "error", e.message)
        raise HTTPException(status_code=e.status_code, detail=e.message)

@router.post("/writing/rewrite")
def writing_rewrite(req: WritingRewriteRequest, db: Session = Depends(get_db)):
    model = get_active_model(db, req.model)
    prompts = {
        "rewrite": f"Rewrite the following text with a '{req.tone}' tone while preserving its core meaning:\n\n{req.text}",
        "grammar": f"Correct all grammar, spelling, and punctuation errors in the following text, then briefly list key fixes:\n\n{req.text}",
        "summarize": f"Provide a clear, concise summary with key bullet takeaways for the following text:\n\n{req.text}",
        "translate": f"Translate the following text accurately into {req.target_language}:\n\n{req.text}",
        "expand": f"Expand and enrich the following text with clearer explanations and supporting details ({req.tone} tone):\n\n{req.text}",
    }
    prompt = prompts.get(req.action, f"Improve this text:\n\n{req.text}")
    try:
        output = gemini_service.generate_text(prompt=prompt, model=model)
        log_usage(db, "/api/writing/rewrite", model, "success")
        return {"model": model, "result": output}
    except GeminiServiceError as e:
        log_usage(db, "/api/writing/rewrite", model, "error", e.message)
        raise HTTPException(status_code=e.status_code, detail=e.message)

@router.post("/code/explain")
def code_explain(req: CodeExplainRequest, db: Session = Depends(get_db)):
    model = get_active_model(db, req.model)
    sys_inst = "You are a Senior Software Engineer. Provide clean, idiomatic, secure code and clear explanations. Never execute user code."
    prompts = {
        "generate": f"Write clean, production-ready {req.language} code for the following requirement:\n\n{req.code_or_prompt}",
        "explain": f"Explain how the following {req.language} code works step-by-step:\n\n```{req.language.lower()}\n{req.code_or_prompt}\n```",
        "review": f"Perform a thorough code review (bugs, security, performance, readability) on this {req.language} code:\n\n```{req.language.lower()}\n{req.code_or_prompt}\n```",
        "sql": f"Write an optimized SQL query and explain its execution logic for:\n\n{req.code_or_prompt}",
        "fastapi": f"Build a complete FastAPI router/endpoint with Pydantic validation and error handling for:\n\n{req.code_or_prompt}",
        "docs": f"Generate docstrings and Markdown API documentation for this {req.language} code:\n\n```{req.language.lower()}\n{req.code_or_prompt}\n```",
        "improve": f"Refactor and optimize this {req.language} code, explaining each improvement:\n\n```{req.language.lower()}\n{req.code_or_prompt}\n```",
    }
    prompt = prompts.get(req.action, req.code_or_prompt)
    try:
        output = gemini_service.generate_text(prompt=prompt, model=model, system_instruction=sys_inst)
        log_usage(db, "/api/code/explain", model, "success")
        return {"model": model, "result": output}
    except GeminiServiceError as e:
        log_usage(db, "/api/code/explain", model, "error", e.message)
        raise HTTPException(status_code=e.status_code, detail=e.message)

@router.post("/code/debug")
def code_debug(req: CodeDebugRequest, db: Session = Depends(get_db)):
    model = get_active_model(db, req.model)
    sys_inst = "You are an expert debugging assistant. Diagnose root causes accurately and provide corrected code."
    prompt = (
        f"Debug the following {req.language} code.\n"
        f"Error / Stack Trace: {req.error_message or 'Not provided'}\n\n"
        f"Code:\n```{req.language.lower()}\n{req.code}\n```\n\n"
        "Provide: 1) Root cause explanation, 2) Fixed code, 3) Prevention tip."
    )
    try:
        output = gemini_service.generate_text(prompt=prompt, model=model, system_instruction=sys_inst)
        log_usage(db, "/api/code/debug", model, "success")
        return {"model": model, "result": output}
    except GeminiServiceError as e:
        log_usage(db, "/api/code/debug", model, "error", e.message)
        raise HTTPException(status_code=e.status_code, detail=e.message)

@router.post("/research")
def research_assistant(req: ResearchRequest, db: Session = Depends(get_db)):
    model = get_active_model(db, req.model)
    sys_inst = (
        "You are an objective AI Research Assistant. Strict rule: NEVER fabricate academic citations, DOIs, "
        "or claim to have verified external URLs. Only extract citations explicitly present in user-supplied text."
    )
    prompts = {
        "explore": f"Provide a structured research overview, key concepts, open questions, and methodology angles for: {req.query}",
        "technical": f"Give a rigorous technical explanation with architecture/mechanism breakdowns for: {req.query}",
        "literature": f"Outline key themes, synthesis structure, and research gaps based on this topic/notes:\nTopic: {req.query}\nNotes: {req.source_text}",
        "summary": f"Summarize the following research text into Objective, Methodology, Key Findings, and Limitations:\n\n{req.source_text or req.query}",
        "academic": f"Refine or draft formal academic prose for the following section:\n\n{req.source_text or req.query}",
        "report": f"Generate a structured executive & technical report on: {req.query}\nContext: {req.source_text}",
        "citations": f"Extract and format only the citations explicitly mentioned in the supplied text below (do not invent any):\n\n{req.source_text or req.query}",
    }
    prompt = prompts.get(req.mode, req.query)
    try:
        output = gemini_service.generate_text(prompt=prompt, model=model, system_instruction=sys_inst)
        log_usage(db, "/api/research", model, "success")
        return {"model": model, "result": output}
    except GeminiServiceError as e:
        log_usage(db, "/api/research", model, "error", e.message)
        raise HTTPException(status_code=e.status_code, detail=e.message)
