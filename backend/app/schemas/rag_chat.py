from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


class ChatAskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    session_id: Optional[str] = None
    language: str = Field(default="en", min_length=2, max_length=20)
    mode: str = Field(
        default="ask_anything",
        pattern="^(ask_anything|simple_language|detailed|with_examples|interview_questions|mcqs|coding_questions|revision_notes|flashcards|compare_concepts)$",
    )


class ChatSourceRef(BaseModel):
    chunk_type: str
    timestamp_label: str
    title: str
    snippet: str
    score: float


class ChatMessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    session_id: str
    role: str
    mode: str
    language: str
    content: str
    video_based_answer: Optional[str] = None
    additional_ai_knowledge: Optional[str] = None
    sources: list[dict[str, Any]] = Field(default_factory=list)
    not_found_in_video: bool = False
    created_at: datetime


class ChatSessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    video_id: str
    title: str
    messages: list[ChatMessageResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class SavedNoteCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    content: str = Field(min_length=1, max_length=10000)
    timestamp_label: Optional[str] = Field(default=None, max_length=20)


class SavedNoteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    video_id: str
    title: str
    content: str
    timestamp_label: Optional[str]
    created_at: datetime
