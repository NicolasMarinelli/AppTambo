from app.models.enums import SequenceName, TipoCria
from app.services.sequences import (
    assign_numbering_for_tipo_cria,
    next_sequence_value,
    numbering_impact_of_change,
    peek_sequence_value,
    set_sequence_watermark,
)


def test_next_sequence_value_increments(db_session):
    assert next_sequence_value(db_session, SequenceName.caravana_macho) == 1
    assert next_sequence_value(db_session, SequenceName.caravana_macho) == 2
    assert next_sequence_value(db_session, SequenceName.caravana_macho) == 3


def test_sequences_are_independent(db_session):
    assert next_sequence_value(db_session, SequenceName.caravana_macho) == 1
    assert next_sequence_value(db_session, SequenceName.caravana_hembra) == 1
    assert next_sequence_value(db_session, SequenceName.caravana_macho) == 2


def test_macho_vivo_gets_caravana_macho_and_senasa(db_session):
    caravana, senasa = assign_numbering_for_tipo_cria(db_session, TipoCria.macho_vivo)
    assert caravana == 1
    assert senasa == 1


def test_hembra_viva_gets_caravana_hembra_and_senasa(db_session):
    caravana, senasa = assign_numbering_for_tipo_cria(db_session, TipoCria.hembra_viva)
    assert caravana == 1
    assert senasa == 1


def test_macho_muerto_also_gets_caravana_macho_and_senasa(db_session):
    caravana, senasa = assign_numbering_for_tipo_cria(db_session, TipoCria.macho_muerto)
    assert caravana == 1
    assert senasa == 1


def test_hembra_muerta_also_gets_caravana_hembra_and_senasa(db_session):
    caravana, senasa = assign_numbering_for_tipo_cria(db_session, TipoCria.hembra_muerta)
    assert caravana == 1
    assert senasa == 1


def test_senasa_sequence_shared_across_sexes(db_session):
    _, senasa_1 = assign_numbering_for_tipo_cria(db_session, TipoCria.macho_vivo)
    _, senasa_2 = assign_numbering_for_tipo_cria(db_session, TipoCria.hembra_viva)
    assert senasa_1 == 1
    assert senasa_2 == 2


def test_caravana_sequences_do_not_collide_across_sexes(db_session):
    caravana_macho, _ = assign_numbering_for_tipo_cria(db_session, TipoCria.macho_vivo)
    caravana_hembra, _ = assign_numbering_for_tipo_cria(db_session, TipoCria.hembra_viva)
    caravana_macho_2, _ = assign_numbering_for_tipo_cria(db_session, TipoCria.macho_vivo)
    assert caravana_macho == 1
    assert caravana_hembra == 1
    assert caravana_macho_2 == 2


def test_numbering_impact_no_change_when_tipo_cria_same():
    caravana_changes, senasa_changes = numbering_impact_of_change(TipoCria.macho_vivo, TipoCria.macho_vivo)
    assert not caravana_changes
    assert not senasa_changes


def test_numbering_impact_live_to_dead_keeps_numbers():
    # Una cría que muere conserva caravana y SENASA: solo cambia el tipo.
    caravana_changes, senasa_changes = numbering_impact_of_change(TipoCria.macho_vivo, TipoCria.macho_muerto)
    assert not caravana_changes
    assert not senasa_changes


def test_numbering_impact_dead_to_live_keeps_numbers():
    caravana_changes, senasa_changes = numbering_impact_of_change(TipoCria.hembra_muerta, TipoCria.hembra_viva)
    assert not caravana_changes
    assert not senasa_changes


def test_numbering_impact_sex_change_between_live_changes_caravana_not_senasa():
    caravana_changes, senasa_changes = numbering_impact_of_change(TipoCria.macho_vivo, TipoCria.hembra_viva)
    assert caravana_changes
    assert not senasa_changes


def test_numbering_impact_both_dead_different_sex_changes_caravana():
    caravana_changes, senasa_changes = numbering_impact_of_change(TipoCria.macho_muerto, TipoCria.hembra_muerta)
    assert caravana_changes
    assert not senasa_changes


def test_peek_sequence_value_does_not_increment(db_session):
    # Llamarlo varias veces seguidas tiene que devolver siempre lo mismo —
    # a diferencia de next_sequence_value, no consume el contador.
    assert peek_sequence_value(db_session, SequenceName.caravana_macho) == 1
    assert peek_sequence_value(db_session, SequenceName.caravana_macho) == 1

    next_sequence_value(db_session, SequenceName.caravana_macho)
    assert peek_sequence_value(db_session, SequenceName.caravana_macho) == 2


def test_set_sequence_watermark_raises_future_values(db_session):
    set_sequence_watermark(db_session, SequenceName.caravana_macho, 10)
    assert next_sequence_value(db_session, SequenceName.caravana_macho) == 11


def test_set_sequence_watermark_ignores_lower_values(db_session):
    next_sequence_value(db_session, SequenceName.caravana_macho)  # ultimo_valor = 1
    next_sequence_value(db_session, SequenceName.caravana_macho)  # ultimo_valor = 2

    set_sequence_watermark(db_session, SequenceName.caravana_macho, 1)  # menor al actual: no-op

    assert next_sequence_value(db_session, SequenceName.caravana_macho) == 3


def test_set_sequence_watermark_does_not_affect_other_sequences(db_session):
    set_sequence_watermark(db_session, SequenceName.caravana_macho, 50)
    assert next_sequence_value(db_session, SequenceName.caravana_hembra) == 1
