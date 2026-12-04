"""Modelo de salida con evidencia de un indicio para revisión humana."""

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Optional

from ..ports.contrato_repository import ContratoDTO
from ...domain.valueobjects.version_expediente import VersionExpediente


@dataclass
class Alerta:
    """Indicio explicable y trazable, no una conclusión jurídica."""

    tipo_regla: str
    descripcion: str
    cif: str
    importe: Decimal
    objeto: str = ""
    detalle: str = ""
    cif_valido: bool = True
    adjudicatario_nombre: str = ""
    adjudicatario_cif: str = ""
    anno: Optional[int] = None
    categoria: str = ""
    expedientes: tuple[str, ...] = ()
    urls_origen: tuple[str, ...] = ()
    contratos_contribuyentes: tuple[ContratoDTO, ...] = field(default_factory=tuple)
    base_calculo: str = ""

    @property
    def versiones_usadas(self) -> tuple[VersionExpediente, ...]:
        versiones = []
        seen = set()
        for contrato in self.contratos_contribuyentes:
            for version in getattr(contrato, "versiones", ()):
                key = version.clave_contenido()
                if key not in seen:
                    seen.add(key)
                    versiones.append(version)
        return tuple(versiones)
