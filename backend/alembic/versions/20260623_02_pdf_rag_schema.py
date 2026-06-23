"""pdf rag schema

Revision ID: 20260623_02
Revises: 20260327_01
Create Date: 2026-06-23 23:00:00
"""

from alembic import op
import sqlalchemy as sa

from app.config import settings


revision = "20260623_02"
down_revision = "20260327_01"
branch_labels = None
depends_on = None


def _has_table(inspector, table_name: str) -> bool:
    return table_name in inspector.get_table_names()


def _has_column(inspector, table_name: str, column_name: str) -> bool:
    if not _has_table(inspector, table_name):
        return False
    return column_name in {column["name"] for column in inspector.get_columns(table_name)}


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    dialect = bind.dialect.name

    if dialect == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    if _has_table(inspector, "chat_history"):
        if not _has_column(inspector, "chat_history", "source_course_id"):
            op.add_column("chat_history", sa.Column("source_course_id", sa.Integer(), nullable=True))
            op.create_index("ix_chat_history_source_course_id", "chat_history", ["source_course_id"])
        if not _has_column(inspector, "chat_history", "use_knowledge"):
            op.add_column("chat_history", sa.Column("use_knowledge", sa.Boolean(), nullable=False, server_default=sa.false()))
            op.create_index("ix_chat_history_use_knowledge", "chat_history", ["use_knowledge"])
        if not _has_column(inspector, "chat_history", "sources_json"):
            op.add_column("chat_history", sa.Column("sources_json", sa.Text(), nullable=False, server_default="[]"))

    if not _has_table(inspector, "courses"):
        op.create_table(
            "courses",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("name", sa.String(length=120), nullable=False),
            sa.Column("description", sa.Text(), nullable=False, server_default=""),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
        )
        op.create_index("ix_courses_id", "courses", ["id"])
        op.create_index("ix_courses_user_id", "courses", ["user_id"])
        op.create_index("ix_courses_name", "courses", ["name"])
        op.create_index("ix_courses_created_at", "courses", ["created_at"])

    if not _has_table(inspector, "course_documents"):
        op.create_table(
            "course_documents",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("course_id", sa.Integer(), sa.ForeignKey("courses.id", ondelete="CASCADE"), nullable=False),
            sa.Column("filename", sa.String(length=255), nullable=False),
            sa.Column("stored_path", sa.String(length=600), nullable=False, server_default=""),
            sa.Column("content_type", sa.String(length=100), nullable=False, server_default="application/pdf"),
            sa.Column("status", sa.String(length=30), nullable=False, server_default="processing"),
            sa.Column("error_message", sa.Text(), nullable=False, server_default=""),
            sa.Column("page_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("chunk_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
        )
        op.create_index("ix_course_documents_id", "course_documents", ["id"])
        op.create_index("ix_course_documents_user_id", "course_documents", ["user_id"])
        op.create_index("ix_course_documents_course_id", "course_documents", ["course_id"])
        op.create_index("ix_course_documents_status", "course_documents", ["status"])
        op.create_index("ix_course_documents_created_at", "course_documents", ["created_at"])

    if not _has_table(inspector, "document_chunks"):
        op.create_table(
            "document_chunks",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("course_id", sa.Integer(), sa.ForeignKey("courses.id", ondelete="CASCADE"), nullable=False),
            sa.Column("document_id", sa.Integer(), sa.ForeignKey("course_documents.id", ondelete="CASCADE"), nullable=False),
            sa.Column("page_number", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("chunk_index", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("content_preview", sa.Text(), nullable=False, server_default=""),
            sa.Column("embedding_json", sa.Text(), nullable=False, server_default="[]"),
            sa.Column("created_at", sa.DateTime(), nullable=False),
        )
        op.create_index("ix_document_chunks_id", "document_chunks", ["id"])
        op.create_index("ix_document_chunks_user_id", "document_chunks", ["user_id"])
        op.create_index("ix_document_chunks_course_id", "document_chunks", ["course_id"])
        op.create_index("ix_document_chunks_document_id", "document_chunks", ["document_id"])
        op.create_index("ix_document_chunks_page_number", "document_chunks", ["page_number"])
        op.create_index("ix_document_chunks_chunk_index", "document_chunks", ["chunk_index"])
        op.create_index("ix_document_chunks_created_at", "document_chunks", ["created_at"])

    inspector = sa.inspect(bind)
    if dialect == "postgresql" and _has_table(inspector, "document_chunks") and not _has_column(inspector, "document_chunks", "embedding"):
        op.execute(f"ALTER TABLE document_chunks ADD COLUMN embedding vector({settings.embedding_dimensions})")
        op.execute("CREATE INDEX IF NOT EXISTS ix_document_chunks_embedding ON document_chunks USING ivfflat (embedding vector_cosine_ops)")


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    dialect = bind.dialect.name

    if dialect == "postgresql" and _has_table(inspector, "document_chunks") and _has_column(inspector, "document_chunks", "embedding"):
        op.execute("DROP INDEX IF EXISTS ix_document_chunks_embedding")
        op.execute("ALTER TABLE document_chunks DROP COLUMN embedding")

    for table_name in ("document_chunks", "course_documents", "courses"):
        if _has_table(inspector, table_name):
            op.drop_table(table_name)

    if _has_table(inspector, "chat_history"):
        for index_name in ("ix_chat_history_use_knowledge", "ix_chat_history_source_course_id"):
            try:
                op.drop_index(index_name, table_name="chat_history")
            except Exception:
                pass
        for column_name in ("sources_json", "use_knowledge", "source_course_id"):
            if _has_column(inspector, "chat_history", column_name):
                op.drop_column("chat_history", column_name)
