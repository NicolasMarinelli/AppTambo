"""tabla serum_analyses (análisis de suero)

Revision ID: 0003
Revises: 0002
Create Date: 2026-10-15

Solo agrega una tabla nueva; no toca datos existentes.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "serum_analyses",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("calf_record_id", sa.Integer(), sa.ForeignKey("calf_records.id"), nullable=False),
        sa.Column("resultado", sa.Numeric(7, 2), nullable=False),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_serum_analyses_calf_record_id", "serum_analyses", ["calf_record_id"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_serum_analyses_calf_record_id", table_name="serum_analyses")
    op.drop_table("serum_analyses")
