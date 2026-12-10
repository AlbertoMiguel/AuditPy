import io
import json
import zipfile

import pytest

from src.infrastructure.adapters import configuracion_impl, placsp_atom_parser
from src.infrastructure.adapters import placsp_pipeline
from src.infrastructure.repositories.contrato_memory_repository import (
    ContratoMemoryRepository,
)


class _DownloadResponse(io.BytesIO):
    headers = {}
    fp = None

    def __init__(self, content: bytes):
        super().__init__(content)
        self.fp = self


def test_download_retries_use_exponential_backoff_without_waiting(
    tmp_path,
    monkeypatch,
):
    import urllib.request

    attempts = []
    delays = []

    def fake_urlopen(_request, timeout):
        attempts.append(timeout)
        if len(attempts) < 3:
            raise OSError("temporary network error")
        return _DownloadResponse(b"archive")

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(placsp_pipeline.time, "sleep", delays.append)
    destination = tmp_path / "source.zip"

    placsp_pipeline.download_file_stream(
        "https://example.test/source.zip",
        destination,
        timeout=7,
        max_retries=3,
        retry_delay=0.25,
        backoff_factor=2,
    )

    assert attempts == [7, 7, 7]
    assert delays == [0.25, 0.5]
    assert destination.read_bytes() == b"archive"


def test_download_rejects_retry_count_below_one(tmp_path):
    with pytest.raises(ValueError, match="al menos 1"):
        placsp_pipeline.download_file_stream(
            "https://example.test/source.zip",
            tmp_path / "source.zip",
            max_retries=0,
        )


def test_invalid_manifest_is_not_trusted(tmp_path, monkeypatch):
    monkeypatch.setattr(placsp_pipeline, "PROJECT_ROOT", tmp_path)
    zip_path = tmp_path / "source.zip"
    extraction_dir = tmp_path / "data" / "placsp_202501"
    extraction_dir.mkdir(parents=True)
    (extraction_dir / ".auditpy_source.json").write_text("{invalid", encoding="utf-8")
    (extraction_dir / "stale.atom").write_text("stale", encoding="utf-8")
    with zipfile.ZipFile(zip_path, "w") as archive:
        archive.writestr("feed.atom", "current")

    signature = {
        "size": zip_path.stat().st_size,
        "mtime_ns": zip_path.stat().st_mtime_ns,
        "zip_sha256": placsp_pipeline._sha256_file(zip_path),
        "parser_version": placsp_pipeline.ATOM_PARSER_VERSION,
    }
    prepared = placsp_pipeline._prepare_extraction(
        zip_path,
        extraction_dir,
        "202501",
        signature,
    )

    assert prepared != extraction_dir
    assert (prepared / "feed.atom").read_text(encoding="utf-8") == "current"
    assert not (prepared / "stale.atom").exists()


class _RunConfig:
    def __init__(self, report_dir):
        self.report_dir = report_dir

    def obtener_cifs_organo(self):
        return []

    def obtener_ruta_reportes(self):
        return str(self.report_dir)

    def obtener_max_reintentos(self):
        return 3

    def obtener_retry_delay(self):
        return 0

    def obtener_backoff_factor(self):
        return 2

    def obtener_timeout_descarga(self):
        return 1


class _Parser:
    def __init__(self, *_args):
        self.estadisticas = {}


def test_run_year_summary_keeps_stage_path_and_failure_cause(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(placsp_pipeline, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(placsp_pipeline, "_start_live", lambda: None)
    monkeypatch.setattr(placsp_pipeline, "_stop_live", lambda: None)
    monkeypatch.setattr(placsp_pipeline, "_progress_bar", lambda *_args: None)
    monkeypatch.setattr(configuracion_impl, "ConfiguracionImpl", lambda _path: _RunConfig(tmp_path / "reports"))
    monkeypatch.setattr(placsp_atom_parser, "PlacspAtomParser", _Parser)

    for month in range(1, 13):
        zip_path = tmp_path / "data" / f"LICITACIONES_2025{month:02d}.zip"
        zip_path.parent.mkdir(parents=True, exist_ok=True)
        if month == 2:
            zip_path.write_bytes(b"not a zip")
        else:
            with zipfile.ZipFile(zip_path, "w") as archive:
                archive.writestr("feed.atom", "<feed />")

    def fail_first_month(path, **_kwargs):
        if "placsp_202501" in str(path):
            raise RuntimeError("malformed announcement")
        return ContratoMemoryRepository()

    monkeypatch.setattr(placsp_pipeline, "process_xml_file", fail_first_month)

    result = placsp_pipeline.run_year(2025)
    summary = json.loads(result.resumen_path.read_text(encoding="utf-8"))

    assert summary["failed_months"] == ["202502"]
    assert len(summary["failed_files"]) == 1
    assert [detail["stage"] for detail in summary["failure_details"]] == [
        "extraction",
        "parsing",
    ]
    assert summary["failure_details"][0]["path"].endswith("202502.zip")
    assert summary["failure_details"][0]["error"]
    assert summary["failure_details"][1]["path"].endswith("feed.atom")
    assert summary["failure_details"][1]["error"] == "malformed announcement"
