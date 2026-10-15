from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.calf_records import _record_to_audit_dict
from app.api.deps import get_current_user, require_operario_or_admin
from app.core.database import get_db
from app.models.calf_death import CalfDeath
from app.models.calf_record import CalfRecord
from app.models.calf_record_audit import CalfRecordAudit
from app.models.enums import DEAD_TIPO_CRIA_OF_LIVE, LIVE_TIPO_CRIA
from app.models.user import User
from app.schemas.calf_death import AliveCalfOut, CalfDeathCreate, CalfDeathOut

router = APIRouter(prefix="/calf-deaths", tags=["calf-deaths"])


def _to_out(death: CalfDeath, calf: CalfRecord) -> CalfDeathOut:
    return CalfDeathOut(
        id=death.id,
        calf_record_id=death.calf_record_id,
        causa_muerte=death.causa_muerte,
        comentario=death.comentario,
        caravana_asignada=calf.caravana_asignada,
        tipo_cria=calf.tipo_cria,
        created_at=death.created_at,
    )


@router.get(
    "/eligible-calves",
    response_model=list[AliveCalfOut],
    description=(
        "Crías para el desplegable de 'Número de cría': vivas y sin muerte registrada. No se filtra "
        "por quién las cargó."
    ),
    dependencies=[Depends(require_operario_or_admin)],
)
def eligible_calves(db: Session = Depends(get_db)):
    return (
        db.query(CalfRecord)
        .outerjoin(CalfDeath, CalfDeath.calf_record_id == CalfRecord.id)
        .filter(CalfRecord.tipo_cria.in_(LIVE_TIPO_CRIA), CalfDeath.id.is_(None))
        .order_by(CalfRecord.fecha_nacimiento.desc(), CalfRecord.id.desc())
        .all()
    )


@router.get(
    "",
    response_model=list[CalfDeathOut],
    description="Listado de muertes registradas",
    dependencies=[Depends(get_current_user)],
)
def list_deaths(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    rows = (
        db.query(CalfDeath, CalfRecord)
        .join(CalfRecord, CalfRecord.id == CalfDeath.calf_record_id)
        .order_by(CalfDeath.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    return [_to_out(death, calf) for death, calf in rows]


@router.post(
    "",
    response_model=CalfDeathOut,
    status_code=status.HTTP_201_CREATED,
    description=(
        "Registra la muerte de una cría viva: pasa de 'vivo' a 'muerto' (mismo sexo) y guarda la "
        "causa y el comentario. No toca la caravana ni el SENASA. Queda trazado en la auditoría del ternero."
    ),
    dependencies=[Depends(require_operario_or_admin)],
)
def register_death(
    payload: CalfDeathCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
):
    calf = db.query(CalfRecord).filter(CalfRecord.id == payload.calf_record_id).first()
    if calf is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cría no encontrada")
    if calf.tipo_cria not in LIVE_TIPO_CRIA:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Solo se puede registrar la muerte de una cría viva"
        )
    if db.query(CalfDeath).filter(CalfDeath.calf_record_id == calf.id).first() is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Esa cría ya tiene una muerte registrada")

    # Todo en una sola transacción: el cambio de estado y el detalle se guardan juntos o ninguno.
    db.add(CalfRecordAudit(calf_record_id=calf.id, previous_state=_record_to_audit_dict(calf), edited_by=current_user.id))
    calf.tipo_cria = DEAD_TIPO_CRIA_OF_LIVE[calf.tipo_cria]
    death = CalfDeath(
        calf_record_id=calf.id,
        causa_muerte=payload.causa_muerte,
        comentario=payload.comentario,
        created_by=current_user.id,
    )
    db.add(death)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Esa cría ya tiene una muerte registrada")
    db.refresh(death)
    db.refresh(calf)
    return _to_out(death, calf)
