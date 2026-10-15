"""tabla nursery_releases (largada de crías a guardería)

Revision ID: 0005
Revises: 0004
Create Date: 2026-10-15

Solo agrega una tabla nueva; no toca datos existentes.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: Union[str, None] = "0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "nursery_releases",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("calf_record_id", sa.Integer(), sa.ForeignKey("calf_records.id"), nullable=False),
        sa.Column("peso_kg", sa.Numeric(6, 2), nullable=False),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_nursery_releases_calf_record_id", "nursery_releases", ["calf_record_id"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_nursery_releases_calf_record_id", table_name="nursery_releases")
    op.drop_table("nursery_releases")
