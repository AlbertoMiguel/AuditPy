"""Códigos de resultado de PLACSP reconocidos según TenderResultCode v2.09.

El parser no valida la lista o versión declarada en cada anuncio; otros códigos
se conservan como desconocidos y no se interpretan como adjudicación.
"""

CODIGOS_RESULTADO_ADJUDICACION = frozenset({"1", "2", "8", "9"})
CODIGOS_RESULTADO_SIN_ADJUDICACION = frozenset({"3", "4", "5", "6", "7"})
CODIGOS_RESULTADO_RECONOCIDOS = (
    CODIGOS_RESULTADO_ADJUDICACION | CODIGOS_RESULTADO_SIN_ADJUDICACION
)
