"""Exportador de alertas a JSON con estructura anidada."""

import json
import logging
from pathlib import Path
from typing import List

from ...application.usecases.generar_informe_alertas_usecase import Alerta
from ...utils.versiones import serializar_versiones

logger = logging.getLogger(__name__)


class ExportadorJSON:
    """Exporta alertas a archivo JSON con estructura anidada."""

    def exportar(
        self,
        alertas: List[Alerta],
        ruta_salida: str,
        nombre_archivo: str = "alertas.json",
    ) -> str:
        directorio = Path(ruta_salida)
        directorio.mkdir(parents=True, exist_ok=True)
        ruta_completa = directorio / nombre_archivo

        data = []
        for alerta in alertas:
            contratos = []
            for contrato in alerta.contratos_contribuyentes:
                importe = (
                    getattr(contrato, "importe_adjudicado_neto", None)
                    if getattr(contrato, "importe_adjudicado_neto", None) is not None
                    else contrato.cbc_total_amount
                )
                contratos.append(
                    {
                        "expediente": contrato.identificador_expediente or contrato.id,
                        "organo": contrato.organo_contratacion,
                        "proveedor": contrato.adjudicatario_nombre,
                        "cif_adjudicatario": contrato.adjudicatario_cif,
                        "objeto": contrato.objeto_contrato,
                        "fecha_adjudicacion": contrato.fecha_adjudicacion,
                        "categoria": contrato.categoria,
                        "codigo_procedimiento": contrato.codigo_procedimiento,
                        "estado_adjudicacion": contrato.estado_adjudicacion,
                        "importe_adjudicado": importe,
                        "moneda": contrato.moneda,
                        "url_origen": contrato.url_origen,
                        "versiones": serializar_versiones(
                            getattr(contrato, "versiones", ())
                        ),
                    }
                )
            data.append(
                {
                    "tipo_regla": alerta.tipo_regla,
                    "descripcion": alerta.descripcion,
                    "cif": alerta.cif,
                    "cif_valido": getattr(alerta, "cif_valido", False),
                    "importe": alerta.importe,
                    "objeto": alerta.objeto,
                    "adjudicatario": alerta.adjudicatario_nombre,
                    "cif_adjudicatario": alerta.adjudicatario_cif,
                    "detalle": alerta.detalle,
                    "periodo": alerta.anno,
                    "categoria": alerta.categoria,
                    "expedientes": list(alerta.expedientes),
                    "urls_origen": list(alerta.urls_origen),
                    "base_calculo": getattr(alerta, "base_calculo", ""),
                    "versiones_usadas": serializar_versiones(
                        getattr(alerta, "versiones_usadas", ())
                    ),
                    "contratos": contratos,
                }
            )

        try:
            with ruta_completa.open("w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            logger.info(
                "Alertas exportadas a JSON: %s (%s registros)", ruta_completa, len(alertas)
            )
            return str(ruta_completa)
        except Exception as e:
            logger.error(f"Error exportando JSON: {e}")
            raise