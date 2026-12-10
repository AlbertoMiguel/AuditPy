"""Puerto de persistencia de contratos y reexportación de compatibilidad."""

from abc import ABC, abstractmethod
from typing import List, Optional

from ...domain.valueobjects.version_expediente import VersionExpediente
from ..models.contrato_dto import ContratoDTO


class ContratoRepository(ABC):
    """Interface para el repositorio de contratos."""

    @abstractmethod
    def guardar(self, contrato: ContratoDTO) -> None:
        """Guarda un contrato."""
        pass

    @abstractmethod
    def obtener_todos(self) -> List[ContratoDTO]:
        """Obtiene todos los contratos."""
        pass

    @abstractmethod
    def obtener_por_cif(self, cif: str) -> List[ContratoDTO]:
        """Obtiene contratos por CIF."""
        pass

    @abstractmethod
    def obtener_historial(
        self,
        expediente: str,
        lote: Optional[str] = None,
        organo: Optional[str] = None,
    ) -> List[VersionExpediente]:
        """Obtiene las versiones observadas de un expediente/lote."""
        pass

    @abstractmethod
    def limpiar(self) -> None:
        """Limpia el repositorio."""
        pass
