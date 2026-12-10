"""Tests para las reglas de detección de fraccionamiento."""

from datetime import date
from decimal import Decimal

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

from src.domain.specifications.reglas_fraccionamiento import (
    ReglaLimite,
    ReglaFraccionamientoTemporal,
    ReglaAnualNatural,
    UmbralConfig,
)
from src.domain.entities.contrato import Contrato


def _dto(id_, cif, amount, date, obj, cpv=None, tipo="servicios"):
    return Contrato(
        id=id_,
        proveedor_cif=cif,
        importe_adjudicado_reportado=amount,
        fecha_adjudicacion=date,
        objeto=obj,
        codigos_cpv=cpv or [],
        categoria_contrato=tipo,
        es_contrato_menor=True,
    )


SERV = UmbralConfig(14000.0, 14999.99, 15000.0)
OBRA = UmbralConfig(38000.0, 39999.99, 40000.0)
VIGENTE_DESDE = date(2018, 3, 9)


def test_regla_limite_servicios():
    regla = ReglaLimite(SERV, OBRA, VIGENTE_DESDE)
    assert regla.es_sospechoso(_dto("C1", "X1", 14500.0, "2024-01-01", "limpieza", tipo="servicios")) is True
    assert regla.es_sospechoso(_dto("C2", "X1", 12000.0, "2024-01-01", "limpieza", tipo="servicios")) is False
    assert regla.es_sospechoso(_dto("C3", "X1", 15000.0, "2024-01-01", "limpieza", tipo="servicios")) is False


def test_regla_limite_obras():
    regla = ReglaLimite(SERV, OBRA, VIGENTE_DESDE)
    # obra en zona sospechosa (38.000 - 39.999,99) debe detectarse
    assert regla.es_sospechoso(_dto("C1", "X1", 38500.0, "2024-01-01", "fachada", [], "obras")) is True
    assert regla.es_sospechoso(_dto("C2", "X1", 39000.0, "2024-01-01", "fachada", [], "obras")) is True
    assert regla.es_sospechoso(_dto("C3", "X1", 37000.0, "2024-01-01", "fachada", [], "obras")) is False
    assert regla.es_sospechoso(_dto("C4", "X1", 40000.0, "2024-01-01", "fachada", [], "obras")) is False

    # rango correcto por tipo
    assert regla.obtener_rango_sospechoso("obras") == (
        Decimal("38000.0"),
        Decimal("39999.99"),
    )
    assert regla.obtener_rango_sospechoso("servicios") == (
        Decimal("14000.0"),
        Decimal("14999.99"),
    )


def test_bandas_de_proximidad_son_inclusivas_y_prefieren_valor_estimado():
    regla = ReglaLimite(SERV, OBRA, VIGENTE_DESDE)
    limite_inferior = _dto("LOWER", "X1", 13000, "2024-01-01", "servicio")
    limite_inferior.valor_estimado = Decimal("14000")
    limite_superior = _dto("UPPER", "X1", 15000, "2024-01-01", "servicio")
    limite_superior.valor_estimado = Decimal("14999.99")
    igual_al_umbral = _dto("THRESHOLD", "X1", 14999.99, "2024-01-01", "servicio")
    igual_al_umbral.valor_estimado = Decimal("15000")

    assert regla.es_sospechoso(limite_inferior) is True
    assert regla.es_sospechoso(limite_superior) is True
    assert regla.es_sospechoso(igual_al_umbral) is False


def test_bandas_de_proximidad_respetan_los_limites_exactos():
    regla = ReglaLimite(SERV, OBRA, VIGENTE_DESDE)
    casos = (
        ("servicios", "14999.99", True),
        ("servicios", "15000.00", False),
        ("servicios", "15000.01", False),
        ("obras", "39999.99", True),
        ("obras", "40000.00", False),
        ("obras", "40000.01", False),
    )

    for categoria, importe, esperado in casos:
        contrato = _dto(
            f"{categoria}-{importe}",
            "X1",
            0,
            "2024-01-01",
            "objeto",
            tipo=categoria,
        )
        contrato.valor_estimado = Decimal(importe)
        assert regla.es_sospechoso(contrato) is esperado


