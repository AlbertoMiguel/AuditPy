"""Serialización común del historial de versiones para informes."""

import json
from collections.abc import Iterable

from ..domain.valueobjects.version_expediente import VersionExpediente


def serializar_versiones(versiones: Iterable[VersionExpediente]) -> str:
    return json.dumps(
        [version.como_dict() for version in versiones],
        ensure_ascii=False,
        separators=(",", ":"),
    )
