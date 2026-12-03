"""Normalizador de texto para comparación de objetos contractuales.

Implementa normalización sin dependencias externas:
- Eliminación de acentos
- Conversión a minúsculas
- Eliminación de stop-words en español (preposiciones, artículos)
"""

import re
from dataclasses import dataclass


# Stop-words en español comunes
_STOP_WORDS = {
    'el', 'la', 'los', 'las', 'un', 'una', 'unos', 'unas',
    'de', 'del', 'al', 'y', 'en', 'con', 'por', 'para',
    'sin', 'sobre', 'entre', 'hacia', 'durante', 'mediante',
    'según', 'excepto', 'hasta', 'desde', 'contra', 'via',
    'a', 'e', 'o', 'u', 'lo', 'se', 'no', 'ni', 'que',
    'mas', 'pero', 'sino', 'como', 'más', 'pues', 'también'
}


@dataclass
class NormalizadorTexto:
    """Normaliza textos para comparación de similitud contractual."""

    _stop_words: set[str] = None

    def __post_init__(self):
        if self._stop_words is None:
            self._stop_words = _STOP_WORDS

    @staticmethod
    def eliminar_acentos(texto: str) -> str:
        """Elimina acentos del texto."""
        # Mapping de caracteres con acento
        mapa = str.maketrans(
            'áéíóúàèìòùâêîôûäëïöüñÁÉÍÓÚÀÈÌÒÙÂÊÎÔÛÄËÏÖÜÑ',
            'aeiouaeiouaeiouaeiounAEIOUAEIOUAEIOUAEIOUN'
        )
        return texto.translate(mapa)

    @staticmethod
    def a_minusculas(texto: str) -> str:
        """Convierte a minúsculas."""
        return texto.lower()

    @staticmethod
    def eliminar_puntuacion(texto: str) -> str:
        """Elimina puntuación y caracteres especiales."""
        return re.sub(r'[^a-z0-9\s]', '', texto)

    @staticmethod
    def eliminar_stop_words(texto: str, stop_words: set[str] = None) -> str:
        """Elimina stop-words del texto."""
        if stop_words is None:
            stop_words = _STOP_WORDS
        palabras = texto.split()
        filtradas = [p for p in palabras if p not in stop_words]
        return ' '.join(filtradas)

    @staticmethod
    def eliminar_espacios_extra(texto: str) -> str:
        """Normaliza espacios múltiples a uno solo."""
        return re.sub(r'\s+', ' ', texto).strip()

    def normalizar(self, texto: str) -> str:
        """Aplica todas las normalizaciones en cadena."""
        if not texto or not texto.strip():
            return ""

        resultado = self.eliminar_acentos(texto)
        resultado = self.a_minusculas(resultado)
        resultado = self.eliminar_puntuacion(resultado)
        resultado = self.eliminar_stop_words(resultado, self._stop_words)
        resultado = self.eliminar_espacios_extra(resultado)

        return resultado

    def son_similares(self, texto1: str, texto2: str, umbral: float = 0.6) -> bool:
        """Compara dos textos normalizados y determina si son similares.

        Usa coincidencia de palabras como métrica simple.
        """
        norm1 = self.normalizar(texto1)
        norm2 = self.normalizar(texto2)

        if not norm1 or not norm2:
            return False

        palabras1 = set(norm1.split())
        palabras2 = set(norm2.split())

        if not palabras1 or not palabras2:
            return False

        interseccion = palabras1 & palabras2
        union = palabras1 | palabras2

        if not union:
            return False

        similitud = len(interseccion) / len(union)
        return similitud >= umbral
