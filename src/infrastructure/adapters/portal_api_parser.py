"""Adapter para APIs REST de portales autonómicos/municipales.

Espera un endpoint que devuelva JSON con lista de adjudicaciones.
"""

import logging
import json
from typing import Iterator
from urllib.request import urlopen, Request
from ...application.models.contrato_dto import ContratoDTO
from ...application.ports.xml_parser_port import XMLParserPort

logger = logging.getLogger(__name__)


class PortalApiParser(XMLParserPort):
    def __init__(self, url: str, headers: dict | None = None):
        self.url = url
        self.headers = headers or {}

    def parsear_streaming(self, ruta: str = None) -> Iterator[ContratoDTO]:
        target = ruta or self.url
        logger.info(f"PortalApiParser: consultando {target}")
        try:
            req = Request(target, headers=self.headers)
            with urlopen(req) as resp:
                data = json.load(resp)
        except Exception as e:
            logger.warning(f"Error llamando API del portal: {e}")
            return

        if isinstance(data, dict) and 'results' in data:
            items = data['results']
        elif isinstance(data, list):
            items = data
        else:
            logger.debug("Formato JSON inesperado de portal API")
            return

        for obj in items:
            try:
                importe = float(str(obj.get('amount', '0')).replace(',', '.'))
                yield ContratoDTO(
                    id=str(obj.get('id', '')),
                    cbc_company_id=obj.get('cif', ''),
                    cbc_total_amount=importe,
                    cbc_issue_date=obj.get('date', ''),
                    cbc_contract_object=obj.get('object', ''),
                    cpv_codes=[obj.get('cpv')] if obj.get('cpv') else [],
                    tipo_contrato=obj.get('tipo', '')
                )
            except Exception as e:
                logger.debug(f"Error parseando item API portal: {e}")
                continue
