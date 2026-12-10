"""Adapter que agrega múltiples parsers y los ejecuta secuencialmente."""

import logging
from typing import Iterator, List
from ...application.models.contrato_dto import ContratoDTO
from ...application.ports.xml_parser_port import XMLParserPort

logger = logging.getLogger(__name__)


class AgregadorParser(XMLParserPort):
    def __init__(self, parsers: List[XMLParserPort]):
        self.parsers = parsers

    def parsear_streaming(self, ruta: str = None) -> Iterator[ContratoDTO]:
        for p in self.parsers:
            try:
                for contrato in p.parsear_streaming(ruta):
                    yield contrato
            except Exception as e:
                logger.warning(f"Error en parser agregado {p}: {e}")
                continue
