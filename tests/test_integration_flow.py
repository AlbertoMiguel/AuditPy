import csv

from src.application.usecases.generar_informe_alertas_usecase import (
    GenerarInformeAlertasUseCase,
)
from src.infrastructure.adapters.configuracion_impl import ConfiguracionImpl
from src.infrastructure.adapters.placsp_atom_parser import PlacspAtomParser
from src.infrastructure.repositories.contrato_memory_repository import (
    ContratoMemoryRepository,
)
from src.infrastructure.repositories.exportador_csv import ExportadorCSV


def test_feed_a_contrato_alerta_y_exportacion_csv(tmp_path):
    feed = tmp_path / "feed.atom"
    feed.write_text(
        """<?xml version="1.0" encoding="UTF-8"?>
        <feed xmlns="http://www.w3.org/2005/Atom"
              xmlns:cbc="urn:example:cbc" xmlns:cac="urn:example:cac">
          <entry>
            <id>ANN-F4-1</id>
            <updated>2025-02-01T10:00:00Z</updated>
            <title>Mantenimiento de equipos</title>
            <link href="https://contrataciondelestado.es/anuncio/ANN-F4-1"/>
            <cbc:ContractFolderID>EXP-F4-1</cbc:ContractFolderID>
            <cac:LocatedContractingParty>
              <cac:PartyIdentification>
                <cbc:ID schemeName="NIF">P2800700C</cbc:ID>
              </cac:PartyIdentification>
            </cac:LocatedContractingParty>
            <cbc:ProcedureCode>6</cbc:ProcedureCode>
            <cbc:TypeCode>2</cbc:TypeCode>
            <cbc:ItemClassificationCode>50200000</cbc:ItemClassificationCode>
            <cbc:EstimatedOverallContractAmount currencyID="EUR">14500.00</cbc:EstimatedOverallContractAmount>
            <cac:TenderResult>
              <cbc:ResultCode>8</cbc:ResultCode>
              <cbc:AwardDate>2025-01-20</cbc:AwardDate>
              <cac:WinningParty>
                <cac:PartyIdentification>
                  <cbc:ID schemeName="NIF">A81883316</cbc:ID>
                </cac:PartyIdentification>
                <cac:PartyName><cbc:Name>Proveedor de prueba</cbc:Name></cac:PartyName>
              </cac:WinningParty>
              <cac:AwardedTenderedProject>
                <cac:LegalMonetaryTotal>
                  <cbc:TaxExclusiveAmount currencyID="EUR">14000.00</cbc:TaxExclusiveAmount>
                  <cbc:PayableAmount currencyID="EUR">16940.00</cbc:PayableAmount>
                </cac:LegalMonetaryTotal>
              </cac:AwardedTenderedProject>
            </cac:TenderResult>
          </entry>
        </feed>
        """,
        encoding="utf-8",
    )

    parser = PlacspAtomParser({"P2800700C"}, 2025)
    contratos = list(parser.parsear_streaming(str(feed)))
    repositorio = ContratoMemoryRepository()
    for contrato in contratos:
        repositorio.guardar(contrato)

    alertas = GenerarInformeAlertasUseCase(
        repositorio,
        ConfiguracionImpl(),
        periodo_anio=2025,
    ).ejecutar()
    ruta_csv = ExportadorCSV().exportar(alertas, str(tmp_path), "alertas.csv")

    assert len(contratos) == 1
    assert contratos[0].es_contrato_menor is True
    assert contratos[0].tipo_contrato == "servicios"
    assert len(alertas) == 1
    assert alertas[0].expedientes == ("EXP-F4-1",)
    assert alertas[0].importe == 14500
    assert alertas[0].versiones_usadas

    with open(ruta_csv, encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))

    assert len(rows) == 1
    assert rows[0]["Expedientes"] == "EXP-F4-1"
    assert rows[0]["Importe (€)"] == "14500.00"
    assert "ANN-F4-1" in rows[0]["Versiones usadas"]
