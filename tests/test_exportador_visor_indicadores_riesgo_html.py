import json

from src.domain.specifications.indicadores_riesgo import (
    DatosContratoIndicador,
    IndicadorRiesgo,
)
from src.domain.valueobjects.version_expediente import VersionExpediente
from src.infrastructure.repositories.exportador_visor_indicadores_riesgo_html import (
    ExportadorVisorIndicadoresRiesgoHTML,
)


def _indicator(
    status,
    *,
    rule="regla_prueba",
    description="Revisión",
    expedientes=("EXP-1",),
    urls=(),
    contracts=(),
):
    return IndicadorRiesgo(
        regla=rule,
        estado=status,
        descripcion=description,
        expedientes=expedientes,
        urls_origen=urls,
        contratos=contracts,
        evidencia="Evidencia de prueba",
        configuracion="Configuración de prueba",
        limitaciones="No determina ilegalidad",
    )


def _contract_reference(expediente, versions=()):
    return DatosContratoIndicador(
        expediente=expediente,
        organo="P2800700C",
        proveedor="A81883316",
        adjudicatario="Proveedor de prueba",
        objeto=f"Servicio {expediente}",
        fecha_adjudicacion="2025-01-01",
        categoria="servicios",
        codigo_procedimiento="6",
        etiqueta_procedimiento="Contrato menor",
        estado_procedimiento="reconocido",
        estado_adjudicacion="8",
        importe_adjudicado=None,
        valor_estimado=None,
        moneda="EUR",
        url_origen=f"https://contrataciondelestado.es/anuncio/{expediente}",
        versiones=versions,
    )


def test_exporta_visor_con_pestanas_conteos_y_csv_relativo(tmp_path):
    version = VersionExpediente(
        expediente="EXP-1",
        lote="",
        numero_version=1,
        identificador_anuncio=(
            "https://contrataciondelestado.es/sindicacion/"
            "licitacionesPerfilContratante/ANN-1"
        ),
        fecha_actualizacion="2025-02-01T10:00:00Z",
        estado_adjudicacion="8",
        importe_adjudicado=1250,
        moneda="EUR",
        adjudicatario_cif="A81883316",
        organo="P2800700C",
        url_origen=(
            "https://contrataciondelestado.es/wps/poc?"
            "uri=deeplink:detalle_licitacion&idEvl=ANN-1"
        ),
        seleccionada=True,
        motivo_seleccion="version_unica",
    )
    indicators = [
        _indicator(
            "INDICIO",
            contracts=(
                _contract_reference("EXP-1", (version,)),
                _contract_reference("EXP-2"),
            ),
        ),
        _indicator("INDICIO", description="Otro indicio"),
        _indicator("INDICIO", rule="expediente_incompleto"),
        _indicator("SIN_HALLAZGOS"),
        _indicator("NO_EVALUABLE"),
        _indicator("SIN_HALLAZGOS", rule="expediente_incompleto"),
        _indicator("NO_EVALUABLE", rule="expediente_incompleto"),
    ]

    path = ExportadorVisorIndicadoresRiesgoHTML().exportar(
        indicators,
        str(tmp_path),
        "revision.html",
        "indicadores_riesgo_2025.csv",
    )

    html = (tmp_path / "revision.html").read_text(encoding="utf-8")
    assert path == str(tmp_path / "revision.html")
    assert 'href="indicadores_riesgo_2025.csv"' in html
    assert 'data-tab-category="INDICIO"' in html
    assert 'data-tab-category="SIN_HALLAZGOS"' in html
    assert 'data-tab-category="NO_EVALUABLE"' in html
    assert 'data-tab-category="EXPEDIENTE_INCOMPLETO"' in html
    assert "Indicios<span class=\"count\">2</span>" in html
    assert "Resultados sin hallazgos<span class=\"count\">1</span>" in html
    assert "No evaluables<span class=\"count\">1</span>" in html
    assert "Expedientes incompletos<span class=\"count\">3</span>" in html
    assert "search.addEventListener(\"input\"," in html
    assert ".contract-table tbody tr { background: var(--bg-card); color: var(--text); }" in html
    assert "Versiones usadas" in html
    assert ".card:hover { max-height: none; }" not in html
    assert "max-width: 1600px" in html
    assert "makeSourceLink(version." not in html
    assert "const label = `v${version.numero_version}`;" in html
    assert 'versionItem.setAttribute("aria-describedby", "version-tooltip")' in html
    assert "className = \"version-tooltip-row\"" in html
    assert "new Date(version.fecha_actualizacion)" in html
    assert 'updatedAt.toLocaleString("es-ES")' in html
    assert "[\"Fecha de actualización\", updatedAtText]" in html
    assert "[\"Importe adjudicado\", importeText]" in html
    assert "versionTooltip.addEventListener(\"pointerenter\"" in html
    assert 'cell.append(" ✅")' in html

    start = html.index('<script id="viewer-data" type="application/json">')
    start += len('<script id="viewer-data" type="application/json">')
    end = html.index("</script>", start)
    embedded_data = json.loads(html[start:end])
    assert [row["expediente"] for row in embedded_data[0]["contracts"]] == [
        "EXP-1",
        "EXP-2",
    ]
    embedded_version = embedded_data[0]["contracts"][0]["versiones_usadas"][0]
    assert embedded_version["seleccionada"] is True
    assert embedded_version["identificador_anuncio"].endswith(
        "/sindicacion/licitacionesPerfilContratante/ANN-1"
    )
    assert embedded_version["url_origen"].startswith(
        "https://contrataciondelestado.es/wps/poc?uri=deeplink:detalle_licitacion"
    )
    assert [row["tab_category"] for row in embedded_data[2:3]] == [
        "EXPEDIENTE_INCOMPLETO",
    ]
    assert [row["tab_category"] for row in embedded_data[5:7]] == [
        "EXPEDIENTE_INCOMPLETO",
        "EXPEDIENTE_INCOMPLETO",
    ]


