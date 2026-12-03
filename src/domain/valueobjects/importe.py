"""Objeto de Valor Importe (cantidad monetaria)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Importe:
    """Representa un importe monetario en euros."""

    valor_eur: float

    def __post_init__(self):
        if self.valor_eur < 0:
            raise ValueError(f"Importe negativo no válido: {self.valor_eur}")
        # Redondear a 2 decimales
        object.__setattr__(self, 'valor_eur', round(self.valor_eur, 2))

    @property
    def valor(self) -> float:
        return self.valor_eur

    def __str__(self) -> str:
        return f"{self.valor_eur:,.2f} €"

    def __hash__(self):
        return hash(self.valor_eur)

    def __eq__(self, other):
        if not isinstance(other, Importe):
            return False
        return abs(self.valor_eur - other.valor_eur) < 0.01
