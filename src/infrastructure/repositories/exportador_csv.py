"""Exportador de alertas a CSV."""

import csv
import logging
from typing import List
from pathlib import Path
from ...application.usecases.generar_informe_alertas_usecase import Alerta
from ...utils.versiones import serializar_versiones

logger = logging.getLogger(__name__)


class ExportadorCSV:
    """Exporta alertas a archivo CSV."""

    def exportar(self, alertas: List[Alerta], ruta_salida: str, nombre_archivo: str = "alertas.csv") -> str:
        """Exporta alertas a CSV y retorna la ruta del archivo generado."""
        directorio = Path(ruta_salida)
        directorio.mkdir(parents=True, exist_ok=True)
        ruta_completa = directorio / nombre_archivo

        try:
            with ruta_completa.open('w', newline='', encoding='utf-8-sig') as f:
                writer = csv.writer(f)
                # Cabecera
                writer.writerow([
                    'Tipo Regla',
                    'Descripción',
                    'CIF',
                    'CIF Válido',
                    'Importe (€)',
                    'Objeto',
                    'Adjudicatario',
                    'CIF Adjudicatario',
                    'Detalle',
                    'Periodo',
                    'Categoría',
                    'Expedientes',
                    'URLs origen',
                    'Importes adjudicados reportados (EUR)',
                    'Base de cálculo declarada',
                    'Versiones usadas',
                ])
                # Datos
                for alerta in alertas:
                    writer.writerow([
                        alerta.tipo_regla,
                        alerta.descripcion,
                        alerta.cif,
                        'True' if getattr(alerta, 'cif_valido', False) else 'False',
                        f"{alerta.importe:.2f}",
                        alerta.objeto,
                        alerta.adjudicatario_nombre,
                        alerta.adjudicatario_cif,
                        alerta.detalle,
                        alerta.anno or '',
                        alerta.categoria,
                        ';'.join(alerta.expedientes),
                        ';'.join(alerta.urls_origen),
                        ';'.join(
                            f"{contrato.identificador_expediente or contrato.id}={importe:.2f}"
                            if (importe := (
                                getattr(contrato, "importe_adjudicado_neto", None)
                                if getattr(contrato, "importe_adjudicado_neto", None) is not None
                                else contrato.cbc_total_amount
                            )) is not None
                            else ""
                            for contrato in alerta.contratos_contribuyentes
                        ),
                        getattr(alerta, "base_calculo", ""),
                        serializar_versiones(getattr(alerta, "versiones_usadas", ())),
                    ])

            logger.info(f"Alertas exportadas a: {ruta_completa} ({len(alertas)} registros)")
            return str(ruta_completa)

        except Exception as e:
            logger.error(f"Error exportando CSV: {e}")
            raise