def test_visor_embebe_datos_seguros_y_urls_de_origen(tmp_path):
    indicator = _indicator(
        "INDICIO",
        description="__CATEGORIES__</script><script>alert(1)</script>",
        urls=(
            "https://contrataciondelestado.es/anuncio/EXP-1",
            "javascript:alert(1)",
        ),
    )
    ExportadorVisorIndicadoresRiesgoHTML().exportar(
        [indicator],
        str(tmp_path),
    )

    html = (tmp_path / "visor_revision.html").read_text(encoding="utf-8")
    start = html.index('<script id="viewer-data" type="application/json">')
    start += len('<script id="viewer-data" type="application/json">')
    end = html.index("</script>", start)
    embedded_data = json.loads(html[start:end])

    assert embedded_data[0]["urls_origen"] == list(indicator.urls_origen)
    assert embedded_data[0]["description"] == indicator.descripcion
    assert "\\u003c/script\\u003e" in html
    assert "</script><script>alert(1)" not in html
    assert 'url.protocol !== "https:" && url.protocol !== "http:"' in html


def test_visor_conserva_referencias_por_expediente_para_agrupacion(tmp_path):
    indicator = _indicator(
        "INDICIO",
        expedientes=("EXP-1", "EXP-2"),
        contracts=(
            _contract_reference("EXP-1"),
            _contract_reference("EXP-2"),
        ),
    )
    ExportadorVisorIndicadoresRiesgoHTML().exportar(
        [indicator],
        str(tmp_path),
        "revision.html",
    )

    html = (tmp_path / "revision.html").read_text(encoding="utf-8")
    start = html.index('<script id="viewer-data" type="application/json">')
    start += len('<script id="viewer-data" type="application/json">')
    end = html.index("</script>", start)
    embedded_data = json.loads(html[start:end])

    assert embedded_data[0]["expedientes"] == ["EXP-1", "EXP-2"]
    assert [contract["expediente"] for contract in embedded_data[0]["contracts"]] == [
        "EXP-1",
        "EXP-2",
    ]
