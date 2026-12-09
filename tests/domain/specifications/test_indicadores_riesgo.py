from decimal import Decimal
from copy import deepcopy

from src.domain.entities.contrato import Contrato
from src.domain.specifications.indicadores_riesgo import EvaluadorIndicadoresRiesgo
from src.domain.valueobjects.version_expediente import VersionExpediente


CONFIG = {
    "umbral_legal": {
        "lcsp": {
            "vigente_desde": "2018-03-09",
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


def _contract(
    identifier,
    *,
    supplier="A81883316",
    authority="P2800700C",
    authority_valid=True,
    amount=Decimal("1000"),
    estimated=None,
    net=None,
    date="2025-01-01",
    category="servicios",
    obj="limpieza de edificios",
    cpv=None,
    bidders=None,
    procedure="6",
    status="8",
    updated="2025-02-01",
    url="",
):
    return Contrato(
        id=identifier,
        expediente=identifier,
        proveedor_cif=supplier,
        adjudicatario_cif=supplier,
        cif_valido=bool(supplier),
        organo_cif=authority,
        organo_cif_valido=authority_valid,
        importe_adjudicado_reportado=amount,
        importe_adjudicado_neto=net,
        valor_estimado=estimated,
        fecha_adjudicacion=date,
        objeto=obj,
        categoria_contrato=category,
        codigos_cpv=cpv or [],
        numero_licitadores=bidders,
        codigo_procedimiento=procedure or "",
        estado_procedimiento="reconocido" if procedure else "no_informado",
        es_contrato_menor=procedure == "6",
        estado_adjudicacion=status,
        fecha_actualizacion=updated,
        url_origen=url,
    )


def _for_rule(rows, rule):
    return [row for row in rows if row.regla == rule]


def test_posible_fraccionamiento_usa_organo_similitud_ventana_y_valor_estimado():
    contracts = [
        _contract(
            "E1",
            supplier="PROV-1",
            amount=Decimal("7000"),
            estimated=Decimal("9000"),
            date="2025-01-01",
            cpv=["50200000"],
            url="https://contrataciondelestado.es/anuncio/E1",
        ),
        _contract(
            "E2",
            supplier="PROV-2",
            amount=Decimal("7000"),
            estimated=Decimal("9000"),
            date="2025-03-20",
            cpv=["50209999"],
            obj="asunto no similar",
            url="https://contrataciondelestado.es/anuncio/E2",
        ),
    ]

    findings = _for_rule(EvaluadorIndicadoresRiesgo(CONFIG).evaluar(contracts), "posible_fraccionamiento")
    alerts = [row for row in findings if row.estado == "INDICIO"]

    assert len(alerts) == 1
    assert alerts[0].subregla == "3.1"
    assert alerts[0].importe == Decimal("18000")
    assert alerts[0].urls_origen == (
        "https://contrataciondelestado.es/anuncio/E1",
        "https://contrataciondelestado.es/anuncio/E2",
    )
    assert [contract.expediente for contract in alerts[0].contratos] == ["E1", "E2"]
    assert [contract.importe_adjudicado for contract in alerts[0].contratos] == [
        Decimal("7000"),
        Decimal("7000"),
    ]
    assert "valor estimado" in alerts[0].evidencia
    assert "no demuestran fraccionamiento" in alerts[0].limitaciones


def test_acumulacion_otros_procedimientos_usa_umbral_separado_y_no_mezcla_alcances():
    config = deepcopy(CONFIG)
    config["indicadores_heuristicos"]["acumulados_otros_procedimientos"] = {
        "suministros_servicios_eur": 12000,
        "obras_eur": 40000,
    }
    contracts = [
        _contract("MINOR-1", estimated=Decimal("6500"), date="2025-01-01", cpv=["50200000"]),
        _contract("MINOR-2", estimated=Decimal("6500"), date="2025-01-02", cpv=["50200000"]),
        _contract(
            "OTHER-1",
            procedure="2",
            estimated=Decimal("6500"),
            date="2025-01-03",
            cpv=["50200000"],
        ),
        _contract(
            "OTHER-2",
            procedure="2",
            estimated=Decimal("6500"),
            date="2025-01-04",
            cpv=["50200000"],
        ),
    ]

    findings = _for_rule(
        EvaluadorIndicadoresRiesgo(config).evaluar(contracts),
        "posible_fraccionamiento",
    )
    alerts = [row for row in findings if row.estado == "INDICIO"]

    assert len(alerts) == 1
    assert alerts[0].expedientes == ("OTHER-1", "OTHER-2")
    assert alerts[0].umbral == "12000.00 EUR"
    assert "ambito=otros_procedimientos" in alerts[0].configuracion
    assert "fuente_umbral=acumulados_otros_procedimientos" in alerts[0].configuracion


def test_procedimiento_no_clasificado_no_usa_el_acumulado_de_otros():
    config = deepcopy(CONFIG)
    config["indicadores_heuristicos"]["acumulados_otros_procedimientos"] = {
        "suministros_servicios_eur": 12000,
        "obras_eur": 40000,
    }
    contracts = [
        _contract("UNKNOWN-1", procedure="77", estimated=Decimal("6500"), cpv=["50200000"]),
        _contract(
            "UNKNOWN-2",
            procedure="77",
            estimated=Decimal("6500"),
            date="2025-01-02",
            cpv=["50200000"],
        ),
    ]
    for contract in contracts:
        contract.estado_procedimiento = "no_reconocido"

    findings = _for_rule(
        EvaluadorIndicadoresRiesgo(config).evaluar(contracts),
        "posible_fraccionamiento",
    )

    assert not [row for row in findings if row.estado == "INDICIO"]


def test_repeticion_se_agrupa_segun_el_alcance_del_umbral():
    config = deepcopy(CONFIG)
    config["indicadores_heuristicos"]["acumulados_otros_procedimientos"] = {
        "suministros_servicios_eur": 12000,
        "obras_eur": 40000,
    }
    contracts = [
        _contract("MINOR-1", estimated=Decimal("14500")),
        _contract("MINOR-2", estimated=Decimal("14500"), date="2025-01-02"),
        _contract("OTHER-1", procedure="2", estimated=Decimal("11500")),
        _contract(
            "OTHER-2",
            procedure="2",
            estimated=Decimal("11500"),
            date="2025-01-02",
        ),
    ]

    repeated = [
        row
        for row in _for_rule(
            EvaluadorIndicadoresRiesgo(config).evaluar(contracts),
            "repeticion_bajo_umbral",
        )
        if row.estado == "INDICIO"
    ]

    assert {row.umbral for row in repeated} == {"12000.00 EUR", "15000.00 EUR"}
    assert all(len(row.expedientes) == 2 for row in repeated)


def test_indicador_exhibe_historial_de_versiones_de_sus_contratos():
    contract = _contract("EXP-VERSION", estimated=Decimal("1000"))
    contract.versiones = (
        VersionExpediente(
            expediente="EXP-VERSION",
            lote="",
            numero_version=1,
            identificador_anuncio="ANN-1",
            fecha_actualizacion="2025-01-01T10:00:00Z",
            estado_adjudicacion="8",
            importe_adjudicado=Decimal("1000"),
            moneda="EUR",
            adjudicatario_cif="A81883316",
            organo="P2800700C",
            url_origen="https://contrataciondelestado.es/anuncio/ANN-1",
        ),
        VersionExpediente(
            expediente="EXP-VERSION",
            lote="",
            numero_version=2,
            identificador_anuncio="ANN-2",
            fecha_actualizacion="2025-02-01T10:00:00Z",
            estado_adjudicacion="9",
            importe_adjudicado=Decimal("1200"),
            moneda="EUR",
            adjudicatario_cif="A81883316",
            organo="P2800700C",
            url_origen="https://contrataciondelestado.es/anuncio/ANN-2",
            seleccionada=True,
            motivo_seleccion="fecha_actualizacion_mas_reciente",
        ),
    )

    findings = EvaluadorIndicadoresRiesgo(CONFIG).evaluar([contract])
    related = [finding for finding in findings if finding.versiones_usadas]

    assert related
    assert [version.numero_version for version in related[0].versiones_usadas] == [1, 2]
    assert related[0].versiones_usadas[1].seleccionada is True


def test_subregla_3_2_identifica_importe_adjudicado_aproximado_y_limite_individual():
    contracts = [
        _contract("EST-1", amount=Decimal("9000"), estimated=None),
        _contract(
            "EST-2",
            supplier="PROV-2",
            amount=Decimal("9000"),
            estimated=None,
            date="2025-01-10",
        ),
    ]

    findings = _for_rule(EvaluadorIndicadoresRiesgo(CONFIG).evaluar(contracts), "posible_fraccionamiento")
    alerts = [row for row in findings if row.estado == "INDICIO"]

    assert len(alerts) == 1
    assert alerts[0].subregla == "3.2"
    assert "importe adjudicado reportado (aproximación" in alerts[0].evidencia
    assert "aproximación" in alerts[0].limitaciones


def test_fraccionamiento_excluye_cualquier_importe_individual_en_o_sobre_umbral():
    contracts = [
        _contract("AT-LIMIT", estimated=Decimal("15000"), amount=Decimal("1000"), cpv=["50200000"]),
        _contract(
            "BELOW",
            supplier="PROV-2",
            estimated=Decimal("1000"),
            amount=Decimal("1000"),
            cpv=["50200000"],
            date="2025-01-10",
        ),
    ]

    findings = _for_rule(EvaluadorIndicadoresRiesgo(CONFIG).evaluar(contracts), "posible_fraccionamiento")

    assert all(row.estado != "INDICIO" for row in findings)
    assert {row.subregla for row in findings} == {"3.1", "3.2"}


def test_fraccionamiento_no_alerta_por_similitud_sola_organo_distinto_duplicado_o_estado_no_adjudicado():
    first = _contract("E1", amount=Decimal("6000"), cpv=["50200000"])
    similar_different_authority = _contract(
        "E2",
        authority="P2800060B",
        amount=Decimal("12000"),
        cpv=["50200001"],
    )
    below_limit = _contract("E3", amount=Decimal("6000"), cpv=["50200002"])
    repeated_version = _contract(
        "E3",
        amount=Decimal("6000"),
        cpv=["50200002"],
        updated="2025-03-01",
    )
    cancelled = _contract("E4", amount=Decimal("20000"), cpv=["50200003"], status="3")

    findings = _for_rule(
        EvaluadorIndicadoresRiesgo(CONFIG).evaluar(
            [first, similar_different_authority, below_limit, repeated_version, cancelled]
        ),
        "posible_fraccionamiento",
    )

    assert all(row.estado != "INDICIO" for row in findings)


def test_fraccionamiento_configura_similitud_textual_y_limite_de_ventana():
    similar_text = [
        _contract(
            "TEXT-1",
            amount=Decimal("9000"),
            obj="limpieza edificios",
        ),
        _contract(
            "TEXT-2",
            supplier="PROV-2",
            amount=Decimal("9000"),
            date="2025-01-10",
            obj="limpieza edificios publicos",
        ),
    ]
    outside_window = [
        _contract("TIME-1", amount=Decimal("9000"), cpv=["50200000"]),
        _contract(
            "TIME-2",
            supplier="PROV-2",
            amount=Decimal("9000"),
            date="2025-04-02",
            cpv=["50209999"],
        ),
    ]
    dissimilar_text = [
        _contract("TEXT-3", amount=Decimal("9000"), obj="limpieza edificios"),
        _contract(
            "TEXT-4",
            supplier="PROV-2",
            amount=Decimal("9000"),
            date="2025-01-10",
            obj="suministro de equipos informaticos",
        ),
    ]

    evaluator = EvaluadorIndicadoresRiesgo(CONFIG)

    positive = _for_rule(evaluator.evaluar(similar_text), "posible_fraccionamiento")
    too_late = _for_rule(evaluator.evaluar(outside_window), "posible_fraccionamiento")
    too_dissimilar = _for_rule(evaluator.evaluar(dissimilar_text), "posible_fraccionamiento")

    assert any(row.estado == "INDICIO" for row in positive)
    assert all(row.estado != "INDICIO" for row in too_late)
    assert all(row.estado != "INDICIO" for row in too_dissimilar)


def test_concentracion_y_licitador_unico_excluyen_dobles_y_estados_no_adjudicados():
    contracts = [
        _contract("E1", amount=Decimal("10000"), bidders=1),
        _contract("E2", amount=Decimal("10000"), bidders=2),
        _contract("E3", amount=Decimal("10000"), bidders=2),
        _contract("E4", supplier="PROV-2", amount=Decimal("20000"), bidders=1),
        _contract("CANCELLED", amount=Decimal("90000"), status="3"),
    ]

    findings = EvaluadorIndicadoresRiesgo(CONFIG).evaluar(contracts)
    concentration = _for_rule(findings, "concentracion_adjudicaciones")
    single_bidder = _for_rule(findings, "licitadores_escasos")

    assert len(concentration) == 1
    assert concentration[0].proveedor == "A81883316"
    assert "60.0%" in concentration[0].evidencia
    assert {row.expedientes for row in single_bidder} == {
        ("E1",),
        ("E4",),
    }


def test_resultado_sin_concentracion_no_se_suprime_por_indicios_de_licitador_unico():
    contracts = [
        _contract("E1", supplier="SUP-1", amount=Decimal("10000"), bidders=1),
        _contract("E2", supplier="SUP-2", amount=Decimal("10000"), bidders=2),
        _contract("E3", supplier="SUP-3", amount=Decimal("10000"), bidders=2),
    ]

    findings = EvaluadorIndicadoresRiesgo(CONFIG).evaluar(contracts)
    concentration = _for_rule(findings, "concentracion_adjudicaciones")
    bidder_count = _for_rule(findings, "licitadores_escasos")

    assert len(concentration) == 1
    assert concentration[0].estado == "SIN_HALLAZGOS"
    assert any(row.estado == "INDICIO" for row in bidder_count)


def test_concentracion_usa_importe_adjudicado_y_no_valor_estimado():
    contracts = [
        _contract(
            f"ESTIMATED-SUPPLIER-{index}",
            supplier="SUPPLIER-1",
            amount=Decimal("100"),
            estimated=Decimal("14999.99"),
        )
        for index in range(3)
    ]
    contracts.append(
        _contract(
            "AWARD-DOMINANT",
            supplier="SUPPLIER-2",
            amount=Decimal("700"),
            estimated=Decimal("100"),
        )
    )

    concentration = _for_rule(
        EvaluadorIndicadoresRiesgo(CONFIG).evaluar(contracts),
        "concentracion_adjudicaciones",
    )

    assert len(concentration) == 1
    assert concentration[0].estado == "SIN_HALLAZGOS"
    assert "base_importe=importe_adjudicado_neto/reportado" in concentration[0].configuracion


def test_repeticion_sin_hallazgos_se_informa_aunque_haya_importes_bajos():
    findings = EvaluadorIndicadoresRiesgo(CONFIG).evaluar([
        _contract("ONE-NEAR", amount=Decimal("14500")),
    ])

    repeated = _for_rule(findings, "repeticion_bajo_umbral")

    assert len(repeated) == 1
    assert repeated[0].estado == "SIN_HALLAZGOS"


def test_registros_sin_organo_solo_se_muestran_como_incompletos():
    contracts = [
        _contract(
            "UNKNOWN-AUTH-1",
            authority="",
            authority_valid=False,
            amount=Decimal("14500"),
            estimated=Decimal("14500"),
            date="2025-01-01",
        ),
        _contract(
            "UNKNOWN-AUTH-2",
            authority="",
            authority_valid=False,
            amount=Decimal("14900"),
            estimated=Decimal("14900"),
            date="2025-01-10",
        ),
    ]
    contracts[0].fecha_formalizacion = "2024-12-31"

    findings = EvaluadorIndicadoresRiesgo(CONFIG).evaluar(contracts)
    low_amounts = _for_rule(findings, "importe_bajo_umbral")
    repeated = _for_rule(findings, "repeticion_bajo_umbral")
    authority_summary = _for_rule(findings, "organo_no_identificable")
    incomplete = _for_rule(findings, "expediente_incompleto")
    temporal = _for_rule(findings, "incoherencia_temporal")

    assert low_amounts == []
    assert not any(row.estado == "INDICIO" for row in temporal)
    assert len(repeated) == 1
    assert repeated[0].estado == "NO_EVALUABLE"
    assert len(authority_summary) == 1
    assert "2" in authority_summary[0].evidencia
    assert {row.expedientes for row in incomplete} == {
        ("UNKNOWN-AUTH-1",),
        ("UNKNOWN-AUTH-2",),
    }


def test_umbrales_lcsp_respetan_margen_estricto_y_valor_estimado():
    contracts = [
        _contract("SERV-BELOW", estimated=Decimal("14999.99")),
        _contract("SERV-EXACT", estimated=Decimal("15000.00")),
        _contract("SERV-ABOVE", estimated=Decimal("15000.01")),
        _contract("EFFECTIVE-DATE", date="2018-03-09", estimated=Decimal("14999.99")),
        _contract("WORK-BELOW", category="obras", estimated=Decimal("39999.99")),
        _contract("WORK-EXACT", category="obras", estimated=Decimal("40000.00")),
        _contract("WORK-ABOVE", category="obras", estimated=Decimal("40000.01")),
        _contract("OLD", date="2018-03-08", estimated=Decimal("10000")),
    ]

    findings = EvaluadorIndicadoresRiesgo(CONFIG).evaluar(contracts)
    below = _for_rule(findings, "importe_bajo_umbral")
    old = _for_rule(findings, "importes_bajo_umbral_historico")

    assert {row.expedientes for row in below} == {
        ("SERV-BELOW",),
        ("EFFECTIVE-DATE",),
        ("WORK-BELOW",),
    }
    assert all(row.importe == Decimal("14999.99") or row.importe == Decimal("39999.99") for row in below)
    assert len(old) == 1
    assert old[0].estado == "NO_EVALUABLE"
    assert old[0].periodo == ""


def test_todos_los_estados_aprobados_se_incluyen_y_conservan_su_codigo():
    contracts = [
        _contract(
            f"STATUS-{status}",
            status=status,
            estimated=Decimal("1000"),
        )
        for status in ("1", "2", "8", "9")
    ]

    findings = EvaluadorIndicadoresRiesgo(CONFIG).evaluar(contracts)
    under_threshold = _for_rule(findings, "importe_bajo_umbral")

    assert {
        finding.contratos[0].estado_adjudicacion
        for finding in under_threshold
    } == {"1", "2", "8", "9"}


def test_codigo_de_estado_desconocido_se_conserva_y_es_no_evaluable():
    contracts = [
        _contract(
            "UNKNOWN-STATUS",
            status="99",
            estimated=Decimal("1000"),
        ),
        _contract(
            "MISSING-STATUS",
            status="",
            estimated=Decimal("1000"),
        ),
    ]

    findings = EvaluadorIndicadoresRiesgo(CONFIG).evaluar(contracts)
    state_findings = _for_rule(findings, "estado_adjudicacion")
    incomplete = _for_rule(findings, "expediente_incompleto")

    assert len(state_findings) == 1
    assert state_findings[0].estado == "NO_EVALUABLE"
    assert "Registros sin estado: 1" in state_findings[0].evidencia
    assert "99: 1" in state_findings[0].evidencia
    assert _for_rule(findings, "importe_bajo_umbral") == []
    assert len(incomplete) == 2
    assert all("estado_adjudicacion" in row.evidencia for row in incomplete)


def test_sin_valor_estimado_no_hay_comparacion_legal_pero_si_alerta_heuristica_explicable():
    contracts = [
        _contract("NEAR-1", amount=Decimal("14500")),
        _contract("NEAR-2", amount=Decimal("14900")),
        _contract(
            "ESTIMATED",
            supplier="PROV-2",
            amount=Decimal("500"),
            estimated=Decimal("14900"),
        ),
    ]

    findings = EvaluadorIndicadoresRiesgo(CONFIG).evaluar(contracts)
    repeated = _for_rule(findings, "repeticion_bajo_umbral")
    estimated = next(row for row in _for_rule(findings, "importe_bajo_umbral") if row.expedientes == ("ESTIMATED",))
    incomplete = next(
        row for row in _for_rule(findings, "importes_bajo_umbral_datos_incompletos")
    )

    assert len(repeated) == 1
    assert set(repeated[0].expedientes) == {"NEAR-1", "NEAR-2"}
    assert estimated.importe == Decimal("14900")
    assert "EstimatedOverallContractAmount" in estimated.evidencia
    assert "aproximación" in repeated[0].evidencia
    assert "base IVA depende del campo de origen" in repeated[0].limitaciones
    assert "sin valor estimado: 2" in incomplete.evidencia
    assert {row.expedientes for row in _for_rule(findings, "importe_bajo_umbral")} == {
        ("ESTIMATED",),
    }


def test_comparacion_legal_prefiere_valor_estimado_y_ignora_importe_bruto():
    contract = _contract(
        "PREFER-ESTIMATED",
        amount=Decimal("16000"),
        net=Decimal("16000"),
        estimated=Decimal("14999.99"),
    )

    finding = next(
        row
        for row in _for_rule(EvaluadorIndicadoresRiesgo(CONFIG).evaluar([contract]), "importe_bajo_umbral")
        if row.expedientes == ("PREFER-ESTIMATED",)
    )

    assert finding.importe == Decimal("14999.99")
    assert "valor_estimado_sin_iva" in finding.evidencia
    assert "19360" not in finding.evidencia


def test_proximidad_porcentaje_095_es_95_por_ciento_del_umbral_estricto():
    contracts = [
        _contract("SERV-UNDER-95-A", supplier="SVC-LOW", estimated=Decimal("14249.99")),
        _contract("SERV-UNDER-95-B", supplier="SVC-LOW", estimated=Decimal("14249.99")),
        _contract("SERV-AT-95-A", supplier="SVC-AT", estimated=Decimal("14250")),
        _contract("SERV-AT-95-B", supplier="SVC-AT", estimated=Decimal("14250")),
        _contract(
            "WORK-AT-95-A",
            supplier="WORK-AT",
            category="obras",
            estimated=Decimal("38000"),
        ),
        _contract(
            "WORK-AT-95-B",
            supplier="WORK-AT",
            category="obras",
            estimated=Decimal("38000"),
        ),
    ]

    repeated = _for_rule(EvaluadorIndicadoresRiesgo(CONFIG).evaluar(contracts), "repeticion_bajo_umbral")

    assert len(repeated) == 2
    assert {row.proveedor for row in repeated} == {"SVC-AT", "WORK-AT"}


def test_falta_de_fecha_o_de_importes_no_produce_comparacion_legal():
    contracts = [
        _contract("NO-DATE", estimated=Decimal("1000"), date=""),
        _contract("NO-AMOUNTS", amount=None, estimated=None),
    ]

    findings = EvaluadorIndicadoresRiesgo(CONFIG).evaluar(contracts)

    assert _for_rule(findings, "importe_bajo_umbral") == []
    assert _for_rule(findings, "importes_bajo_umbral_datos_incompletos")
    assert _for_rule(findings, "importes_bajo_umbral")


def test_importe_bruto_no_sustituye_al_valor_estimado_en_comparacion_legal():
    gross_only = _contract(
        "GROSS-ONLY",
        amount=None,
        net=None,
        estimated=None,
    )

    findings = EvaluadorIndicadoresRiesgo(CONFIG).evaluar([gross_only])

    assert _for_rule(findings, "importe_bajo_umbral") == []
    assert _for_rule(findings, "importes_bajo_umbral")
    assert "sin valor estimado: 1" in _for_rule(
        findings,
        "importes_bajo_umbral_datos_incompletos",
    )[0].evidencia


def test_datos_incompletos_se_reportan_sin_convertir_desconocidos_en_categorias():
    incomplete = _contract(
        "INCOMPLETE",
        supplier="",
        authority="",
        authority_valid=False,
        amount=None,
        date="",
        category="desconocido",
        procedure=None,
        status="",
    )

    findings = _for_rule(
        EvaluadorIndicadoresRiesgo(CONFIG).evaluar([incomplete]),
        "expediente_incompleto",
    )

    assert len(findings) == 1
    assert "tipo_contractual" in findings[0].evidencia
    assert "importe_adjudicado" in findings[0].evidencia
    assert "codigo_procedimiento" in findings[0].evidencia
    assert "organo_contratacion" in findings[0].evidencia
    assert findings[0].categoria == "desconocido"


def test_fechas_incompatibles_son_indicios_y_datos_ausentes_no_se_completan():
    invalid = _contract("BAD-DATES")
    invalid.fecha_formalizacion = "2024-12-30"
    invalid.fecha_inicio_ejecucion = "2025-01-01"
    invalid.fecha_fin_ejecucion = "2024-12-31"
    invalid.fecha_inicio_periodo_planificado = "2025-01-02"
    invalid.fecha_fin_periodo_planificado = "2025-01-01"
    incomplete = _contract("NO-DATES")
    valid = _contract("VALID-DATES")
    valid.fecha_formalizacion = "2025-01-02"
    valid.fecha_inicio_ejecucion = "2025-01-03"
    valid.fecha_fin_ejecucion = "2025-12-31"
    valid.fecha_inicio_periodo_planificado = "2025-01-03"
    valid.fecha_fin_periodo_planificado = "2025-12-31"

    findings = EvaluadorIndicadoresRiesgo(CONFIG).evaluar([invalid, incomplete, valid])
    temporal = _for_rule(findings, "incoherencia_temporal")

    alerts = [row for row in temporal if row.estado == "INDICIO"]
    assert len(alerts) == 1
    assert "formalización 2024-12-30 anterior a adjudicación 2025-01-01" in alerts[0].evidencia
    assert "fin de ejecución 2024-12-31 anterior al inicio 2025-01-01" in alerts[0].evidencia
    assert "fin del periodo planificado 2025-01-01" in alerts[0].evidencia
    assert any(row.estado == "NO_EVALUABLE" for row in temporal)


def test_modificaciones_y_pagos_se_marcan_no_evaluables():
    findings = EvaluadorIndicadoresRiesgo(CONFIG).evaluar([_contract("E1")])

    modifications = _for_rule(findings, "modificaciones_incrementos")
    payments = _for_rule(findings, "pagos_ejecucion")

    assert modifications[0].estado == "NO_EVALUABLE"
    assert payments[0].estado == "NO_EVALUABLE"
