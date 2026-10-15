from datetime import date, datetime

from pydantic import BaseModel, Field

from app.models.enums import TipoCria

RESULTADO_MIN = 0
RESULTADO_MAX = 9999


class SerumAnalysisCreate(BaseModel):
    calf_record_id: int = Field(..., description="Cría a la que se le hizo el análisis")
    resultado: float = Field(
        ..., ge=RESULTADO_MIN, le=RESULTADO_MAX, description=f"Resultado numérico (entre {RESULTADO_MIN} y {RESULTADO_MAX})"
    )


class SerumAnalysisOut(BaseModel):
    id: int
    calf_record_id: int
    resultado: float
    caravana_asignada: int | None
    tipo_cria: TipoCria
    created_at: datetime


class EligibleCalfOut(BaseModel):
    id: int
    caravana_asignada: int | None
    tipo_cria: TipoCria
    fecha_nacimiento: date

    model_config = {"from_attributes": True}
