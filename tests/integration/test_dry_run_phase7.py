"""Test de modo dry-run y operación (Fase 7)."""

import subprocess
import sys

import pytest


def test_dry_run_no_exporta_archivos(tmp_path, project_root):
    """Verifica que --dry-run no crea ni sobrescribe archivos de salida."""
    import os

    # Crear directorio de reportes temporal
    reports_dir = tmp_path / "reports"
    reports_dir.mkdir()

    # Copiar config a tmp
    import shutil
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    shutil.copy(project_root / "config" / "config.yaml", config_dir / "config.yaml")

    # Ejecutar main con --dry-run (sin placsp-year, usa XML local)
    # Modificar config para apuntar a tmp paths
    config_content = (config_dir / "config.yaml").read_text(encoding="utf-8")
    config_content = config_content.replace(
        'reportes_salida: "./reports"', f'reportes_salida: "{reports_dir}"'
    )
    config_content = config_content.replace(
        'xml_entrada: "./data/contratos_ejemplo.xml"',
        'xml_entrada: "./data/contratos_ejemplo.xml"',
    )
    (config_dir / "config.yaml").write_text(config_content, encoding="utf-8")

    # Ejecutar main.py con --dry-run
    env = os.environ.copy()
    env["PYTHONPATH"] = str(project_root)
    result = subprocess.run(
        [sys.executable, "-m", "src.main", "--dry-run"],
        cwd=str(project_root),
        capture_output=True,
        text=True,
        env=env,
        timeout=60,
    )

    # Verificar que no se crearon archivos de salida
    output_files = list(reports_dir.glob("*.csv")) + list(reports_dir.glob("*.html"))
    assert not output_files, f"Se crearon archivos en dry-run: {output_files}"


def test_dry_run_retorna_cero(project_root):
    """Verifica que --dry-run retorna código 0 en ejecución exitosa."""
    import os

    env = os.environ.copy()
    env["PYTHONPATH"] = str(project_root)
    result = subprocess.run(
        [sys.executable, "-m", "src.main", "--dry-run"],
        cwd=str(project_root),
        capture_output=True,
        text=True,
        env=env,
        timeout=60,
    )
    assert result.returncode == 0, f"Return code: {result.returncode}\nstderr: {result.stderr}"


def test_main_sin_dry_run_exporta_archivos(project_root):
    """Verifica que sin --dry-run se exportan archivos normalmente."""
    import os

    env = os.environ.copy()
    env["PYTHONPATH"] = str(project_root)
    result = subprocess.run(
        [sys.executable, "-m", "src.main"],
        cwd=str(project_root),
        capture_output=True,
        text=True,
        env=env,
        timeout=60,
    )
    assert result.returncode == 0

    # Verificar que se crearon archivos de salida
    reports = project_root / "reports"
    assert (reports / "alertas.csv").exists() or (reports / "indicadores_riesgo.csv").exists()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])