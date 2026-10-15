import enum


class UserRole(str, enum.Enum):
    admin = "admin"
    operario = "operario"
    laboratorio = "laboratorio"


class TipoCria(str, enum.Enum):
    macho_vivo = "macho_vivo"
    macho_muerto = "macho_muerto"
    hembra_viva = "hembra_viva"
    hembra_muerta = "hembra_muerta"


class CalostroTipo(str, enum.Enum):
    natural = "natural"
    mejorado = "mejorado"
    preparado = "preparado"


class SequenceName(str, enum.Enum):
    caravana_macho = "caravana_macho"
    caravana_hembra = "caravana_hembra"
    senasa = "senasa"


LIVE_TIPO_CRIA = {TipoCria.macho_vivo, TipoCria.hembra_viva}
DEAD_TIPO_CRIA = {TipoCria.macho_muerto, TipoCria.hembra_muerta}

# Estado al que pasa una cría viva cuando muere (mismo sexo).
DEAD_TIPO_CRIA_OF_LIVE = {
    TipoCria.macho_vivo: TipoCria.macho_muerto,
    TipoCria.hembra_viva: TipoCria.hembra_muerta,
}

# Toda cría (viva o muerta) recibe caravana y SENASA: la caravana sale de la
# secuencia de su sexo, el SENASA de una única secuencia compartida. Una cría
# que muere conserva sus números (solo cambia el tipo_cria).
TIPO_CRIA_TO_CARAVANA_SEQUENCE = {
    TipoCria.macho_vivo: SequenceName.caravana_macho,
    TipoCria.macho_muerto: SequenceName.caravana_macho,
    TipoCria.hembra_viva: SequenceName.caravana_hembra,
    TipoCria.hembra_muerta: SequenceName.caravana_hembra,
}

# Tipos de cría de cada sexo: la unicidad de la caravana es por sexo.
TIPOS_CRIA_POR_SEXO = {
    "macho": (TipoCria.macho_vivo, TipoCria.macho_muerto),
    "hembra": (TipoCria.hembra_viva, TipoCria.hembra_muerta),
}


def tipos_cria_del_mismo_sexo(tipo_cria: TipoCria) -> tuple[TipoCria, ...]:
    return next(tipos for tipos in TIPOS_CRIA_POR_SEXO.values() if tipo_cria in tipos)
