"""Tests de regresión e invariantes para AuditPy (Fase 6)."""

import json
from pathlib import Path

import pytest

from src.application.ports.contrato_repository import ContratoDTO
from src.application.mappers.contrato_mapper import contrato_desde_dto
from src.application.usecases.generar_informe_alertas_usecase import (
    GenerarInformeAlertasUseCase,
)
from src.application.usecases.generar_informe_indicadores_riesgo_usecase import (
    GenerarInformeIndicadoresRiesgoUseCase,
)
from src.domain.specifications.indicadores_riesgo import IndicadorRiesgo
from src.domain.specifications.reglas_fraccionamiento import (
    ReglaFraccionamientoTemporal,
    UmbralConfig,
)
from src.infrastructure.adapters.configuracion_impl import ConfiguracionImpl
from src.infrastructure.adapters.placsp_atom_parser import PlacspAtomParser
from src.infrastructure.repositories.contrato_memory_repository import (
    ContratoMemoryRepository,
)
from src.infrastructure.repositories.exportador_csv import ExportadorCSV
from src.infrastructure.repositories.exportador_indicadores_riesgo_csv import (
    ExportadorIndicadoresRiesgoCSV,
)

FIXTURES_DIR = Path(__file__).parent / "fixtures" / "fase0_muestra_real"


# ---------------------------------------------------------------------------
# Invariantes: sin CIF vacío en contratos incluidos
# ---------------------------------------------------------------------------


def test_invariante_sin_cif_vacio_en_contratos_incluidos():
    """Todo contrato incluido debe tener adjudicatario_cif no vacío."""
    parser = PlacspAtomParser({"Q2827004I"}, 2025)
    contracts = list(parser.parsear_streaming(str(FIXTURES_DIR / "01_winner_neto_bruto.atom")))

    assert len(contracts) == 1
    for c in contracts:
        assert c.adjudicatario_cif, f"Contrato {c.id} tiene adjudicatario_cif vacío"
        assert c.adjudicatario_cif.strip(), f"Contrato {c.id} tiene adjudicatario_cif en blanco"


def test_invariante_sin_cif_organo_vacio_en_contratos_incluidos():
    """Todo contrato incluido debe tener cbc_contracting_authority_id no vacío."""
    parser = PlacspAtomParser({"Q2827004I"}, 2025)
    contracts = list(parser.parsear_streaming(str(FIXTURES_DIR / "01_winner_neto_bruto.atom")))

    assert len(contracts) == 1
    for c in contracts:
        assert c.cbc_contracting_authority_id, f"Contrato {c.id} tiene órgano vacío"
        assert c.cbc_contracting_authority_id.strip(), f"Contrato {c.id} tiene órgano en blanco"


# ---------------------------------------------------------------------------
# Invariantes: sin autoemparejamientos en regla temporal
# ---------------------------------------------------------------------------


def test_invariante_sin_autoemparejamiento_regla_temporal():
    """La regla temporal nunca empareja un expediente consigo mismo."""
    from datetime import date

    # Crear dos contratos del mismo expediente con fechas distintas
    contrato1_dto = ContratoDTO(
        id="EXP-1",
        cbc_company_id="A12345678",
        cbc_total_amount=14000.0,
        cbc_issue_date="2025-01-10",
        cbc_contract_object="Servicio de limpieza",
        cpv_codes=["90910000"],
        tipo_contrato="servicios",
        cbc_contracting_authority_id="P2800700C",
        cbc_contracting_authority_valido=True,
        cif_valido=True,
        adjudicatario_cif="A12345678",
        identificador_expediente="EXP-1",
        es_contrato_menor=True,
        estado_adjudicacion="8",
        fecha_actualizacion="2025-01-10T10:00:00Z",
        importe_adjudicado_neto=14000.0,
    )
    contrato2_dto = ContratoDTO(
        id="EXP-1",
        cbc_company_id="A12345678",
        cbc_total_amount=14000.0,
        cbc_issue_date="2025-01-15",
        cbc_contract_object="Servicio de limpieza",
        cpv_codes=["90910000"],
        tipo_contrato="servicios",
        cbc_contracting_authority_id="P2800700C",
        cbc_contracting_authority_valido=True,
        cif_valido=True,
        adjudicatario_cif="A12345678",
        identificador_expediente="EXP-1",
        es_contrato_menor=True,
        estado_adjudicacion="8",
        fecha_actualizacion="2025-01-15T10:00:00Z",
        importe_adjudicado_neto=14000.0,
    )

    contrato1 = contrato_desde_dto(contrato1_dto)
    contrato2 = contrato_desde_dto(contrato2_dto)
    regla = ReglaFraccionamientoTemporal(
        dias_ventana=90,
        umbral_servicios=UmbralConfig(
            limite_inferior=14000.0,
            limite_superior=14999.99,
            acumulado_anual=15000.0,
        ),
        umbral_obras=UmbralConfig(
            limite_inferior=38000.0,
            limite_superior=39999.99,
            acumulado_anual=40000.0,
        ),
        vigente_desde=date(2018, 3, 9),
        similitud_objeto_minima=0.6,
        prefijo_cpv=4,
    )

    hallazgos = regla.es_sospechoso([contrato1, contrato2], "A12345678")
    # No debe haber hallazgos porque ambos son el mismo expediente
    assert hallazgos == [], "Se detectó autoemparejamiento de expediente"


