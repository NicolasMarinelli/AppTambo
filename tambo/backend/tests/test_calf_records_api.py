from datetime import date, time

from app.models.calf_record import CalfRecord
from app.models.enums import CalostroTipo, TipoCria


def payload(tipo_cria="macho_vivo", **overrides):
    base = dict(
        fecha_nacimiento="2026-07-01",
        hora_parto="08:30:00",
        madre_caravana="123",
        parto_asistido=False,
        mellizo=False,
        peso_nacimiento_kg=35,
        tipo_cria=tipo_cria,
        calostro_tipo="natural",
        calostro_brix=22,
        calostro_cantidad_litros=4,
        calostro_bolsa_numero="B-1",
    )
    base.update(overrides)
    return base


def create(client, tipo_cria="macho_vivo", **overrides):
    return client.post("/calf-records", json=payload(tipo_cria, **overrides))


def next_numbering(client, tipo_cria):
    response = client.get("/calf-records/next-numbering", params={"tipo_cria": tipo_cria})
    assert response.status_code == 200
    return response.json()


# --- Numeración consecutiva ------------------------------------------------

def test_macho_and_hembra_sequences_are_independent_and_senasa_is_shared(client):
    assert next_numbering(client, "macho_vivo") == {"caravana_asignada": 1, "numero_senasa": 1}
    assert next_numbering(client, "hembra_viva") == {"caravana_asignada": 1, "numero_senasa": 1}

    macho = create(client, "macho_vivo").json()
    assert (macho["caravana_asignada"], macho["numero_senasa"]) == (1, 1)

    # Siguiente macho: 2. Hembra: sigue en 1 (otra secuencia). SENASA: 2 (compartido).
    assert next_numbering(client, "macho_vivo") == {"caravana_asignada": 2, "numero_senasa": 2}
    assert next_numbering(client, "hembra_viva") == {"caravana_asignada": 1, "numero_senasa": 2}

    hembra = create(client, "hembra_viva").json()
    assert (hembra["caravana_asignada"], hembra["numero_senasa"]) == (1, 2)


def test_dead_calves_also_get_caravana_and_senasa(client):
    macho_muerto = create(client, "macho_muerto").json()
    hembra_muerta = create(client, "hembra_muerta").json()
    assert (macho_muerto["caravana_asignada"], macho_muerto["numero_senasa"]) == (1, 1)
    assert (hembra_muerta["caravana_asignada"], hembra_muerta["numero_senasa"]) == (1, 2)


def test_dead_and_live_of_same_sex_share_the_caravana_sequence(client):
    create(client, "macho_vivo")
    muerto = create(client, "macho_muerto").json()
    assert muerto["caravana_asignada"] == 2


def test_next_numbering_for_dead_types_is_not_null(client):
    assert next_numbering(client, "hembra_muerta") == {"caravana_asignada": 1, "numero_senasa": 1}


# --- Edición manual: la propuesta sigue desde el mayor número usado ---------

def test_manual_caravana_raises_next_suggestion(client):
    response = create(client, "macho_vivo", caravana_asignada=10)
    assert response.status_code == 201
    assert next_numbering(client, "macho_vivo")["caravana_asignada"] == 11
    # La otra secuencia no se mueve.
    assert next_numbering(client, "hembra_viva")["caravana_asignada"] == 1


def test_manual_lower_number_does_not_lower_next_suggestion(client):
    create(client, "macho_vivo", caravana_asignada=10)
    create(client, "macho_vivo", caravana_asignada=5)
    assert next_numbering(client, "macho_vivo")["caravana_asignada"] == 11


def test_manual_senasa_new_range_continues_from_last_used(client):
    create(client, "macho_vivo", numero_senasa=5000)
    assert next_numbering(client, "hembra_viva")["numero_senasa"] == 5001


# --- Unicidad ----------------------------------------------------------------

def test_duplicate_caravana_in_same_sex_is_rejected(client):
    create(client, "macho_vivo", caravana_asignada=7)
    response = create(client, "macho_vivo", caravana_asignada=7)
    assert response.status_code == 409
    assert "caravana 7" in response.json()["detail"]


def test_duplicate_caravana_between_live_and_dead_of_same_sex_is_rejected(client):
    create(client, "macho_vivo", caravana_asignada=7)
    response = create(client, "macho_muerto", caravana_asignada=7)
    assert response.status_code == 409


def test_same_caravana_in_macho_and_hembra_is_allowed(client):
    assert create(client, "macho_vivo", caravana_asignada=7).status_code == 201
    assert create(client, "hembra_viva", caravana_asignada=7).status_code == 201


