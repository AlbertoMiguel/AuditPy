"""Exportador CSV de indicadores de riesgo y estados de evaluabilidad."""

import csv
import logging
from pathlib import Path

from ...domain.specifications.indicadores_riesgo import IndicadorRiesgo
from ...utils.versiones import serializar_versiones

logger = logging.getLogger(__name__)


class ExportadorIndicadoresRiesgoCSV:
    """Escribe un informe separado para no modificar las alertas existentes."""

    def exportar(
        self,
        indicadores: list[IndicadorRiesgo],
        ruta_salida: str,
        nombre_archivo: str = "indicadores_riesgo.csv",
    ) -> str:
        directorio = Path(ruta_salida)
        directorio.mkdir(parents=True, exist_ok=True)
        ruta = directorio / nombre_archivo
        with ruta.open("w", newline="", encoding="utf-8-sig") as file:
            writer = csv.writer(file)
            writer.writerow([
                "Regla",
                "Subregla",
                "Estado",
                "Descripción",
                "Órgano",
                "Proveedor",
                "Periodo",
                "Categoría",
                "Expedientes",
                "URLs origen",
                "Importe EUR",
                "Umbral/configuración normativa",
                "Evidencia",
                "Configuración aplicada",
                "Limitaciones",
                "Versiones usadas",
            ])
            for indicador in indicadores:
                writer.writerow([
                    indicador.regla,
                    indicador.subregla,
                    indicador.estado,
                    indicador.descripcion,
                    indicador.organo,
                    indicador.proveedor,
                    indicador.periodo,
                    indicador.categoria,
                    ";".join(indicador.expedientes),
                    ";".join(indicador.urls_origen),
                    f"{indicador.importe:.2f}" if indicador.importe is not None else "",
                    indicador.umbral,
                    indicador.evidencia,
                    indicador.configuracion,
                    indicador.limitaciones,
                    serializar_versiones(indicador.versiones_usadas),
                ])
        logger.info("Indicadores de riesgo exportados a %s (%s filas)", ruta, len(indicadores))
        return str(ruta)
