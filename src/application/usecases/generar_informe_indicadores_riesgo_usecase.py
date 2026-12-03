"""Caso de uso de indicadores de riesgo separados de las alertas históricas."""

from ..ports.configuracion_port import ConfiguracionPort
from ..ports.contrato_repository import ContratoRepository
from ...domain.specifications.indicadores_riesgo import (
    EvaluadorIndicadoresRiesgo,
    IndicadorRiesgo,
)


class GenerarInformeIndicadoresRiesgoUseCase:
    """Genera indicios y estados de evaluabilidad sin alterar las reglas actuales."""

    def __init__(
        self,
        repositorio: ContratoRepository,
        configuracion: ConfiguracionPort,
    ):
        self._repositorio = repositorio
        self._configuracion = configuracion

    def ejecutar(self) -> list[IndicadorRiesgo]:
        evaluator = EvaluadorIndicadoresRiesgo(
            self._configuracion.obtener_indicadores_riesgo()
        )
        return evaluator.evaluar(self._repositorio.obtener_todos())
