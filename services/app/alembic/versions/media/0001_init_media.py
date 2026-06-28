"""init media tables

Revision ID: media_0001
Revises:
Create Date: 2026-06-26 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "media_0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "media_recording",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("aircraft_id", sa.String(), nullable=False),
        sa.Column("org_id", sa.String(), nullable=False),
        sa.Column("team_id", sa.String(), nullable=True),
        sa.Column("bucket", sa.String(), nullable=False),
        sa.Column("s3_key", sa.String(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_s", sa.Integer(), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("codec", sa.String(), nullable=False),
        sa.Column("thumb_key", sa.String(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("s3_key"),
        schema="media",
    )
    op.create_index("ix_media_recording_aircraft", "media_recording", ["aircraft_id", "started_at"], schema="media")
    op.create_index("ix_media_recording_team", "media_recording", ["team_id", "started_at"], schema="media")
    op.create_table(
        "media_snapshot",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("aircraft_id", sa.String(), nullable=False),
        sa.Column("org_id", sa.String(), nullable=False),
        sa.Column("team_id", sa.String(), nullable=True),
        sa.Column("bucket", sa.String(), nullable=False),
        sa.Column("s3_key", sa.String(), nullable=False),
        sa.Column("taken_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
        sa.Column("taken_by", sa.String(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("s3_key"),
        schema="media",
    )
    op.create_index("ix_media_snapshot_aircraft", "media_snapshot", ["aircraft_id", "taken_at"], schema="media")
    op.create_index("ix_media_snapshot_team", "media_snapshot", ["team_id", "taken_at"], schema="media")
    op.create_table(
        "media_stream",
        sa.Column("aircraft_id", sa.String(), nullable=False),
        sa.Column("path", sa.String(), nullable=False),
        sa.Column("org_id", sa.String(), nullable=True),
        sa.Column("team_id", sa.String(), nullable=True),
        sa.Column("state", sa.String(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("aircraft_id"),
        schema="media",
    )


def downgrade() -> None:
    op.drop_table("media_stream", schema="media")
    op.drop_index("ix_media_snapshot_team", table_name="media_snapshot", schema="media")
    op.drop_index("ix_media_snapshot_aircraft", table_name="media_snapshot", schema="media")
    op.drop_table("media_snapshot", schema="media")
    op.drop_index("ix_media_recording_team", table_name="media_recording", schema="media")
    op.drop_index("ix_media_recording_aircraft", table_name="media_recording", schema="media")
    op.drop_table("media_recording", schema="media")
