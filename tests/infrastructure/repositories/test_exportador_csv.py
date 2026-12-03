import csv
import json

from src.application.ports.contrato_repository import ContratoDTO
from src.application.usecases.generar_informe_alertas_usecase import Alerta
from src.domain.specifications.indicadores_riesgo import (
    DatosContratoIndicador,
    IndicadorRiesgo,
)
from src.domain.valueobjects.version_expediente import VersionExpediente
from src.infrastructure.repositories.exportador_csv import ExportadorCSV
from src.infrastructure.repositories.exportador_indicadores_riesgo_csv import (
    ExportadorIndicadoresRiesgoCSV,
)


def test_exporta_cabecera_y_evidencia_de_alerta(tmp_path):
    class Contrato:
        identificador_expediente = "EXP-1"
        id = "ANN-1"
        cbc_total_amount = 1234.5

    class Alerta:
        tipo_regla = "Regla 1"
        descripcion = "Revisión"
        cif = "A12345678"
        cif_valido = True
        importe = 1234.5
        objeto = "Servicio"
        adjudicatario_nombre = "Proveedor"
        adjudicatario_cif = "A12345678"
        anno = 2025
        categoria = "servicios"
        expedientes = ("EXP-1",)
        urls_origen = ("https://example.invalid/exp-1",)
        contratos_contribuyentes = (Contrato(),)
        detalle = "Indicio"
        base_calculo = "importe adjudicado reportado"

    exporter = ExportadorCSV()
    empty_path = exporter.exportar([], str(tmp_path), "empty.csv")
    output_path = exporter.exportar([Alerta()], str(tmp_path), "alerts.csv")

    with open(empty_path, encoding="utf-8-sig", newline="") as file:
        empty_rows = list(csv.reader(file))
    with open(output_path, encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))

    assert len(empty_rows) == 1
    assert empty_rows[0][:9] == [
        "Tipo Regla",
        "Descripción",
        "CIF",
        "CIF Válido",
        "Importe (€)",
        "Objeto",
        "Adjudicatario",
        "CIF Adjudicatario",
        "Detalle",
    ]
    assert rows[0]["Periodo"] == "2025"
    assert rows[0]["Expedientes"] == "EXP-1"
    assert rows[0]["URLs origen"] == "https://example.invalid/exp-1"
    assert rows[0]["Importes adjudicados reportados (EUR)"] == "EXP-1=1234.50"
    assert rows[0]["Base de cálculo declarada"] == "importe adjudicado reportado"


def test_exporta_indicadores_con_evidencia_y_limitaciones(tmp_path):
    version = VersionExpediente(
        expediente="EXP-1",
        lote="",
        numero_version=1,
        identificador_anuncio="ANN-1",
        fecha_actualizacion="2025-02-01T10:00:00Z",
        estado_adjudicacion="8",
        importe_adjudicado=1234.5,
        moneda="EUR",
        adjudicatario_cif="A12345678",
        organo="P2800700C",
        url_origen="https://contrataciondelestado.es/anuncio/ANN-1",
        seleccionada=True,
        motivo_seleccion="version_unica",
    )
    indicator = IndicadorRiesgo(
        regla="posible_fraccionamiento",
        estado="INDICIO",
        descripcion="Revisión",
        subregla="3.1",
        periodo="2025-01-01/2025-02-01",
        expedientes=("EXP-1", "EXP-2"),
        urls_origen=(
            "https://contrataciondelestado.es/anuncio/1",
            "https://contrataciondelestado.es/anuncio/2",
        ),
        evidencia="Total superior al umbral",
        configuracion="90 días",
        limitaciones="No determina ilegalidad",
        contratos=(
            DatosContratoIndicador(
                expediente="EXP-1",
                organo="P2800700C",
                proveedor="A12345678",
                adjudicatario="Proveedor",
                objeto="Servicio",
                fecha_adjudicacion="2025-01-01",
                categoria="servicios",
                codigo_procedimiento="6",
                etiqueta_procedimiento="Contrato menor",
                estado_procedimiento="reconocido",
                estado_adjudicacion="8",
                importe_adjudicado=1234.5,
                valor_estimado=None,
                moneda="EUR",
                url_origen="https://contrataciondelestado.es/anuncio/ANN-1",
                versiones=(version,),
            ),
        ),
    )

    path = ExportadorIndicadoresRiesgoCSV().exportar([indicator], str(tmp_path))

    with open(path, encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))

    assert rows[0]["Regla"] == "posible_fraccionamiento"
    assert rows[0]["Subregla"] == "3.1"
    assert rows[0]["Estado"] == "INDICIO"
    assert rows[0]["Expedientes"] == "EXP-1;EXP-2"
    assert rows[0]["URLs origen"] == (
        "https://contrataciondelestado.es/anuncio/1;"
        "https://contrataciondelestado.es/anuncio/2"
    )
    assert rows[0]["Evidencia"] == "Total superior al umbral"
    assert rows[0]["Limitaciones"] == "No determina ilegalidad"
    versions = json.loads(rows[0]["Versiones usadas"])
    assert versions[0]["identificador_anuncio"] == "ANN-1"
    assert versions[0]["seleccionada"] is True


def test_exporta_historial_de_versiones_en_alertas(tmp_path):
    version = VersionExpediente(
        expediente="EXP-1",
        lote="L1",
        numero_version=1,
        identificador_anuncio="ANN-1",
        fecha_actualizacion="2025-02-01T10:00:00Z",
        estado_adjudicacion="8",
        importe_adjudicado=1234.5,
        moneda="EUR",
        adjudicatario_cif="A12345678",
        organo="P2800700C",
        url_origen="https://contrataciondelestado.es/anuncio/ANN-1",
        seleccionada=True,
        motivo_seleccion="fecha_actualizacion_mas_reciente",
    )
    contract = ContratoDTO(
        id="EXP-1",
        identificador_expediente="EXP-1",
        cbc_company_id="A12345678",
        cbc_total_amount=1234.5,
        cbc_issue_date="2025-01-01",
        cbc_contract_object="Servicio",
        versiones=(version,),
    )
    alert = Alerta(
        tipo_regla="Regla 1",
        descripcion="Revisión",
        cif="A12345678",
        importe=1234.5,
        contratos_contribuyentes=(contract,),
    )

    path = ExportadorCSV().exportar([alert], str(tmp_path), "alerts-history.csv")

    with open(path, encoding="utf-8-sig", newline="") as file:
        row = next(csv.DictReader(file))
    versions = json.loads(row["Versiones usadas"])
    assert versions[0]["identificador_anuncio"] == "ANN-1"
    assert versions[0]["seleccionada"] is True
