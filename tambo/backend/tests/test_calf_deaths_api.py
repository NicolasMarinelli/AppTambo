from tests.test_calf_records_api import create
from tests.test_serum_analyses_api import eligible_ids as serum_eligible_ids
from tests.test_serum_analyses_api import post_analysis


def eligible_ids(client):
    response = client.get("/calf-deaths/eligible-calves")
    assert response.status_code == 200
    return [c["id"] for c in response.json()]


def register_death(client, calf_id, causa="Neumonía", comentario=None):
    body = {"calf_record_id": calf_id, "causa_muerte": causa}
    if comentario is not None:
        body["comentario"] = comentario
    return client.post("/calf-deaths", json=body)


def get_calf(client, calf_id):
    return client.get(f"/calf-records/{calf_id}").json()


# --- Filtro del desplegable ----------------------------------------------------

def test_eligible_only_alive_calves(client):
    macho = create(client, "macho_vivo").json()
    hembra = create(client, "hembra_viva").json()
    create(client, "macho_muerto")
    create(client, "hembra_muerta")
    assert sorted(eligible_ids(client)) == sorted([macho["id"], hembra["id"]])


def test_eligible_does_not_depend_on_colostrum_type(client):
    formula = create(client, "macho_vivo", calostro_tipo="preparado", calostro_bolsa_numero=None).json()
    assert formula["id"] in eligible_ids(client)


def test_calf_leaves_dropdown_after_death(client):
    calf = create(client, "macho_vivo").json()
    assert register_death(client, calf["id"]).status_code == 201
    assert eligible_ids(client) == []


# --- Cambio de estado -------------------------------------------------------------

def test_death_changes_tipo_cria_keeping_sex_and_numbers(client):
    macho = create(client, "macho_vivo").json()
    hembra = create(client, "hembra_viva").json()

    assert register_death(client, macho["id"]).status_code == 201
    assert register_death(client, hembra["id"]).status_code == 201

    macho_after = get_calf(client, macho["id"])
    hembra_after = get_calf(client, hembra["id"])
    assert macho_after["tipo_cria"] == "macho_muerto"
    assert hembra_after["tipo_cria"] == "hembra_muerta"
    for before, after in [(macho, macho_after), (hembra, hembra_after)]:
        assert after["caravana_asignada"] == before["caravana_asignada"]
        assert after["numero_senasa"] == before["numero_senasa"]


def test_death_does_not_consume_sequences(client):
    calf = create(client, "macho_vivo").json()
    register_death(client, calf["id"])
    nxt = client.get("/calf-records/next-numbering", params={"tipo_cria": "macho_vivo"}).json()
    assert nxt == {"caravana_asignada": 2, "numero_senasa": 2}


def test_death_is_traced_in_calf_audit(client):
    calf = create(client, "macho_vivo").json()
    register_death(client, calf["id"])
    audit = client.get(f"/calf-records/{calf['id']}/audit").json()
    assert len(audit) == 1
    assert audit[0]["previous_state"]["tipo_cria"] == "macho_vivo"


def test_death_record_stores_cause_and_optional_comment(client):
    calf = create(client, "macho_vivo").json()
    body = register_death(client, calf["id"], causa="  Diarrea  ", comentario="Se encontró a la mañana").json()
    assert body["causa_muerte"] == "Diarrea"
    assert body["comentario"] == "Se encontró a la mañana"
    assert body["caravana_asignada"] == calf["caravana_asignada"]
    assert body["tipo_cria"] == "macho_muerto"

    other = create(client, "hembra_viva").json()
    assert register_death(client, other["id"]).json()["comentario"] is None


def test_list_deaths(client):
    calf = create(client, "macho_vivo").json()
    register_death(client, calf["id"])
    listado = client.get("/calf-deaths").json()
    assert len(listado) == 1
    assert listado[0]["calf_record_id"] == calf["id"]


# --- Validaciones en backend --------------------------------------------------------

def test_cannot_register_death_of_already_dead_calf(client):
    calf = create(client, "hembra_muerta").json()
    assert register_death(client, calf["id"]).status_code == 422


def test_death_can_only_be_registered_once(client):
    calf = create(client, "macho_vivo").json()
    assert register_death(client, calf["id"]).status_code == 201
    # Ya no está viva: se rechaza antes de llegar al UNIQUE.
    assert register_death(client, calf["id"]).status_code == 422


def test_unknown_calf_is_404(client):
    assert register_death(client, 9999).status_code == 404


def test_cause_is_required(client):
    calf = create(client, "macho_vivo").json()
    assert register_death(client, calf["id"], causa="").status_code == 422
    assert register_death(client, calf["id"], causa="   ").status_code == 422
    assert get_calf(client, calf["id"])["tipo_cria"] == "macho_vivo"


# --- Interacción con el análisis de suero ---------------------------------------------

def test_serum_analysis_is_kept_and_calf_not_eligible_for_serum_after_death(client):
    calf = create(client, "macho_vivo").json()
    assert post_analysis(client, calf["id"], 15).status_code == 201
    register_death(client, calf["id"])

    assert len(client.get("/serum-analyses").json()) == 1
    assert serum_eligible_ids(client) == []
