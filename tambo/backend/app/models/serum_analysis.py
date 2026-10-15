from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Numeric, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class SerumAnalysis(Base):
    """Análisis de suero de una cría. Una sola por cría (UNIQUE); si la cría
    muere después el análisis se conserva como histórico."""

    __tablename__ = "serum_analyses"

    id: Mapped[int] = mapped_column(primary_key=True)
    calf_record_id: Mapped[int] = mapped_column(
        ForeignKey("calf_records.id"), unique=True, index=True, nullable=False
    )
    resultado: Mapped[float] = mapped_column(Numeric(7, 2), nullable=False)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
