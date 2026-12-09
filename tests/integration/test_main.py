import csv
from types import SimpleNamespace

from src.infrastructure.repositories.contrato_memory_repository import ContratoMemoryRepository
from src.main import parse_args, run_application


class EmptyConfig:
    def __init__(self, report_dir):
        self.report_dir = report_dir

    def obtener_encoding(self):
        return "utf-8"

    def obtener_umbrales(self):
        return {
            "servicios": {
                "limite_inferior": 14000,
                "limite_superior": 14999.99,
                "acumulado_anual": 15000,
            },
            "obras": {
                "limite_inferior": 38000,
                "limite_superior": 39999.99,
                "acumulado_anual": 40000,
            },
        }

    def obtener_dias_ventana(self):
        return 90

    def obtener_indicadores_riesgo(self):
        return {
            "umbral_legal": {
                "lcsp": {
                    "vigente_desde": "2018-03-09",
                    "base_importe": "valor_estimado_sin_iva",
                    "suministros_servicios_eur": 15000,
                    "obras_eur": 40000,
                },
            },
            "indicadores_heuristicos": {
                "importes": {
                    "proximidad_porcentaje": 0.95,
                    "repeticiones_minimas": 2,
                },
                "acumulado_anual": {
                    "suministros_servicios_eur": 15000,
                    "obras_eur": 40000,
                },
                "fraccionamiento": {
                    "dias_ventana": 90,
                    "similitud_objeto_minima": 0.6,
                    "prefijo_cpv": 4,
                },
                "concentracion": {
                    "proporcion_minima": 0.5,
                    "adjudicaciones_minimas": 3,
                    "max_licitadores": 1,
                },
            },
        }

    def obtener_ruta_reportes(self):
        return str(self.report_dir)

    def obtener_ruta_xml(self):
        return "unused.xml"

    def obtener_fuentes_externas(self):
        return {}


def test_main_emits_empty_reports_when_year_has_no_eligible_contracts(
    tmp_path,
):
    config = EmptyConfig(tmp_path)
    repo = ContratoMemoryRepository()
    options = parse_args(["--placsp-year", "2025"])

    class FakePipeline:
        def ejecutar(self, year, config_path):
            return SimpleNamespace(
                repositorio=repo,
                errores=[],
                resumen_path=tmp_path / f"resumen_auditoria_{year}.json",
            )

    status = run_application(
        options,
        config_factory=lambda _path: config,
        placsp_pipeline=FakePipeline(),
        auditoria_exporter=lambda _repo, _config, name: tmp_path / name,
    )

    assert status == 0

    for filename in ("alertas.csv", "alertas_2025.csv"):
        with (tmp_path / filename).open(encoding="utf-8-sig", newline="") as file:
            rows = list(csv.reader(file))
        assert len(rows) == 1
        assert rows[0][0] == "Tipo Regla"

    with (tmp_path / "indicadores_riesgo_2025.csv").open(
        encoding="utf-8-sig",
        newline="",
    ) as file:
        rows = list(csv.DictReader(file))
    assert any(row["Regla"] == "pagos_ejecucion" and row["Estado"] == "NO_EVALUABLE" for row in rows)

    for filename, csv_filename in (
        ("visor_revision_2025.html", "indicadores_riesgo_2025.csv"),
        ("visor_revision.html", "indicadores_riesgo.csv"),
    ):
        html = (tmp_path / filename).read_text(encoding="utf-8")
        assert "Indicios" in html
        assert "Resultados sin hallazgos" in html
        assert "No evaluables" in html
        assert "Expedientes incompletos" in html
        assert 'data-tab-category="EXPEDIENTE_INCOMPLETO"' in html
        assert f'href="{csv_filename}"' in html


def test_parse_args_preserves_year_aliases_and_mode_flags():
    options = parse_args(
        [
            "--all-year",
            "2024",
            "--dry-run",
            "--incremental",
            "--limpiar-cache",
            "--other-option",
        ]
    )

    assert options.all_year == 2024
    assert options.dry_run
    assert options.incremental
    assert options.limpiar_cache


def test_incremental_flag_is_deprecated_and_dry_run_skips_final_exports(
    tmp_path,
    caplog,
):
    repo = ContratoMemoryRepository()

    class FakePipeline:
        called = False

        def ejecutar(self, year, config_path):
            self.called = True
            return SimpleNamespace(
                repositorio=repo,
                errores=[],
                resumen_path=tmp_path / f"resumen_auditoria_{year}.json",
            )

    pipeline = FakePipeline()

    def unexpected_export(*_args):
        raise AssertionError("dry-run no debe exportar informes finales")

    status = run_application(
        parse_args(
            [
                "--placsp-year",
                "2025",
                "--incremental",
                "--dry-run",
            ]
        ),
        config_factory=lambda _path: EmptyConfig(tmp_path),
        placsp_pipeline=pipeline,
        auditoria_exporter=unexpected_export,
    )

    assert status == 0
    assert pipeline.called
    assert "--incremental está obsoleta" in caplog.text


def test_pipeline_partial_errors_return_nonzero(tmp_path):
    class FakePipeline:
        def ejecutar(self, year, config_path):
            return SimpleNamespace(
                repositorio=ContratoMemoryRepository(),
                errores=["Mes 202501"],
                resumen_path=tmp_path / f"resumen_auditoria_{year}.json",
            )

    status = run_application(
        parse_args(["--placsp-year", "2025", "--dry-run"]),
        config_factory=lambda _path: EmptyConfig(tmp_path),
        placsp_pipeline=FakePipeline(),
    )

    assert status == 1


def test_pipeline_failure_returns_nonzero_with_injected_ports(tmp_path):
    class FakePipeline:
        def ejecutar(self, year, config_path):
            raise RuntimeError("fallo de descarga")

    status = run_application(
        parse_args(["--placsp-year", "2025"]),
        config_factory=lambda _path: EmptyConfig(tmp_path),
        placsp_pipeline=FakePipeline(),
        auditoria_exporter=lambda _repo, _config, name: tmp_path / name,
    )

    assert status == 1
