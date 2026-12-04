"""Mapeos entre datos de transporte y el modelo de análisis del dominio."""

from ...domain.entities.contrato import Contrato
from ..ports.contrato_repository import ContratoDTO


def contrato_desde_dto(dto: ContratoDTO) -> Contrato:
    """Construye la proyección de dominio sin propagar campos de transporte."""
    return Contrato(
        id=dto.id,
        expediente=dto.identificador_expediente,
        lote=dto.identificador_lote,
        proveedor_cif=dto.cbc_company_id,
        adjudicatario_cif=dto.adjudicatario_cif,
        adjudicatario_nombre=dto.adjudicatario_nombre,
        cif_valido=dto.cif_valido,
        organo_cif=dto.cbc_contracting_authority_id,
        organo_cif_valido=dto.cbc_contracting_authority_valido,
        importe_adjudicado_reportado=dto.cbc_total_amount,
        importe_adjudicado_neto=dto.importe_adjudicado_neto,
        valor_estimado=dto.valor_estimado,
        fecha_adjudicacion=dto.cbc_issue_date,
        fecha_actualizacion=dto.fecha_actualizacion,
        objeto=dto.cbc_contract_object,
        codigos_cpv=tuple(dto.cpv_codes),
        categoria_contrato=dto.tipo_contrato,
        es_contrato_menor=dto.es_contrato_menor,
        codigo_procedimiento=dto.codigo_procedimiento,
        codigo_procedimiento_original=dto.codigo_procedimiento_original,
        etiqueta_procedimiento=dto.etiqueta_codigo_procedimiento or "",
        estado_procedimiento=dto.estado_codigo_procedimiento,
        estado_adjudicacion=dto.estado_adjudicacion,
        numero_licitadores=dto.numero_licitadores,
        moneda=dto.moneda,
        url_origen=dto.url_origen,
        versiones=tuple(dto.versiones),
        fecha_formalizacion=dto.fecha_formalizacion,
        fecha_inicio_ejecucion=dto.fecha_inicio_ejecucion,
        fecha_fin_ejecucion=dto.fecha_fin_ejecucion,
        fecha_inicio_periodo_planificado=dto.fecha_inicio_periodo_planificado,
        fecha_fin_periodo_planificado=dto.fecha_fin_periodo_planificado,
        numero_nodos_extension=dto.numero_nodos_extension,
    )