def test_duplicate_senasa_is_rejected_even_across_sexes(client):
    create(client, "macho_vivo", numero_senasa=9)
    response = create(client, "hembra_viva", numero_senasa=9)
    assert response.status_code == 409
    assert "SENASA 9" in response.json()["detail"]


def test_database_enforces_uniqueness_even_if_api_check_is_bypassed(api_session_factory):
    import pytest
    from sqlalchemy.exc import IntegrityError

    def row(tipo, caravana, senasa):
        return CalfRecord(
            fecha_nacimiento=date(2026, 7, 1),
            hora_parto=time(8, 0),
            peso_nacimiento_kg=30,
            tipo_cria=tipo,
            calostro_tipo=CalostroTipo.preparado,
            calostro_brix=20,
            calostro_cantidad_litros=3,
            created_by=1,
            caravana_asignada=caravana,
            numero_senasa=senasa,
        )

    with api_session_factory() as db:
        db.add(row(TipoCria.macho_vivo, 1, 1))
        db.add(row(TipoCria.hembra_viva, 1, 2))  # misma caravana, otro sexo: OK
        db.add(row(TipoCria.macho_muerto, None, None))  # NULL no choca
        db.add(row(TipoCria.hembra_muerta, None, None))
        db.commit()

        db.add(row(TipoCria.macho_muerto, 1, 3))  # caravana repetida en macho
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()

        db.add(row(TipoCria.hembra_viva, 5, 1))  # SENASA repetido
        with pytest.raises(IntegrityError):
            db.commit()


def test_failed_create_does_not_consume_the_sequence(client):
    create(client, "macho_vivo", caravana_asignada=7)
    create(client, "macho_vivo", caravana_asignada=7)  # 409
    assert next_numbering(client, "macho_vivo")["caravana_asignada"] == 8


# --- Edición / cambios de estado ---------------------------------------------

def put_payload(record, **overrides):
    body = payload(
        record["tipo_cria"],
        caravana_asignada=record["caravana_asignada"],
        numero_senasa=record["numero_senasa"],
    )
    body.update(overrides)
    return body


def test_live_to_dead_keeps_numbers_without_warning(client):
    record = create(client, "macho_vivo").json()
    response = client.put(f"/calf-records/{record['id']}", json=put_payload(record, tipo_cria="macho_muerto"))
    assert response.status_code == 200
    body = response.json()
    assert body["tipo_cria"] == "macho_muerto"
    assert (body["caravana_asignada"], body["numero_senasa"]) == (1, 1)


def test_sex_change_requires_confirmation_and_moves_to_other_sequence(client):
    record = create(client, "macho_vivo").json()
    url = f"/calf-records/{record['id']}"

    sin_confirmar = client.put(url, json=put_payload(record, tipo_cria="hembra_viva"))
    assert sin_confirmar.status_code == 409
    assert sin_confirmar.json()["detail"]["would_gain_new_numbers"] is True
    assert sin_confirmar.json()["detail"]["would_lose_caravana"] is None

    confirmado = client.put(url, json=put_payload(record, tipo_cria="hembra_viva", confirm_numbering_change=True))
    assert confirmado.status_code == 200
    body = confirmado.json()
    assert body["caravana_asignada"] == 1  # primera de la secuencia hembra
    assert body["numero_senasa"] == record["numero_senasa"]  # SENASA no cambia


def test_editing_a_record_does_not_conflict_with_itself(client):
    record = create(client, "macho_vivo").json()
    response = client.put(f"/calf-records/{record['id']}", json=put_payload(record, mellizo=True))
    assert response.status_code == 200


def test_editing_to_a_number_used_by_another_record_is_rejected(client):
    create(client, "macho_vivo")  # caravana 1
    segundo = create(client, "macho_vivo").json()  # caravana 2
    response = client.put(f"/calf-records/{segundo['id']}", json=put_payload(segundo, caravana_asignada=1))
    assert response.status_code == 409


def test_legacy_dead_record_without_numbers_gets_them_on_edit(client, api_session_factory):
    with api_session_factory() as db:
        legacy = CalfRecord(
            fecha_nacimiento=date(2026, 7, 1),
            hora_parto=time(8, 0),
            peso_nacimiento_kg=30,
            tipo_cria=TipoCria.macho_muerto,
            calostro_tipo=CalostroTipo.preparado,
            calostro_brix=20,
            calostro_cantidad_litros=3,
            created_by=1,
        )
        db.add(legacy)
        db.commit()
        record_id = legacy.id

    body = payload("macho_muerto", calostro_tipo="preparado", calostro_bolsa_numero=None)
    response = client.put(f"/calf-records/{record_id}", json=body)
    assert response.status_code == 200
    assert (response.json()["caravana_asignada"], response.json()["numero_senasa"]) == (1, 1)
