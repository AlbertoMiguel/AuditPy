import json
import zipfile

import pytest

from src.infrastructure.adapters import placsp_pipeline


def _write_zip(path, filename, content):
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(filename, content)


def _signature(zip_path, parser_version="5"):
    stat = zip_path.stat()
    return {
        "size": stat.st_size,
        "mtime_ns": stat.st_mtime_ns,
        "zip_sha256": placsp_pipeline._sha256_file(zip_path),
        "parser_version": parser_version,
    }


def test_changed_source_uses_extraction_for_new_zip(tmp_path, monkeypatch):
    monkeypatch.setattr(placsp_pipeline, "PROJECT_ROOT", tmp_path)
    zip_path = tmp_path / "source.zip"
    extraction_dir = tmp_path / "data" / "placsp_202501"
    zip_path.parent.mkdir(parents=True, exist_ok=True)

    _write_zip(zip_path, "feed.atom", "old source")
    old_dir = placsp_pipeline._prepare_extraction(
        zip_path,
        extraction_dir,
        "202501",
        _signature(zip_path),
    )

    _write_zip(zip_path, "feed.atom", "new source")
    new_dir = placsp_pipeline._prepare_extraction(
        zip_path,
        extraction_dir,
        "202501",
        _signature(zip_path),
    )

    assert new_dir != old_dir
    assert (new_dir / "feed.atom").read_text(encoding="utf-8") == "new source"
    assert (old_dir / "feed.atom").read_text(encoding="utf-8") == "old source"


def test_unmanifested_extraction_is_not_trusted(tmp_path, monkeypatch):
    monkeypatch.setattr(placsp_pipeline, "PROJECT_ROOT", tmp_path)
    zip_path = tmp_path / "source.zip"
    extraction_dir = tmp_path / "data" / "placsp_202501"
    extraction_dir.mkdir(parents=True)
    (extraction_dir / "stale.atom").write_text("partial old extraction", encoding="utf-8")
    _write_zip(zip_path, "feed.atom", "complete source")

    prepared_dir = placsp_pipeline._prepare_extraction(
        zip_path,
        extraction_dir,
        "202501",
        _signature(zip_path),
    )

    assert prepared_dir != extraction_dir
    assert (prepared_dir / "feed.atom").read_text(encoding="utf-8") == "complete source"
    assert not (prepared_dir / "stale.atom").exists()


def test_partial_extraction_is_retried_without_reusing_partial_files(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(placsp_pipeline, "PROJECT_ROOT", tmp_path)
    zip_path = tmp_path / "source.zip"
    extraction_dir = tmp_path / "data" / "placsp_202501"
    _write_zip(zip_path, "feed.atom", "complete source")
    signature = _signature(zip_path)
    extract_zip = placsp_pipeline.extract_zip

    def fail_after_partial_extract(_zip_path, target_dir):
        target_dir.mkdir(parents=True, exist_ok=True)
        (target_dir / "partial.atom").write_text("partial", encoding="utf-8")
        raise zipfile.BadZipFile("interrupted extraction")

    monkeypatch.setattr(placsp_pipeline, "extract_zip", fail_after_partial_extract)
    with pytest.raises(zipfile.BadZipFile):
        placsp_pipeline._prepare_extraction(
            zip_path,
            extraction_dir,
            "202501",
            signature,
        )

    monkeypatch.setattr(placsp_pipeline, "extract_zip", extract_zip)
    prepared_dir = placsp_pipeline._prepare_extraction(
        zip_path,
        extraction_dir,
        "202501",
        signature,
    )

    assert (prepared_dir / "feed.atom").read_text(encoding="utf-8") == "complete source"
    assert not (prepared_dir / "partial.atom").exists()
    assert (prepared_dir / ".auditpy_source.json").is_file()


def test_parser_version_change_updates_manifest_without_reextracting(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(placsp_pipeline, "PROJECT_ROOT", tmp_path)
    zip_path = tmp_path / "source.zip"
    extraction_dir = tmp_path / "data" / "placsp_202501"
    extraction_dir.mkdir(parents=True)
    (extraction_dir / "legacy.atom").write_text("unverified", encoding="utf-8")
    _write_zip(zip_path, "feed.atom", "source")
    first_signature = _signature(zip_path, parser_version="5")
    prepared_dir = placsp_pipeline._prepare_extraction(
        zip_path,
        extraction_dir,
        "202501",
        first_signature,
    )

    def unexpected_extract(*_args):
        raise AssertionError("la extracción del ZIP no depende de la versión del parser")

    monkeypatch.setattr(placsp_pipeline, "extract_zip", unexpected_extract)
    updated_signature = _signature(zip_path, parser_version="6")
    reused_dir = placsp_pipeline._prepare_extraction(
        zip_path,
        extraction_dir,
        "202501",
        updated_signature,
    )

    manifest = json.loads(
        (reused_dir / ".auditpy_source.json").read_text(encoding="utf-8")
    )
    assert reused_dir == prepared_dir
    assert manifest["parser_version"] == "6"
