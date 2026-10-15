from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_operario_or_admin
from app.core.database import get_db
from app.models.calf_record import CalfRecord
from app.models.enums import LIVE_TIPO_CRIA, CalostroTipo
from app.models.serum_analysis import SerumAnalysis
from app.models.user import User
from app.schemas.serum_analysis import EligibleCalfOut, SerumAnalysisCreate, SerumAnalysisOut

router = APIRouter(prefix="/serum-analyses", tags=["serum-analyses"])


def _to_out(analysis: SerumAnalysis, calf: CalfRecord) -> SerumAnalysisOut:
    return SerumAnalysisOut(
        id=analysis.id,
        calf_record_id=analysis.calf_record_id,
        resultado=float(analysis.resultado),
        caravana_asignada=calf.caravana_asignada,
        tipo_cria=calf.tipo_cria,
        created_at=analysis.created_at,
    )


@router.get(
    "/eligible-calves",
    response_model=list[EligibleCalfOut],
    description=(
        "Crías para el desplegable de 'Número de cría': vivas, con calostro natural y sin análisis "
        "de suero. No se filtra por quién las cargó (un operario puede analizar crías de otro)."
    ),
    dependencies=[Depends(require_operario_or_admin)],
)
def eligible_calves(db: Session = Depends(get_db)):
    return (
        db.query(CalfRecord)
        .outerjoin(SerumAnalysis, SerumAnalysis.calf_record_id == CalfRecord.id)
        .filter(
            CalfRecord.tipo_cria.in_(LIVE_TIPO_CRIA),
            CalfRecord.calostro_tipo == CalostroTipo.natural,
            SerumAnalysis.id.is_(None),
        )
        .order_by(CalfRecord.fecha_nacimiento.desc(), CalfRecord.id.desc())
        .all()
    )


@router.get(
    "",
    response_model=list[SerumAnalysisOut],
    description="Listado de análisis de suero (incluye los de crías que después murieron)",
    dependencies=[Depends(get_current_user)],
)
def list_serum_analyses(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    rows = (
        db.query(SerumAnalysis, CalfRecord)
        .join(CalfRecord, CalfRecord.id == SerumAnalysis.calf_record_id)
        .order_by(SerumAnalysis.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    return [_to_out(analysis, calf) for analysis, calf in rows]


@router.post(
    "",
    response_model=SerumAnalysisOut,
    status_code=status.HTTP_201_CREATED,
    description="Registra el análisis de suero de una cría viva con calostro natural (uno por cría)",
    dependencies=[Depends(require_operario_or_admin)],
)
def create_serum_analysis(
    payload: SerumAnalysisCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
):
    calf = db.query(CalfRecord).filter(CalfRecord.id == payload.calf_record_id).first()
    if calf is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cría no encontrada")
    if calf.tipo_cria not in LIVE_TIPO_CRIA:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Solo se puede analizar el suero de crías vivas"
        )
    if calf.calostro_tipo != CalostroTipo.natural:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Solo las crías con calostro natural tienen análisis de suero",
        )
    if db.query(SerumAnalysis).filter(SerumAnalysis.calf_record_id == calf.id).first() is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Esa cría ya tiene un análisis de suero")

    analysis = SerumAnalysis(calf_record_id=calf.id, resultado=payload.resultado, created_by=current_user.id)
    db.add(analysis)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Esa cría ya tiene un análisis de suero")
    db.refresh(analysis)
    return _to_out(analysis, calf)
