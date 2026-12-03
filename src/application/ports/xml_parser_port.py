"""Puerto para el parser XML."""

from abc import ABC, abstractmethod
from typing import Iterator

from ..ports.contrato_repository import ContratoDTO


class XMLParserPort(ABC):
    """Interface para parsing de XML con streaming."""

    @abstractmethod
    def parsear_streaming(self, ruta_xml: str) -> Iterator[ContratoDTO]:
        """Parsea XML por streaming, yielding contratos."""
        pass
