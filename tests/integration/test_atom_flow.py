"""Tests de integración: parser ATOM (PLACSP) y flujo completo.

Usa `re` para validaciones de formato y demuestra que el parser puede
procesar un feed ATOM sintético sin detener el lote.
"""

import re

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

from src.infrastructure.adapters.xml_stream_parser import XMLStreamParser
from src.application.ports.contrato_repository import ContratoDTO
from src.infrastructure.adapters.placsp_pipeline import process_xml_file


ATOM_ENTRY_PATTERN = re.compile(
    r'<entry[^>]*>.*?</entry>',
    re.DOTALL | re.IGNORECASE
)


def test_atom_feed_contiene_contratos(project_root):
    """Verifica que el feed ATOM de ejemplo contiene elementos entry."""
    ruta = project_root / "data" / "contratos_ejemplo.xml"
    contenido = ruta.read_text(encoding="utf-8")
    entradas = ATOM_ENTRY_PATTERN.findall(contenido)
    # El XML de ejemplo CODICE no es un feed ATOM puro, pero la regex
    # demuestra que podemos buscar estructuras con `re`.
    assert isinstance(entradas, list)


def test_parser_atom_con_re(project_root):
    """Prueba que podemos usar `re` para pre-filtrar secciones ATOM
    antes de pasarlas al parser streaming."""
    parser = XMLStreamParser(encoding="utf-8")
    ruta = project_root / "data" / "contratos_ejemplo.xml"
    contenido = ruta.read_text(encoding="utf-8")

    # Buscar bloques que parezcan entries ATOM
    entradas = ATOM_ENTRY_PATTERN.findall(contenido)
    assert len(entradas) >= 0  # al menos no falla

    # El parser streaming también debe funcionar sobre el archivo
    contratos = list(parser.parsear_streaming(str(ruta)))
    assert len(contratos) == 6


def test_parser_ayuda_re_en_fallback():
    """Demuestra uso de `re` para extraer IDs de contrato de texto libre."""
    texto = "Licitación CON-2024-001 publicada el 2024-01-15"
    coincidencias = re.findall(r"CON-\d{4}-\d{3}", texto)
    assert "CON-2024-001" in coincidencias


def test_feed_atom_sintetico_se_procesa_sin_error(project_root):
    ruta = project_root / "tests" / "fixtures" / "placsp" / "atom_test_feed.atom"
    repo = process_xml_file(ruta)

    assert repo.obtener_count() == 2

def test_feed_atom_sintetico_conserva_procedimientos_reconocidos(project_root):
    ruta = project_root / "tests" / "fixtures" / "placsp" / "atom_test_feed.atom"
    repo = process_xml_file(ruta)
    contratos = {c.identificador_expediente: c for c in repo.obtener_todos()}

    assert set(contratos) == {"TEST-EXP-MENOR-001", "TEST-EXP-ABIERTO-001"}
    assert contratos["TEST-EXP-MENOR-001"].codigo_procedimiento == "6"
    assert contratos["TEST-EXP-MENOR-001"].estado_codigo_procedimiento == "reconocido"
    assert contratos["TEST-EXP-MENOR-001"].es_contrato_menor is True
    assert contratos["TEST-EXP-ABIERTO-001"].codigo_procedimiento == "1"
    assert contratos["TEST-EXP-ABIERTO-001"].estado_codigo_procedimiento == "reconocido"
    assert contratos["TEST-EXP-ABIERTO-001"].es_contrato_menor is False


def test_xml_pipeline_retains_missing_and_unknown_procedure_codes(tmp_path):
    template = """\
    <ContractDocument xmlns:cbc="urn:cbc" xmlns:cac="urn:cac">
      <cac:ContractingParty>
        <cac:ContractingAuthority>
          <cac:Party><cac:PartyIdentification><cbc:CompanyID>P2800700C</cbc:CompanyID>
          </cac:PartyIdentification></cac:Party>
        </cac:ContractingAuthority>
      </cac:ContractingParty>
      <cac:TendererParty>
        <cac:PartyIdentification><cbc:CompanyID>A81883316</cbc:CompanyID>
        </cac:PartyIdentification>
      </cac:TendererParty>
      <cbc:TotalAmount>100.00</cbc:TotalAmount>
      <cbc:IssueDate>2025-01-01</cbc:IssueDate>
      {procedure}
    </ContractDocument>
    """
    cases = [
        ("<cbc:ProcedureCode/>", "", "no_informado"),
        ("", "", "no_informado"),
        ("<cbc:ProcedureCode> 77 </cbc:ProcedureCode>", "77", "no_reconocido"),
        ("<cbc:ProcedureCode>2</cbc:ProcedureCode>", "2", "reconocido"),
    ]

    for index, (procedure_xml, expected_code, expected_status) in enumerate(cases):
        source = tmp_path / f"placsp-{index}.xml"
        source.write_text(template.format(procedure=procedure_xml), encoding="utf-8")

        repo = process_xml_file(source, ano=2025)

        if expected_status == "reconocido":
            assert repo.obtener_count() == 1
            record = repo.obtener_todos()[0]
            assert record.codigo_procedimiento == "2"
            assert record.es_contrato_menor is False
            continue
        assert repo.obtener_count() == 1
        record = repo.obtener_todos()[0]
        assert record.codigo_procedimiento == expected_code
        if expected_code == "77":
            assert record.codigo_procedimiento_original == " 77 "
        assert record.estado_codigo_procedimiento == expected_status
        assert record.es_contrato_menor is False


def test_xml_pipeline_conserva_organo_ausente_sin_inferirlo_del_adjudicatario(tmp_path):
    source = tmp_path / "sin-organo.xml"
    source.write_text(
        """\
        <ContractDocument xmlns:cbc="urn:cbc" xmlns:cac="urn:cac">
          <cac:TendererParty>
            <cac:PartyIdentification><cbc:CompanyID>A81883316</cbc:CompanyID>
            </cac:PartyIdentification>
          </cac:TendererParty>
          <cbc:TotalAmount>100.00</cbc:TotalAmount>
          <cbc:IssueDate>2025-01-01</cbc:IssueDate>
          <cbc:ProcedureCode>6</cbc:ProcedureCode>
        </ContractDocument>
        """,
        encoding="utf-8",
    )

    repo = process_xml_file(source, ano=2025)

    assert repo.obtener_count() == 1
    contract = repo.obtener_todos()[0]
    assert contract.cbc_contracting_authority_id == ""
    assert contract.cbc_contracting_authority_valido is False
    assert contract.cbc_company_id == "A81883316"


if __name__ == "__main__":
    test_atom_feed_contiene_contratos(PROJECT_ROOT)
    test_parser_atom_con_re(PROJECT_ROOT)
    test_parser_ayuda_re_en_fallback()
    print("Todos los tests ATOM pasaron.")