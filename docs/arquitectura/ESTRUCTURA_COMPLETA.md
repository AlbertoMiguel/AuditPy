# Estructura del proyecto AuditPy

## Árbol actual

```text
AuditPy/
├── config/
│   ├── config.yaml
│   └── cpv_mapping.yaml
├── data/                              # Fuentes y caché PLACSP
├── docs/
│   ├── arquitectura/
│   │   ├── ARQUITECTURA_MULTIFUENTE_CONTRATACION.md
│   │   └── ESTRUCTURA_COMPLETA.md
│   ├── planes/
│   │   ├── ESPECIFICACION_PLAN_MEJORAS.md
│   │   ├── PLAN_ACTUACION_ACTUALIZADO.md
│   │   ├── PLAN_ARQUITECTURA_TESTS_DDD.md
│   │   └── PLAN_MEJORAS_FUTURAS.md
│   └── validacion/
│       ├── INFORME_VERIFICACION_2025.md
│       └── INFORME_VERIFICACION_JURIDICA.md
├── reports/                           # Informes generados
├── .github/
│   └── workflows/
│       └── ci.yml
├── scripts/                           # Utilidades y fachadas de compatibilidad
│   └── download_and_filter_placsp.py
├── src/
│   ├── application/
│   │   ├── mappers/
│   │   │   └── contrato_mapper.py
│   │   ├── models/
│   │   │   ├── alerta.py
│   │   │   └── contrato_dto.py
│   │   ├── ports/
│   │   │   ├── configuracion_port.py
│   │   │   ├── contrato_repository.py
│   │   │   ├── placsp_pipeline_port.py
│   │   │   └── xml_parser_port.py
│   │   └── usecases/
│   │       ├── analizar_xml_usecase.py
│   │       ├── generar_informe_alertas_usecase.py
│   │       └── generar_informe_indicadores_riesgo_usecase.py
│   ├── domain/
│   │   ├── entities/
│   │   │   └── contrato.py
│   │   ├── exceptions/
│   │   ├── specifications/
│   │   │   ├── indicadores_riesgo.py
│   │   │   └── reglas_fraccionamiento.py
│   │   └── valueobjects/
│   │       ├── cif.py
│   │       ├── cpv_mapping.py
│   │       ├── fecha.py
│   │       ├── importe.py
│   │       ├── normalizador_texto.py
│   │       └── version_expediente.py
│   ├── infrastructure/
│   │   ├── adapters/                 # Parsers, configuración, caché y pipeline
│   │   └── repositories/             # Repositorios y exportadores
│   ├── utils/                        # Utilidades compartidas/de compatibilidad
│   ├── config.py
│   └── main.py                       # CLI y composición de dependencias
├── tests/
│   ├── architecture/
│   ├── application/
│   │   ├── mappers/
│   │   └── usecases/
│   ├── domain/
│   │   ├── specifications/
│   │   └── valueobjects/
│   ├── infrastructure/
│   │   ├── adapters/
│   │   ├── test_contract_identity.py
│   │   └── repositories/
│   ├── integration/
│   └── conftest.py
├── pytest.ini
├── requirements.txt
└── requirements-dev.txt
```

Los directorios `data/` y `reports/` contienen entradas y salidas de ejecución;
no forman parte de los módulos de producción. El árbol muestra los módulos
representativos de cada paquete. En infraestructura hay adaptadores para
distintas fuentes y exportadores CSV, JSON y HTML.

## Responsabilidades y dependencias

### Dominio — `src/domain/`

Contiene el modelo `Contrato`, los value objects, las excepciones y las
especificaciones que expresan reglas de evaluación de riesgos. No debe depender
de aplicación, infraestructura, la CLI ni los scripts.

Los importes ausentes se mantienen como `None`; se usa `Decimal` para valores
monetarios y `VersionExpediente` para representar versiones de un expediente.
La normalización del CIF se concentra en el value object `CIF`.

