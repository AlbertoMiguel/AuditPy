"""Adapter para parsear feeds TED (Tenders Electronic Daily).

Implementación básica: si se recibe una ruta/URL a un XML TED, delega al XMLStreamParser
para extraer contratos en forma de `ContratoDTO`.
"""

import logging
from typing import Iterator
from urllib.parse import urlparse
from ...application.models.contrato_dto import ContratoDTO
from ...application.ports.xml_parser_port import XMLParserPort
from .xml_stream_parser import XMLStreamParser

logger = logging.getLogger(__name__)


class TEDParser(XMLParserPort):
    """Parser para TED. Actualmente delega en XMLStreamParser si se le pasa una ruta a XML."""

    def __init__(self, ruta: str, encoding: str = 'utf-8'):
        self.ruta = ruta
        self.encoding = encoding
        self._delegate = XMLStreamParser(encoding=self.encoding)

    def parsear_streaming(self, ruta_xml: str = None) -> Iterator[ContratoDTO]:
        """Parsea el XML TED; si se llamó sin ruta usa la configurada."""
        ruta = ruta_xml or self.ruta
        logger.info(f"TEDParser: parseando {ruta}")
        # Delegar al parser XML genérico
        for contrato in self._delegate.parsear_streaming(ruta):
            yield contrato
