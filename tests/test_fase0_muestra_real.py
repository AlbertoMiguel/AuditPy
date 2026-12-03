import json
from pathlib import Path

from src.infrastructure.adapters.placsp_atom_parser import PlacspAtomParser
from src.infrastructure.repositories.contrato_memory_repository import ContratoMemoryRepository


FIXTURES_DIR = Path(__file__).parent / "fixtures" / "fase0_muestra_real"


def test_muestra_real_fase0_tiene_los_siete_casos():
    manifest = json.loads((FIXTURES_DIR / "muestra_real.json").read_text(encoding="utf-8"))

    assert len(manifest["casos"]) == 7
    for case in manifest["casos"]:
        assert (FIXTURES_DIR / case["fixture"]).is_file()


def test_muestra_real_importes_neto_bruto_y_ganador():
    parser = PlacspAtomParser({"Q2827004I"}, 2025)
    contracts = list(
        parser.parsear_streaming(str(FIXTURES_DIR / "01_winner_neto_bruto.atom"))
    )

    assert len(contracts) == 1
    contract = contracts[0]
    assert contract.identificador_expediente == "858/2024"
    assert str(contract.cbc_total_amount) == "84305.31"
    assert str(contract.importe_adjudicado_bruto) == "92735.84"
    assert contract.adjudicatario_cif == "B27249598"
    assert contract.tipo_contrato == "servicios"


def test_muestra_real_varios_tender_result():
    parser = PlacspAtomParser({"P3727600C"}, None)
    contracts = list(
        parser.parsear_streaming(str(FIXTURES_DIR / "02_varios_tender_result.atom"))
    )

    assert len(contracts) == 3
    assert {contract.identificador_expediente for contract in contracts} == {"1130/2024"}
    assert {contract.identificador_lote for contract in contracts} == {"1", "2", "3"}
    repository = ContratoMemoryRepository()
    for contract in contracts:
        repository.guardar(contract)
    assert repository.obtener_count() == 3


def test_muestra_real_sin_adjudicacion_se_excluye():
    parser = PlacspAtomParser({"P3602100D"}, None)
    contracts = list(
        parser.parsear_streaming(str(FIXTURES_DIR / "03_sin_adjudicacion.atom"))
    )

    assert contracts == []
    assert parser.estadisticas["descartadas_sin_adjudicacion"] == 1


def test_muestra_real_sin_winner_se_excluye():
    parser = PlacspAtomParser({"A28476208"}, None)
    contracts = list(
        parser.parsear_streaming(str(FIXTURES_DIR / "04_sin_winner.atom"))
    )

    assert contracts == []
    assert parser.estadisticas["descartadas_estado_no_adjudicado"] == 1


def test_muestra_real_adjudicatario_extranjero_no_pasa_cif_espanol():
    parser = PlacspAtomParser({"A87299848"}, 2025)
    contracts = list(
        parser.parsear_streaming(str(FIXTURES_DIR / "05_adjudicatario_extranjero.atom"))
    )

    assert len(contracts) == 1
    contract = contracts[0]
    assert contract.identificador_expediente == "SOLPED11264"
    assert contract.adjudicatario_cif == ""
    assert str(contract.cbc_total_amount) == "368403.09"
    assert str(contract.importe_adjudicado_bruto) == "445767.74"


def test_muestra_real_suministro_neto_bruto():
    parser = PlacspAtomParser({"Q2801660H"}, None)
    contracts = list(
        parser.parsear_streaming(str(FIXTURES_DIR / "06_suministro_neto_bruto.atom"))
    )

    assert len(contracts) == 1
    contract = contracts[0]
    assert contract.tipo_contrato == "suministros"
    assert str(contract.cbc_total_amount) == "317400"
    assert str(contract.importe_adjudicado_bruto) == "384054"


def test_muestra_real_republicacion_conserva_actualizaciones():
    parser = PlacspAtomParser({"A39008073"}, None)
    contracts = list(
        parser.parsear_streaming(
            str(FIXTURES_DIR / "07_anuncio_modificado_republicado.atom")
        )
    )

    assert contracts == []
    assert parser.estadisticas["entradas_leidas"] == 2
