from pathlib import Path
from decimal import Decimal
from typing import Optional

import pytest

from src.infrastructure.adapters.placsp_atom_parser import PlacspAtomParser


ATOM_NS = "http://www.w3.org/2005/Atom"
CODICE_NS = "urn:example:codice"


def _entry(
    identifier: str,
    *,
    year: int = 2025,
    procedure: Optional[str] = "6",
    winner: bool = True,
    result_code: Optional[int] = 8,
    winner_cif: str = "A81883316",
    procedure_nil: bool = False,
    type_code: str = "2",
    cpv: str = "50200000",
    amount: Optional[str] = "65.00",
    estimated: Optional[str] = None,
    planned_period: bool = True,
    include_detail_link: bool = True,
) -> str:
    winning_party = (
        f"""
        <cac:WinningParty>
          <cac:PartyIdentification>
            <cbc:ID schemeName="NIF">{winner_cif}</cbc:ID>
          </cac:PartyIdentification>
          <cac:PartyName><cbc:Name>Proveedor</cbc:Name></cac:PartyName>
        </cac:WinningParty>
        """
        if winner
        else ""
    )
    procedure_element = ""
    if procedure_nil:
        procedure_element = '<cbc:ProcedureCode xsi:nil="true"/>'
    elif procedure is not None:
        procedure_element = f"<cbc:ProcedureCode>{procedure}</cbc:ProcedureCode>"
    awarded_project = (
        f"""
        <cac:AwardedTenderedProject>
          <cac:LegalMonetaryTotal>
            <cbc:TaxExclusiveAmount currencyID="EUR">{amount}</cbc:TaxExclusiveAmount>
            <cbc:PayableAmount currencyID="EUR">78.65</cbc:PayableAmount>
          </cac:LegalMonetaryTotal>
        </cac:AwardedTenderedProject>
        """
        if amount is not None
        else ""
    )
    estimated_amount = (
        f"<cbc:EstimatedOverallContractAmount currencyID=\"EUR\">{estimated}</cbc:EstimatedOverallContractAmount>"
        if estimated is not None
        else ""
    )
    result_code_element = (
        f"<cbc:ResultCode>{result_code}</cbc:ResultCode>"
        if result_code is not None
        else ""
    )
    planned_period_xml = (
        f"""
        <cac:ProcurementProject>
          <cac:PlannedPeriod>
            <cbc:StartDate>{year}-05-02</cbc:StartDate>
            <cbc:EndDate>{year}-12-31</cbc:EndDate>
          </cac:PlannedPeriod>
        </cac:ProcurementProject>
        """
        if planned_period
        else ""
    )
    detail_link = (
        f'<link href="https://contrataciondelestado.es/wps/poc?uri='
        f'deeplink:detalle_licitacion&amp;idEvl={identifier}" />'
        if include_detail_link
        else ""
    )
    return f"""
    <entry xmlns="{ATOM_NS}" xmlns:cbc="{CODICE_NS}" xmlns:cac="urn:example:cac"
           xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
      <id>{identifier}</id>
      <updated>{year}-05-01T10:00:00Z</updated>
      <title>Servicio de mantenimiento</title>
      {detail_link}
      <cac:LocatedContractingParty>
        <cac:PartyIdentification>
          <cbc:ID schemeName="NIF">P2800700C</cbc:ID>
        </cac:PartyIdentification>
      </cac:LocatedContractingParty>
      <cbc:ContractFolderID>{identifier}</cbc:ContractFolderID>
      {procedure_element}
      {estimated_amount}
      <cbc:TypeCode>{type_code}</cbc:TypeCode>
      <cbc:ItemClassificationCode>{cpv}</cbc:ItemClassificationCode>
      <cac:TenderingProcess>
        <cac:TenderSubmissionDeadlinePeriod>
          <cbc:EndDate>{year}-04-15</cbc:EndDate>
        </cac:TenderSubmissionDeadlinePeriod>
      </cac:TenderingProcess>
      {planned_period_xml}
      <cbc:ContractFormalizationDate>{year}-04-25</cbc:ContractFormalizationDate>
      <cac:TenderResult>
        {result_code_element}
        <cbc:AwardDate>{year}-04-20</cbc:AwardDate>
        <cbc:StartDate>{year}-05-01</cbc:StartDate>
        <cbc:ReceivedTenderQuantity>2</cbc:ReceivedTenderQuantity>
        {winning_party}
        {awarded_project}
      </cac:TenderResult>
    </entry>
    """


