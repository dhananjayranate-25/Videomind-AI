"""Section 2 AI Understanding, Transcripts, Chapters, and Teaching Style

Revision ID: 0002_section2_ai_understanding
Revises: 0001_initial_schema
Create Date: 2026-12-03

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_section2_ai_understanding"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "transcript_segments",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("video_id", sa.String(length=36), sa.ForeignKey("videos.id", ondelete="CASCADE"), nullable=False),
        sa.Column("segment_index", sa.Integer(), nullable=False),
        sa.Column("utterance_index", sa.Integer(), nullable=False),
        sa.Column("start_seconds", sa.Float(), nullable=False),
        sa.Column("end_seconds", sa.Float(), nullable=False),
        sa.Column("start_timestamp", sa.String(length=20), nullable=False),
        sa.Column("end_timestamp", sa.String(length=20), nullable=False),
        sa.Column("speaker_label", sa.String(length=64), nullable=False, server_default="Instructor"),
        sa.Column("original_language", sa.String(length=32), nullable=False, server_default="en"),
        sa.Column("original_text", sa.Text(), nullable=False),
        sa.Column("translated_texts", sa.JSON(), nullable=False),
        sa.Column("is_unclear", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0.95"),
        sa.Column("technical_terms", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_transcript_segments_video_id", "transcript_segments", ["video_id"])

    op.create_table(
        "video_chapters",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("video_id", sa.String(length=36), sa.ForeignKey("videos.id", ondelete="CASCADE"), nullable=False),
        sa.Column("chapter_index", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("chapter_type", sa.String(length=40), nullable=False, server_default="concept"),
        sa.Column("start_seconds", sa.Float(), nullable=False),
        sa.Column("end_seconds", sa.Float(), nullable=False),
        sa.Column("start_timestamp", sa.String(length=20), nullable=False),
        sa.Column("end_timestamp", sa.String(length=20), nullable=False),
        sa.Column("detailed_explanation", sa.Text(), nullable=False),
        sa.Column("important_points", sa.JSON(), nullable=False),
        sa.Column("related_questions", sa.JSON(), nullable=False),
        sa.Column("related_artifacts", sa.JSON(), nullable=False),
        sa.Column("translations", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_video_chapters_video_id", "video_chapters", ["video_id"])

    op.create_table(
        "video_analyses",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("video_id", sa.String(length=36), sa.ForeignKey("videos.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("detected_language", sa.String(length=32), nullable=False, server_default="en"),
        sa.Column("language_settings", sa.JSON(), nullable=False),
        sa.Column("completeness_status", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("is_complete", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("total_expected_segments", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("covered_segments", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("coverage_percent", sa.Float(), nullable=False, server_default="0"),
        sa.Column("coverage_report", sa.JSON(), nullable=False),
        sa.Column("summaries_by_lang", sa.JSON(), nullable=False),
        sa.Column("teaching_by_lang", sa.JSON(), nullable=False),
        sa.Column("preserved_technical_terms", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_video_analyses_video_id", "video_analyses", ["video_id"], unique=True)


def downgrade() -> None:
    op.drop_table("video_analyses")
    op.drop_table("video_chapters")
    op.drop_table("transcript_segments")
