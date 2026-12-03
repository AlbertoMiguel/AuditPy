"""Test de compatibilidad Excel para exportaciones CSV.

Verifica que los CSV generados son compatibles con Excel:
- UTF-8 BOM (utf-8-sig) para acentos y caracteres especiales
- Separador decimal con punto (estándar CSV internacional)
- CIFs y campos de texto se conservan correctamente
- Estructura de columnas esperada
"""

import csv
import json
from pathlib import Path

import pytest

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


def _leer_csv_utf8_sig(ruta: Path) -> list[dict]:
    """Lee CSV con UTF-8-SIG (maneja BOM) y retorna lista de dicts."""
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _leer_csv_raw(ruta: Path) -> list[list]:
    """Lee CSV raw para verificar estructura."""
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        return list(csv.reader(f))


def test_csv_alertas_compatible_excel(tmp_path):
    """Verifica que el CSV de alertas tiene formato compatible con Excel."""
    version = VersionExpediente(
        expediente="EXP-2025-001",
        lote="L1",
        numero_version=1,
        identificador_anuncio="ANN-2025-001",
        fecha_actualizacion="2025-02-01T10:00:00Z",
        estado_adjudicacion="8",
        importe_adjudicado=14500.75,
        moneda="EUR",
        adjudicatario_cif="A12345678",
        organo="P2800700C",
        url_origen="https://contrataciondelestado.es/anuncio/ANN-2025-001",
        seleccionada=True,
        motivo_seleccion="fecha_actualizacion_mas_reciente",
    )

    class Contrato:
        identificador_expediente = "EXP-2025-001"
        id = "ANN-2025-001"
        cbc_total_amount = 14500.75
        versiones = (version,)

    alerta = Alerta(
        tipo_regla="Indicador heurístico 1 - Proximidad al umbral",
        descripcion="Contrato menor dentro de banda configurable de proximidad",
        cif="P2800700C",
        cif_valido=True,
        importe=14500.75,
        objeto="Servicios de limpieza y mantenimiento de edificios municipales",
        adjudicatario_nombre="Empresa de Servicios Municipales SA",
        adjudicatario_cif="A12345678",
        anno=2025,
        categoria="servicios",
        expedientes=("EXP-2025-001",),
        urls_origen=("https://contrataciondelestado.es/anuncio/ANN-2025-001",),
        contratos_contribuyentes=(Contrato(),),
        base_calculo="valor estimado (base IVA según campo de origen)",
        detalle="Importe: 14500.75 EUR (valor estimado); banda: 14000.00-14999.99 EUR",
    )

    exporter = ExportadorCSV()
    ruta = exporter.exportar([alerta], str(tmp_path), "alertas_excel_test.csv")

    # Verificar BOM UTF-8
    with open(ruta, "rb") as f:
        assert f.read(3) == b"\xef\xbb\xbf"

    filas = _leer_csv_utf8_sig(Path(ruta))

    # Verificar columnas esperadas
    assert "Tipo Regla" in filas[0]
    assert "Versiones usadas" in filas[0]
    assert "Importes adjudicados reportados (EUR)" in filas[0]
    assert "Base de cálculo declarada" in filas[0]

    # Verificar datos
    row = filas[0]
    assert row["Tipo Regla"] == "Indicador heurístico 1 - Proximidad al umbral"
    assert "banda configurable" in row["Descripción"]
    assert row["CIF"] == "P2800700C"
    assert row["CIF Válido"] == "True"
    assert row["Importe (€)"] == "14500.75"
    assert "limpieza" in row["Objeto"].lower()
    assert "Municipales" in row["Adjudicatario"]
    assert row["CIF Adjudicatario"] == "A12345678"
    assert row["Periodo"] == "2025"
    assert row["Categoría"] == "servicios"
    assert row["Expedientes"] == "EXP-2025-001"
    assert "contrataciondelestado.es" in row["URLs origen"]
    assert "EXP-2025-001=14500.75" in row["Importes adjudicados reportados (EUR)"]
    assert "valor estimado" in row["Base de cálculo declarada"]

    # Verificar versiones (JSON válido)
    versiones = json.loads(row["Versiones usadas"])
    assert versiones[0]["identificador_anuncio"] == "ANN-2025-001"
    assert versiones[0]["seleccionada"] is True