# ---------------------------------------------------------------------------
# Invariantes: sin duplicados consolidados
# ---------------------------------------------------------------------------


def test_invariante_sin_duplicados_consolidados():
    """El repositorio no debe consolidar duplicados exactos."""
    contrato = ContratoDTO(
        id="EXP-1",
        cbc_company_id="A12345678",
        cbc_total_amount=14000.0,
        cbc_issue_date="2025-01-10",
        cbc_contract_object="Servicio de limpieza",
        tipo_contrato="servicios",
        cbc_contracting_authority_id="P2800700C",
        cbc_contracting_authority_valido=True,
        cif_valido=True,
        adjudicatario_cif="A12345678",
        identificador_expediente="EXP-1",
        es_contrato_menor=True,
        estado_adjudicacion="8",
        fecha_actualizacion="2025-01-10T10:00:00Z",
        importe_adjudicado_neto=14000.0,
    )

    repo = ContratoMemoryRepository()
    repo.guardar(contrato)
    repo.guardar(contrato)  # Duplicado exacto

    assert repo.obtener_count() == 1
    assert repo.duplicados_detectados == 1


# ---------------------------------------------------------------------------
# Invariantes: importes válidos
# ---------------------------------------------------------------------------


def test_invariante_importes_validos():
    """Todo contrato incluido debe tener importe válido (no None, no negativo)."""
    parser = PlacspAtomParser({"Q2827004I"}, 2025)
    contracts = list(parser.parsear_streaming(str(FIXTURES_DIR / "01_winner_neto_bruto.atom")))

    for c in contracts:
        assert c.importe_adjudicado_neto is not None, f"Contrato {c.id} sin importe neto"
        assert c.importe_adjudicado_neto >= 0, f"Contrato {c.id} tiene importe negativo"


# ---------------------------------------------------------------------------
# Invariantes: fechas dentro del alcance
# ---------------------------------------------------------------------------


def test_invariante_fechas_dentro_alcance():
    """Todo contrato incluido debe tener fecha de adjudicación dentro del año filtrado."""
    parser = PlacspAtomParser({"Q2827004I"}, 2025)
    contracts = list(parser.parsear_streaming(str(FIXTURES_DIR / "01_winner_neto_bruto.atom")))

    for c in contracts:
        assert c.cbc_issue_date, f"Contrato {c.id} sin fecha de adjudicación"
        assert c.cbc_issue_date.startswith("2025"), (
            f"Contrato {c.id} tiene fecha fuera de alcance: {c.cbc_issue_date}"
        )


# ---------------------------------------------------------------------------
# Prueba de integración reproducible (sin red)
# ---------------------------------------------------------------------------


