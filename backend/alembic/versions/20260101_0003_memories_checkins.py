"""Memories (episodic, semantic, procedural), check-ins, user preferences, episode markers.

Revision ID: 0003
Revises: 0002

- memories: 384-dim embeddings with an HNSW cosine index, a generated tsvector for keyword
  search, soft deletes, supersession links, and RLS per user.
- checkins: proactive follow-ups with RLS per user.
- users.preferences: JSON preferences (default mode, theme).
- conversations.summarised_at: marks conversations already written to episodic memory.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_USING = "user_id = nullif(current_setting('app.user_id', true), '')::uuid"


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("preferences", postgresql.JSON(), server_default="{}", nullable=False),
    )
    op.add_column(
        "conversations",
        sa.Column("summarised_at", sa.DateTime(timezone=True), nullable=True),
    )
    # Raw DDL: the vector column and the generated tsvector are not expressible portably in
    # SQLAlchemy's op.create_table, and the exact types matter for the indexes below.
    op.execute(
        """
        CREATE TABLE memories (
            id uuid PRIMARY KEY,
            user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            type varchar(16) NOT NULL CHECK (type IN ('episodic', 'semantic', 'procedural')),
            content text NOT NULL,
            embedding vector(384) NOT NULL,
            importance smallint NOT NULL,
            confidence double precision NOT NULL,
            source_message_id uuid NULL,
            conversation_id uuid NULL,
            pinned boolean NOT NULL DEFAULT false,
            superseded_by uuid NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            last_accessed_at timestamptz NOT NULL DEFAULT now(),
            last_confirmed_at timestamptz NOT NULL DEFAULT now(),
            deleted_at timestamptz NULL,
            content_tsv tsvector GENERATED ALWAYS AS (to_tsvector('simple', content)) STORED
        )
        """
    )
    op.execute("CREATE INDEX ix_memories_user_id ON memories (user_id)")
    op.execute("CREATE INDEX ix_memories_user_type ON memories (user_id, type)")
    op.execute(
        "CREATE INDEX ix_memories_embedding_hnsw ON memories "
        "USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64)"
    )
    op.execute("CREATE INDEX ix_memories_content_tsv ON memories USING gin (content_tsv)")

    op.create_table(
        "checkins",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("prompt", sa.Text(), nullable=False),
        sa.Column("source_memory_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_checkins_user_id_users", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_checkins"),
    )
    op.create_index("ix_checkins_user_id", "checkins", ["user_id"])
    op.create_index("ix_checkins_user_due", "checkins", ["user_id", "due_at"])

    for table in ("memories", "checkins"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY {table}_owner ON {table} USING ({_USING}) WITH CHECK ({_USING})")


def downgrade() -> None:
    for table in ("checkins", "memories"):
        op.execute(f"DROP POLICY IF EXISTS {table}_owner ON {table}")
    op.drop_table("checkins")
    op.drop_table("memories")
    op.drop_column("conversations", "summarised_at")
    op.drop_column("users", "preferences")
