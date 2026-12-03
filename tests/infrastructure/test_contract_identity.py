from lxml import etree

from src.infrastructure.adapters.xml_stream_parser import XMLStreamParser
from src.infrastructure.repositories.contrato_memory_repository import ContratoMemoryRepository
from src.application.ports.contrato_repository import ContratoDTO


def test_extrae_organo_y_adjudicatario_por_nodos_especificos():
    xml = b"""
    <ContractDocument>
      <ContractingParty>
        <Party>
          <PartyIdentification><ID>P2800700C</ID></PartyIdentification>
        </Party>
      </ContractingParty>
      <AwardedTendererParty>
        <PartyIdentification><ID>B12345678</ID></PartyIdentification>
        <PartyName><Name>Empresa Ganadora</Name></PartyName>
      </AwardedTendererParty>
      <cbc:ID xmlns:cbc="urn:cbc">CON-1</cbc:ID>
      <cbc:TotalAmount xmlns:cbc="urn:cbc">12.345,67</cbc:TotalAmount>
    </ContractDocument>
    """
    elem = etree.fromstring(xml)
    parser = XMLStreamParser()
    authority = parser._extraer_organo_contratante(elem)
    adjudicatario_cif, adjudicatario_nombre = parser._extraer_adjudicatario(elem)
    assert authority == "P2800700C"
    assert adjudicatario_cif == "B12345678"
    assert adjudicatario_nombre == "Empresa Ganadora"


def test_repositorio_elimina_duplicados_exactos():
    repo = ContratoMemoryRepository()
    dto = ContratoDTO(
        id="CON-1",
        cbc_company_id="B12345678",
        cbc_total_amount=12345.67,
        cbc_issue_date="2024-01-15",
        cbc_contract_object="Limpieza",
        cbc_contracting_authority_id="P2800700C",
    )
    repo.guardar(dto)
    repo.guardar(dto)
    assert repo.obtener_count() == 1
    assert len(repo.obtener_historial("CON-1")) == 1
    assert repo.versiones_historial_duplicadas == 1


def test_repositorio_conserva_la_version_mas_reciente():
    repo = ContratoMemoryRepository()
    common = {
        "id": "ANN-1",
        "cbc_company_id": "B12345678",
        "cbc_issue_date": "2025-01-15",
        "cbc_contract_object": "Limpieza",
        "identificador_expediente": "EXP-1",
        "identificador_lote": "LOTE-1",
    }
    repo.guardar(
        ContratoDTO(
            **common,
            cbc_total_amount=100,
            fecha_actualizacion="2025-01-01T10:00:00Z",
        )
    )
    repo.guardar(
        ContratoDTO(
            **common,
            cbc_total_amount=200,
            fecha_actualizacion="2025-02-01T10:00:00Z",
        )
    )

    assert repo.obtener_count() == 1
    assert repo.obtener_todos()[0].cbc_total_amount == 200
    assert repo.duplicados_detectados == 1
    assert repo.versiones_reemplazadas == 1
    assert repo.versiones_ignoradas == 0
    contract = repo.obtener_todos()[0]
    assert [version.numero_version for version in contract.versiones] == [1, 2]
    assert [version.importe_adjudicado for version in contract.versiones] == [100, 200]
    assert contract.versiones[0].seleccionada is False
    assert contract.versiones[1].seleccionada is True
    assert contract.versiones[1].motivo_seleccion == "fecha_actualizacion_mas_reciente"
    assert repo.obtener_historial("EXP-1", "LOTE-1") == list(contract.versiones)


def test_repositorio_no_colapsa_expedientes_de_organos_distintos():
    repo = ContratoMemoryRepository()
    common = {
        "id": "ANN-1",
        "cbc_company_id": "B12345678",
        "cbc_total_amount": 100,
        "cbc_issue_date": "2025-01-15",
        "cbc_contract_object": "Limpieza",
        "identificador_expediente": "EXP-1",
    }

    repo.guardar(ContratoDTO(**common, cbc_contracting_authority_id="P2800700C"))
    repo.guardar(ContratoDTO(**common, cbc_contracting_authority_id="P2800060B"))

    assert repo.obtener_count() == 2


