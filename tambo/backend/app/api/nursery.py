from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_operario_or_admin
from app.core.database import get_db
from app.models.calf_record import CalfRecord
from app.models.enums import LIVE_TIPO_CRIA
from app.models.nursery_release import NurseryRelease
from app.models.user import User
from app.schemas.calf_death import AliveCalfOut
from app.schemas.nursery_release import NurseryReleaseCreate, NurseryReleaseOut

router = APIRouter(prefix="/nursery", tags=["nursery"])


def _to_out(release: NurseryRelease, calf: CalfRecord) -> NurseryReleaseOut:
    return NurseryReleaseOut(
        id=release.id,
        calf_record_id=release.calf_record_id,
        peso_kg=float(release.peso_kg),
        caravana_asignada=calf.caravana_asignada,
        tipo_cria=calf.tipo_cria,
        created_at=release.created_at,
    )


@router.get(
    "/eligible-calves",
    response_model=list[AliveCalfOut],
    description=(
        "Crías para el desplegable de 'Número de cría': vivas y que todavía no pasaron a guardería. "
        "No se filtra por quién las cargó."
    ),
    dependencies=[Depends(require_operario_or_admin)],
)
def eligible_calves(db: Session = Depends(get_db)):
    return (
        db.query(CalfRecord)
        .outerjoin(NurseryRelease, NurseryRelease.calf_record_id == CalfRecord.id)
        .filter(CalfRecord.tipo_cria.in_(LIVE_TIPO_CRIA), NurseryRelease.id.is_(None))
        .order_by(CalfRecord.fecha_nacimiento.desc(), CalfRecord.id.desc())
        .all()
    )


@router.get(
    "",
    response_model=list[NurseryReleaseOut],
    description="Listado de largadas a guardería (incluye las de crías que después murieron)",
    dependencies=[Depends(get_current_user)],
)
def list_releases(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    rows = (
        db.query(NurseryRelease, CalfRecord)
        .join(CalfRecord, CalfRecord.id == NurseryRelease.calf_record_id)
        .order_by(NurseryRelease.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    return [_to_out(release, calf) for release, calf in rows]


@router.post(
    "",
    response_model=NurseryReleaseOut,
    status_code=status.HTTP_201_CREATED,
    description="Largada de una cría viva a guardería, con su peso (una sola vez por cría)",
    dependencies=[Depends(require_operario_or_admin)],
)
def create_release(
    payload: NurseryReleaseCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
):
    calf = db.query(CalfRecord).filter(CalfRecord.id == payload.calf_record_id).first()
    if calf is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cría no encontrada")
    if calf.tipo_cria not in LIVE_TIPO_CRIA:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Solo se puede largar a guardería una cría viva"
        )
    if db.query(NurseryRelease).filter(NurseryRelease.calf_record_id == calf.id).first() is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Esa cría ya fue largada a guardería")

    release = NurseryRelease(calf_record_id=calf.id, peso_kg=payload.peso_kg, created_by=current_user.id)
    db.add(release)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Esa cría ya fue largada a guardería")
    db.refresh(release)
    return _to_out(release, calf)
