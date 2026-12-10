import yaml

from src.infrastructure.adapters.configuracion_impl import ConfiguracionImpl


def test_config_separa_referencias_legales_y_parametros_heuristicos():
    configuracion = ConfiguracionImpl()
    riesgo = configuracion.obtener_indicadores_riesgo()
    legal = riesgo["umbral_legal"]["lcsp"]
    heuristic = riesgo["indicadores_heuristicos"]

    assert legal == {
        "vigente_desde": "2018-03-09",
        "base_importe": "valor_estimado_sin_iva",
        "suministros_servicios_eur": 15000.0,
        "obras_eur": 40000.0,
    }
    assert heuristic["importes"]["proximidad_porcentaje"] == 0.95
    assert heuristic["importes"]["bandas_proximidad"]["suministros_servicios"] == {
        "desde_eur": 14000.0,
        "hasta_eur": 14999.99,
    }
    assert heuristic["importes"]["bandas_proximidad"]["obras"] == {
        "desde_eur": 38000.0,
        "hasta_eur": 39999.99,
    }
    assert heuristic["limites_contratos_menores"]["acumulado_anual"] == {
        "suministros_servicios_eur": 15000.0,
        "obras_eur": 40000.0,
    }
    assert heuristic["acumulados_otros_procedimientos"] == {
        "suministros_servicios_eur": 15000.0,
        "obras_eur": 40000.0,
    }


def test_ventana_temporal_tiene_una_sola_fuente_de_configuracion(project_root):
    config_path = project_root / "config" / "config.yaml"
    with config_path.open(encoding="utf-8") as file:
        raw_config = yaml.safe_load(file)

    assert "fraccionamiento" not in raw_config
    assert raw_config["indicadores_heuristicos"]["fraccionamiento"]["dias_ventana"] == 90
    configuracion = ConfiguracionImpl()
    assert configuracion.obtener_dias_ventana() == (
        configuracion.obtener_indicadores_riesgo()["indicadores_heuristicos"]
        ["fraccionamiento"]["dias_ventana"]
    )


def test_configuracion_expone_numero_de_reintentos_de_descarga(tmp_path):
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        yaml.safe_dump({"descarga": {"max_reintentos": 5}}),
        encoding="utf-8",
    )

    assert ConfiguracionImpl(str(config_path)).obtener_max_reintentos() == 5


def test_umbrales_compatibles_proceden_de_bandas_y_acumulados_heuristicos():
    umbrales = ConfiguracionImpl().obtener_umbrales()

    assert umbrales["servicios"] == {
        "limite_inferior": 14000.0,
        "limite_superior": 14999.99,
        "acumulado_anual": 15000.0,
    }
    assert umbrales["obras"] == {
        "limite_inferior": 38000.0,
        "limite_superior": 39999.99,
        "acumulado_anual": 40000.0,
    }


def test_configuracion_legacy_migra_a_limites_menores_y_conserva_otros(tmp_path):
    legacy_config = {
        "umbral_legal": {
            "lcsp": {
                "suministros_servicios_eur": 16000,
                "obras_eur": 41000,
            },
        },
        "indicadores_heuristicos": {
            "importes": {
                "bandas_proximidad": {
                    "suministros_servicios": {
                        "desde_eur": 14500,
                        "hasta_eur": 15999.99,
                    },
                },
            },
            "acumulado_anual": {
                "suministros_servicios_eur": 16000,
            },
        },
    }
    config_path = tmp_path / "legacy_config.yaml"
    config_path.write_text(yaml.safe_dump(legacy_config), encoding="utf-8")
    configuracion = ConfiguracionImpl(str(config_path))
    indicadores = configuracion.obtener_indicadores_riesgo()
    heuristicas = indicadores["indicadores_heuristicos"]

    assert heuristicas["limites_contratos_menores"]["bandas_proximidad"][
        "suministros_servicios"
    ] == {"desde_eur": 14500, "hasta_eur": 15999.99}
    assert heuristicas["limites_contratos_menores"]["acumulado_anual"][
        "suministros_servicios_eur"
    ] == 16000
    assert heuristicas["acumulados_otros_procedimientos"] == {
        "suministros_servicios_eur": 16000,
        "obras_eur": 41000,
    }
