"""Punto de entrada del sistema de auditoría fiscal.

Flujo documentado en README:
  1. Cargar configuración (config/config.yaml)
  2. Parsear XML de entrada (data/contratos_ejemplo.xml)
  3. Contar contratos procesados
  4. Generar alertas (3 reglas de fraccionamiento)
  5. Exportar alertas a reports/alertas.csv

Opción:
  --placsp-year YEAR : descarga y procesa los ZIP mensuales PLACSP para YEAR,
                       y genera las alertas sobre esos contratos en lugar del XML local.
"""

import logging
import argparse
from pathlib import Path

from src.infrastructure.adapters.xml_stream_parser import XMLStreamParser
from src.infrastructure.adapters.configuracion_impl import ConfiguracionImpl
from src.infrastructure.repositories.contrato_memory_repository import ContratoMemoryRepository
from src.infrastructure.repositories.exportador_csv import ExportadorCSV
from src.application.usecases.analizar_xml_usecase import AnalizarXmlUseCase, AnalizarXmlInput
from src.application.usecases.generar_informe_alertas_usecase import GenerarInformeAlertasUseCase
from src.application.usecases.generar_informe_indicadores_riesgo_usecase import (
    GenerarInformeIndicadoresRiesgoUseCase,
)
from src.infrastructure.repositories.exportador_indicadores_riesgo_csv import (
    ExportadorIndicadoresRiesgoCSV,
)
from src.infrastructure.repositories.exportador_visor_indicadores_riesgo_html import (
    ExportadorVisorIndicadoresRiesgoHTML,
)


import colorama
colorama.init(autoreset=True)

class ColoredFormatter(logging.Formatter):
    COLORS = {
        logging.DEBUG: "\033[36m",     # cyan
        logging.INFO: "\033[32m",      # green
        logging.WARNING: "\033[33m",    # yellow/orange
        logging.ERROR: "\033[31m",      # red
        logging.CRITICAL: "\033[35m",   # magenta
    }
    RESET = "\033[0m"

    def format(self, record):
        color = self.COLORS.get(record.levelno, "")
        record.levelname = f"{color}{record.levelname}{self.RESET}"
        return super().format(record)

