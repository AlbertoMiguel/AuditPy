"""Objeto de Valor Fecha."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Fecha:
    """Representa una fecha del contrato."""

    valor: datetime

    def __post_init__(self):
        if self.valor is None:
            raise ValueError("Fecha no puede ser None")

    @property
    def anno(self) -> int:
        return self.valor.year

    @property
    def fecha_sin_hora(self) -> datetime:
        return self.valor.replace(hour=0, minute=0, second=0, microsecond=0)

    def dias_entre(self, otra: 'Fecha') -> int:
        """Calcula los días entre esta fecha y otra."""
        delta = abs((self.valor.date() - otra.valor.date()).days)
        return delta

    def __hash__(self):
        return hash(self.valor.date())

    def __eq__(self, other):
        if not isinstance(other, Fecha):
            return False
        return self.valor.date() == other.valor.date()