def test_repositorio_consolida_cambio_de_adjudicatario_y_conserva_historial():
    repo = ContratoMemoryRepository()
    common = {
        "cbc_issue_date": "2025-01-15",
        "cbc_contract_object": "Limpieza",
        "identificador_expediente": "EXP-CAMBIO",
        "identificador_lote": "LOTE-1",
        "cbc_contracting_authority_id": "P2800700C",
    }

    repo.guardar(
        ContratoDTO(
            id="EXP-CAMBIO|LOTE-1|B12345678",
            identificador_anuncio="ANN-1",
            cbc_company_id="B12345678",
            adjudicatario_cif="B12345678",
            cbc_total_amount=100,
            fecha_actualizacion="2025-01-01T10:00:00Z",
            estado_adjudicacion="8",
            **common,
        )
    )
    repo.guardar(
        ContratoDTO(
            id="EXP-CAMBIO|LOTE-1|B87654321",
            identificador_anuncio="ANN-2",
            cbc_company_id="B87654321",
            adjudicatario_cif="B87654321",
            cbc_total_amount=200,
            fecha_actualizacion="2025-02-01T10:00:00Z",
            estado_adjudicacion="9",
            **common,
        )
    )

    contracts = repo.obtener_todos()
    history = repo.obtener_historial("EXP-CAMBIO", "LOTE-1", "P2800700C")

    assert len(contracts) == 1
    assert contracts[0].cbc_company_id == "B87654321"
    assert [version.adjudicatario_cif for version in history] == [
        "B12345678",
        "B87654321",
    ]
    assert [version.estado_adjudicacion for version in history] == ["8", "9"]
    assert [version.importe_adjudicado for version in history] == [100, 200]
    assert history[1].seleccionada is True


def test_repositorio_no_colapsa_adjudicatarios_distintos_sin_identificador_de_lote():
    repo = ContratoMemoryRepository()
    common = {
        "cbc_issue_date": "2025-01-15",
        "cbc_contract_object": "Servicio",
        "identificador_expediente": "EXP-SIN-LOTE",
        "cbc_contracting_authority_id": "P2800700C",
    }

    repo.guardar(
        ContratoDTO(
            id="ANN-1",
            identificador_anuncio="ANN-1",
            cbc_company_id="B12345678",
            cbc_total_amount=100,
            **common,
        )
    )
    repo.guardar(
        ContratoDTO(
            id="ANN-1",
            identificador_anuncio="ANN-1",
            cbc_company_id="B87654321",
            cbc_total_amount=200,
            **common,
        )
    )

    assert repo.obtener_count() == 2


def test_repositorio_registra_reversiones_sin_reemplazar_la_version_actual():
    repo = ContratoMemoryRepository()
    common = {
        "id": "ANN",
        "cbc_company_id": "B12345678",
        "cbc_issue_date": "2025-01-15",
        "cbc_contract_object": "Limpieza",
        "identificador_expediente": "EXP-REORDER",
        "cbc_contracting_authority_id": "P2800700C",
    }
    newer = ContratoDTO(
        **common,
        cbc_total_amount=200,
        identificador_anuncio="ANN",
        fecha_actualizacion="2025-02-01T10:00:00+01:00",
    )
    older = ContratoDTO(
        **common,
        cbc_total_amount=100,
        identificador_anuncio="ANN",
        fecha_actualizacion="2025-02-01T08:00:00Z",
    )

    repo.guardar(newer)
    repo.guardar(older)

    assert repo.obtener_todos()[0].cbc_total_amount == 200
    assert [version.importe_adjudicado for version in repo.obtener_historial("EXP-REORDER")] == [
        100,
        200,
    ]
    assert repo.versiones_ignoradas == 1


def test_repositorio_limpiar_elimina_contratos_e_historial():
    repo = ContratoMemoryRepository()
    repo.guardar(
        ContratoDTO(
            id="EXP-CLEAR",
            cbc_company_id="B12345678",
            cbc_total_amount=100,
            cbc_issue_date="2025-01-15",
            cbc_contract_object="Limpieza",
            identificador_expediente="EXP-CLEAR",
        )
    )

    repo.limpiar()

    assert repo.obtener_count() == 0
    assert repo.obtener_historial("EXP-CLEAR") == []


def test_repositorio_transfiere_historial_sin_crear_versiones_artificiales():
    source = ContratoMemoryRepository()
    common = {
        "cbc_issue_date": "2025-01-15",
        "cbc_contract_object": "Servicio",
        "identificador_expediente": "EXP-COPY",
        "identificador_lote": "L1",
        "cbc_contracting_authority_id": "P2800700C",
        "cbc_company_id": "B12345678",
    }
    source.guardar(
        ContratoDTO(
            id="EXP-COPY",
            identificador_anuncio="ANN-1",
            cbc_total_amount=100,
            fecha_actualizacion="2025-01-01T10:00:00Z",
            **common,
        )
    )
    source.guardar(
        ContratoDTO(
            id="EXP-COPY",
            identificador_anuncio="ANN-2",
            cbc_total_amount=200,
            fecha_actualizacion="2025-02-01T10:00:00Z",
            **common,
        )
    )

    target = ContratoMemoryRepository()
    target.guardar(source.obtener_todos()[0])

    assert len(target.obtener_historial("EXP-COPY", "L1")) == 2
    assert target.versiones_historial_duplicadas == 0
