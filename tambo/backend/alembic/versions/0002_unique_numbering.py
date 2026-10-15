"""unicidad de caravana (por sexo) y numero_senasa a nivel base

Revision ID: 0002
Revises: 0001
Create Date: 2026-10-15

Solo agrega índices únicos: no modifica ni borra datos. Los NULL (registros
sin número) no chocan entre sí. Si ya hubiera duplicados cargados, el
upgrade falla sin cambiar nada — hay que resolverlos antes (ver README).
La caravana es única dentro de cada sexo (viva y muerta comparten secuencia).
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

MACHO = "tipo_cria IN ('macho_vivo', 'macho_muerto')"
HEMBRA = "tipo_cria IN ('hembra_viva', 'hembra_muerta')"


def upgrade() -> None:
    op.create_index(
        "uq_calf_records_caravana_macho",
        "calf_records",
        ["caravana_asignada"],
        unique=True,
        postgresql_where=sa.text(MACHO),
    )
    op.create_index(
        "uq_calf_records_caravana_hembra",
        "calf_records",
        ["caravana_asignada"],
        unique=True,
        postgresql_where=sa.text(HEMBRA),
    )
    op.create_index("uq_calf_records_numero_senasa", "calf_records", ["numero_senasa"], unique=True)


def downgrade() -> None:
    op.drop_index("uq_calf_records_numero_senasa", table_name="calf_records")
    op.drop_index("uq_calf_records_caravana_hembra", table_name="calf_records")
    op.drop_index("uq_calf_records_caravana_macho", table_name="calf_records")
