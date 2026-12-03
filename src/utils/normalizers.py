"""Funciones de normalización reutilizables para el proyecto.

Aquí centralizamos normalizadores (CIF, texto, etc.) para evitar duplicación.
"""

import re
from typing import Optional


def normalize_cif(valor: Optional[str]) -> str:
    """Normaliza un CIF: elimina separadores, espacios y pone en mayúsculas.

    Ejemplos:
    - 'A-1234567' -> 'A1234567'
    - ' a1234567 ' -> 'A1234567'
    - None -> ''
    """
    if valor is None:
        return ""
    s = re.sub(r'[^A-Za-z0-9]', '', str(valor))
    return s.upper().strip()
