"""Exportador de alertas a JSON con estructura anidada."""

import json
import logging
from decimal import Decimal
from pathlib import Path
from typing import List

from ...application.models.alerta import Alerta
from ...utils.versiones import serializar_versiones

logger = logging.getLogger(__name__)


def _importe_json(
    value: Decimal | float | int | None,
) -> str | float | int | None:
    return str(value) if isinstance(value, Decimal) else value


class ExportadorJSON:
    """Exporta alertas a archivo JSON con estructura anidada."""

    def exportar(
        self,
        alertas: List[Alerta],
        ruta_salida: str,
        nombre_archivo: str = "alertas.json",
    ) -> str:
        directorio = Path(ruta_salida)
        ruta_completa = directorio / nombre_archivo

        try:
            directorio.mkdir(parents=True, exist_ok=True)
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
                            "organo": contrato.cbc_contracting_authority_id,
                            "proveedor": contrato.adjudicatario_nombre,
                            "cif_adjudicatario": contrato.adjudicatario_cif,
                            "objeto": contrato.cbc_contract_object,
                            "fecha_adjudicacion": contrato.cbc_issue_date,
                            "categoria": contrato.tipo_contrato,
                            "codigo_procedimiento": contrato.codigo_procedimiento,
                            "estado_adjudicacion": contrato.estado_adjudicacion,
                            "importe_adjudicado": _importe_json(importe),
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
                        "importe": _importe_json(alerta.importe),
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
            with ruta_completa.open("w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            logger.info(
                "Alertas exportadas a JSON: %s (%s registros)", ruta_completa, len(alertas)
            )
            return str(ruta_completa)
        except (OSError, TypeError, ValueError):
            logger.exception("Error exportando JSON a %s", ruta_completa)
            raise