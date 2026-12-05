from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


class ImageExtractionOptions(BaseModel):
    extract_important_images: bool = True
    extract_all_visual_scenes: bool = False
    extract_ppt_slides: bool = True
    extract_diagrams: bool = True
    extract_programming_screenshots: bool = True
    extract_charts_graphs: bool = True
    enable_image_explanation: bool = True


class CodeVisualAnalyzeRequest(BaseModel):
    target_language: str = Field(default="en", min_length=2, max_length=20)
    code_language_override: Optional[str] = None
    image_options: ImageExtractionOptions = Field(default_factory=ImageExtractionOptions)
    source_code_snippet: Optional[str] = Field(
        default=None,
        description="Optional uploaded/pasted source code snippet to analyze alongside video frames and transcript.",
    )
    force_reprocess: bool = False


class ExtractedCodeBlockResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    block_index: int
    programming_language: str
    topic_name: str
    source_method: str
    start_seconds: float
    video_timestamp: str
    chapter_index: Optional[int]
    screenshot_storage_key: Optional[str]
    screenshot_download_url: Optional[str] = None
    is_ocr_uncertain: bool
    original_code: str
    ai_reconstructed_code: Optional[str]
    ai_corrected_code: Optional[str]
    code_diff: Optional[str]
    final_working_code: Optional[str]
    explanation: dict[str, Any] = Field(default_factory=dict)
    active_language: str = "en"
    created_at: datetime


class ExtractedVisualResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    figure_number: int
    title: str
    visual_category: str
    timestamp_seconds: float
    timestamp_formatted: str
    chapter_index: Optional[int]
    topic_name: Optional[str]
    image_storage_key: str
    image_download_url: Optional[str] = None
    ocr_text: Optional[str]
    explanation_enabled: bool
    explanation: dict[str, Any] = Field(default_factory=dict)
    active_language: str = "en"
    created_at: datetime


class CodeAndVisualsSummaryResponse(BaseModel):
    video_id: str
    code_blocks: list[ExtractedCodeBlockResponse] = Field(default_factory=list)
    visuals: list[ExtractedVisualResponse] = Field(default_factory=list)
    active_code_language: str = "en"
    active_image_language: str = "en"
