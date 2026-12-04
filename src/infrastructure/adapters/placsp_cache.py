"""Operaciones sobre la caché local de extracción PLACSP."""

import shutil
from pathlib import Path
from typing import Protocol


class _ConfiguracionCache(Protocol):
    def obtener_cache_persistente(self) -> str:
        ...


def limpiar_cache_persistente(
    config: _ConfiguracionCache,
    project_root: Path,
) -> tuple[Path, bool]:
    cache_dir = Path(config.obtener_cache_persistente())
    if not cache_dir.is_absolute():
        cache_dir = project_root / cache_dir
    if not cache_dir.exists():
        return cache_dir, False
    shutil.rmtree(cache_dir)
    return cache_dir, True
