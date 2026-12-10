"""Modelo de transporte compartido por parsers, casos de uso y repositorios."""

from dataclasses import dataclass, field
from decimal import Decimal
from typing import List, Optional

from ...domain.valueobjects.version_expediente import VersionExpediente


@dataclass
class ContratoDTO:
    """Data Transfer Object para contratos de contratación pública."""

    id: str
    cbc_company_id: str
    cbc_total_amount: Optional[Decimal]
    cbc_issue_date: str
    cbc_contract_object: str
    cpv_codes: List[str] = field(default_factory=list)
    tipo_contrato: str = "desconocido"
    cbc_contracting_authority_id: str = ""
    cbc_contracting_authority_valido: bool = True
    cif_valido: bool = False
    adjudicatario_cif: str = ""
    adjudicatario_nombre: str = ""
    identificador_expediente: str = ""
    identificador_anuncio: str = ""
    identificador_lote: str = ""
    codigo_procedimiento: str = ""
    codigo_procedimiento_original: str = ""
    estado_codigo_procedimiento: str = "no_informado"
    etiqueta_codigo_procedimiento: Optional[str] = None
    es_contrato_menor: bool = False
    estado_adjudicacion: str = ""
    fecha_actualizacion: str = ""
    importe_adjudicado_neto: Optional[Decimal] = None
    importe_adjudicado_bruto: Optional[Decimal] = None
    valor_estimado: Optional[Decimal] = None
    numero_licitadores: Optional[int] = None
    fecha_formalizacion: str = ""
    fecha_inicio_ejecucion: str = ""
    fecha_fin_ejecucion: str = ""
    fecha_inicio_periodo_planificado: str = ""
    fecha_fin_periodo_planificado: str = ""
    numero_nodos_extension: int = 0
    moneda: str = "EUR"
    importe_original: str = ""
    campo_importe_origen: str = ""
    url_origen: str = ""
    archivo_origen: str = ""
    metodo_clasificacion: str = ""
    tipo_registro: str = "adjudicacion"
    versiones: tuple[VersionExpediente, ...] = ()
    motivo_seleccion_version: str = ""

    def __post_init__(self):
        if self.cbc_total_amount is not None:
            self.cbc_total_amount = Decimal(str(self.cbc_total_amount))
        if self.importe_adjudicado_neto is not None:
            self.importe_adjudicado_neto = Decimal(str(self.importe_adjudicado_neto))
        if self.importe_adjudicado_bruto is not None:
            self.importe_adjudicado_bruto = Decimal(str(self.importe_adjudicado_bruto))
        if self.valor_estimado is not None:
            self.valor_estimado = Decimal(str(self.valor_estimado))
