"""init org

Revision ID: org_0001
Revises:
Create Date: 2026-06-24 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "org_0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "organization",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("license_key", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("license_key"),
        schema="org",
    )
    op.create_table(
        "personnel",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("org_id", sa.String(), nullable=False),
        sa.Column("role", sa.String(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("access_key", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("access_key"),
        schema="org",
    )
    op.create_table(
        "team",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("org_id", sa.String(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("captain_id", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        schema="org",
    )
    op.create_table(
        "team_member",
        sa.Column("team_id", sa.String(), nullable=False),
        sa.Column("personnel_id", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("team_id", "personnel_id"),
        schema="org",
    )
    op.create_table(
        "park",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("org_id", sa.String(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("available", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        schema="org",
    )
    op.create_table(
        "park_item",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("park_id", sa.String(), nullable=False),
        sa.Column("model_code", sa.String(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("available_qty", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        schema="org",
    )
    op.create_table(
        "group",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("operator_id", sa.String(), nullable=False),
        sa.Column("team_id", sa.String(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        schema="org",
    )
    op.create_table(
        "drone",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("org_id", sa.String(), nullable=False),
        sa.Column("park_id", sa.String(), nullable=False),
        sa.Column("model_code", sa.String(), nullable=False),
        sa.Column("team_id", sa.String(), nullable=True),
        sa.Column("operator_id", sa.String(), nullable=True),
        sa.Column("group_id", sa.String(), nullable=True),
        sa.Column("status", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        schema="org",
    )
    op.create_foreign_key("personnel_org_id_fkey", "personnel", "organization", ["org_id"], ["id"], source_schema="org", referent_schema="org")
    op.create_foreign_key("team_org_id_fkey", "team", "organization", ["org_id"], ["id"], source_schema="org", referent_schema="org")
    op.create_foreign_key("team_captain_id_fkey", "team", "personnel", ["captain_id"], ["id"], source_schema="org", referent_schema="org")
    op.create_foreign_key("team_member_team_id_fkey", "team_member", "team", ["team_id"], ["id"], source_schema="org", referent_schema="org")
    op.create_foreign_key("team_member_personnel_id_fkey", "team_member", "personnel", ["personnel_id"], ["id"], source_schema="org", referent_schema="org")
    op.create_foreign_key("park_org_id_fkey", "park", "organization", ["org_id"], ["id"], source_schema="org", referent_schema="org")
    op.create_foreign_key("park_item_park_id_fkey", "park_item", "park", ["park_id"], ["id"], source_schema="org", referent_schema="org")
    op.create_foreign_key("group_operator_id_fkey", "group", "personnel", ["operator_id"], ["id"], source_schema="org", referent_schema="org")
    op.create_foreign_key("group_team_id_fkey", "group", "team", ["team_id"], ["id"], source_schema="org", referent_schema="org")
    op.create_foreign_key("drone_org_id_fkey", "drone", "organization", ["org_id"], ["id"], source_schema="org", referent_schema="org")
    op.create_foreign_key("drone_park_id_fkey", "drone", "park", ["park_id"], ["id"], source_schema="org", referent_schema="org")
    op.create_foreign_key("drone_team_id_fkey", "drone", "team", ["team_id"], ["id"], source_schema="org", referent_schema="org")
    op.create_foreign_key("drone_operator_id_fkey", "drone", "personnel", ["operator_id"], ["id"], source_schema="org", referent_schema="org")
    op.create_foreign_key("drone_group_id_fkey", "drone", "group", ["group_id"], ["id"], source_schema="org", referent_schema="org")


def downgrade() -> None:
    op.drop_constraint("drone_group_id_fkey", "drone", schema="org", type_="foreignkey")
    op.drop_constraint("drone_operator_id_fkey", "drone", schema="org", type_="foreignkey")
    op.drop_constraint("drone_team_id_fkey", "drone", schema="org", type_="foreignkey")
    op.drop_constraint("drone_park_id_fkey", "drone", schema="org", type_="foreignkey")
    op.drop_constraint("drone_org_id_fkey", "drone", schema="org", type_="foreignkey")
    op.drop_constraint("group_team_id_fkey", "group", schema="org", type_="foreignkey")
    op.drop_constraint("group_operator_id_fkey", "group", schema="org", type_="foreignkey")
    op.drop_constraint("park_item_park_id_fkey", "park_item", schema="org", type_="foreignkey")
    op.drop_constraint("park_org_id_fkey", "park", schema="org", type_="foreignkey")
    op.drop_constraint("team_member_personnel_id_fkey", "team_member", schema="org", type_="foreignkey")
    op.drop_constraint("team_member_team_id_fkey", "team_member", schema="org", type_="foreignkey")
    op.drop_constraint("team_captain_id_fkey", "team", schema="org", type_="foreignkey")
    op.drop_constraint("team_org_id_fkey", "team", schema="org", type_="foreignkey")
    op.drop_constraint("personnel_org_id_fkey", "personnel", schema="org", type_="foreignkey")
    op.drop_table("drone", schema="org")
    op.drop_table("group", schema="org")
    op.drop_table("park_item", schema="org")
    op.drop_table("park", schema="org")
    op.drop_table("team_member", schema="org")
    op.drop_table("team", schema="org")
    op.drop_table("personnel", schema="org")
    op.drop_table("organization", schema="org")
