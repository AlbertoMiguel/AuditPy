"""Tests para el caso de uso GenerarInformeAlertasUseCase."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.application.usecases.generar_informe_alertas_usecase import (
    GenerarInformeAlertasUseCase,
)
from src.application.ports.contrato_repository import ContratoRepository, ContratoDTO
from src.application.ports.configuracion_port import ConfiguracionPort
from src.infrastructure.repositories.contrato_memory_repository import ContratoMemoryRepository


class FakeConfig(ConfiguracionPort):
    def obtener_cifs_organo(self):
        return ["P2800700C", "A81883316", "P2800060B"]

    def obtener_umbrales(self):
        return {
            "servicios": {
                "limite_inferior": 14000.0,
                "limite_superior": 14999.99,
                "acumulado_anual": 15000.0,
            },
            "obras": {
                "limite_inferior": 38000.0,
                "limite_superior": 39999.99,
                "acumulado_anual": 40000.0,
            },
        }

    def obtener_dias_ventana(self):
        return 90

    def obtener_indicadores_riesgo(self):
        return {
            "umbral_legal": {
                "lcsp": {
                    "vigente_desde": "2020-02-06",
                    "base_importe": "valor_estimado_sin_iva",
                    "suministros_servicios_eur": 15000,
                    "obras_eur": 40000,
                },
            },
            "indicadores_heuristicos": {
                "importes": {
                    "proximidad_porcentaje": 0.95,
                    "repeticiones_minimas": 2,
                },
                "acumulado_anual": {
                    "suministros_servicios_eur": 15000,
                    "obras_eur": 40000,
                },
                "fraccionamiento": {
                    "dias_ventana": 90,
                    "similitud_objeto_minima": 0.6,
                    "prefijo_cpv": 4,
                },
                "concentracion": {
                    "proporcion_minima": 0.5,
                    "adjudicaciones_minimas": 3,
                    "max_licitadores": 1,
                },
            },
        }

    def obtener_ruta_xml(self):
        return "./data/contratos_ejemplo.xml"

    def obtener_ruta_reportes(self):
        return "./reports"

    def obtener_encoding(self):
        return "utf-8"

    def obtener_fuentes_externas(self):
        return {}


class FakeRepo(ContratoRepository):
    def __init__(self, contratos):
        self._contratos = list(contratos)

    def guardar(self, contrato):
        self._contratos.append(contrato)

    def obtener_todos(self):
        return list(self._contratos)

    def obtener_por_cif(self, cif):
        return [c for c in self._contratos if c.cbc_company_id == cif]

    def obtener_historial(self, expediente, lote=None, organo=None):
        return []

    def limpiar(self):
        self._contratos.clear()


def _dto(id_, cif, amount, date, obj, cpv=None, tipo="servicios", minor=True):
    return ContratoDTO(
        id=id_,
        cbc_company_id=cif,
        cbc_total_amount=amount,
        cbc_issue_date=date,
        cbc_contract_object=obj,
        cpv_codes=cpv or [],
        tipo_contrato=tipo,
        cif_valido=True,
        es_contrato_menor=minor,
    )


def test_regla_1_detecta_servicios_y_obras():
    contratos = [
        _dto("C1", "P1", 14500.0, "2024-01-15", "limpieza", ["50200000"], "servicios"),
        _dto("C2", "P1", 38500.0, "2024-03-10", "fachada", ["71251714"], "obras"),
    ]
    repo = FakeRepo(contratos)
    usecase = GenerarInformeAlertasUseCase(repo, FakeConfig())
    alertas = usecase.ejecutar()

    tipo1 = [
        a for a in alertas
        if a.tipo_regla == "Indicador heurístico 1 - Proximidad al umbral"
    ]
    assert len(tipo1) == 2  # servicios 14500 y obra 38500 ambas en zona sospechosa
    assert all("no límite legal" in alerta.detalle for alerta in tipo1)


def test_regla_2_fraccionamiento_temporal():
    contratos = [
        _dto("C1", "P1", 14500.0, "2024-01-15", "limpieza", ["50200000"], "servicios"),
        _dto("C2", "P1", 12300.0, "2024-02-20", "limpieza", ["50200000"], "servicios"),
    ]
    repo = FakeRepo(contratos)
    usecase = GenerarInformeAlertasUseCase(repo, FakeConfig())
    alertas = usecase.ejecutar()

    tipo2 = [
        a for a in alertas
        if a.tipo_regla == "Indicador heurístico 2 - Coincidencia temporal y de objeto"
    ]
    assert len(tipo2) == 1
    assert tipo2[0].cif == "P1"
    assert tipo2[0].expedientes == ("C1", "C2")
    assert len(tipo2[0].contratos_contribuyentes) == 2
    assert "solo activan una alerta para revisión" in tipo2[0].detalle


def test_regla_3_anual_natural():
    contratos = [
        _dto("C1", "P1", 14500.0, "2024-01-15", "limpieza", [], "servicios"),
        _dto("C2", "P1", 12300.0, "2024-02-20", "limpieza", [], "servicios"),
        _dto("C3", "P1", 10000.0, "2024-03-10", "jardín", [], "servicios"),
    ]
    repo = FakeRepo(contratos)
    usecase = GenerarInformeAlertasUseCase(repo, FakeConfig())
    alertas = usecase.ejecutar()

    tipo3 = [
        a for a in alertas
        if a.tipo_regla == "Indicador heurístico 3 - Acumulación anual"
    ]
    assert len(tipo3) == 1
    assert tipo3[0].cif == "P1"
    assert tipo3[0].importe == 36800.0
    assert tipo3[0].expedientes == ("C1", "C2", "C3")
    assert "no es una conclusión de fraccionamiento o ilegalidad" in tipo3[0].detalle


def test_regla_3_separa_categorias():
    contratos = [
        _dto("C1", "P1", 10000.0, "2024-01-15", "limpieza", ["50200000"], "servicios"),
        _dto("C2", "P1", 10000.0, "2024-02-15", "limpieza", ["50200000"], "servicios"),
        _dto("C3", "P1", 30000.0, "2024-03-15", "obra", ["71251714"], "obras"),
    ]
    repo = FakeRepo(contratos)
    usecase = GenerarInformeAlertasUseCase(repo, FakeConfig())
    alertas = usecase.ejecutar()
    tipo3 = [
        a for a in alertas
        if a.tipo_regla == "Indicador heurístico 3 - Acumulación anual"
    ]
    assert len(tipo3) == 1
    assert tipo3[0].importe == 20000.0


def test_periodo_filtra_fecha_y_procedimientos_no_menores():
    contratos = [
        _dto("C-2025", "P1", 14500, "2025-03-10", "limpieza", ["50200000"]),
        _dto("C-2024", "P1", 14500, "2024-03-10", "limpieza", ["50200000"]),
        _dto(
            "NO-MENOR",
            "P1",
            14500,
            "2025-04-10",
            "limpieza",
            ["50200000"],
            minor=False,
        ),
    ]
    usecase = GenerarInformeAlertasUseCase(FakeRepo(contratos), FakeConfig(), periodo_anio=2025)

    alertas = usecase.ejecutar()

    assert len(alertas) == 1
    assert alertas[0].anno == 2025
    assert alertas[0].expedientes == ("C-2025",)
    assert alertas[0].importe == 14500


def test_alerta_incluye_historial_de_versiones_del_contrato_consolidado():
    repo = ContratoMemoryRepository()
    common = {
        "cbc_issue_date": "2025-01-15",
        "cbc_contract_object": "limpieza de edificios",
        "identificador_expediente": "EXP-HIST",
        "identificador_lote": "LOTE-1",
        "cbc_contracting_authority_id": "P2800700C",
        "codigo_procedimiento": "6",
        "es_contrato_menor": True,
        "tipo_contrato": "servicios",
    }
    for announcement, updated, amount in (
        ("ANN-1", "2025-01-01T10:00:00Z", 14000),
        ("ANN-2", "2025-02-01T10:00:00Z", 14500),
    ):
        repo.guardar(
            ContratoDTO(
                id=f"EXP-HIST|LOTE-1|{announcement}",
                identificador_anuncio=announcement,
                cbc_company_id="A81883316",
                adjudicatario_cif="A81883316",
                cbc_total_amount=amount,
                fecha_actualizacion=updated,
                estado_adjudicacion="8",
                **common,
            )
        )

    alerts = GenerarInformeAlertasUseCase(repo, FakeConfig(), 2025).ejecutar()
    near_threshold = next(
        alert for alert in alerts
        if alert.tipo_regla == "Indicador heurístico 1 - Proximidad al umbral"
    )

    assert [version.numero_version for version in near_threshold.versiones_usadas] == [1, 2]
    assert [version.seleccionada for version in near_threshold.versiones_usadas] == [
        False,
        True,
    ]


def test_codigos_de_procedimiento_no_informados_o_desconocidos_no_generan_alertas():
    sin_codigo = _dto(
        "SIN-CODIGO",
        "P1",
        14500,
        "2025-03-10",
        "limpieza",
        minor=False,
    )
    sin_codigo.estado_codigo_procedimiento = "no_informado"
    desconocido = _dto(
        "CODIGO-X",
        "P1",
        14500,
        "2025-03-10",
        "limpieza",
        minor=False,
    )
    desconocido.codigo_procedimiento = "77"
    desconocido.estado_codigo_procedimiento = "no_reconocido"

    usecase = GenerarInformeAlertasUseCase(
        FakeRepo([sin_codigo, desconocido]),
        FakeConfig(),
        periodo_anio=2025,
    )

    assert usecase.ejecutar() == []


def test_umbrales_heuristicos_no_se_aplican_a_contratos_anteriores_a_su_vigencia():
    contrato_historico = _dto(
        "HISTORICO",
        "P1",
        14500,
        "2020-02-05",
        "limpieza",
        ["50200000"],
    )

    alertas = GenerarInformeAlertasUseCase(
        FakeRepo([contrato_historico]),
        FakeConfig(),
    ).ejecutar()

    assert alertas == []


if __name__ == "__main__":
    test_regla_1_detecta_servicios_y_obras()
    test_regla_2_fraccionamiento_temporal()
    test_regla_3_anual_natural()
    print("Todos los tests del caso de uso de alertas pasaron.")