def test_csv_indicadores_compatible_excel(tmp_path):
    """Verifica que el CSV de indicadores tiene formato compatible con Excel."""
    version = VersionExpediente(
        expediente="EXP-2025-002",
        lote="",
        numero_version=1,
        identificador_anuncio="ANN-2025-002",
        fecha_actualizacion="2025-03-15T14:30:00Z",
        estado_adjudicacion="1",
        importe_adjudicado=38500.00,
        moneda="EUR",
        adjudicatario_cif="B87654321",
        organo="P2800060B",
        url_origen="https://contrataciondelestado.es/anuncio/ANN-2025-002",
        seleccionada=True,
        motivo_seleccion="version_unica",
    )

    indicator = IndicadorRiesgo(
        regla="posible_fraccionamiento",
        estado="INDICIO",
        descripcion="Valores estimados individuales inferiores al umbral y suma agregada superior",
        subregla="3.1",
        organo="P2800060B",
        proveedor="B87654321",
        periodo="2025-03-01/2025-03-20",
        categoria="obras",
        expedientes=("EXP-2025-002", "EXP-2025-003"),
        urls_origen=(
            "https://contrataciondelestado.es/anuncio/ANN-2025-002",
            "https://contrataciondelestado.es/anuncio/ANN-2025-003",
        ),
        importe=77000.00,
        umbral="40000.00 EUR",
        evidencia="Total 77000.00 EUR frente a 40000.00 EUR",
        configuracion="indicador_heuristico=posible_fraccionamiento; subregla=3.1; dias=90",
        limitaciones="La similitud no demuestra fraccionamiento",
        contratos=(
            DatosContratoIndicador(
                expediente="EXP-2025-002",
                organo="P2800060B",
                proveedor="B87654321",
                adjudicatario="Constructora Ejemplo SL",
                objeto="Obras de reforma en edificio administrativo",
                fecha_adjudicacion="2025-03-01",
                categoria="obras",
                codigo_procedimiento="6",
                etiqueta_procedimiento="Contrato menor",
                estado_procedimiento="reconocido",
                estado_adjudicacion="1",
                importe_adjudicado=38500.00,
                valor_estimado=38500.00,
                moneda="EUR",
                url_origen="https://contrataciondelestado.es/anuncio/ANN-2025-002",
                versiones=(version,),
            ),
        ),
    )

    path = ExportadorIndicadoresRiesgoCSV().exportar([indicator], str(tmp_path), "indicadores_excel_test.csv")

    # Verificar BOM UTF-8
    with open(path, "rb") as f:
        assert f.read(3) == b"\xef\xbb\xbf"

    filas = _leer_csv_utf8_sig(Path(path))

    # Verificar columnas esperadas
    assert "Regla" in filas[0]
    assert "Versiones usadas" in filas[0]
    assert "Evidencia" in filas[0]
    assert "Configuración aplicada" in filas[0]
    assert "Limitaciones" in filas[0]

    row = filas[0]
    assert row["Regla"] == "posible_fraccionamiento"
    assert row["Subregla"] == "3.1"
    assert row["Estado"] == "INDICIO"
    assert "inferiores" in row["Descripción"]
    assert row["Órgano"] == "P2800060B"
    assert row["Proveedor"] == "B87654321"
    assert "2025-03" in row["Periodo"]
    assert row["Categoría"] == "obras"
    assert row["Expedientes"] == "EXP-2025-002;EXP-2025-003"
    assert "ANN-2025-002" in row["URLs origen"]
    assert row["Importe EUR"] == "77000.00"
    assert row["Umbral/configuración normativa"] == "40000.00 EUR"
    assert "77000" in row["Evidencia"]
    assert "posible_fraccionamiento" in row["Configuración aplicada"]
    assert "demuestra" in row["Limitaciones"]

    # Verificar versiones
    versiones = json.loads(row["Versiones usadas"])
    assert versiones[0]["identificador_anuncio"] == "ANN-2025-002"
    assert versiones[0]["seleccionada"] is True


def test_csv_caracteres_especiales_y_acentos(tmp_path):
    """Verifica que caracteres especiales, acentos y CIFs se conservan correctamente."""
    alerta = Alerta(
        tipo_regla="Indicador heurístico 2 - Coincidencia temporal y de objeto",
        descripcion="Grupo de contratos con coincidencia en descripción y fechas próximas",
        cif="A81883316",
        cif_valido=True,
        importe=12345.67,
        objeto="Servicios de limpieza y conservación de instalaciones deportivas municipales",
        adjudicatario_nombre="Gestión Integral de Servicios S.L.",
        adjudicatario_cif="B12345678",
        anno=2025,
        categoria="servicios",
        expedientes=("EXP-2025-ÓSCAR", "EXP-2025-MÁLAGA"),
        urls_origen=("https://ejemplo.es/óscar", "https://ejemplo.es/málaga"),
        contratos_contribuyentes=(),
        base_calculo="importe adjudicado neto reportado",
    )

    exporter = ExportadorCSV()
    ruta = exporter.exportar([alerta], str(tmp_path), "alertas_acentos.csv")

    # Verificar BOM UTF-8
    with open(ruta, "rb") as f:
        assert f.read(3) == b"\xef\xbb\xbf"

    filas = _leer_csv_utf8_sig(Path(ruta))
    row = filas[0]

    # Verificar acentos y caracteres especiales
    assert "ÓSCAR" in row["Expedientes"]
    assert "MÁLAGA" in row["Expedientes"]
    assert "óscar" in row["URLs origen"].lower()
    assert "málaga" in row["URLs origen"].lower()
    assert "limpieza" in row["Objeto"].lower()
    assert "conservación" in row["Objeto"].lower()
    assert "deportivas" in row["Objeto"].lower()
    assert "municipales" in row["Objeto"].lower()
    assert "Gestión" in row["Adjudicatario"]
    assert "Integral" in row["Adjudicatario"]

    # Verificar CIFs
    assert row["CIF"] == "A81883316"
    assert row["CIF Adjudicatario"] == "B12345678"


