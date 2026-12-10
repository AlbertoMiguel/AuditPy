"""Tests unitarios para el normalizador de texto."""

if __name__ == "__main__":
    import sys
    from pathlib import Path

    tests_directory = next(
        parent
        for parent in Path(__file__).resolve().parents
        if parent.name == "tests"
    )
    sys.path.insert(0, str(tests_directory))
    from conftest import PROJECT_ROOT

    sys.path.insert(0, str(PROJECT_ROOT))

from src.domain.valueobjects.normalizador_texto import NormalizadorTexto
from src.utils.normalizers import normalize_cif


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


def test_normalizers_wrapper_keeps_legacy_cif_import_working():
    assert normalize_cif("p-2800700c") == "P2800700C"


if __name__ == "__main__":
    test_normalizar()
    print("Todos los tests de normalización pasaron.")