def test_atom_parser_uses_award_date_net_amount_and_minor_scope(tmp_path: Path):
    feed = tmp_path / "feed.atom"
    feed.write_text(
        f"""<feed xmlns="{ATOM_NS}">
        {_entry("ACCEPTED")}
        {_entry("SD17-24B02", procedure="2")}
        {_entry("NOT-AWARDED", result_code=3)}
        {_entry("WRONG-YEAR", year=2024)}
        {_entry("NO-WINNER", winner=False)}
        {_entry("NO-CIF", winner_cif="")}
        {_entry("BAD-CIF", winner_cif="A04026937")}
        {_entry("EMPTY-PROCEDURE", procedure="")}
        {_entry("NULL-PROCEDURE", procedure_nil=True)}
        {_entry("MISSING-PROCEDURE", procedure=None)}
        {_entry("UNKNOWN-PROCEDURE", procedure=" 77 ")}
        {_entry("NO-PROCEDURE-UNKNOWN-TYPE", procedure=None, type_code="", cpv="99900000")}
        {_entry("NO-AMOUNT", amount=None)}
        {_entry("WITH-ESTIMATE", estimated="14500.00")}
        {_entry("UNKNOWN-RESULT", result_code=99)}
        {_entry("MISSING-RESULT", result_code=None)}
        </feed>""",
        encoding="utf-8",
    )

    parser = PlacspAtomParser({"P2800700C"}, 2025)
    contracts = list(parser.parsear_streaming(str(feed)))

    assert len(contracts) == 14
    contracts_by_id = {contract.identificador_expediente: contract for contract in contracts}
    contract = contracts_by_id["ACCEPTED"]
    assert contract.identificador_expediente == "ACCEPTED"
    assert contract.identificador_anuncio == "ACCEPTED"
    assert contract.url_origen == (
        "https://contrataciondelestado.es/wps/poc?"
        "uri=deeplink:detalle_licitacion&idEvl=ACCEPTED"
    )
    assert contract.cbc_total_amount == 65
    assert contract.importe_adjudicado_bruto == Decimal("78.65")
    assert contract.campo_importe_origen == "TaxExclusiveAmount"
    assert contract.es_contrato_menor
    assert contract.estado_codigo_procedimiento == "reconocido"
    assert contract.etiqueta_codigo_procedimiento == "contrato_menor"
    assert contract.valor_estimado is None
    assert contract.numero_licitadores == 2
    assert contract.fecha_formalizacion == "2025-04-25"
    assert contract.fecha_inicio_ejecucion == "2025-05-01"
    assert contract.fecha_fin_ejecucion == ""
    assert contract.fecha_inicio_periodo_planificado == "2025-05-02"
    assert contract.fecha_fin_periodo_planificado == "2025-12-31"
    assert not contracts_by_id["SD17-24B02"].es_contrato_menor
    assert contracts_by_id["SD17-24B02"].cbc_total_amount == 65
    assert contracts_by_id["NO-WINNER"].cbc_company_id == ""
    assert contracts_by_id["NO-CIF"].cbc_company_id == ""
    assert contracts_by_id["BAD-CIF"].cbc_company_id == ""
    assert contracts_by_id["NO-AMOUNT"].cbc_total_amount is None
    assert contracts_by_id["WITH-ESTIMATE"].valor_estimado == Decimal("14500.00")
    assert contracts_by_id["UNKNOWN-RESULT"].estado_adjudicacion == "99"
    assert contracts_by_id["MISSING-RESULT"].estado_adjudicacion == ""
    for identifier in ("EMPTY-PROCEDURE", "NULL-PROCEDURE", "MISSING-PROCEDURE"):
        retained = contracts_by_id[identifier]
        assert retained.codigo_procedimiento == ""
        assert retained.estado_codigo_procedimiento == "no_informado"
        assert retained.etiqueta_codigo_procedimiento is None
        assert retained.es_contrato_menor is False
        assert retained.tipo_contrato == "servicios"
    unknown = contracts_by_id["UNKNOWN-PROCEDURE"]
    assert unknown.codigo_procedimiento == "77"
    assert unknown.codigo_procedimiento_original == " 77 "
    assert unknown.estado_codigo_procedimiento == "no_reconocido"
    assert unknown.etiqueta_codigo_procedimiento is None
    assert unknown.es_contrato_menor is False
    unknown_type = contracts_by_id["NO-PROCEDURE-UNKNOWN-TYPE"]
    assert unknown_type.estado_codigo_procedimiento == "no_informado"
    assert unknown_type.tipo_contrato == "desconocido"
    assert unknown_type.es_contrato_menor is False
    assert parser.estadisticas["procedimientos_reconocidos_no_menores"] == 1
    assert parser.estadisticas["descartadas_estado_no_adjudicado"] == 1
    assert parser.estadisticas["registros_resultado_no_reconocido"] == 1
    assert parser.estadisticas["registros_sin_resultado_adjudicacion"] == 1
    assert parser.estadisticas["descartadas_fuera_periodo"] == 1
    assert parser.estadisticas["registros_sin_cif_adjudicatario"] == 2
    assert parser.estadisticas["registros_cif_adjudicatario_invalido"] == 1
    assert parser.estadisticas["registros_sin_importe_adjudicado"] == 1
    assert parser.estadisticas["entradas_codigo_procedimiento_no_informado"] == 4
    assert parser.estadisticas["entradas_codigo_procedimiento_no_reconocido"] == 1


