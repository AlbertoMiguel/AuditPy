"""Compatibilidad para normalizadores cuya implementación vive en el dominio."""

from typing import Optional

from src.domain.valueobjects.cif import CIF


def normalize_cif(valor: Optional[str]) -> str:
    """Normaliza un CIF mediante el value object canónico del dominio."""
    return CIF.normalize(valor)
