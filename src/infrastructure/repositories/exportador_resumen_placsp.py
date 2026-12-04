"""Persiste el resumen de ejecución del pipeline PLACSP."""

import json
import logging
from collections.abc import Mapping
from pathlib import Path
from typing import Protocol

from ...application.ports.configuracion_port import ConfiguracionPort
from ...application.ports.contrato_repository import ContratoRepository

logger = logging.getLogger(__name__)

__all__ = ["exportar_resumen_ejecucion", "_exportar_resumen_ejecucion"]


class _ParserConEstadisticas(Protocol):
    @property
    def estadisticas(self) -> Mapping[str, int]:
        ...


def exportar_resumen_ejecucion(
    year: int,
    config: ConfiguracionPort,
    config_path: str | Path,
    *,
    repo: ContratoRepository | None = None,
    atom_parser: _ParserConEstadisticas | None = None,
    warnings: list[str] | None = None,
    **kwargs: object,
) -> Path:
    reportes = Path(config.obtener_ruta_reportes())
    reportes.mkdir(parents=True, exist_ok=True)
    summary_path = reportes / f"resumen_{year}.json"
    summary: dict[str, object] = {"year": year, "config": str(config_path)}

    stats = atom_parser.estadisticas if atom_parser is not None else {}
    entries_without = stats.get("entradas_codigo_procedimiento_no_informado", 0)
    entries_unrecognized = stats.get("entradas_codigo_procedimiento_no_reconocido", 0)

    retained_without = 0
    retained_unrecognized = 0
    contracts = repo.obtener_todos() if repo is not None else []
    for contrato in contracts:
        code = getattr(contrato, "codigo_procedimiento", "")
        status = getattr(contrato, "estado_codigo_procedimiento", "")
        if not code:
            retained_without += 1
        elif status == "no_reconocido":
            retained_unrecognized += 1

    procedure_code_counts = {
        "entries_without_code": entries_without,
        "entries_with_unrecognized_code": entries_unrecognized,
        "retained_records_without_code": retained_without,
        "retained_records_with_unrecognized_code": retained_unrecognized,
    }

    records_retained = len(contracts)
    minor_eligible = 0
    for contrato in contracts:
        if getattr(contrato, "es_contrato_menor", False):
            minor_eligible += 1

    if not warnings:
        if minor_eligible == 0:
            warnings = ["No se encontraron contratos menores elegibles"]
        elif records_retained == 0:
            warnings = ["No se encontraron contratos elegibles"]

    summary["procedure_code_counts"] = procedure_code_counts
    summary["records_retained"] = records_retained
    summary["minor_contracts_eligible"] = minor_eligible
    summary["warnings"] = warnings

    for key, value in kwargs.items():
        if key not in ("repo", "atom_parser", "warnings"):
            try:
                json.dumps(value)
                summary[key] = value
            except (TypeError, ValueError):
                continue

    summary_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    logger.info("Resumen de ejecucion guardado en %s", summary_path)
    return summary_path


_exportar_resumen_ejecucion = exportar_resumen_ejecucion
