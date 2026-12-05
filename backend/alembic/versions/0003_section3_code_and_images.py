"""Section 3 Programming Code Extraction and Image Extraction

Revision ID: 0003_section3_code_and_images
Revises: 0002_section2_ai_understanding
Create Date: 2026-12-03

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0003_section3_code_and_images"
down_revision: Union[str, None] = "0002_section2_ai_understanding"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "extracted_code_blocks",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("video_id", sa.String(length=36), sa.ForeignKey("videos.id", ondelete="CASCADE"), nullable=False),
        sa.Column("block_index", sa.Integer(), nullable=False),
        sa.Column("programming_language", sa.String(length=64), nullable=False, server_default="python"),
        sa.Column("topic_name", sa.String(length=300), nullable=False),
        sa.Column("source_method", sa.String(length=64), nullable=False, server_default="transcript_and_captions"),
        sa.Column("start_seconds", sa.Float(), nullable=False, server_default="0"),
        sa.Column("video_timestamp", sa.String(length=20), nullable=False, server_default="00:00:00"),
        sa.Column("chapter_index", sa.Integer(), nullable=True),
        sa.Column("screenshot_storage_key", sa.String(length=1024), nullable=True),
        sa.Column("screenshot_file_id", sa.String(length=36), nullable=True),
        sa.Column("is_ocr_uncertain", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("original_code", sa.Text(), nullable=False),
        sa.Column("ai_reconstructed_code", sa.Text(), nullable=True),
        sa.Column("ai_corrected_code", sa.Text(), nullable=True),
        sa.Column("code_diff", sa.Text(), nullable=True),
        sa.Column("final_working_code", sa.Text(), nullable=True),
        sa.Column("explanation_data", sa.JSON(), nullable=False),
        sa.Column("translations", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_extracted_code_blocks_video_id", "extracted_code_blocks", ["video_id"])

    op.create_table(
        "extracted_visuals",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("video_id", sa.String(length=36), sa.ForeignKey("videos.id", ondelete="CASCADE"), nullable=False),
        sa.Column("figure_number", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("visual_category", sa.String(length=64), nullable=False, server_default="visual_scene"),
        sa.Column("timestamp_seconds", sa.Float(), nullable=False, server_default="0"),
        sa.Column("timestamp_formatted", sa.String(length=20), nullable=False, server_default="00:00:00"),
        sa.Column("chapter_index", sa.Integer(), nullable=True),
        sa.Column("topic_name", sa.String(length=300), nullable=True),
        sa.Column("image_storage_key", sa.String(length=1024), nullable=False),
        sa.Column("image_file_id", sa.String(length=36), nullable=True),
        sa.Column("perceptual_hash", sa.String(length=64), nullable=True),
        sa.Column("ocr_text", sa.Text(), nullable=True),
        sa.Column("explanation_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("explanation_data", sa.JSON(), nullable=False),
        sa.Column("translations", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_extracted_visuals_video_id", "extracted_visuals", ["video_id"])


def downgrade() -> None:
    op.drop_table("extracted_visuals")
    op.drop_table("extracted_code_blocks")
