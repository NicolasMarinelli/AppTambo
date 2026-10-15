from datetime import date, datetime

from pydantic import BaseModel, Field, field_validator

from app.models.enums import TipoCria

CAUSA_MAX_LENGTH = 255
COMENTARIO_MAX_LENGTH = 2000


class CalfDeathCreate(BaseModel):
    calf_record_id: int = Field(..., description="Cría (viva) que murió")
    causa_muerte: str = Field(..., max_length=CAUSA_MAX_LENGTH, description="Causa de muerte (texto libre)")
    comentario: str | None = Field(
        None, max_length=COMENTARIO_MAX_LENGTH, description="Comentario adicional, opcional"
    )

    @field_validator("causa_muerte")
    @classmethod
    def causa_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("La causa de muerte es obligatoria")
        return value

    @field_validator("comentario")
    @classmethod
    def comentario_blank_to_none(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None


class CalfDeathOut(BaseModel):
    id: int
    calf_record_id: int
    causa_muerte: str
    comentario: str | None
    caravana_asignada: int | None
    tipo_cria: TipoCria
    created_at: datetime


class AliveCalfOut(BaseModel):
    id: int
    caravana_asignada: int | None
    tipo_cria: TipoCria
    fecha_nacimiento: date

    model_config = {"from_attributes": True}
