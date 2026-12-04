from decimal import Decimal

from src.application.mappers.contrato_mapper import contrato_desde_dto
from src.application.ports.contrato_repository import ContratoDTO


def test_mapea_solo_datos_relevantes_para_el_analisis_de_dominio():
    dto = ContratoDTO(
        id="ANN-1",
        cbc_company_id="A81883316",
        adjudicatario_cif="A81883316",
        adjudicatario_nombre="Proveedor",
        cif_valido=True,
        cbc_contracting_authority_id="P2800700C",
        cbc_contracting_authority_valido=True,
        cbc_total_amount=100,
        importe_adjudicado_neto=80,
        importe_adjudicado_bruto=96,
        valor_estimado=120,
        cbc_issue_date="2025-01-15",
        cbc_contract_object="Limpieza",
        cpv_codes=["90910000"],
        tipo_contrato="servicios",
        identificador_expediente="EXP-1",
        identificador_lote="L1",
        codigo_procedimiento="6",
        codigo_procedimiento_original=" 6 ",
        etiqueta_codigo_procedimiento="Contrato menor",
        estado_codigo_procedimiento="reconocido",
        es_contrato_menor=True,
        estado_adjudicacion="8",
        fecha_actualizacion="2025-01-16",
        numero_licitadores=2,
        moneda="EUR",
        url_origen="https://example.invalid/ANN-1",
        fecha_formalizacion="2025-01-20",
        fecha_inicio_ejecucion="2025-02-01",
        fecha_fin_ejecucion="2025-12-31",
        fecha_inicio_periodo_planificado="2025-02-01",
        fecha_fin_periodo_planificado="2025-12-31",
        numero_nodos_extension=1,
        importe_original="100",
        campo_importe_origen="TaxExclusiveAmount",
        archivo_origen="feed.atom",
    )

    contrato = contrato_desde_dto(dto)

    assert contrato.id == "ANN-1"
    assert contrato.expediente == "EXP-1"
    assert contrato.lote == "L1"
    assert contrato.proveedor_cif == "A81883316"
    assert contrato.organo_cif == "P2800700C"
    assert contrato.importe_adjudicado_reportado == Decimal("100")
    assert contrato.importe_adjudicado_neto == Decimal("80")
    assert contrato.valor_estimado == Decimal("120")
    assert contrato.fecha_adjudicacion == "2025-01-15"
    assert contrato.objeto == "Limpieza"
    assert contrato.codigos_cpv == ("90910000",)
    assert contrato.categoria_contrato == "servicios"
    assert contrato.codigo_procedimiento_original == " 6 "
    assert contrato.numero_nodos_extension == 1
    assert not hasattr(contrato, "importe_adjudicado_bruto")
    assert not hasattr(contrato, "archivo_origen")


def test_ignora_importe_bruto_cuando_no_hay_base_de_calculo_admitida():
    dto = ContratoDTO(
        id="ANN-2",
        cbc_company_id="A81883316",
        cbc_total_amount=None,
        cbc_issue_date="2025-01-15",
        cbc_contract_object="Servicio",
        importe_adjudicado_bruto=Decimal("14900"),
    )

    contrato = contrato_desde_dto(dto)

    assert contrato.importe_para_revision is None
