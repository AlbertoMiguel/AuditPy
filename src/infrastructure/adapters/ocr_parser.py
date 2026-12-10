"""Adapter stub para OCR en PDFs — no implementado.

Se deja como placeholder para futuras integraciones con Tesseract o servicios OCR.
"""

import logging
from typing import Iterator
from ...application.models.contrato_dto import ContratoDTO
from ...application.ports.xml_parser_port import XMLParserPort

logger = logging.getLogger(__name__)


class OCRParser(XMLParserPort):
    def __init__(self, ruta_pdf: str):
        self.ruta_pdf = ruta_pdf

    def parsear_streaming(self, ruta: str = None) -> Iterator[ContratoDTO]:
        logger.warning("OCRParser: OCR no implementado en esta versión. Skipping.")
        return
        yield  # pragma: no cover