def test_regla_limite_no_aplica_banda_actual_a_fecha_historica_o_ausente():
    regla = ReglaLimite(SERV, OBRA, VIGENTE_DESDE)
    anterior = _dto("OLD", "X1", 14500, "2018-03-08", "servicio")
    sin_fecha = _dto("NO-DATE", "X1", 14500, "", "servicio")

    assert regla.es_sospechoso(anterior) is False
    assert regla.es_sospechoso(sin_fecha) is False


def test_regla_fraccionamiento_temporal():
    regla = ReglaFraccionamientoTemporal(
        dias_ventana=90,
        umbral_servicios=SERV,
        umbral_obras=OBRA,
        vigente_desde=VIGENTE_DESDE,
        similitud_objeto_minima=0.6,
        prefijo_cpv=4,
    )
    contratos = [
        _dto("C1", "P1", 14500.0, "2024-01-15", "limpieza", ["50200000"], "servicios"),
        _dto("C2", "P1", 12300.0, "2024-02-20", "limpieza", ["50200000"], "servicios"),
    ]
    pares = regla.es_sospechoso(contratos, "P1")
    assert len(pares) == 1
    assert pares[0][0].id == "C1"
    assert pares[0][1].id == "C2"

    # fuera de ventana -> no sospechoso
    contratos[1].fecha_adjudicacion = "2024-06-01"
    assert regla.es_sospechoso(contratos, "P1") == []

    # CIF distinto -> no sospechoso
    assert regla.es_sospechoso(contratos, "P2") == []


def test_fraccionamiento_temporal_acumula_ventana_completa():
    regla = ReglaFraccionamientoTemporal(
        dias_ventana=90,
        umbral_servicios=SERV,
        umbral_obras=OBRA,
        vigente_desde=VIGENTE_DESDE,
        similitud_objeto_minima=0.6,
        prefijo_cpv=4,
    )
    contratos = [
        _dto("C1", "P1", 6000.0, "2024-01-10", "limpieza", ["50200000"], "servicios"),
        _dto("C2", "P1", 6000.0, "2024-01-20", "limpieza", ["50200000"], "servicios"),
        _dto("C3", "P1", 6000.0, "2024-02-10", "limpieza", ["50200000"], "servicios"),
    ]
    pares = regla.es_sospechoso(contratos, "P1")
    assert len(pares) == 1
    assert pares[0][2] == 18000.0
    assert pares[0][3] == 15000.0


def test_fraccionamiento_no_compara_un_expediente_consigo_mismo():
    regla = ReglaFraccionamientoTemporal(
        90, SERV, OBRA, VIGENTE_DESDE, 0.6, 4
    )
    primero = _dto("ANN-1", "P1", 14500, "2024-01-10", "limpieza", ["50200000"])
    segundo = _dto("ANN-2", "P1", 14500, "2024-01-20", "limpieza", ["50200000"])
    primero.expediente = "EXP-1"
    segundo.expediente = "EXP-1"

    assert regla.es_sospechoso([primero, segundo], "P1") == []


def test_fraccionamiento_usa_prefijo_cpv_y_similitud_configurables():
    regla = ReglaFraccionamientoTemporal(
        90,
        SERV,
        OBRA,
        vigente_desde=VIGENTE_DESDE,
        similitud_objeto_minima=0.9,
        prefijo_cpv=4,
    )
    primero = _dto(
        "PREFIX-1",
        "P1",
        10000,
        "2024-01-10",
        "limpieza de edificios",
        ["71250000"],
    )
    mismo_prefijo = _dto(
        "PREFIX-2",
        "P1",
        10000,
        "2024-01-20",
        "conservación de carreteras",
        ["71259999"],
    )
    distinto_prefijo = _dto(
        "DIFFERENT-CPV",
        "P1",
        10000,
        "2024-01-20",
        "conservación de carreteras",
        ["71300000"],
    )

    assert len(regla.es_sospechoso([primero, mismo_prefijo], "P1")) == 1
    assert regla.es_sospechoso([primero, distinto_prefijo], "P1") == []


