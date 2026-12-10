"""Adapter básico para extraer anuncios del BOE o boletines.

Sólo implementa extracción desde HTML con selectores configurables.
PDF/OCR no está implementado aquí (se deja como extensión futura).
"""

import logging
from typing import Iterator
from urllib.request import urlopen
from lxml import html
from ...application.models.contrato_dto import ContratoDTO
from ...application.ports.xml_parser_port import XMLParserPort

logger = logging.getLogger(__name__)


class BOEParser(XMLParserPort):
    def __init__(self, url: str, selector_anuncios: str = None):
        self.url = url
        self.selector_anuncios = selector_anuncios

    def parsear_streaming(self, ruta: str = None) -> Iterator[ContratoDTO]:
        target = ruta or self.url
        logger.info(f"BOEParser: consultando {target}")
        try:
            resp = urlopen(target)
            doc = html.fromstring(resp.read())
        except Exception as e:
            logger.warning(f"No se pudo obtener BOE: {e}")
            return

        if not self.selector_anuncios:
            logger.debug("No hay selector para anuncios en BOE configurado")
            return

        items = doc.cssselect(self.selector_anuncios)
        for el in items:
            try:
                text = el.text_content().strip()
                # Mapeo básico: no structured fields available
                yield ContratoDTO(
                    id='',
                    cbc_company_id='',
                    cbc_total_amount=0.0,
                    cbc_issue_date='',
                    cbc_contract_object=text[:200],
                    cpv_codes=[],
                    tipo_contrato=''
                )
            except Exception as e:
                logger.debug(f"Error extrayendo anuncio BOE: {e}")
                continue