# Configurar logging
handler = logging.StreamHandler()
handler.setFormatter(ColoredFormatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s'))
logging.basicConfig(level=logging.INFO, handlers=[handler])
logger = logging.getLogger(__name__)


def main():
    """Orquesta la ejecución completa del sistema de auditoría."""

    # parsear args simples
    parser_args = argparse.ArgumentParser(add_help=False)
    parser_args.add_argument('--placsp-year', type=int, help='Año para descargar y procesar PLACSP (ej. 2025)')
    parser_args.add_argument('--all-year', type=int, help='Alias de --placsp-year')
    parser_args.add_argument('--dry-run', action='store_true', help='Modo validación: ejecuta sin exportar/sobrescribir informes')
    parser_args.add_argument('--incremental', action='store_true', help='Modo incremental: reutiliza caché de extracción cuando sea posible')
    parser_args.add_argument('--limpiar-cache', action='store_true', help='Limpia la caché persistente de contratos extraídos')
    parsed, _ = parser_args.parse_known_args()
    placsp_year = parsed.placsp_year or parsed.all_year
    dry_run = parsed.dry_run
    incremental = parsed.incremental
    limpiar_cache = parsed.limpiar_cache

    if limpiar_cache:
        import shutil
        config_path = Path(__file__).resolve().parents[1] / "config" / "config.yaml"
        config = ConfiguracionImpl(str(config_path))
        cache_dir = Path(config.obtener_cache_persistente())
        if not cache_dir.is_absolute():
            cache_dir = Path(__file__).resolve().parents[1] / cache_dir
        if cache_dir.exists():
            shutil.rmtree(cache_dir)
            logger.info(f"Caché persistente eliminada: {cache_dir}")
        else:
            logger.info(f"No existe caché persistente en: {cache_dir}")
        return 0

    logger.info("=" * 60)
    logger.info("Sistema de Auditoría Fiscal - Inicio")
    logger.info("=" * 60)

    try:
        # 1. Cargar configuración
        logger.info("Cargando configuración...")
        config_path = Path(__file__).resolve().parents[1] / "config" / "config.yaml"
        config = ConfiguracionImpl(str(config_path))

        # 2. Crear componentes
        parser = XMLStreamParser(encoding=config.obtener_encoding())
        repositorio = ContratoMemoryRepository()
        input_usecase = AnalizarXmlInput(
            configuracion=config,
            repositorio=repositorio,
            parser=parser
        )
        usecase_analizar = AnalizarXmlUseCase(input_usecase)
        errores_pipeline = []

        # 3. Fuente de datos: pipeline PLACSP (año indicado) O XML local (README)
        if placsp_year:
            logger.info(f"Iniciando pipeline PLACSP para el año {placsp_year}")
            try:
                from scripts.download_and_filter_placsp import run_year as run_placsp_year
                from scripts.download_and_filter_placsp import export_auditoria
                resultado_placsp = run_placsp_year(
                    int(placsp_year),
                    config_path=str(config_path),
                )
                repo_placsp = resultado_placsp.repositorio
                errores_pipeline = resultado_placsp.errores
                if repo_placsp.obtener_count():
                    for c in repo_placsp.obtener_todos():
                        repositorio.guardar(c)
                    logger.info("Contratos PLACSP cargados: %s", repo_placsp.obtener_count())
                    if not dry_run:
                        ruta_auditoria = export_auditoria(
                            repo_placsp,
                            config,
                            f"auditoria_{placsp_year}_contratos.csv",
                        )
                        logger.info(f"Contratos exportados a: {ruta_auditoria}")
                    else:
                        logger.info("Modo dry-run: se omiten las exportaciones de contratos.")
                else:
                    if not dry_run:
                        export_auditoria(
                            repo_placsp,
                            config,
                            f"auditoria_{placsp_year}_contratos.csv",
                        )
                    logger.warning(
                        "No hay contratos elegibles para %s; se generan salidas vacías y resumen.",
                        placsp_year,
                    )
            except Exception as e:
                logger.error(f"El pipeline PLACSP falló: {e}")
                return 1
        else:
            # Flujo local documentado en README
            ruta_xml = config.obtener_ruta_xml()
            logger.info(f"Ruta XML: {ruta_xml}")
            logger.info(f"Iniciando parseo streaming de: {ruta_xml}")
            contratos_procesados = usecase_analizar.ejecutar()
            logger.info(f"Contratos procesados: {contratos_procesados}")

        # 4. Generar alertas
        logger.info("Generando alertas...")
        usecase_alertas = GenerarInformeAlertasUseCase(
            repositorio,
            config,
            periodo_anio=placsp_year,
        )
        alertas = usecase_alertas.ejecutar()
        logger.info(f"Alertas detectadas: {len(alertas)}")

        # 5. Exportar resultados a reports/alertas.csv
        ruta_reportes = config.obtener_ruta_reportes()
        Path(ruta_reportes).mkdir(parents=True, exist_ok=True)
        exportador = ExportadorCSV()
        if dry_run:
            logger.info("Modo dry-run: se omiten las exportaciones de alertas.")
            ruta_salida = None
        else:
            ruta_salida = exportador.exportar(alertas, ruta_reportes)
            if placsp_year:
                ruta_anual = exportador.exportar(
                    alertas,
                    ruta_reportes,
                    f"alertas_{placsp_year}.csv",
                )
                logger.info(f"Alertas anuales exportadas a: {ruta_anual}")
            logger.info(f"Alertas exportadas a: {ruta_salida} ({len(alertas)} registros)")

        indicadores = GenerarInformeIndicadoresRiesgoUseCase(
            repositorio,
            config,
        ).ejecutar()
        exportador_indicadores = ExportadorIndicadoresRiesgoCSV()
        nombre_indicadores = (
            f"indicadores_riesgo_{placsp_year}.csv"
            if placsp_year
            else "indicadores_riesgo.csv"
        )
        if dry_run:
            logger.info("Modo dry-run: se omiten las exportaciones de indicadores.")
        else:
            exportador_indicadores.exportar(
                indicadores,
                ruta_reportes,
                nombre_indicadores,
            )
            exportador_visor = ExportadorVisorIndicadoresRiesgoHTML()
            exportador_visor.exportar(
                indicadores,
                ruta_reportes,
                (
                    f"visor_revision_{placsp_year}.html"
                    if placsp_year
                    else "visor_revision.html"
                ),
                nombre_indicadores,
            )
            if placsp_year:
                exportador_indicadores.exportar(
                    indicadores,
                    ruta_reportes,
                    "indicadores_riesgo.csv",
                )
                exportador_visor.exportar(
                    indicadores,
                    ruta_reportes,
                    "visor_revision.html",
                    "indicadores_riesgo.csv",
                )
        if not alertas:
            logger.info("No se detectaron alertas.")

        logger.info("=" * 60)
        logger.info("Proceso completado exitosamente")
        logger.info("=" * 60)

        if errores_pipeline:
            logger.error("Pipeline finalizado con %s errores de procesamiento.", len(errores_pipeline))
            return 1
        return 0

    except Exception as e:
        logger.error(f"Error fatal: {e}", exc_info=True)
        return 1


if __name__ == "__main__":
    import sys
    sys.exit(main())