def test_regla_anual_natural():
    regla = ReglaAnualNatural(SERV, OBRA, VIGENTE_DESDE)
    contratos = [
        _dto("C1", "P1", 14500.0, "2024-01-15", "limpieza", ["50200000"], "servicios"),
        _dto("C2", "P1", 12300.0, "2024-02-20", "limpieza", ["50200000"], "servicios"),
        _dto("C3", "P1", 10000.0, "2024-03-10", "jardín", ["52340000"], "servicios"),
    ]
    alertas = regla.es_sospechoso(contratos, "P1")
    # 14500+12300+10000 = 36800 > 15000
    assert len(alertas) == 1
    assert alertas[0].anno == 2024
    assert alertas[0].importe == Decimal("36800")
    assert alertas[0].limite == Decimal("15000")

    # debajo del umbral -> sin alerta
    contratos_bajos = [
        _dto("C1", "P1", 4000.0, "2024-01-15", "limpieza", [], "servicios"),
        _dto("C2", "P1", 5000.0, "2024-02-20", "limpieza", [], "servicios"),
    ]
    assert regla.es_sospechoso(contratos_bajos, "P1") == []


def test_acumulado_anual_aplica_estrictamente_los_limites_de_servicios_y_obras():
    regla = ReglaAnualNatural(SERV, OBRA, VIGENTE_DESDE)
    casos = (
        ("servicios", "14999.99", False),
        ("servicios", "15000.00", False),
        ("servicios", "15000.01", True),
        ("obras", "39999.99", False),
        ("obras", "40000.00", False),
        ("obras", "40000.01", True),
    )

    for categoria, importe, esperado in casos:
        contrato = _dto(
            f"{categoria}-{importe}",
            "P1",
            Decimal(importe),
            "2024-01-01",
            "objeto",
            tipo=categoria,
        )
        assert bool(regla.es_sospechoso([contrato], "P1")) is esperado


def test_acumulado_anual_heuristico_prefiere_valor_estimado_y_expone_base():
    contratos = [
        _dto("E1", "P1", 500.0, "2024-01-15", "limpieza"),
        _dto("E2", "P1", 500.0, "2024-02-20", "limpieza"),
    ]
    contratos[0].valor_estimado = Decimal("8000")
    contratos[1].valor_estimado = Decimal("8000")

    alertas = ReglaAnualNatural(SERV, OBRA, VIGENTE_DESDE).es_sospechoso(
        contratos,
        "P1",
    )

    assert len(alertas) == 1
    assert alertas[0].importe == Decimal("16000")
    assert alertas[0].bases == (
        "valor estimado (base IVA según campo de origen)",
        "valor estimado (base IVA según campo de origen)",
    )


def test_reglas_de_acumulacion_no_aplican_referencias_actuales_a_fechas_historicas():
    anteriores = [
        _dto("OLD-1", "P1", 14500, "2018-03-08", "limpieza"),
        _dto("OLD-2", "P1", 12300, "2018-03-08", "limpieza"),
    ]
    temporal = ReglaFraccionamientoTemporal(90, SERV, OBRA, VIGENTE_DESDE, 0.6, 4)
    anual = ReglaAnualNatural(SERV, OBRA, VIGENTE_DESDE)

    assert temporal.es_sospechoso(anteriores, "P1") == []
    assert anual.es_sospechoso(anteriores, "P1") == []


if __name__ == "__main__":
    test_regla_limite_servicios()
    test_regla_limite_obras()
    test_regla_fraccionamiento_temporal()
    test_regla_anual_natural()
    print("Todos los tests de reglas pasaron.")