def test_csv_bom_utf8_sig(tmp_path):
    """Verifica que el CSV se escribe con UTF-8 BOM (utf-8-sig)."""
    alerta = Alerta(
        tipo_regla="Test",
        descripcion="Test",
        cif="A12345678",
        importe=1000.0,
        contratos_contribuyentes=(),
    )

    exporter = ExportadorCSV()
    ruta = exporter.exportar([alerta], str(tmp_path), "test_bom.csv")

    with open(ruta, "rb") as f:
        contenido = f.read(3)
    assert contenido == b"\xef\xbb\xbf", "El archivo debe empezar con BOM UTF-8"


def test_csv_decimales_punto_para_importacion(tmp_path):
    """Verifica que los decimales usan punto (formato interoperable) no coma."""
    alerta = Alerta(
        tipo_regla="Test",
        descripcion="Test decimales",
        cif="A12345678",
        importe=1234.56,
        contratos_contribuyentes=(),
    )

    exporter = ExportadorCSV()
    ruta = exporter.exportar([alerta], str(tmp_path), "test_decimales.csv")

    with open(ruta, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        row = next(reader)
        assert row["Importe (€)"] == "1234.56"
        assert "," not in row["Importe (€)"]


def test_csv_estructura_columnas_completa(tmp_path):
    """Verifica que todas las columnas esperadas están presentes en orden."""
    alerta = Alerta(
        tipo_regla="Test",
        descripcion="Test",
        cif="A12345678",
        importe=1000.0,
        contratos_contribuyentes=(),
    )

    exporter = ExportadorCSV()
    ruta = exporter.exportar([alerta], str(tmp_path), "test_structure.csv")

    filas_raw = _leer_csv_raw(Path(ruta))
    cabecera = filas_raw[0]

    columnas_esperadas = [
        "Tipo Regla",
        "Descripción",
        "CIF",
        "CIF Válido",
        "Importe (€)",
        "Objeto",
        "Adjudicatario",
        "CIF Adjudicatario",
        "Detalle",
        "Periodo",
        "Categoría",
        "Expedientes",
        "URLs origen",
        "Importes adjudicados reportados (EUR)",
        "Base de cálculo declarada",
        "Versiones usadas",
    ]

    assert cabecera == columnas_esperadas, f"Cabecera: {cabecera}"


def test_csv_indicadores_estructura_columnas_completa(tmp_path):
    """Verifica columnas del CSV de indicadores."""
    indicator = IndicadorRiesgo(
        regla="test",
        estado="INDICIO",
        descripcion="Test",
        subregla="3.1",
        organo="P2800700C",
        proveedor="A12345678",
        periodo="2025",
        categoria="servicios",
        expedientes=("EXP-1",),
        urls_origen=("https://ejemplo.es",),
        importe=1000.0,
        umbral="15000.00 EUR",
        evidencia="Test",
        configuracion="test",
        limitaciones="Test",
        contratos=(),
    )

    path = ExportadorIndicadoresRiesgoCSV().exportar([indicator], str(tmp_path), "test_ind_structure.csv")

    filas_raw = _leer_csv_raw(Path(path))
    cabecera = filas_raw[0]

    columnas_esperadas = [
        "Regla",
        "Subregla",
        "Estado",
        "Descripción",
        "Órgano",
        "Proveedor",
        "Periodo",
        "Categoría",
        "Expedientes",
        "URLs origen",
        "Importe EUR",
        "Umbral/configuración normativa",
        "Evidencia",
        "Configuración aplicada",
        "Limitaciones",
        "Versiones usadas",
    ]

    assert cabecera == columnas_esperadas, f"Cabecera: {cabecera}"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])