from tests.test_calf_records_api import create, put_payload


def eligible_ids(client):
    response = client.get("/serum-analyses/eligible-calves")
    assert response.status_code == 200
    return [c["id"] for c in response.json()]


def post_analysis(client, calf_id, resultado=12.5):
    return client.post("/serum-analyses", json={"calf_record_id": calf_id, "resultado": resultado})


# --- Filtro del desplegable ----------------------------------------------------

def test_eligible_only_alive_natural_without_analysis(client):
    macho_natural = create(client, "macho_vivo").json()
    hembra_natural = create(client, "hembra_viva").json()
    create(client, "macho_vivo", calostro_tipo="mejorado")  # no natural
    create(client, "hembra_viva", calostro_tipo="preparado", calostro_bolsa_numero=None)  # fórmula
    create(client, "macho_muerto")  # muerta
    create(client, "hembra_muerta")  # muerta

    assert sorted(eligible_ids(client)) == sorted([macho_natural["id"], hembra_natural["id"]])


def test_eligible_excludes_calves_that_already_have_analysis(client):
    a = create(client, "macho_vivo").json()
    b = create(client, "hembra_viva").json()
    assert post_analysis(client, a["id"]).status_code == 201
    assert eligible_ids(client) == [b["id"]]


def test_eligible_exposes_sex_and_numero_de_cria(client):
    create(client, "hembra_viva")
    item = client.get("/serum-analyses/eligible-calves").json()[0]
    assert item["tipo_cria"] == "hembra_viva"
    assert item["caravana_asignada"] == 1


# --- Alta con validación en backend --------------------------------------------

def test_create_analysis_ok(client):
    calf = create(client, "macho_vivo").json()
    response = post_analysis(client, calf["id"], 18.25)
    assert response.status_code == 201
    body = response.json()
    assert body["calf_record_id"] == calf["id"]
    assert body["resultado"] == 18.25


def test_only_one_analysis_per_calf(client):
    calf = create(client, "macho_vivo").json()
    assert post_analysis(client, calf["id"]).status_code == 201
    assert post_analysis(client, calf["id"]).status_code == 409


def test_cannot_register_for_dead_calf(client):
    calf = create(client, "macho_muerto").json()
    assert post_analysis(client, calf["id"]).status_code == 422


def test_cannot_register_for_non_natural_colostrum(client):
    calf = create(client, "macho_vivo", calostro_tipo="mejorado").json()
    assert post_analysis(client, calf["id"]).status_code == 422


def test_unknown_calf_is_404(client):
    assert post_analysis(client, 9999).status_code == 404


def test_negative_or_absurd_resultado_is_rejected(client):
    calf = create(client, "macho_vivo").json()
    assert post_analysis(client, calf["id"], -1).status_code == 422
    assert post_analysis(client, calf["id"], 100000).status_code == 422


# --- Cambio de estado: el análisis se conserva como histórico ---------------------

def test_analysis_is_kept_when_calf_dies_and_calf_leaves_dropdown(client):
    calf = create(client, "macho_vivo").json()
    post_analysis(client, calf["id"], 20)

    client.put(f"/calf-records/{calf['id']}", json=put_payload(calf, tipo_cria="macho_muerto"))

    listado = client.get("/serum-analyses").json()
    assert len(listado) == 1
    assert listado[0]["resultado"] == 20
    assert listado[0]["tipo_cria"] == "macho_muerto"
    assert eligible_ids(client) == []