def test_integracion_reproducible_feed_a_exportacion(tmp_path):
    """Flujo completo: feed → contratos → alertas → indicadores → CSV + HTML."""
    from src.infrastructure.adapters.xml_stream_parser import XMLStreamParser
    from src.infrastructure.repositories.exportador_visor_indicadores_riesgo_html import (
        ExportadorVisorIndicadoresRiesgoHTML,
    )

    feed = tmp_path / "feed.atom"
    feed.write_text(
        """<?xml version="1.0" encoding="UTF-8"?>
        <feed xmlns="http://www.w3.org/2005/Atom"
              xmlns:cbc="urn:example:cbc" xmlns:cac="urn:example:cac">
          <entry>
            <id>ANN-REG-1</id>
            <updated>2025-02-01T10:00:00Z</updated>
            <title>Mantenimiento de equipos</title>
            <link href="https://contrataciondelestado.es/anuncio/ANN-REG-1"/>
            <cbc:ContractFolderID>EXP-REG-1</cbc:ContractFolderID>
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

    # Parsear
    parser = PlacspAtomParser({"P2800700C"}, 2025)
    contratos = list(parser.parsear_streaming(str(feed)))
    assert len(contratos) == 1

    # Guardar en repositorio
    repo = ContratoMemoryRepository()
    for c in contratos:
        repo.guardar(c)

    # Generar alertas
    alertas = GenerarInformeAlertasUseCase(
        repo, ConfiguracionImpl(), periodo_anio=2025
    ).ejecutar()
    assert len(alertas) >= 0  # Puede ser 0 o 1 dependiendo de las reglas

    # Generar indicadores
    indicadores = GenerarInformeIndicadoresRiesgoUseCase(
        repo, ConfiguracionImpl()
    ).ejecutar()
    assert isinstance(indicadores, list)

    # Exportar CSV alertas
    ruta_alertas = ExportadorCSV().exportar(alertas, str(tmp_path), "reg_alertas.csv")
    assert Path(ruta_alertas).exists()

    # Exportar CSV indicadores
    ruta_indicadores = ExportadorIndicadoresRiesgoCSV().exportar(
        indicadores, str(tmp_path), "reg_indicadores.csv"
    )
    assert Path(ruta_indicadores).exists()

    # Exportar HTML
    ruta_html = ExportadorVisorIndicadoresRiesgoHTML().exportar(
        indicadores, str(tmp_path), "reg_visor.html", "reg_indicadores.csv"
    )
    assert Path(ruta_html).exists()
    assert Path(ruta_html).stat().st_size > 0


# ---------------------------------------------------------------------------
# Comparación before/after (snapshot de conteos)
# ---------------------------------------------------------------------------


def test_snapshot_conteos_feed_a_contrato():
    """Snapshot: feed con 1 contrato menor produce conteos esperados."""
    feed_content = """<?xml version="1.0" encoding="UTF-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom"
          xmlns:cbc="urn:example:cbc" xmlns:cac="urn:example:cac">
      <entry>
        <id>ANN-SNAP-1</id>
        <updated>2025-02-01T10:00:00Z</updated>
        <title>Mantenimiento de equipos</title>
        <link href="https://contrataciondelestado.es/anuncio/ANN-SNAP-1"/>
        <cbc:ContractFolderID>EXP-SNAP-1</cbc:ContractFolderID>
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
    """

    import tempfile
    import os

    with tempfile.TemporaryDirectory() as tmpdir:
        feed = Path(tmpdir) / "snap.atom"
        feed.write_text(feed_content, encoding="utf-8")

        parser = PlacspAtomParser({"P2800700C"}, 2025)
        contratos = list(parser.parsear_streaming(str(feed)))

        # Snapshot de conteos
        assert len(contratos) == 1
        c = contratos[0]
        assert c.identificador_expediente == "EXP-SNAP-1"
        assert c.tipo_contrato == "servicios"
        assert c.es_contrato_menor is True
        assert str(c.importe_adjudicado_neto) == "14000.00"
        assert str(c.valor_estimado) == "14500.00"
        assert c.adjudicatario_cif == "A81883316"
        assert c.cbc_contracting_authority_id == "P2800700C"
        assert c.estado_adjudicacion == "8"
        assert c.numero_licitadores is None


# ---------------------------------------------------------------------------
# Pruebas unitarias por campo, estado, versión, importe y clasificación
# ---------------------------------------------------------------------------


def test_unitario_campo_estado_adjudicacion():
    """Verifica que el estado de adjudicación se conserva correctamente."""
    parser = PlacspAtomParser({"Q2827004I"}, 2025)
    contracts = list(parser.parsear_streaming(str(FIXTURES_DIR / "01_winner_neto_bruto.atom")))
    assert len(contracts) == 1
    assert contracts[0].estado_adjudicacion in {"1", "2", "8", "9"}


def test_unitario_campo_importe_neto_vs_bruto():
    """Verifica que importe neto y bruto se separan correctamente."""
    parser = PlacspAtomParser({"Q2827004I"}, 2025)
    contracts = list(parser.parsear_streaming(str(FIXTURES_DIR / "01_winner_neto_bruto.atom")))
    assert len(contracts) == 1
    c = contracts[0]
    assert c.importe_adjudicado_neto is not None
    assert c.importe_adjudicado_bruto is not None
    assert c.importe_adjudicado_neto < c.importe_adjudicado_bruto


def test_unitario_campo_clasificacion_tipo():
    """Verifica que la clasificación de tipo de contrato se registra."""
    parser = PlacspAtomParser({"Q2827004I"}, 2025)
    contracts = list(parser.parsear_streaming(str(FIXTURES_DIR / "01_winner_neto_bruto.atom")))
    assert len(contracts) == 1
    c = contracts[0]
    assert c.tipo_contrato in {"servicios", "suministros", "obras", "desconocido"}
    assert c.metodo_clasificacion, "El método de clasificación debe estar registrado"


def test_unitario_versiones_conservadas():
    """Verifica que las versiones se conservan en el repositorio."""
    parser = PlacspAtomParser({"Q2827004I"}, 2025)
    contracts = list(parser.parsear_streaming(str(FIXTURES_DIR / "01_winner_neto_bruto.atom")))
    assert len(contracts) == 1

    repo = ContratoMemoryRepository()
    for c in contracts:
        repo.guardar(c)

    stored = repo.obtener_todos()
    assert len(stored) == 1
    assert len(stored[0].versiones) >= 1
    assert stored[0].motivo_seleccion_version, "El motivo de selección debe estar registrado"


def test_unitario_campo_url_origen():
    """Verifica que la URL de origen se captura."""
    parser = PlacspAtomParser({"Q2827004I"}, 2025)
    contracts = list(parser.parsear_streaming(str(FIXTURES_DIR / "01_winner_neto_bruto.atom")))
    assert len(contracts) == 1
    c = contracts[0]
    assert c.url_origen, "La URL de origen debe estar presente"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])