from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


class LanguageSettingsSchema(BaseModel):
    summary: str = "en"
    transcript: str = "en"
    chapter_notes: str = "en"
    code_explanation: str = "en"
    image_explanation: str = "en"
    chat_answers: str = "en"


class AIAnalyzeRequest(BaseModel):
    target_language: str = Field(default="en", min_length=2, max_length=20)
    language_settings: Optional[LanguageSettingsSchema] = None
    teaching_style: str = Field(default="instructor_sequence")
    force_reprocess: bool = False


class TranslateSectionRequest(BaseModel):
    section: str = Field(
        pattern="^(summary|transcript|chapter_notes|code_explanation|image_explanation|chat_answers|all)$"
    )
    target_language: str = Field(min_length=2, max_length=20)


class TranscriptSegmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    segment_index: int
    utterance_index: int
    start_seconds: float
    end_seconds: float
    start_timestamp: str
    end_timestamp: str
    speaker_label: str
    original_language: str
    original_text: str
    translated_text: Optional[str] = None
    translated_texts: dict[str, str] = Field(default_factory=dict)
    is_unclear: bool
    confidence: float
    technical_terms: list[str] = Field(default_factory=list)


class TranscriptResponse(BaseModel):
    video_id: str
    original_language: str
    target_language: str
    total_utterances: int
    coverage_percent: float
    unclear_count: int
    segments: list[TranscriptSegmentResponse]
    full_original_transcript: str
    full_translated_transcript: str


class VideoChapterResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    chapter_index: int
    title: str
    chapter_type: str
    start_seconds: float
    end_seconds: float
    start_timestamp: str
    end_timestamp: str
    detailed_explanation: str
    important_points: list[str] = Field(default_factory=list)
    related_questions: list[dict[str, str]] = Field(default_factory=list)
    related_artifacts: dict[str, Any] = Field(default_factory=dict)
    translations: dict[str, Any] = Field(default_factory=dict)


class VideoAnalysisResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    video_id: str
    detected_language: str
    language_settings: dict[str, str]
    completeness_status: str
    is_complete: bool
    total_expected_segments: int
    covered_segments: int
    coverage_percent: float
    coverage_report: dict[str, Any]
    summaries: dict[str, Any] = Field(default_factory=dict)
    teaching: dict[str, Any] = Field(default_factory=dict)
    chapters: list[VideoChapterResponse] = Field(default_factory=list)
    preserved_technical_terms: list[str] = Field(default_factory=list)
    active_summary_language: str = "en"
    active_chapter_language: str = "en"
    updated_at: datetime
