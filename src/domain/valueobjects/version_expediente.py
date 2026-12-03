"""Snapshot auditable de una versión de un expediente."""

from dataclasses import dataclass
from decimal import Decimal
from typing import Optional


@dataclass(frozen=True)
class VersionExpediente:
    expediente: str
    lote: str
    numero_version: int
    identificador_anuncio: str
    fecha_actualizacion: str
    estado_adjudicacion: str
    importe_adjudicado: Optional[Decimal]
    moneda: str
    adjudicatario_cif: str
    organo: str
    url_origen: str
    seleccionada: bool = False
    motivo_seleccion: str = ""

    def __post_init__(self):
        if self.importe_adjudicado is not None:
            object.__setattr__(
                self,
                "importe_adjudicado",
                Decimal(str(self.importe_adjudicado)),
            )

    def clave_contenido(self) -> tuple[str, ...]:
        """Identidad de un snapshot para evitar duplicarlo al releer un feed."""
        return (
            self.expediente,
            self.lote,
            self.identificador_anuncio,
            self.fecha_actualizacion,
            self.estado_adjudicacion,
            str(self.importe_adjudicado),
            self.moneda,
            self.adjudicatario_cif,
            self.organo,
            self.url_origen,
        )

    def como_dict(self) -> dict[str, str | int | bool | None]:
        return {
            "expediente": self.expediente,
            "lote": self.lote,
            "numero_version": self.numero_version,
            "identificador_anuncio": self.identificador_anuncio,
            "fecha_actualizacion": self.fecha_actualizacion,
            "estado_adjudicacion": self.estado_adjudicacion,
            "importe_adjudicado": (
                f"{self.importe_adjudicado:.2f}"
                if self.importe_adjudicado is not None
                else None
            ),
            "moneda": self.moneda,
            "adjudicatario_cif": self.adjudicatario_cif,
            "organo": self.organo,
            "url_origen": self.url_origen,
            "seleccionada": self.seleccionada,
            "motivo_seleccion": self.motivo_seleccion,
        }
