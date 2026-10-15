from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_operario_or_admin
from app.core.database import get_db
from app.models.calf_record import CalfRecord
from app.models.calf_record_audit import CalfRecordAudit
from app.models.enums import TipoCria, UserRole
from app.models.user import User
from app.schemas.calf_record import (
    CalfRecordAuditOut,
    CalfRecordCreate,
    CalfRecordOut,
    CalfRecordUpdate,
    NextNumberingOut,
    NumberingWarning,
)
from app.services.sequences import (
    next_sequence_value,
    numbering_impact_of_change,
    peek_sequence_value,
    set_sequence_watermark,
)
from app.models.enums import TIPO_CRIA_TO_CARAVANA_SEQUENCE, SequenceName, tipos_cria_del_mismo_sexo

router = APIRouter(prefix="/calf-records", tags=["calf-records"])


def _validate_numbering_uniqueness(
    db: Session,
    record_id: int | None,
    tipo_cria: TipoCria,
    caravana_asignada: int | None,
    numero_senasa: int | None,
) -> None:
    """Un usuario puede editar a mano la caravana/SENASA sugeridos — esto
    valida que el valor final no choque con el de otro ternero ya cargado
    (excluyendo el propio registro cuando es una edición).

    La caravana es única dentro de cada sexo (macho/hembra, vivo o muerto
    comparten secuencia); el SENASA es único en toda la tabla."""
    if caravana_asignada is not None:
        conflict = (
            db.query(CalfRecord)
            .filter(
                CalfRecord.caravana_asignada == caravana_asignada,
                CalfRecord.tipo_cria.in_(tipos_cria_del_mismo_sexo(tipo_cria)),
                CalfRecord.id != (record_id or -1),
            )
            .first()
        )
        if conflict is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"La caravana {caravana_asignada} ya está asignada a otra cría del mismo sexo (ternero #{conflict.id})",
            )

    if numero_senasa is not None:
        conflict = (
            db.query(CalfRecord)
            .filter(CalfRecord.numero_senasa == numero_senasa, CalfRecord.id != (record_id or -1))
            .first()
        )
        if conflict is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"El número SENASA {numero_senasa} ya está asignado al ternero #{conflict.id}",
            )


def _commit_or_conflict(db: Session) -> None:
    """Red de seguridad ante dos cargas simultáneas con el mismo número: los
    índices únicos de la base lo rechazan aunque el chequeo previo haya pasado."""
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="La caravana o el número SENASA ya fue asignado a otra cría. Probá de nuevo con otro número.",
        )


def _record_to_audit_dict(record: CalfRecord) -> dict:
    return {
        "fecha_nacimiento": record.fecha_nacimiento.isoformat(),
        "hora_parto": record.hora_parto.isoformat(),
        "madre_caravana": record.madre_caravana,
        "parto_asistido": record.parto_asistido,
        "mellizo": record.mellizo,
        "peso_nacimiento_kg": float(record.peso_nacimiento_kg),
        "tipo_cria": record.tipo_cria.value,
        "caravana_asignada": record.caravana_asignada,
        "numero_senasa": record.numero_senasa,
        "calostro_tipo": record.calostro_tipo.value,
        "calostro_brix": float(record.calostro_brix),
        "calostro_cantidad_litros": float(record.calostro_cantidad_litros),
        "calostro_bolsa_numero": record.calostro_bolsa_numero,
    }


@router.post(
    "",
    response_model=CalfRecordOut,
    status_code=status.HTTP_201_CREATED,
    description="Registra el nacimiento de un ternero y asigna caravana (por sexo) y SENASA (secuencia única)",
    dependencies=[Depends(require_operario_or_admin)],
)
def create_calf_record(
    payload: CalfRecordCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
):
    caravana_sequence = TIPO_CRIA_TO_CARAVANA_SEQUENCE[payload.tipo_cria]
    caravana_asignada = payload.caravana_asignada
    numero_senasa = payload.numero_senasa

    _validate_numbering_uniqueness(db, None, payload.tipo_cria, caravana_asignada, numero_senasa)

    # El formulario prellena estos campos con una sugerencia (ver
    # /next-numbering) que el usuario puede editar. Si la dejó tal cual (o
    # la vació), se autoasigna; si la editó a mano, se respeta ese valor y se
    # sube la marca de agua de la secuencia para que la próxima sugerencia
    # continúe desde el mayor número usado.
    if caravana_asignada is not None:
        set_sequence_watermark(db, caravana_sequence, caravana_asignada)
    else:
        caravana_asignada = next_sequence_value(db, caravana_sequence)
    if numero_senasa is not None:
        set_sequence_watermark(db, SequenceName.senasa, numero_senasa)
    else:
        numero_senasa = next_sequence_value(db, SequenceName.senasa)

    record = CalfRecord(
        **payload.model_dump(exclude={"caravana_asignada", "numero_senasa"}),
        caravana_asignada=caravana_asignada,
        numero_senasa=numero_senasa,
        created_by=current_user.id,
    )
    db.add(record)
    _commit_or_conflict(db)
    db.refresh(record)
    return record


