import json
from pathlib import Path

import pytest
from lxml import etree

from src.domain.valueobjects.cpv_mapping import CPVMapping
from src.infrastructure.adapters.placsp_atom_parser import PlacspAtomParser
from src.infrastructure.adapters.xml_stream_parser import XMLStreamParser


CPV_CASES = json.loads(
    (Path(__file__).parent / "fixtures" / "cpv_clasificacion.json").read_text(
        encoding="utf-8"
    )
)


@pytest.mark.parametrize(
    "cpv_codes, expected_category, expected_method",
    [
        (case["cpv"], case["categoria"], case["metodo"])
        for case in CPV_CASES
    ]
    + [
        (["71200000", "79100000"], "servicios", "CPV.division"),
        (["71200000", "99900000"], "desconocido", "CPV.division_unmapped"),
        (["7120000", "7A200000"], "desconocido", ""),
    ],
)
def test_clasifica_codigos_cpv(cpv_codes, expected_category, expected_method):
    mapping = CPVMapping.from_yaml()

    assert mapping.clasificar(cpv_codes) == (expected_category, expected_method)


def test_cpv_de_servicios_con_primer_digito_siete_no_es_obra():
    mapping = CPVMapping.from_yaml()

    assert mapping.clasificar(["71200000"]) == ("servicios", "CPV.division")


def test_typecode_codice_tiene_prioridad_sobre_cpv():
    parser = PlacspAtomParser({"P2800700C"}, 2025)
    entry = etree.fromstring(b"<entry><TypeCode>1</TypeCode></entry>")

    assert parser._clasificar_tipo(entry, ["45200000"]) == (
        "suministros",
        "CODICE.ContractCode",
    )


@pytest.mark.parametrize(
    ("cpv_codes", "expected"),
    [
        (["71200000"], ("servicios", "CPV.division")),
        (["45200000", "71200000"], ("desconocido", "CPV.division_conflict")),
    ],
)
def test_parser_xml_usa_mapeo_versionado(cpv_codes, expected):
    parser = XMLStreamParser()

    assert parser._determinar_tipo_contrato(cpv_codes) == expected


def test_parser_xml_prioriza_typecode_sobre_cpv():
    parser = XMLStreamParser()

    assert parser._determinar_tipo_contrato(["45200000"], "1") == (
        "suministros",
        "CODICE.ContractCode",
    )


@pytest.mark.parametrize(
    ("yaml_content", "error"),
    [
        ("version: CPV 2008\ndivisiones:\n  '4': obras\n", "División CPV inválida"),
        (
            "version: CPV 2008\ndivisiones:\n  '45': mixto\n",
            "Categoría CPV inválida",
        ),
    ],
)
def test_loader_rechaza_mapeo_invalido(tmp_path: Path, yaml_content, error):
    mapping_path = tmp_path / "cpv_mapping.yaml"
    mapping_path.write_text(yaml_content, encoding="utf-8")

    with pytest.raises(ValueError, match=error):
        CPVMapping.from_yaml(mapping_path)
