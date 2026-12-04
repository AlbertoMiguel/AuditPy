"""Puerto de aplicación para ejecutar una importación anual de PLACSP."""

from typing import Protocol

from .contrato_repository import ContratoRepository


class ResultadoPipelinePlacsp(Protocol):
    repositorio: ContratoRepository
    errores: list[str]


class PlacspPipelinePort(Protocol):
    def ejecutar(
        self,
        year: int,
        config_path: str,
    ) -> ResultadoPipelinePlacsp:
        """Descarga, procesa y devuelve los contratos y errores del periodo."""
        ...
