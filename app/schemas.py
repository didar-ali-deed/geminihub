import re
from datetime import datetime
from typing import List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


def _require_non_blank(value: str, field_name: str = "Field") -> str:
    stripped = value.strip()
    if not stripped:
        raise ValueError(f"{field_name} must not be blank")
    return stripped


class ChatRequest(BaseModel):
    session_id: Optional[int] = None
    message: str = Field(..., min_length=1)
    model: Optional[str] = None
    system_instruction: Optional[str] = None

    @field_validator("message")
    @classmethod
    def message_must_not_be_blank(cls, value: str) -> str:
        return _require_non_blank(value, "Message")


class ChatMessageOut(BaseModel):
    id: int
    role: str
    content: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ChatSessionOut(BaseModel):
    id: int
    title: str
    model_name: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class WritingGenerateRequest(BaseModel):
    tool_type: Literal["blog", "email", "cv", "cover_letter", "social", "article"]
    topic: str = Field(..., min_length=1)
    tone: str = "Professional"
    additional_context: Optional[str] = ""
    model: Optional[str] = None

    @field_validator("topic")
    @classmethod
    def topic_must_not_be_blank(cls, value: str) -> str:
        return _require_non_blank(value, "Topic")


class WritingRewriteRequest(BaseModel):
    action: Literal["rewrite", "grammar", "summarize", "translate", "expand"]
    text: str = Field(..., min_length=1)
    target_language: Optional[str] = "English"
    tone: Optional[str] = "Clear and concise"
    model: Optional[str] = None

    @field_validator("text")
    @classmethod
    def text_must_not_be_blank(cls, value: str) -> str:
        return _require_non_blank(value, "Text")


class CodeExplainRequest(BaseModel):
    action: Literal["generate", "explain", "review", "sql", "fastapi", "docs", "improve"]
    code_or_prompt: str = Field(..., min_length=1)
    language: str = "Python"
    model: Optional[str] = None

    @field_validator("code_or_prompt")
    @classmethod
    def code_or_prompt_must_not_be_blank(cls, value: str) -> str:
        return _require_non_blank(value, "Code or prompt")


class CodeDebugRequest(BaseModel):
    code: str = Field(..., min_length=1)
    error_message: Optional[str] = ""
    language: str = "Python"
    model: Optional[str] = None

    @field_validator("code")
    @classmethod
    def code_must_not_be_blank(cls, value: str) -> str:
        return _require_non_blank(value, "Code")


class DocumentAnalyzeRequest(BaseModel):
    document_ids: List[int]
    task: Literal["qa", "summarize", "extract", "generate_qa", "compare"]
    question: Optional[str] = ""
    model: Optional[str] = None

    @model_validator(mode="after")
    def validate_qa_question(self):
        if self.task == "qa" and not (self.question and self.question.strip()):
            raise ValueError("Question is required when task is 'qa'")
        return self


class ResearchRequest(BaseModel):
    mode: Literal["explore", "technical", "literature", "summary", "academic", "report", "citations"]
    query: str = Field(..., min_length=1)
    source_text: Optional[str] = ""
    model: Optional[str] = None

    @field_validator("query")
    @classmethod
    def query_must_not_be_blank(cls, value: str) -> str:
        return _require_non_blank(value, "Query")


class ModelPreferenceUpdate(BaseModel):
    model: str = Field(..., min_length=1, max_length=100)

    @field_validator("model")
    @classmethod
    def model_must_not_be_blank(cls, value: str) -> str:
        cleaned = _require_non_blank(value, "Model")
        if not re.fullmatch(r"[a-zA-Z0-9._:/-]+", cleaned):
            raise ValueError("Model identifier contains invalid characters")
        return cleaned
