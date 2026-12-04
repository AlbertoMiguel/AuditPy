"""Modelo de dominio del contrato como observación para análisis de riesgos."""

from dataclasses import dataclass, field
from decimal import Decimal

from ..valueobjects.version_expediente import VersionExpediente


@dataclass
class Contrato:
    """Observación contractual con los datos que consumen las reglas de dominio.

    Se conservan datos ausentes o no válidos para que las reglas puedan informar
    cuándo un indicador no es evaluable, en vez de descartar el registro.
    """

    id: str
    expediente: str = ""
    lote: str = ""
    proveedor_cif: str = ""
    adjudicatario_cif: str = ""
    adjudicatario_nombre: str = ""
    cif_valido: bool = False
    organo_cif: str = ""
    organo_cif_valido: bool = True
    importe_adjudicado_reportado: Decimal | None = None
    importe_adjudicado_neto: Decimal | None = None
    valor_estimado: Decimal | None = None
    fecha_adjudicacion: str = ""
    fecha_actualizacion: str = ""
    objeto: str = ""
    codigos_cpv: tuple[str, ...] = ()
    categoria_contrato: str = "desconocido"
    es_contrato_menor: bool = False
    codigo_procedimiento: str = ""
    codigo_procedimiento_original: str = ""
    etiqueta_procedimiento: str = ""
    estado_procedimiento: str = "no_informado"
    estado_adjudicacion: str = ""
    numero_licitadores: int | None = None
    moneda: str = "EUR"
    url_origen: str = ""
    versiones: tuple[VersionExpediente, ...] = field(default_factory=tuple)
    fecha_formalizacion: str = ""
    fecha_inicio_ejecucion: str = ""
    fecha_fin_ejecucion: str = ""
    fecha_inicio_periodo_planificado: str = ""
    fecha_fin_periodo_planificado: str = ""
    numero_nodos_extension: int = 0

    def __post_init__(self) -> None:
        self.importe_adjudicado_reportado = _decimal_or_none(
            self.importe_adjudicado_reportado
        )
        self.importe_adjudicado_neto = _decimal_or_none(self.importe_adjudicado_neto)
        self.valor_estimado = _decimal_or_none(self.valor_estimado)
        self.codigos_cpv = tuple(self.codigos_cpv)
        self.versiones = tuple(self.versiones)

    @property
    def importe_para_revision(self) -> Decimal | None:
        if self.valor_estimado is not None:
            return self.valor_estimado
        if self.importe_adjudicado_neto is not None:
            return self.importe_adjudicado_neto
        return self.importe_adjudicado_reportado

    @property
    def base_importe_para_revision(self) -> str:
        if self.valor_estimado is not None:
            return "valor estimado (base IVA según campo de origen)"
        if self.importe_adjudicado_neto is not None:
            return "importe adjudicado neto reportado"
        return "importe adjudicado reportado (base IVA no verificada)"


def _decimal_or_none(value: Decimal | int | float | None) -> Decimal | None:
    if value is None or isinstance(value, Decimal):
        return value
    return Decimal(str(value))
