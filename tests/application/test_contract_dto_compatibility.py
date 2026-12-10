from src.application.models.contrato_dto import ContratoDTO as CanonicalContratoDTO
from src.application.ports.contrato_repository import ContratoDTO as RepositoryPortContratoDTO
from src.application.ports.xml_parser_port import ContratoDTO as ParserPortContratoDTO


def test_legacy_ports_reexport_the_canonical_contract_dto():
    assert RepositoryPortContratoDTO is CanonicalContratoDTO
    assert ParserPortContratoDTO is CanonicalContratoDTO