def test_atom_parser_no_confunde_el_plazo_de_presentacion_con_el_fin_del_contrato(tmp_path: Path):
    feed = tmp_path / "deadline.atom"
    feed.write_text(
        f'<feed xmlns="{ATOM_NS}">{_entry("DEADLINE-ONLY", planned_period=False)}</feed>',
        encoding="utf-8",
    )

    contract = next(PlacspAtomParser({"P2800700C"}, 2025).parsear_streaming(str(feed)))

    assert contract.fecha_inicio_ejecucion == "2025-05-01"
    assert contract.fecha_fin_ejecucion == ""
    assert contract.fecha_inicio_periodo_planificado == ""
    assert contract.fecha_fin_periodo_planificado == ""


def test_atom_parser_recurre_al_id_si_falta_enlace_de_detalle(tmp_path: Path):
    feed = tmp_path / "sin-enlace.atom"
    feed.write_text(
        f'<feed xmlns="{ATOM_NS}">'
        f'{_entry("NO-DETAIL-LINK", include_detail_link=False)}</feed>',
        encoding="utf-8",
    )

    contract = next(PlacspAtomParser({"P2800700C"}, 2025).parsear_streaming(str(feed)))

    assert contract.url_origen == "NO-DETAIL-LINK"


def test_atom_parser_no_duplica_el_valor_estimado_total_en_lotes(tmp_path: Path):
    entry = _entry("MULTI-LOT", estimated="14500.00").replace(
        "</cac:TenderResult>",
        """
        <cac:AwardedTenderedProject>
          <cac:LegalMonetaryTotal>
            <cbc:TaxExclusiveAmount currencyID="EUR">25.00</cbc:TaxExclusiveAmount>
          </cac:LegalMonetaryTotal>
        </cac:AwardedTenderedProject>
        </cac:TenderResult>
        """,
    )
    feed = tmp_path / "multi-lot.atom"
    feed.write_text(f'<feed xmlns="{ATOM_NS}">{entry}</feed>', encoding="utf-8")

    contracts = list(PlacspAtomParser({"P2800700C"}, 2025).parsear_streaming(str(feed)))

    assert len(contracts) == 2
    assert all(contract.valor_estimado is None for contract in contracts)


@pytest.mark.parametrize(
    ("cpv", "expected_type"),
    [
        ("45200000", "obras"),
        ("30100000", "suministros"),
        ("71200000", "servicios"),
        ("99900000", "desconocido"),
    ],
)
def test_fallback_cpv_classification_uses_division(cpv, expected_type):
    parser = PlacspAtomParser({"P2800700C"}, 2025)

    class EmptyEntry:
        def iter(self):
            return iter(())

    tipo, method = parser._clasificar_tipo(EmptyEntry(), [cpv])

    assert tipo == expected_type
    assert method == {
        "obras": "CPV.division",
        "suministros": "CPV.division",
        "servicios": "CPV.division",
        "desconocido": "CPV.division_unmapped",
    }[expected_type]
