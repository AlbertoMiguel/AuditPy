import json
from decimal import Decimal
from pathlib import Path

import pytest

from src.application.models.alerta import Alerta
from src.application.ports.contrato_repository import ContratoDTO
from src.domain.valueobjects.version_expediente import VersionExpediente
from src.infrastructure.repositories.exportador_json import ExportadorJSON


def _contract() -> ContratoDTO:
    version = VersionExpediente(
        expediente="EXP-1",
        lote="L1",
        numero_version=1,
        identificador_anuncio="ANN-1",
        fecha_actualizacion="2025-01-02T10:00:00Z",
        estado_adjudicacion="8",
        importe_adjudicado=Decimal("123.45"),
        moneda="EUR",
        adjudicatario_cif="A12345678",
        organo="P2800700C",
        url_origen="https://example.test/expediente",
        seleccionada=True,
    )
    return ContratoDTO(
        id="ANN-1",
        identificador_expediente="EXP-1",
        cbc_company_id="A12345678",
        cbc_total_amount=Decimal("123.45"),
        cbc_issue_date="2025-01-02",
        cbc_contract_object="Servicio público",
        adjudicatario_cif="A12345678",
        adjudicatario_nombre="Empresa",
        versiones=(version,),
    )


def test_exporta_json_utf8_importes_exactos_y_versiones(tmp_path):
    contract = _contract()
    alert = Alerta(
        tipo_regla="regla",
        descripcion="Descripción",
        cif="P2800700C",
        importe=Decimal("123.4500"),
        contratos_contribuyentes=(contract,),
    )

    path = ExportadorJSON().exportar([alert], str(tmp_path))

    output = Path(path)
    assert output.read_bytes()[:3] != b"\xef\xbb\xbf"
    data = json.loads(output.read_text(encoding="utf-8"))
    assert data[0]["descripcion"] == "Descripción"
    assert data[0]["importe"] == "123.4500"
    assert data[0]["contratos"][0]["importe_adjudicado"] == "123.45"
    assert json.loads(data[0]["contratos"][0]["versiones"])[0]["seleccionada"]


def test_exporta_lista_vacia_como_array_json(tmp_path):
    path = ExportadorJSON().exportar([], str(tmp_path))

    assert json.loads(Path(path).read_text(encoding="utf-8")) == []


def test_error_de_escritura_se_registra_y_se_propaga(tmp_path, monkeypatch):
    target_path = tmp_path / "alertas.json"
    original_open = type(target_path).open

    def failing_open(path, *args, **kwargs):
        if path == target_path:
            raise OSError("disco lleno")
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr(type(target_path), "open", failing_open)

    with pytest.raises(OSError, match="disco lleno"):
        ExportadorJSON().exportar([], str(tmp_path))