### Aplicación — `src/application/`

- `ports/` define los límites que usan los casos de uso: repositorio,
  configuración, parser y pipeline PLACSP. `ContratoDTO` está definido como
  modelo de transporte en `models/contrato_dto.py`; los módulos de puerto
  históricos lo reexportan por compatibilidad.
- `usecases/` coordina operaciones y reglas de dominio.
- `mappers/` convierte los DTO de entrada al modelo de dominio.
- `models/` contiene modelos de resultado usados por los casos de uso y por
  adaptadores de salida, como `Alerta`.

La aplicación puede depender del dominio, pero no de infraestructura ni de la
composición de `main.py`.

### Infraestructura — `src/infrastructure/`

- `adapters/` contiene implementaciones de puertos y mecanismos concretos:
  parsers, lectura de configuración, caché y pipeline PLACSP.
- `repositories/` contiene repositorios concretos y adaptadores de salida para
  CSV, JSON y HTML.

La infraestructura depende del dominio y de contratos de aplicación
(`ports/` y modelos de salida), pero no de los casos de uso, la CLI ni los
scripts.

La propuesta para incorporar portales de contratación adicionales, preservar
procedencia y aislar los conectores del análisis actual está en
[ARQUITECTURA_MULTIFUENTE_CONTRATACION.md](./ARQUITECTURA_MULTIFUENTE_CONTRATACION.md).

### Entrada y compatibilidad

`src/main.py` analiza las opciones CLI y ensambla dependencias concretas para
ejecutar la aplicación. La implementación del proceso anual PLACSP está en
`src/infrastructure/adapters/placsp_pipeline.py`; `scripts/download_and_filter_placsp.py`
se conserva como fachada de compatibilidad y no como implementación paralela.

`src/utils/` contiene dos utilidades con responsabilidades distintas:
`versiones.py` es el serializador común del historial usado por exportadores,
y `normalizers.py` conserva el import histórico `normalize_cif` delegando al
value object `CIF`. No hay dependencias desde el dominio hacia ese wrapper; se
mantiene por compatibilidad. La prueba de arquitectura impide que este paquete
dependa de aplicación o infraestructura.

## Organización y verificación de tests

La ubicación de los tests indica el ámbito que verifican:

- `tests/domain/`: value objects y especificaciones.
- `tests/application/`: casos de uso y mapeadores.
- `tests/infrastructure/`: adaptadores y repositorios.
- `tests/integration/`: flujos que conectan varias capas.
- `tests/architecture/`: reglas estáticas de dependencias entre capas.

`tests/architecture/test_layer_dependencies.py` analiza los imports de `src/`
con la biblioteca estándar `ast`; no añade dependencias al proyecto. Comprueba
que dominio y aplicación no dependan de capas externas, que infraestructura
consuma contratos de aplicación en vez de casos de uso, y que las capas no
importen `main.py` o `scripts/`.

Desde la raíz del repositorio:

```powershell
python -m pip install -r requirements.txt
```

Para instalar las dependencias de desarrollo y ejecutar toda la suite,
incluidas las reglas de arquitectura:

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

GitHub Actions prueba Python 3.10–3.14 en cada push y pull request.

## Informes y alcance de los indicadores

La ejecución puede producir informes CSV, JSON y HTML en `reports/`. Las
alertas y los indicadores son heurísticas explicables para revisión humana,
no conclusiones jurídicas ni determinaciones de fraude o ilegalidad. Los
resultados indican las fuentes, evidencias, bases monetarias y limitaciones
disponibles; cuando faltan datos necesarios, la evaluación se identifica como
no evaluable.

Las reglas históricas de contratos menores solo consideran elegible
`ProcedureCode=6`. Los registros con código ausente o no reconocido conservan
su estado y no se incorporan a esas alertas. Los indicadores adicionales se
calculan separadamente sobre los registros conservados. La interpretación
jurídica de los datos publicados y de los parámetros debe verificarse para
cada caso.
