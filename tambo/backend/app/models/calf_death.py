from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class CalfDeath(Base):
    """Información de la muerte de una cría que estaba viva. El cambio de
    estado (tipo_cria vivo -> muerto) vive en calf_records; acá solo el detalle."""

    __tablename__ = "calf_deaths"

    id: Mapped[int] = mapped_column(primary_key=True)
    calf_record_id: Mapped[int] = mapped_column(
        ForeignKey("calf_records.id"), unique=True, index=True, nullable=False
    )
    causa_muerte: Mapped[str] = mapped_column(String(255), nullable=False)
    comentario: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
