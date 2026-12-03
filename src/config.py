"""Gestor de rutas del proyecto: todas las rutas se resuelven de forma absoluta
respecto a la raiz del proyecto (D:\\AuditPy), independientemente del cwd.
"""

from pathlib import Path
from typing import Optional

# Raíz del proyecto: el directorio que contiene src/, config/, data/, reports/
ROOT_DIR: Path = Path(__file__).resolve().parents[1]


def project_root() -> Path:
    """Retorna la ruta absoluta de la raíz del proyecto."""
    return ROOT_DIR


def data_dir(subpath: Optional[str] = None) -> Path:
    """Ruta absoluta a data/ o a un subdirectorio/data."""
    p = ROOT_DIR / "data"
    if subpath:
        p = p / subpath
    return p


def reports_dir(subpath: Optional[str] = None) -> Path:
    """Ruta absoluta a reports/ o a un subdirectorio/reports."""
    p = ROOT_DIR / "reports"
    if subpath:
        p = p / subpath
    return p


def config_dir(subpath: Optional[str] = None) -> Path:
    """Ruta absoluta a config/ o a un subdirectorio/config."""
    p = ROOT_DIR / "config"
    if subpath:
        p = p / subpath
    return p


def src_dir(subpath: Optional[str] = None) -> Path:
    """Ruta absoluta a src/ o a un subdirectorio/src."""
    p = ROOT_DIR / "src"
    if subpath:
        p = p / subpath
    return p


def resolve_path(relative_path: str) -> Path:
    """Convierte una ruta relativa (ej. './data/contratos.xml') en absoluta
    respecto a la raíz del proyecto. Si la ruta ya es absoluta, la retorna
    tal cual.
    """
    p = Path(relative_path)
    if p.is_absolute():
        return p
    # Resolver respecto a la raíz del proyecto
    return (ROOT_DIR / p).resolve()