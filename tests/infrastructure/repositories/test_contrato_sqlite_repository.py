from decimal import Decimal

from src.application.ports.contrato_repository import ContratoDTO
from src.domain.valueobjects.version_expediente import VersionExpediente
from src.infrastructure.repositories.contrato_sqlite_repository import (
    ContratoSQLiteRepository,
)


def _version(
    *,
    date: str,
    announcement: str,
    lot: str = "L1",
    authority: str = "P2800700C",
) -> VersionExpediente:
    return VersionExpediente(
        expediente="EXP-1",
        lote=lot,
        numero_version=1,
        identificador_anuncio=announcement,
        fecha_actualizacion=date,
        estado_adjudicacion="8",
        importe_adjudicado=Decimal("123.45"),
        moneda="EUR",
        adjudicatario_cif="A12345678",
        organo=authority,
        url_origen=f"https://example.test/{announcement}",
    )


def _contract(versions=()) -> ContratoDTO:
    return ContratoDTO(
        id="ANN-1",
        identificador_expediente="EXP-1",
        identificador_anuncio="ANN-1",
        identificador_lote="L1",
        cbc_company_id="A12345678",
        cbc_total_amount=Decimal("130.00"),
        importe_adjudicado_neto=Decimal("123.45"),
        valor_estimado=Decimal("140.00"),
        cbc_issue_date="2025-01-02",
        fecha_actualizacion="2025-01-03T10:00:00Z",
        cbc_contract_object="Servicio",
        cbc_contracting_authority_id="P2800700C",
        adjudicatario_cif="A12345678",
        versiones=tuple(versions),
    )


def test_round_trip_reconstruye_dto_decimales_e_historial(tmp_path):
    repo = ContratoSQLiteRepository(tmp_path / "contracts.db")
    newer = _version(date="2025-01-03T10:00:00Z", announcement="ANN-2")
    older = _version(date="2025-01-02T10:00:00Z", announcement="ANN-1")

    repo.guardar(_contract((newer, older)))

    restored = repo.obtener_todos()[0]
    assert isinstance(restored, ContratoDTO)
    assert restored.cbc_total_amount == Decimal("130.00")
    assert restored.importe_adjudicado_neto == Decimal("123.45")
    assert isinstance(restored.versiones, tuple)
    assert all(isinstance(version, VersionExpediente) for version in restored.versiones)
    assert repo.obtener_por_cif("A12345678") == [restored]
    assert [
        version.identificador_anuncio
        for version in repo.obtener_historial("EXP-1", "L1", "P2800700C")
    ] == ["ANN-1", "ANN-2"]
    assert repo.obtener_historial("EXP-1", "other-lot") == []
    assert repo.obtener_count() == 1

    repo.limpiar()
    assert repo.obtener_count() == 0
    assert repo.obtener_todos() == []
    repo.cerrar()


def test_guarda_y_reconstruye_version_si_el_dto_no_tiene_historial(tmp_path):
    repo = ContratoSQLiteRepository(tmp_path / "contracts.db")

    repo.guardar(_contract())

    history = repo.obtener_historial("EXP-1", "L1", "P2800700C")
    assert len(history) == 1
    assert history[0].identificador_anuncio == "ANN-1"
    assert history[0].seleccionada is True
    repo.cerrar()


def test_cerrar_y_reabrir_conserva_los_datos(tmp_path):
    path = tmp_path / "contracts.db"
    first = ContratoSQLiteRepository(path)
    first.guardar(_contract())
    first.cerrar()

    reopened = ContratoSQLiteRepository(path)
    assert reopened.obtener_count() == 1
    assert reopened.obtener_todos()[0].id == "ANN-1"
    reopened.cerrar()
