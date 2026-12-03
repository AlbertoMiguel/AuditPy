"""Clasificación CPV versionada por división."""

from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Sequence

import yaml


_CATEGORIES = {"obras", "suministros", "servicios"}
_DEFAULT_MAPPING_PATH = Path(__file__).resolve().parents[3] / "config" / "cpv_mapping.yaml"


@dataclass(frozen=True)
class CPVMapping:
    """Mapea divisiones CPV a categorías de contrato."""

    version: str
    divisions: Mapping[str, str]

    @classmethod
    def from_yaml(cls, path: Path | None = None) -> "CPVMapping":
        mapping_path = path or _DEFAULT_MAPPING_PATH
        with mapping_path.open(encoding="utf-8") as mapping_file:
            data = yaml.safe_load(mapping_file)

        if not isinstance(data, dict):
            raise ValueError(f"El mapeo CPV debe ser un objeto YAML: {mapping_path}")
        version = data.get("version")
        divisions = data.get("divisiones")
        if not isinstance(version, str) or not version.strip():
            raise ValueError(f"Falta una versión CPV válida en {mapping_path}")
        if not isinstance(divisions, dict) or not divisions:
            raise ValueError(f"Falta el mapa de divisiones CPV en {mapping_path}")

        validated_divisions: dict[str, str] = {}
        for division, category in divisions.items():
            if not isinstance(division, str) or len(division) != 2 or not division.isdigit():
                raise ValueError(f"División CPV inválida: {division!r}")
            if not isinstance(category, str) or category not in _CATEGORIES:
                raise ValueError(f"Categoría CPV inválida para {division}: {category!r}")
            validated_divisions[division] = category

        return cls(version=version.strip(), divisions=validated_divisions)

    def clasificar(self, cpv_codes: Sequence[str]) -> tuple[str, str]:
        """Devuelve categoría y método; los CPV mixtos no se fuerzan a una categoría."""
        divisions = {
            code[:2]
            for code in cpv_codes
            if isinstance(code, str) and len(code) == 8 and code.isdigit()
        }
        unmapped_divisions = divisions - self.divisions.keys()
        if unmapped_divisions:
            return "desconocido", "CPV.division_unmapped"

        categories = {
            self.divisions[division]
            for division in divisions
        }
        if len(categories) > 1:
            return "desconocido", "CPV.division_conflict"
        if not categories:
            return "desconocido", ""
        return categories.pop(), "CPV.division"
