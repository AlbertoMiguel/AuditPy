# AuditPy — Análisis de contratación pública

## Propósito y límites

AuditPy procesa registros de contratación pública y produce indicadores
explicables para revisión humana. Sus resultados no determinan por sí mismos
fraccionamiento, fraude ni ilegalidad. La interpretación de campos publicados,
umbrales y estados requiere validación conforme al contexto jurídico aplicable.

La aplicación puede procesar un XML CODICE local o ejecutar el flujo anual de
PLACSP. Conserva información de procedencia y señala limitaciones cuando los
datos no permiten evaluar un indicador.

## Características implementadas

### Ingesta y operación

- Parseo XML por streaming, evitando cargar cada fichero completo en memoria.
- Pipeline anual PLACSP que descarga ZIP mensuales, procesa los anuncios ATOM,
  muestra el progreso y registra errores de descarga o procesamiento.
- Reintentos de descarga configurables, con espera exponencial y timeout.
- Manifiestos de extracción que registran tamaño, fecha de modificación,
  SHA-256 del ZIP y versión del parser.
- Opción para limpiar la caché persistente configurada.

`--incremental` está obsoleta y se conserva temporalmente por compatibilidad:
no omite el reprocesamiento ni acelera la ejecución. El flujo reutiliza la
extracción de un ZIP cuando su manifiesto de fuente coincide, pero vuelve a
parsear los archivos extraídos en cada ejecución.

`--dry-run` evita las exportaciones posteriores de auditoría, alertas,
indicadores y visor. En el flujo anual PLACSP, el pipeline puede descargar ZIP,
actualizar la caché y sus manifiestos, y guardar el resumen de ejecución. Por
tanto, no es un modo sin escrituras.

### Alertas e indicadores

Las alertas históricas de contratos menores incluyen:

1. Proximidad a bandas heurísticas configurables.
2. Coincidencias temporales y de objeto, con similitud y CPV.
3. Acumulación anual por adjudicatario y categoría.

Solo los registros clasificados con `ProcedureCode=6` se incorporan a esas
alertas. Los códigos ausentes o no reconocidos se conservan con estado
explícito, pero no se clasifican automáticamente como contratos menores.

El informe separado de indicadores de riesgo incluye patrones como
fraccionamiento por órgano y periodo (subreglas 3.1/3.2), concentración,
licitadores, importes, datos incompletos y secuencias temporales. Los
indicadores incluyen evidencia, configuración y limitaciones disponibles;
cuando faltan datos necesarios, la evaluación puede quedar como no evaluable.

La referencia general configurable usa una comparación estricta (`<`) del
valor estimado sin IVA desde la fecha configurada. Si falta ese valor, no se
sustituye por el importe adjudicado para la comparación legal. Las heurísticas
monetarias pueden indicar una base aproximada distinta, identificándola como
tal. Los importes, fechas y categorías configurados no constituyen una
validación jurídica.

### Informes

Con XML local, la CLI genera en `reports/`:

- `alertas.csv`
- `indicadores_riesgo.csv`
- `visor_revision.html`

Con `--placsp-year AÑO`, además de las salidas anuales de alertas e indicadores,
el flujo genera:

- `auditoria_AÑO_contratos.csv`
- `alertas_AÑO.csv` y `alertas.csv`
- `indicadores_riesgo_AÑO.csv` y `indicadores_riesgo.csv`
- `visor_revision_AÑO.html` y `visor_revision.html`
- `resumen_AÑO.json` con contadores, advertencias, configuración y datos de
  ejecución del pipeline

El visor HTML es autónomo y se puede abrir directamente en el navegador. Sus
contadores representan filas de indicadores, no expedientes únicos; los
expedientes incompletos se agrupan aparte y se muestran con sus limitaciones.

El código incluye un exportador JSON y un módulo SQLite en desarrollo. Ninguno
forma parte del flujo principal de la CLI; el contrato de tipos del módulo
SQLite aún debe verificarse antes de considerarlo una opción soportada.

## Arquitectura y tests

El código de producción está organizado en capas:

- `src/domain/`: entidad `Contrato`, value objects, excepciones y reglas.
- `src/application/`: casos de uso, puertos, mapeadores y modelos de resultado.
- `src/infrastructure/`: parsers, pipeline PLACSP, caché, repositorios y
  exportadores.
- `src/main.py`: CLI y composición de dependencias.

La implementación anual PLACSP está en
`src/infrastructure/adapters/placsp_pipeline.py`.
`scripts/download_and_filter_placsp.py` se mantiene como fachada de
compatibilidad.

Los tests siguen una estructura por capas en `tests/domain/`,
`tests/application/`, `tests/infrastructure/` y `tests/integration/`.
`tests/architecture/` contiene una comprobación estática con AST de la
dirección de dependencias. La estructura detallada está en
[docs/arquitectura/ESTRUCTURA_COMPLETA.md](docs/arquitectura/ESTRUCTURA_COMPLETA.md).

## Configuración e instalación

La configuración del municipio, rutas, umbrales de referencia, parámetros
heurísticos y descarga se encuentra en `config/config.yaml`. El mapeo de
divisiones CPV está en `config/cpv_mapping.yaml`. Revise esos ficheros antes
de usar el sistema con otra entidad.

AuditPy soporta Python 3.10–3.14. Para ejecutar la aplicación, instala las
dependencias de runtime de `requirements.txt`. Para contribuir y ejecutar los
tests, instala `requirements-dev.txt`, que incluye las dependencias de runtime
y las herramientas de pruebas.
Desde la raíz del repositorio:

```powershell
python -m pip install -r requirements.txt
```

## Ejecución

Procesar el XML local configurado:

```powershell
python -m src.main
```

Procesar PLACSP para un año:

```powershell
python -m src.main --placsp-year 2025
```

`--all-year AÑO` es un alias de `--placsp-year AÑO`. Para omitir las
exportaciones finales:

```powershell
python -m src.main --placsp-year 2025 --dry-run
```

Limpiar la caché persistente:

```powershell
python -m src.main --limpiar-cache
```

Ejecutar la suite completa, incluidos los tests de arquitectura:

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

GitHub Actions ejecuta esa suite para Python 3.10, 3.11, 3.12, 3.13 y 3.14 en
cambios enviados por push o pull request.

## Planificación

Las tareas técnicas y decisiones pendientes se mantienen en el
[plan de mejoras futuras](docs/planes/PLAN_MEJORAS_FUTURAS.md). La especificación
de criterios y decisiones del sistema está en
[docs/planes/ESPECIFICACION_PLAN_MEJORAS.md](docs/planes/ESPECIFICACION_PLAN_MEJORAS.md).
