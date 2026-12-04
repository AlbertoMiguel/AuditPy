"""Compatibilidad para las importaciones anteriores del pipeline PLACSP."""

from src.infrastructure.adapters.placsp_pipeline import (
    ATOM_PARSER_VERSION,
    CHUNK_SIZE,
    PlacspPipelineAdapter,
    ResultadoEjecucionAnual,
    download_file_stream,
    extract_zip,
    merge_repos,
    process_xml_file,
    run_year,
)
from src.infrastructure.repositories.exportador_auditoria_placsp import (
    export_auditoria,
)
from src.infrastructure.repositories.exportador_resumen_placsp import (
    _exportar_resumen_ejecucion,
)

__all__ = [
    "ATOM_PARSER_VERSION",
    "CHUNK_SIZE",
    "PlacspPipelineAdapter",
    "ResultadoEjecucionAnual",
    "download_file_stream",
    "export_auditoria",
    "extract_zip",
    "merge_repos",
    "process_xml_file",
    "run_year",
]
