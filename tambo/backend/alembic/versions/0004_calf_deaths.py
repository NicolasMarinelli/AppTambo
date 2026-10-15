"""tabla calf_deaths (detalle de la muerte de una cría)

Revision ID: 0004
Revises: 0003
Create Date: 2026-10-15

Solo agrega una tabla nueva; no toca datos existentes.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: Union[str, None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "calf_deaths",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("calf_record_id", sa.Integer(), sa.ForeignKey("calf_records.id"), nullable=False),
        sa.Column("causa_muerte", sa.String(255), nullable=False),
        sa.Column("comentario", sa.Text(), nullable=True),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_calf_deaths_calf_record_id", "calf_deaths", ["calf_record_id"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_calf_deaths_calf_record_id", table_name="calf_deaths")
    op.drop_table("calf_deaths")
