"""Tests para el parser XML streaming."""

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


def test_parsear_ejemplo(project_root):
    parser = XMLStreamParser(encoding="utf-8")
    ruta = project_root / "data" / "contratos_ejemplo.xml"
    contratos = list(parser.parsear_streaming(str(ruta)))

    assert len(contratos) == 6
    ids = [c.id for c in contratos]
    assert "CON-2024-001" in ids
    assert "CON-2024-006" in ids

    c1 = next(c for c in contratos if c.id == "CON-2024-001")
    assert c1.cbc_company_id == "P2800700C"
    assert c1.cbc_total_amount == 14500.0
    assert c1.cbc_issue_date == "2024-01-15"
    assert "50200000" in c1.cpv_codes
    assert c1.tipo_contrato == "servicios"
    assert c1.cif_valido is True

    # obra detectada como tal
    c3 = next(c for c in contratos if c.id == "CON-2024-003")
    assert c3.tipo_contrato == "obras"
    assert c3.cbc_total_amount == 38500.0

    # suministro detectado
    c5 = next(c for c in contratos if c.id == "CON-2024-005")
    assert c5.tipo_contrato == "suministros"


def test_parsear_ruta_inexistente(project_root):
    parser = XMLStreamParser(encoding="utf-8")
    try:
        ruta = project_root / "data" / "no_existe.xml"
        list(parser.parsear_streaming(str(ruta)))
        assert False, "debería haber lanzado FileNotFoundError"
    except FileNotFoundError:
        pass


def test_parser_xml_preserva_estado_y_valor_de_procedure_code(tmp_path):
    parser = XMLStreamParser(encoding="utf-8")
    cases = [
        ("<cbc:ProcedureCode>6</cbc:ProcedureCode>", "6", "6", "reconocido", True),
        ("<cbc:ProcedureCode/>", "", "", "no_informado", False),
        ("", "", "", "no_informado", False),
        ("<cbc:ProcedureCode> 77 </cbc:ProcedureCode>", "77", " 77 ", "no_reconocido", False),
    ]

    for index, (procedure_xml, code, original, status, is_minor) in enumerate(cases):
        source = tmp_path / f"contract-{index}.xml"
        source.write_text(
            f"""
            <Root xmlns:cbc="urn:cbc">
              <ContractDocument>
                <cbc:CompanyID>A81883316</cbc:CompanyID>
                <cbc:TotalAmount>100.00</cbc:TotalAmount>
                <cbc:IssueDate>2025-01-01</cbc:IssueDate>
                {procedure_xml}
              </ContractDocument>
            </Root>
            """,
            encoding="utf-8",
        )

        contracts = list(parser.parsear_streaming(str(source)))

        assert len(contracts) == 1
        assert contracts[0].codigo_procedimiento == code
        assert contracts[0].codigo_procedimiento_original == original
        assert contracts[0].estado_codigo_procedimiento == status
        assert contracts[0].es_contrato_menor is is_minor


if __name__ == "__main__":
    test_parsear_ejemplo(PROJECT_ROOT)
    test_parsear_ruta_inexistente(PROJECT_ROOT)
    print("Todos los tests del parser pasaron.")
