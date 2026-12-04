"""Especificaciones y reglas de validación del dominio."""
from .reglas_fraccionamiento import (
    ReglaLimite,
    ReglaFraccionamientoTemporal,
    ReglaAnualNatural,
    ResultadoAcumulacionAnual,
    UmbralConfig,
)

__all__ = [
    "ReglaLimite",
    "ReglaFraccionamientoTemporal",
    "ReglaAnualNatural",
    "ResultadoAcumulacionAnual",
    "UmbralConfig",
]
