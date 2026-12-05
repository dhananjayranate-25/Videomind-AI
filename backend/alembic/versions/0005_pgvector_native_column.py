"""Upgrade video_knowledge_chunks.embedding to native pgvector VECTOR on PostgreSQL

Revision ID: 0005_pgvector_native_column
Revises: 0004_section4_rag_chat_and_notes
Create Date: 2026-12-03

"""
from typing import Sequence, Union

from alembic import op

revision: str = "0005_pgvector_native_column"
down_revision: Union[str, None] = "0004_section4_rag_chat_and_notes"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute(
            """
            ALTER TABLE video_knowledge_chunks
            ALTER COLUMN embedding TYPE vector
            USING (embedding::text::vector)
            """
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute(
            """
            ALTER TABLE video_knowledge_chunks
            ALTER COLUMN embedding TYPE json
            USING (to_json(embedding::float4[]))
            """
        )
