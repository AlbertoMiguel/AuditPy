"""Adapter para extraer contratos desde el Perfil del Contratante (HTML).

Funciona con una configuración mínima: `selector_filas` (CSS) y campos en columnas.
Si no se configura, intenta detectar tablas simples en la página.
"""

import logging
from typing import Iterator
from urllib.request import urlopen
from lxml import html
from ...application.models.contrato_dto import ContratoDTO
from ...application.ports.xml_parser_port import XMLParserPort

logger = logging.getLogger(__name__)


class PerfilContratanteParser(XMLParserPort):
    def __init__(self, url: str, selector_filas: str = None):
        self.url = url
        self.selector_filas = selector_filas

    def parsear_streaming(self, ruta: str = None) -> Iterator[ContratoDTO]:
        target = ruta or self.url
        logger.info(f"PerfilContratanteParser: scrapeando {target}")
        try:
            resp = urlopen(target)
            doc = html.fromstring(resp.read())
        except Exception as e:
            logger.warning(f"No se pudo obtener perfil contratante: {e}")
            return

        rows = []
        if self.selector_filas:
            rows = doc.cssselect(self.selector_filas)
        else:
            # Buscar la primera tabla
            tables = doc.cssselect('table')
            if not tables:
                logger.debug("No se encontraron tablas en perfil contratante")
                return
            rows = tables[0].cssselect('tr')

        for tr in rows[1:]:
            cols = [td.text_content().strip() for td in tr.cssselect('td')]
            if not cols:
                continue
            # Intentar mapear columnas comunes
            try:
                idv = cols[0]
                cif = cols[1]
                date = cols[2] if len(cols) > 2 else ''
                amount = cols[3] if len(cols) > 3 else '0'
                obj = cols[4] if len(cols) > 4 else ''
                cpv = ''
                tipo = ''
                importe = float(amount.replace(',', '.')) if amount else 0.0
                yield ContratoDTO(
                    id=idv,
                    cbc_company_id=cif,
                    cbc_total_amount=importe,
                    cbc_issue_date=date,
                    cbc_contract_object=obj,
                    cpv_codes=[cpv] if cpv else [],
                    tipo_contrato=tipo
                )
            except Exception as e:
                logger.debug(f"Error mapeando fila PerfilContratante: {e}")
                continue
