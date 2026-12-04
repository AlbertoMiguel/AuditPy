"""Exporta los contratos procesados por el flujo PLACSP a CSV."""

import csv
import logging
from pathlib import Path

from ...application.ports.configuracion_port import ConfiguracionPort
from ...application.ports.contrato_repository import ContratoRepository

logger = logging.getLogger(__name__)


def export_auditoria(
    repo: ContratoRepository,
    config: ConfiguracionPort,
    out_name: str = "auditoria_alcorcon_contratos.csv",
) -> Path:
    reportes = Path(config.obtener_ruta_reportes())
    reportes.mkdir(parents=True, exist_ok=True)
    ruta = reportes / out_name
    contratos = repo.obtener_todos()
    columns = list(vars(contratos[0])) if contratos else []
    with ruta.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for contrato in contratos:
            writer.writerow(vars(contrato))
    logger.info("Contratos exportados a: %s", ruta)
    return ruta
