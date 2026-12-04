import csv
import json
from src.infrastructure.repositories.exportador_resumen_placsp import (
    _exportar_resumen_ejecucion,
)
from src.infrastructure.repositories.exportador_auditoria_placsp import (
    export_auditoria,
)
from src.application.ports.contrato_repository import ContratoDTO
from src.infrastructure.adapters.placsp_atom_parser import PlacspAtomParser
from src.infrastructure.repositories.contrato_memory_repository import ContratoMemoryRepository


class ReportConfig:
    def __init__(self, report_dir):
        self.report_dir = report_dir

    def obtener_ruta_reportes(self):
        return str(self.report_dir)


def _contract(code: str, status: str) -> ContratoDTO:
    return ContratoDTO(
        id=f"EXP-{status}",
        identificador_expediente=f"EXP-{status}",
        cbc_company_id="A81883316",
        cbc_total_amount=100,
        cbc_issue_date="2025-01-01",
        cbc_contract_object="Servicio",
        codigo_procedimiento=code,
        codigo_procedimiento_original=f" {code} " if code else "",
        estado_codigo_procedimiento=status,
        es_contrato_menor=False,
    )


def test_contract_report_preserves_procedure_code_and_its_status(tmp_path):
    repo = ContratoMemoryRepository()
    no_code = _contract("", "no_informado")
    no_code.fecha_inicio_periodo_planificado = "2025-01-02"
    no_code.fecha_fin_periodo_planificado = "2025-12-31"
    repo.guardar(no_code)
    repo.guardar(_contract("77", "no_reconocido"))
    config = ReportConfig(tmp_path)

    path = export_auditoria(repo, config, "contracts.csv")

    with path.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    assert [
        (
            row["codigo_procedimiento"],
            row["codigo_procedimiento_original"],
            row["estado_codigo_procedimiento"],
        )
        for row in rows
    ] == [
        ("", "", "no_informado"),
        ("77", " 77 ", "no_reconocido"),
    ]
    assert rows[0]["fecha_inicio_periodo_planificado"] == "2025-01-02"
    assert rows[0]["fecha_fin_periodo_planificado"] == "2025-12-31"


def test_run_summary_exposes_missing_and_unknown_procedure_counts(tmp_path):
    config_path = tmp_path / "config.yaml"
    config_path.write_text("test: true\n", encoding="utf-8")
    parser = PlacspAtomParser({"P2800700C"}, 2025)
    parser.estadisticas.update(
        {
            "entradas_codigo_procedimiento_no_informado": 3,
            "entradas_codigo_procedimiento_no_reconocido": 2,
        }
    )
    repo = ContratoMemoryRepository()
    repo.guardar(_contract("", "no_informado"))
    repo.guardar(_contract("77", "no_reconocido"))

    summary_path = _exportar_resumen_ejecucion(
        year=2025,
        config=ReportConfig(tmp_path),
        config_path=config_path,
        repo=repo,
        atom_parser=parser,
        months_attempted=1,
        months_with_source=1,
        source_manifests={},
        files_found=1,
        files_processed=1,
        failed_files=[],
        failed_months=[],
    )

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    assert summary["procedure_code_counts"] == {
        "entries_without_code": 3,
        "entries_with_unrecognized_code": 2,
        "retained_records_without_code": 1,
        "retained_records_with_unrecognized_code": 1,
    }
    assert summary["records_retained"] == 2
    assert summary["minor_contracts_eligible"] == 0
    assert summary["warnings"][0].startswith("No se encontraron")
