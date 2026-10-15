from datetime import datetime

from pydantic import BaseModel, Field

from app.models.enums import TipoCria

PESO_GUARDERIA_MAX_KG = 500


class NurseryReleaseCreate(BaseModel):
    calf_record_id: int = Field(..., description="Cría (viva) que se larga a guardería")
    peso_kg: float = Field(
        ..., gt=0, le=PESO_GUARDERIA_MAX_KG, description=f"Peso del animal en kg (mayor a 0 y hasta {PESO_GUARDERIA_MAX_KG})"
    )


class NurseryReleaseOut(BaseModel):
    id: int
    calf_record_id: int
    peso_kg: float
    caravana_asignada: int | None
    tipo_cria: TipoCria
    created_at: datetime
