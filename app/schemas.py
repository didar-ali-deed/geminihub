from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field, field_validator

class ChatRequest(BaseModel):
    session_id: Optional[int] = None
    message: str = Field(..., min_length=1)
    model: Optional[str] = None
    system_instruction: Optional[str] = None

    @field_validator("message")
    @classmethod
    def message_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Message must not be blank")
        return value

class ChatMessageOut(BaseModel):
    id: int
    role: str
    content: str
    created_at: datetime

    class Config:
        from_attributes = True

class ChatSessionOut(BaseModel):
    id: int
    title: str
    model_name: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class WritingGenerateRequest(BaseModel):
    tool_type: str  # blog, email, cv, cover_letter, social, article
    topic: str
    tone: str = "Professional"
    additional_context: Optional[str] = ""
    model: Optional[str] = None

class WritingRewriteRequest(BaseModel):
    action: str  # rewrite, grammar, summarize, translate, expand
    text: str
    target_language: Optional[str] = "English"
    tone: Optional[str] = "Clear and concise"
    model: Optional[str] = None

class CodeExplainRequest(BaseModel):
    action: str  # generate, explain, review, sql, fastapi, docs, improve
    code_or_prompt: str
    language: str = "Python"
    model: Optional[str] = None

class CodeDebugRequest(BaseModel):
    code: str
    error_message: Optional[str] = ""
    language: str = "Python"
    model: Optional[str] = None

class DocumentAnalyzeRequest(BaseModel):
    document_ids: List[int]
    task: str  # qa, summarize, extract, generate_qa, compare
    question: Optional[str] = ""
    model: Optional[str] = None

class ResearchRequest(BaseModel):
    mode: str  # explore, technical, literature, summary, academic, report, citations
    query: str
    source_text: Optional[str] = ""
    model: Optional[str] = None

class ModelPreferenceUpdate(BaseModel):
    model: str
