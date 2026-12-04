"""Puerto para la configuración del sistema."""

from abc import ABC, abstractmethod
from typing import List


class ConfiguracionPort(ABC):
    """Interface para la configuración."""

    @abstractmethod
    def obtener_cifs_organo(self) -> List[str]:
        """Devuelve los CIFs del órgano de contratación a auditar."""
        pass

    @abstractmethod
    def obtener_umbrales(self) -> dict:
        """Devuelve los umbrales de alerta."""
        pass

    @abstractmethod
    def obtener_dias_ventana(self) -> int:
        """Devuelve la ventana de días para fraccionamiento temporal."""
        pass

    @abstractmethod
    def obtener_indicadores_riesgo(self) -> dict:
        """Devuelve los parámetros configurados para indicadores de riesgo."""
        pass

    @abstractmethod
    def obtener_ruta_xml(self) -> str:
        """Devuelve la ruta del XML de entrada."""
        pass

    @abstractmethod
    def obtener_ruta_reportes(self) -> str:
        """Devuelve la ruta de salida para reportes."""
        pass

    @abstractmethod
    def obtener_encoding(self) -> str:
        """Devuelve la codificación de los ficheros de entrada."""
        pass

    @abstractmethod
    def obtener_cache_persistente(self) -> str:
        """Devuelve la ruta de la caché persistente del pipeline."""
        pass
    
    @abstractmethod
    def obtener_fuentes_externas(self) -> dict:
        """Devuelve configuración de fuentes externas (TED, datos.gob.es, perfiles, APIs, BOE, agregadores, OCR)."""
        pass
