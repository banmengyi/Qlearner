"""app schema compatibility

Revision ID: 20260624_03
Revises: 20260623_02
Create Date: 2026-06-24 10:30:00
"""

from alembic import op
import sqlalchemy as sa


revision = "20260624_03"
down_revision = "20260623_02"
branch_labels = None
depends_on = None


def _has_table(inspector, table_name: str) -> bool:
    return table_name in inspector.get_table_names()


def _has_column(inspector, table_name: str, column_name: str) -> bool:
    if not _has_table(inspector, table_name):
        return False
    return column_name in {column["name"] for column in inspector.get_columns(table_name)}


def _has_index(inspector, table_name: str, index_name: str) -> bool:
    if not _has_table(inspector, table_name):
        return False
    return index_name in {index["name"] for index in inspector.get_indexes(table_name)}


def _add_column_if_missing(inspector, table_name: str, column: sa.Column, index_name: str | None = None) -> None:
    if not _has_table(inspector, table_name):
        return
    if not _has_column(inspector, table_name, column.name):
        op.add_column(table_name, column)
    if index_name and not _has_index(inspector, table_name, index_name):
        op.create_index(index_name, table_name, [column.name])


def _create_index_if_missing(inspector, table_name: str, index_name: str, columns: list[str]) -> None:
    inspector = sa.inspect(op.get_bind())
    if _has_table(inspector, table_name) and not _has_index(inspector, table_name, index_name):
        op.create_index(index_name, table_name, columns)


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    _add_column_if_missing(
        inspector,
        "chat_history",
        sa.Column("mode_key", sa.String(length=40), nullable=False, server_default="general"),
        "ix_chat_history_mode_key",
    )
    _add_column_if_missing(
        inspector,
        "chat_history",
        sa.Column("model", sa.String(length=100), nullable=False, server_default=""),
    )
    _add_column_if_missing(
        inspector,
        "chat_history",
        sa.Column("structured_json", sa.Text(), nullable=False, server_default="{}"),
    )
    _add_column_if_missing(
        inspector,
        "chat_history",
        sa.Column("source_course_id", sa.Integer(), nullable=True),
        "ix_chat_history_source_course_id",
    )
    _add_column_if_missing(
        inspector,
        "chat_history",
        sa.Column("use_knowledge", sa.Boolean(), nullable=False, server_default=sa.false()),
        "ix_chat_history_use_knowledge",
    )
    _add_column_if_missing(
        inspector,
        "chat_history",
        sa.Column("sources_json", sa.Text(), nullable=False, server_default="[]"),
    )

    _add_column_if_missing(
        inspector,
        "quiz_sessions",
        sa.Column("mode_key", sa.String(length=40), nullable=False, server_default="general"),
        "ix_quiz_sessions_mode_key",
    )

    _add_column_if_missing(
        inspector,
        "wrong_questions",
        sa.Column("source_chat_id", sa.Integer(), nullable=True),
        "ix_wrong_questions_source_chat_id",
    )
    _add_column_if_missing(
        inspector,
        "wrong_questions",
        sa.Column("source_quiz_id", sa.Integer(), nullable=True),
        "ix_wrong_questions_source_quiz_id",
    )
    _add_column_if_missing(
        inspector,
        "wrong_questions",
        sa.Column("mode_key", sa.String(length=40), nullable=False, server_default="general"),
        "ix_wrong_questions_mode_key",
    )
    _add_column_if_missing(
        inspector,
        "wrong_questions",
        sa.Column("options_json", sa.Text(), nullable=False, server_default="[]"),
    )
    _add_column_if_missing(
        inspector,
        "wrong_questions",
        sa.Column("correct_answer", sa.String(length=100), nullable=False, server_default=""),
    )
    _add_column_if_missing(
        inspector,
        "wrong_questions",
        sa.Column("mastery_status", sa.String(length=20), nullable=False, server_default="unmastered"),
        "ix_wrong_questions_mastery_status",
    )
    _add_column_if_missing(
        inspector,
        "wrong_questions",
        sa.Column("review_count", sa.Integer(), nullable=False, server_default="0"),
    )
    _add_column_if_missing(
        inspector,
        "wrong_questions",
        sa.Column("wrong_count", sa.Integer(), nullable=False, server_default="1"),
    )
    _add_column_if_missing(
        inspector,
        "wrong_questions",
        sa.Column("correct_count", sa.Integer(), nullable=False, server_default="0"),
    )
    _add_column_if_missing(
        inspector,
        "wrong_questions",
        sa.Column("last_review_at", sa.DateTime(), nullable=True),
    )

    if not _has_table(inspector, "chat_feedbacks"):
        op.create_table(
            "chat_feedbacks",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("chat_id", sa.Integer(), sa.ForeignKey("chat_history.id", ondelete="CASCADE"), nullable=False),
            sa.Column("feedback_type", sa.String(length=30), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
        )
    _create_index_if_missing(inspector, "chat_feedbacks", "ix_chat_feedbacks_id", ["id"])
    _create_index_if_missing(inspector, "chat_feedbacks", "ix_chat_feedbacks_user_id", ["user_id"])
    _create_index_if_missing(inspector, "chat_feedbacks", "ix_chat_feedbacks_chat_id", ["chat_id"])
    _create_index_if_missing(inspector, "chat_feedbacks", "ix_chat_feedbacks_feedback_type", ["feedback_type"])
    _create_index_if_missing(inspector, "chat_feedbacks", "ix_chat_feedbacks_created_at", ["created_at"])

    if not _has_table(inspector, "review_tasks"):
        op.create_table(
            "review_tasks",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("source_wrong_question_id", sa.Integer(), sa.ForeignKey("wrong_questions.id"), nullable=False),
            sa.Column("source_chat_id", sa.Integer(), sa.ForeignKey("chat_history.id"), nullable=True),
            sa.Column("subject", sa.String(length=50), nullable=False, server_default="通用"),
            sa.Column("mode_key", sa.String(length=40), nullable=False, server_default="general"),
            sa.Column("title", sa.String(length=200), nullable=False, server_default=""),
            sa.Column("reason", sa.Text(), nullable=False, server_default=""),
            sa.Column("content", sa.Text(), nullable=False, server_default=""),
            sa.Column("estimated_minutes", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("priority", sa.String(length=20), nullable=False, server_default="medium"),
            sa.Column("status", sa.String(length=20), nullable=False, server_default="pending"),
            sa.Column("task_date", sa.Date(), nullable=False),
            sa.Column("due_date", sa.Date(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
        )
    _create_index_if_missing(inspector, "review_tasks", "ix_review_tasks_id", ["id"])
    _create_index_if_missing(inspector, "review_tasks", "ix_review_tasks_user_id", ["user_id"])
    _create_index_if_missing(inspector, "review_tasks", "ix_review_tasks_source_wrong_question_id", ["source_wrong_question_id"])
    _create_index_if_missing(inspector, "review_tasks", "ix_review_tasks_source_chat_id", ["source_chat_id"])
    _create_index_if_missing(inspector, "review_tasks", "ix_review_tasks_mode_key", ["mode_key"])
    _create_index_if_missing(inspector, "review_tasks", "ix_review_tasks_status", ["status"])
    _create_index_if_missing(inspector, "review_tasks", "ix_review_tasks_task_date", ["task_date"])
    _create_index_if_missing(inspector, "review_tasks", "ix_review_tasks_due_date", ["due_date"])
    _create_index_if_missing(inspector, "review_tasks", "ix_review_tasks_created_at", ["created_at"])
    _create_index_if_missing(inspector, "review_tasks", "ix_review_tasks_updated_at", ["updated_at"])

    if not _has_table(inspector, "mindmap_records"):
        op.create_table(
            "mindmap_records",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("source_chat_id", sa.Integer(), sa.ForeignKey("chat_history.id"), nullable=True),
            sa.Column("mode_key", sa.String(length=40), nullable=False, server_default="general"),
            sa.Column("topic", sa.String(length=100), nullable=False, server_default="思维导图"),
            sa.Column("text_tree", sa.Text(), nullable=False, server_default=""),
            sa.Column("nodes_json", sa.Text(), nullable=False, server_default="[]"),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
        )
    _create_index_if_missing(inspector, "mindmap_records", "ix_mindmap_records_id", ["id"])
    _create_index_if_missing(inspector, "mindmap_records", "ix_mindmap_records_user_id", ["user_id"])
    _create_index_if_missing(inspector, "mindmap_records", "ix_mindmap_records_source_chat_id", ["source_chat_id"])
    _create_index_if_missing(inspector, "mindmap_records", "ix_mindmap_records_mode_key", ["mode_key"])
    _create_index_if_missing(inspector, "mindmap_records", "ix_mindmap_records_created_at", ["created_at"])
    _create_index_if_missing(inspector, "mindmap_records", "ix_mindmap_records_updated_at", ["updated_at"])

    if not _has_table(inspector, "mindmap_versions"):
        op.create_table(
            "mindmap_versions",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("mindmap_key", sa.String(length=120), nullable=False),
            sa.Column("version_no", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("parent_version_id", sa.Integer(), sa.ForeignKey("mindmap_versions.id"), nullable=True),
            sa.Column("source_type", sa.String(length=30), nullable=False, server_default="topic"),
            sa.Column("mode_key", sa.String(length=40), nullable=False, server_default="general"),
            sa.Column("source_ref_id", sa.Integer(), nullable=True),
            sa.Column("source_chat_id", sa.Integer(), sa.ForeignKey("chat_history.id"), nullable=True),
            sa.Column("source_wrong_question_id", sa.Integer(), sa.ForeignKey("wrong_questions.id"), nullable=True),
            sa.Column("topic", sa.String(length=100), nullable=False, server_default="思维导图"),
            sa.Column("nodes_json", sa.Text(), nullable=False, server_default="[]"),
            sa.Column("text_tree", sa.Text(), nullable=False, server_default=""),
            sa.Column("source_snapshot_json", sa.Text(), nullable=False, server_default="{}"),
            sa.Column("change_type", sa.String(length=30), nullable=False, server_default="generate"),
            sa.Column("change_summary", sa.Text(), nullable=False, server_default=""),
            sa.Column("is_current", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
        )
    _create_index_if_missing(inspector, "mindmap_versions", "ix_mindmap_versions_id", ["id"])
    _create_index_if_missing(inspector, "mindmap_versions", "ix_mindmap_versions_user_id", ["user_id"])
    _create_index_if_missing(inspector, "mindmap_versions", "ix_mindmap_versions_mindmap_key", ["mindmap_key"])
    _create_index_if_missing(inspector, "mindmap_versions", "ix_mindmap_versions_version_no", ["version_no"])
    _create_index_if_missing(inspector, "mindmap_versions", "ix_mindmap_versions_parent_version_id", ["parent_version_id"])
    _create_index_if_missing(inspector, "mindmap_versions", "ix_mindmap_versions_source_type", ["source_type"])
    _create_index_if_missing(inspector, "mindmap_versions", "ix_mindmap_versions_mode_key", ["mode_key"])
    _create_index_if_missing(inspector, "mindmap_versions", "ix_mindmap_versions_source_ref_id", ["source_ref_id"])
    _create_index_if_missing(inspector, "mindmap_versions", "ix_mindmap_versions_source_chat_id", ["source_chat_id"])
    _create_index_if_missing(inspector, "mindmap_versions", "ix_mindmap_versions_source_wrong_question_id", ["source_wrong_question_id"])
    _create_index_if_missing(inspector, "mindmap_versions", "ix_mindmap_versions_change_type", ["change_type"])
    _create_index_if_missing(inspector, "mindmap_versions", "ix_mindmap_versions_is_current", ["is_current"])
    _create_index_if_missing(inspector, "mindmap_versions", "ix_mindmap_versions_created_at", ["created_at"])
    _create_index_if_missing(inspector, "mindmap_versions", "ix_mindmap_versions_updated_at", ["updated_at"])

    if not _has_table(inspector, "learning_assets"):
        op.create_table(
            "learning_assets",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("chat_id", sa.Integer(), sa.ForeignKey("chat_history.id"), nullable=False),
            sa.Column("asset_type", sa.String(length=30), nullable=False),
            sa.Column("asset_ref_id", sa.Integer(), nullable=False),
            sa.Column("status", sa.String(length=20), nullable=False, server_default="active"),
            sa.Column("created_at", sa.DateTime(), nullable=False),
        )
    _create_index_if_missing(inspector, "learning_assets", "ix_learning_assets_id", ["id"])
    _create_index_if_missing(inspector, "learning_assets", "ix_learning_assets_user_id", ["user_id"])
    _create_index_if_missing(inspector, "learning_assets", "ix_learning_assets_chat_id", ["chat_id"])
    _create_index_if_missing(inspector, "learning_assets", "ix_learning_assets_asset_type", ["asset_type"])
    _create_index_if_missing(inspector, "learning_assets", "ix_learning_assets_asset_ref_id", ["asset_ref_id"])
    _create_index_if_missing(inspector, "learning_assets", "ix_learning_assets_created_at", ["created_at"])


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    for table_name in ("learning_assets", "mindmap_versions", "mindmap_records", "review_tasks", "chat_feedbacks"):
        if _has_table(inspector, table_name):
            op.drop_table(table_name)

    for table_name, index_name in (
        ("wrong_questions", "ix_wrong_questions_last_review_at"),
        ("wrong_questions", "ix_wrong_questions_mastery_status"),
        ("wrong_questions", "ix_wrong_questions_mode_key"),
        ("wrong_questions", "ix_wrong_questions_source_quiz_id"),
        ("wrong_questions", "ix_wrong_questions_source_chat_id"),
        ("quiz_sessions", "ix_quiz_sessions_mode_key"),
        ("chat_history", "ix_chat_history_use_knowledge"),
        ("chat_history", "ix_chat_history_source_course_id"),
        ("chat_history", "ix_chat_history_mode_key"),
    ):
        if _has_index(inspector, table_name, index_name):
            op.drop_index(index_name, table_name=table_name)

    for column_name in (
        "last_review_at",
        "correct_count",
        "wrong_count",
        "review_count",
        "mastery_status",
        "correct_answer",
        "options_json",
        "mode_key",
        "source_quiz_id",
        "source_chat_id",
    ):
        if _has_column(inspector, "wrong_questions", column_name):
            op.drop_column("wrong_questions", column_name)

    if _has_column(inspector, "quiz_sessions", "mode_key"):
        op.drop_column("quiz_sessions", "mode_key")

    for column_name in ("sources_json", "use_knowledge", "source_course_id", "structured_json", "model", "mode_key"):
        if _has_column(inspector, "chat_history", column_name):
            op.drop_column("chat_history", column_name)
