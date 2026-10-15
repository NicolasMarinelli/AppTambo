from tests.test_calf_deaths_api import register_death
from tests.test_calf_records_api import create


def eligible_ids(client):
    response = client.get("/nursery/eligible-calves")
    assert response.status_code == 200
    return [c["id"] for c in response.json()]


def release(client, calf_id, peso=85.5):
    return client.post("/nursery", json={"calf_record_id": calf_id, "peso_kg": peso})


# --- Filtro del desplegable ----------------------------------------------------

def test_eligible_only_alive_calves_not_yet_in_nursery(client):
    macho = create(client, "macho_vivo").json()
    hembra = create(client, "hembra_viva").json()
    create(client, "macho_muerto")
    create(client, "hembra_muerta")
    en_guarderia = create(client, "hembra_viva").json()
    release(client, en_guarderia["id"])

    assert sorted(eligible_ids(client)) == sorted([macho["id"], hembra["id"]])


def test_eligible_does_not_depend_on_colostrum_or_serum(client):
    formula = create(client, "macho_vivo", calostro_tipo="preparado", calostro_bolsa_numero=None).json()
    assert formula["id"] in eligible_ids(client)


def test_calf_leaves_dropdown_after_release(client):
    calf = create(client, "macho_vivo").json()
    assert release(client, calf["id"]).status_code == 201
    assert eligible_ids(client) == []


def test_calf_that_died_is_not_eligible(client):
    calf = create(client, "macho_vivo").json()
    register_death(client, calf["id"])
    assert eligible_ids(client) == []


# --- Alta con validación en backend --------------------------------------------

def test_release_stores_weight_and_calf_data(client):
    calf = create(client, "hembra_viva").json()
    response = release(client, calf["id"], 92.25)
    assert response.status_code == 201
    body = response.json()
    assert body["peso_kg"] == 92.25
    assert body["calf_record_id"] == calf["id"]
    assert body["caravana_asignada"] == calf["caravana_asignada"]
    assert body["tipo_cria"] == "hembra_viva"


def test_release_does_not_change_calf_record(client):
    calf = create(client, "macho_vivo").json()
    release(client, calf["id"])
    after = client.get(f"/calf-records/{calf['id']}").json()
    assert after["tipo_cria"] == "macho_vivo"
    assert after["caravana_asignada"] == calf["caravana_asignada"]


def test_only_one_release_per_calf(client):
    calf = create(client, "macho_vivo").json()
    assert release(client, calf["id"]).status_code == 201
    assert release(client, calf["id"]).status_code == 409


def test_cannot_release_dead_calf(client):
    calf = create(client, "hembra_muerta").json()
    assert release(client, calf["id"]).status_code == 422


def test_unknown_calf_is_404(client):
    assert release(client, 9999).status_code == 404


def test_invalid_weight_is_rejected(client):
    calf = create(client, "macho_vivo").json()
    assert release(client, calf["id"], 0).status_code == 422
    assert release(client, calf["id"], -5).status_code == 422
    assert release(client, calf["id"], 5000).status_code == 422
    assert eligible_ids(client) == [calf["id"]]


def test_list_releases(client):
    calf = create(client, "macho_vivo").json()
    release(client, calf["id"], 80)
    listado = client.get("/nursery").json()
    assert len(listado) == 1
    assert listado[0]["peso_kg"] == 80


# --- Cambio de estado: el registro de guardería se conserva ------------------------

def test_release_is_kept_if_calf_dies_later(client):
    calf = create(client, "macho_vivo").json()
    release(client, calf["id"], 90)
    assert register_death(client, calf["id"]).status_code == 201

    listado = client.get("/nursery").json()
    assert len(listado) == 1
    assert listado[0]["tipo_cria"] == "macho_muerto"
