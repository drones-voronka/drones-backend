"""init drone_model

Revision ID: catalog_0001
Revises:
Create Date: 2026-06-24 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "catalog_0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "drone_model",
        sa.Column("code", sa.String(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("modules", sa.ARRAY(sa.String()), server_default="{}", nullable=False),
        sa.Column("manufacturer", sa.String(), nullable=True),
        sa.Column("range_km", sa.Integer(), nullable=True),
        sa.Column("payload_kg", sa.Float(), nullable=True),
        sa.PrimaryKeyConstraint("code"),
        schema="catalog",
    )


def downgrade() -> None:
    op.drop_table("drone_model", schema="catalog")
