"""Tests unitarios para el normalizador de texto."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.domain.valueobjects.normalizador_texto import NormalizadorTexto


def test_normalizar():
    normalizador = NormalizadorTexto()

    # Eliminar acentos
    texto = "Contratación de Servicios de Limpieza"
    resultado = normalizador.normalizar(texto)
    assert "contratacion" in resultado
    assert "limpieza" in resultado

    # Eliminar stop-words
    texto = "el contrato de servicios y suministros"
    resultado = normalizador.normalizar(texto)
    assert "el" not in resultado
    assert "de" not in resultado
    assert "y" not in resultado

    # Similitud (Jaccard sobre palabras normalizadas)
    t1 = "Servicios de limpieza"
    t2 = "Limpieza de servicios"
    assert normalizador.son_similares(t1, t2)

    # Vacío / solo espacios
    assert normalizador.normalizar("") == ""
    assert normalizador.normalizar("   ") == ""


if __name__ == "__main__":
    test_normalizar()
    print("Todos los tests de normalización pasaron.")
