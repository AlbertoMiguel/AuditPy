"""Clasificación técnica según la lista CODICE 2.07 de sindicación.

La etiqueta refleja la lista de códigos publicada, no su elegibilidad jurídica.
"""

from typing import Optional

PROCEDURE_CODE_LABELS = {
    "1": "abierto",
    "2": "restringido",
    "3": "negociado_sin_publicidad",
    "4": "negociado_con_publicidad",
    "5": "dialogo_competitivo",
    "6": "contrato_menor",
    "7": "derivado_acuerdo_marco",
    "8": "concurso_proyectos",
    "9": "abierto_simplificado",
    "10": "asociacion_innovacion",
    "11": "derivado_asociacion_innovacion",
    "12": "sistema_dinamico_adquisicion",
    "13": "licitacion_con_negociacion",
    "100": "normas_internas",
    "999": "otros",
}


def clasificar_codigo_procedimiento(
    codigo: Optional[str],
) -> tuple[str, Optional[str]]:
    """Devuelve estado y etiqueta CODICE, sin inferir códigos ausentes/desconocidos."""
    normalized = (codigo or "").strip()
    if not normalized:
        return "no_informado", None
    label = PROCEDURE_CODE_LABELS.get(normalized)
    if label is None:
        return "no_reconocido", None
    return "reconocido", label