@router.get(
    "",
    response_model=list[CalfRecordOut],
    description="Listado de terneros con filtros por fecha, tipo de cría y madre, y paginación",
    dependencies=[Depends(get_current_user)],
)
def list_calf_records(
    fecha_desde: date | None = None,
    fecha_hasta: date | None = None,
    tipo_cria: TipoCria | None = None,
    madre_caravana: str | None = None,
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(CalfRecord)

    # Un operario solo ve los terneros que cargó él mismo; admin (y
    # cualquier otro rol que llegue a pegarle a este endpoint) ve todo.
    # Se aplica acá, no solo ocultando el link en el frontend, para que no
    # alcance con pegarle directo a la API para ver registros ajenos.
    if current_user.role == UserRole.operario:
        query = query.filter(CalfRecord.created_by == current_user.id)

    if fecha_desde is not None:
        query = query.filter(CalfRecord.fecha_nacimiento >= fecha_desde)
    if fecha_hasta is not None:
        query = query.filter(CalfRecord.fecha_nacimiento <= fecha_hasta)
    if tipo_cria is not None:
        query = query.filter(CalfRecord.tipo_cria == tipo_cria)
    if madre_caravana:
        query = query.filter(CalfRecord.madre_caravana.ilike(f"%{madre_caravana}%"))

    return (
        query.order_by(CalfRecord.fecha_nacimiento.desc(), CalfRecord.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )


@router.get(
    "/next-numbering",
    response_model=NextNumberingOut,
    description=(
        "Sugerencia (no reservada) de la próxima caravana (secuencia del sexo) y SENASA para un tipo de cría, para "
        "prellenar el formulario de alta. No incrementa ningún contador — la asignación real, "
        "atómica, sigue pasando al guardar."
    ),
    dependencies=[Depends(require_operario_or_admin)],
)
def next_numbering(tipo_cria: TipoCria, db: Session = Depends(get_db)):
    return NextNumberingOut(
        caravana_asignada=peek_sequence_value(db, TIPO_CRIA_TO_CARAVANA_SEQUENCE[tipo_cria]),
        numero_senasa=peek_sequence_value(db, SequenceName.senasa),
    )


@router.get(
    "/{record_id}",
    response_model=CalfRecordOut,
    description="Detalle de un registro de ternero",
    dependencies=[Depends(get_current_user)],
)
def get_calf_record(record_id: int, db: Session = Depends(get_db)):
    record = db.query(CalfRecord).filter(CalfRecord.id == record_id).first()
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Registro no encontrado")
    return record


@router.put(
    "/{record_id}",
    response_model=CalfRecordOut,
    description=(
        "Edita un registro de ternero. Si el cambio de tipo_cria cambia el sexo (y por lo tanto la "
        "secuencia de caravana), responde 409 con el detalle a menos que se envíe confirm_numbering_change=true."
    ),
    dependencies=[Depends(require_operario_or_admin)],
)
def update_calf_record(
    record_id: int,
    payload: CalfRecordUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    record = db.query(CalfRecord).filter(CalfRecord.id == record_id).first()
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Registro no encontrado")

    previous_state = _record_to_audit_dict(record)

    caravana_sequence = TIPO_CRIA_TO_CARAVANA_SEQUENCE[payload.tipo_cria]

    # Punto de partida: lo que mandó el formulario (el form siempre manda el
    # valor que tiene mostrado, lo haya tocado el usuario o no) — esto es lo
    # que habilita editar caravana/SENASA a mano.
    new_caravana = payload.caravana_asignada
    new_senasa = payload.numero_senasa

    # Vivo <-> muerto no toca la numeración (la cría conserva sus números).
    # Solo cambiar de sexo la mueve a la secuencia de caravana del otro sexo.
    if payload.tipo_cria != record.tipo_cria:
        caravana_changes, _ = numbering_impact_of_change(record.tipo_cria, payload.tipo_cria)

        if caravana_changes and not payload.confirm_numbering_change:
            warning = NumberingWarning(
                detail=(
                    "Cambiar el tipo de cría de "
                    f"'{record.tipo_cria.value}' a '{payload.tipo_cria.value}' cambia el sexo: se asignará una "
                    "nueva caravana de la secuencia del otro sexo (el número SENASA se mantiene). "
                    "Confirmá el cambio para aplicarlo (no se renumeran otros registros)."
                ),
                previous_tipo_cria=record.tipo_cria,
                new_tipo_cria=payload.tipo_cria,
                would_lose_caravana=None,
                would_lose_senasa=False,
                would_gain_new_numbers=True,
            )
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=warning.model_dump())

        if caravana_changes:
            new_caravana = next_sequence_value(db, caravana_sequence)

    # Registros viejos que quedaron sin número (p. ej. crías muertas cargadas
    # antes de que también se numeraran): se les asigna al editarlos.
    if new_caravana is None:
        new_caravana = record.caravana_asignada
    if new_caravana is None:
        new_caravana = next_sequence_value(db, caravana_sequence)
    if new_senasa is None:
        new_senasa = record.numero_senasa
    if new_senasa is None:
        new_senasa = next_sequence_value(db, SequenceName.senasa)

    _validate_numbering_uniqueness(db, record_id, payload.tipo_cria, new_caravana, new_senasa)
    set_sequence_watermark(db, caravana_sequence, new_caravana)
    set_sequence_watermark(db, SequenceName.senasa, new_senasa)

    for field, value in payload.model_dump(
        exclude={"confirm_numbering_change", "caravana_asignada", "numero_senasa"}
    ).items():
        setattr(record, field, value)
    record.caravana_asignada = new_caravana
    record.numero_senasa = new_senasa

    audit = CalfRecordAudit(calf_record_id=record.id, previous_state=previous_state, edited_by=current_user.id)
    db.add(audit)

    _commit_or_conflict(db)
    db.refresh(record)
    return record


@router.get(
    "/{record_id}/audit",
    response_model=list[CalfRecordAuditOut],
    description="Histórico de ediciones de un registro de ternero",
    dependencies=[Depends(get_current_user)],
)
def get_calf_record_audit(record_id: int, db: Session = Depends(get_db)):
    record = db.query(CalfRecord).filter(CalfRecord.id == record_id).first()
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Registro no encontrado")

    return (
        db.query(CalfRecordAudit)
        .filter(CalfRecordAudit.calf_record_id == record_id)
        .order_by(CalfRecordAudit.edited_at.desc())
        .all()
    )
