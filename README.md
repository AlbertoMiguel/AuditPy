# AuditPy - Revisión de contratación pública en España

[![CI](https://github.com/AlbertoMiguel/AuditPy/actions/workflows/ci.yml/badge.svg)](https://github.com/AlbertoMiguel/AuditPy/actions/workflows/ci.yml)
![Python 3.10 to 3.14](https://img.shields.io/badge/Python-3.10%20to%203.14-blue?logo=python&logoColor=white)
[![License: PolyForm Noncommercial 1.0.0](https://img.shields.io/badge/License-PolyForm%20Noncommercial%201.0.0-blue)](https://polyformproject.org/licenses/noncommercial/1.0.0)

## Indicios explicables para revisión humana

### Documentación y planificación

- [Documentación general](DOCUMENTACION.md)
- [Especificación del plan de mejoras](docs/planes/ESPECIFICACION_PLAN_MEJORAS.md)
- [Plan de actuación actualizado](docs/planes/PLAN_ACTUACION_ACTUALIZADO.md)
- [Plan de mejoras futuras](docs/planes/PLAN_MEJORAS_FUTURAS.md)
- [Plan de arquitectura hexagonal, DDD y tests](docs/planes/PLAN_ARQUITECTURA_TESTS_DDD.md)
- [Informe de verificación jurídica y técnica (decisiones de implementación aprobadas)](docs/validacion/INFORME_VERIFICACION_JURIDICA.md)
- [Informe de verificación 2025](docs/validacion/INFORME_VERIFICACION_2025.md)
- [Estructura completa del proyecto](docs/arquitectura/ESTRUCTURA_COMPLETA.md)

### Estructura del Proyecto

```
AuditPy/
├── README.md
├── DOCUMENTACION.md
├── .github/
│   └── workflows/
│       └── ci.yml
├── config/
│   ├── config.yaml
│   └── cpv_mapping.yaml
├── docs/
│   ├── arquitectura/
│   │   └── ESTRUCTURA_COMPLETA.md
│   ├── planes/
│   │   ├── ESPECIFICACION_PLAN_MEJORAS.md
│   │   ├── PLAN_ACTUACION_ACTUALIZADO.md
│   │   ├── PLAN_ARQUITECTURA_TESTS_DDD.md
│   │   └── PLAN_MEJORAS_FUTURAS.md
│   └── validacion/
│       ├── INFORME_VERIFICACION_2025.md
│       └── INFORME_VERIFICACION_JURIDICA.md
├── data/                       # Fuentes y caché PLACSP
├── reports/                    # Informes generados
├── src/
│   ├── domain/                 # Entidades, value objects y reglas
│   ├── application/
│   │   ├── mappers/
│   │   ├── models/             # Modelos de aplicación, como Alerta
│   │   ├── ports/
│   │   └── usecases/
│   ├── infrastructure/
│   │   ├── adapters/           # Parsers, configuración y pipeline PLACSP
│   │   └── repositories/       # Repositorios y exportadores
│   ├── utils/                  # Utilidades de compatibilidad
│   └── main.py                 # CLI y composición de dependencias
├── tests/
│   ├── architecture/
│   ├── domain/
│   ├── application/
│   ├── infrastructure/
│   └── integration/
├── scripts/
│   └── download_and_filter_placsp.py  # Fachada de compatibilidad PLACSP
├── requirements.txt
├── requirements-dev.txt
└── pytest.ini
```

`src/main.py` compone los casos de uso y adaptadores. El pipeline PLACSP está
implementado en `src/infrastructure/adapters/placsp_pipeline.py`; el script de
`scripts/` conserva la interfaz de compatibilidad.

### Indicadores heurísticos de alertas de contratos menores

1. **Proximidad al umbral**: importe dentro de una banda configurable de revisión.
2. **Coincidencia temporal y de objeto**: grupo similar dentro de la ventana configurada que supera una referencia de acumulación.
3. **Acumulación anual**: importe agregado por adjudicatario, año y categoría por encima de una referencia heurística.

Estas reglas generan alertas explicables para revisión; la suma o coincidencia
no declara fraccionamiento ni ilegalidad. Las reglas históricas no se aplican
automáticamente a fechas anteriores al 6 de febrero de 2020.

### Indicadores de riesgo adicionales

Se generan en `indicadores_riesgo.csv` (y en el fichero anual correspondiente),
separados de `alertas.csv`; ambos informes presentan alertas heurísticas para
revisión humana:

- posible fraccionamiento por órgano y ventana temporal, catalogado como:
  - **3.1**: cada valor estimado individual está bajo el umbral y la suma lo
    supera;
  - **3.2**: se cumple el mismo criterio, pero falta al menos un valor
    estimado y se usa el importe adjudicado reportado como aproximación,
    indicando que la base de IVA del dato de origen debe verificarse;
  - si algún importe individual alcanza el umbral, el grupo no se cataloga
    como 3.1/3.2. La agrupación exige similitud CPV/objeto, órgano identificable
    y fechas próximas;
- concentración por proveedor y adjudicaciones con una sola oferta, cuando el
  dato de licitadores está publicado;
- importes por debajo y repeticiones próximas a los umbrales configurados;
- campos esenciales ausentes o clasificados como desconocidos;
- secuencias incompatibles entre adjudicación, formalización e inicio publicado
  si esas fechas están disponibles, y entre inicio/fin del periodo planificado
  solo cuando se extraen de su contenedor XML correspondiente.

Todos los resultados son **indicios para revisión**, nunca conclusiones de
fraccionamiento, fraude o ilegalidad. Los parámetros heurísticos (por defecto,
90 días, similitud de texto 0,6, concentración del 50% con al menos 3 contratos
y umbral de una oferta) se encuentran en `config/config.yaml` y no son reglas
legales universales.

Los códigos 3.1 y 3.2 identifican subreglas del indicador de riesgo de
fraccionamiento; no son las reglas históricas de alerta de contratos menores.

La configuración separa `umbral_legal.lcsp` de `indicadores_heuristicos`.
Como referencia general LCSP desde el 2018-03-09, se usan comparaciones
estrictas (`<`) de valor estimado sin IVA: 15.000 EUR para suministros/servicios
y 40.000 EUR para obras. Para la regla `importe_bajo_umbral` solo se compara
`EstimatedOverallContractAmount`; no se sustituye por precio adjudicado ni por
importe bruto. Si falta valor estimado, la comparación legal queda no evaluable.
La revisión experta confirmó la aplicabilidad a las entidades configuradas; no
se presume para otras entidades. La semántica fiscal concreta del dato
publicado no se puede verificar solo por el nombre del campo.

Los indicadores incluyen `ResultCode` 1, 2, 8 y 9 conservando el código
individual; esto no declara equivalencia jurídica entre sus etapas. Los
códigos ausentes o no reconocidos se conservan como no evaluables. AuditPy no
comprueba la versión CODICE declarada por cada anuncio.

Las bandas 14.000–14.999,99 EUR y 38.000–39.999,99 EUR son alertas
heurísticas configurables, no límites legales. Por separado,
`proximidad_porcentaje: 0.95` activa la agrupación de repeticiones cuando el
importe queda en `[95 % del umbral, umbral)`: 14.250–menos de 15.000 EUR para
suministros/servicios y 38.000–menos de 40.000 EUR para obras. Acumulados,
ventanas temporales, similitud de objeto, prefijos CPV, concentración, número
de ofertas y repeticiones son parámetros heurísticos. La ventana se configura
una sola vez en `indicadores_heuristicos.fraccionamiento.dias_ventana`.

En las heurísticas de proximidad y agrupación se prefiere el valor estimado; si
falta, puede usarse el importe adjudicado neto reportado o, como último recurso,
el importe adjudicado genérico. Cada alerta indica la base usada y advierte si
el tratamiento del IVA no puede verificarse. La concentración usa importes
adjudicados; las reglas sobre ofertas usan el número de licitadores, cuando
está disponible.
No se aplican esos valores a fechas anteriores. Debe confirmarse que cada
entidad y contrato está sujeto a ese régimen; la referencia normativa es el
[texto consolidado de la LCSP en el BOE](https://www.boe.es/buscar/act.php?id=BOE-A-2017-12902),
artículo 118.

En PLACSP ATOM, `TenderResult/StartDate` se conserva como inicio publicado y
`ProcurementProject/PlannedPeriod/StartDate`/`EndDate` como periodo planificado.
Los `EndDate` de plazos de presentación o disponibilidad de documentos no se
usan como fin de ejecución. Si falta una fecha de fin contractual validada, la
comparación queda como **NO_EVALUABLE**. Las fechas publicadas tampoco
demuestran por sí mismas la ejecución real.

Los registros sin órgano identificable se conservan y se informan aparte; no
se atribuyen a un órgano ni se usan para generar indicios de riesgo por importe
o incoherencias temporales. Se muestran como expedientes incompletos o resultados
no evaluables hasta que puedan vincularse a un órgano identificable.

En las reglas históricas de alerta, solo `ProcedureCode=6` sigue siendo elegible.
Los procedimientos reconocidos no menores ahora se conservan para el análisis
adicional, pero no se incorporan a esas alertas. Los códigos ausentes y
desconocidos conservan su estado y no se clasifican como contratos menores. La
etiqueta de `ProcedureCode` es una clasificación técnica de la
[lista CODICE de sindicación](https://contrataciondelestado.es/codice/cl/2.07/SyndicationTenderingProcessCode-2.07.gc);
no sustituye la validación jurídica.

### Ejecución

```bash
cd d:\AuditPy
python -m pip install -r requirements.txt
python -m src.main
```

Para instalar también las dependencias de desarrollo y ejecutar la suite
(incluidos los tests de arquitectura):

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

La integración continua prueba Python 3.10, 3.11, 3.12, 3.13 y 3.14 en Linux
y también ejecuta la suite en Windows con Python 3.14, en cada push y pull
request. `requirements.txt` contiene dependencias de ejecución;
`requirements-dev.txt` las incluye y añade pytest, pytest-cov y Ruff.

Un job separado ejecuta `python -m ruff check .` con las reglas definidas en
`ruff.toml`; el mismo comando puede ejecutarse localmente.
La suite también exige al menos un 70 % de cobertura de líneas.

La suite incluye `tests/architecture/test_layer_dependencies.py`, que verifica
estáticamente con AST las dependencias entre capas y no requiere herramientas
adicionales.

Para procesar los datos mensuales PLACSP descargados o disponibles en `data/`:

```bash
python -m src.main --placsp-year 2025
```

### Adaptadores opcionales

`ExportadorJSON` y `ContratoSQLiteRepository` están disponibles como
componentes reutilizables, pero no se integran en la CLI ni forman parte de
las salidas generadas automáticamente. El exportador JSON produce un array
UTF-8 sin BOM; los importes `Decimal` se escriben como cadenas para conservar
su precisión y los campos `versiones`/`versiones_usadas` contienen JSON
serializado como cadena. El repositorio SQLite persiste y reconstruye
`ContratoDTO`, incluidos importes `Decimal` e historial `VersionExpediente`;
su ciclo de vida se administra llamando a `cerrar()`.

El proceso genera `auditoria_<año>_contratos.csv`, `alertas_<año>.csv`,
`alertas.csv`, `indicadores_riesgo_<año>.csv`,
`visor_revision_<año>.html` y `resumen_auditoria_<año>.json` en `reports/`.
También actualiza las salidas genéricas `indicadores_riesgo.csv` y
`visor_revision.html`. Abre el HTML localmente en un navegador: es
autónomo, ofrece pestañas para indicios, resultados sin hallazgos y no
evaluables y expedientes incompletos, con contadores, búsqueda, evidencia,
limitaciones y enlaces a los anuncios de origen disponibles. Los registros
`expediente_incompleto` se agrupan aparte de su estado. Al desplegar un
indicador, muestra sus contratos relacionados en una tabla, una fila por
contrato. No necesita servidor ni dependencias web.

El CSV de indicadores incluye las URLs de detalle de cada fila, deduplicadas
para los indicadores agrupados. Se toma el enlace de detalle publicado en
ATOM; si no está disponible, se conserva como respaldo el ID del anuncio. El resumen
incluye el criterio temporal y económico, la versión del parser, huellas de
origen/configuración, contadores de inclusión y descarte y errores de fuentes.
Las rutas se resuelven desde la raíz del proyecto. Los CSV se generan con
codificación UTF-8 BOM, conservan las columnas anteriores y añaden periodo,
categoría, expedientes, URL de origen e importes contribuyentes. El CSV
contractual incluye `codigo_procedimiento`,
`estado_codigo_procedimiento` y su etiqueta conocida; el resumen indica cuántas
entradas carecían de código o tenían un código no reconocido y cuántos
registros de cada estado se conservaron.

## Licencia

El material original de AuditPy se ofrece bajo la
[PolyForm Noncommercial License 1.0.0](https://polyformproject.org/licenses/noncommercial/1.0.0).
Consulta [LICENSE](LICENSE) y el texto oficial para conocer sus permisos,
definiciones y condiciones. Los materiales de terceros quedan sujetos a sus
propias licencias. Esta licencia restringe el uso comercial y no es una
licencia open source aprobada por la OSI.
