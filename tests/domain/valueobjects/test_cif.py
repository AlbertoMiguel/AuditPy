import pytest

from src.domain.valueobjects.cif import CIF


def test_normaliza_identificador_fiscal_sin_dependencia_de_utils():
    assert CIF.normalize(" p-2800700c ") == "P2800700C"
    assert CIF.normalize(None) == ""


def test_cif_valido_se_construye_a_partir_del_valor_normalizado():
    assert CIF(" p-2800700c ").valor == "P2800700C"


def test_cif_invalido_se_rechaza():
    with pytest.raises(ValueError, match="CIF inválido"):
        CIF("no-es-un-cif")
