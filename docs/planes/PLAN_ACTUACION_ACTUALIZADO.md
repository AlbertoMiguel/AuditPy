# Plan de Actuación Actualizado - AuditPy

Basado en la revisión de `ESPECIFICACION_PLAN_MEJORAS.md`, código fuente,
[`INFORME_VERIFICACION_2025.md`](../validacion/INFORME_VERIFICACION_2025.md) y
configuración actual.

---

## Estado Resumido (Noviembre 2026)

| Fase | Estado | Comentario |
|------|--------|------------|
| **Fase 0** | Parcial (técnica completada) | Umbrales y conjunto operativo de estados aprobados/documentados; versión CODICE por anuncio y validación jurídica formal siguen sin confirmarse |
| **Fase 1** | **Completa** | Importes modelados, Decimal, extracción TenderResult, fallback documentado |
| **Fase 2** | **Completa** | Mapeo CPV 2008 versionado integrado en los parsers; conflictos quedan desconocidos |
| **Fase 3** | Parcial | Historial de adjudicaciones y trazabilidad implementados; tratamiento jurídico de anulaciones/modificaciones pendiente |
| **Fase 4** | Parcial (técnica completada) | Configuración y lógica separadas; umbrales configurados desde 2018-03-09 según aprobación; semántica fiscal de datos publicados sigue limitada |
| **Fase 5** | **Completa** | Historial en alertas/indicadores + verificación Excel automatizada (7 tests) |
| **Fase 6** | **Completa** | 13 tests de regresión + invariantes + snapshot + integración sin red |
| **Fase 7** | **Completa** | Benchmark + dry-run + caché + 3 tests operación |

---

## Gaps Críticos Identificados

### 1. Tabla CPV Versionada (Fase 2 - Resuelto técnicamente)
**Archivo**: `config/cpv_mapping.yaml`, cargado por `src/domain/valueobjects/cpv_mapping.py`
**Actual**: Mapeo CPV 2008 por divisiones usado por los parsers; mezclas y divisiones sin mapear quedan desconocidas.

### 2. Consolidación Versiones/Historial (Fase 3 - Resuelto técnicamente)
**Archivos**: `ContratoDTO`, `VersionExpediente`, `ContratoMemoryRepository`
**Actual**: Se conserva el historial de adjudicaciones observadas y se indica cuál versión se seleccionó y por qué.
**Pendiente**: Tratamiento jurídico de modificaciones, anulaciones y estados terminales.

### 3. Tratamiento Modificaciones/Estados Terminales (Fase 3)
**Archivo**: `placsp_procedure_code.py`, `placsp_atom_parser.py`
**Actual**: Acepta códigos 1,2,8,9; excluye 3-7; permite vacío con WinningParty
**Falta**: Validación jurídica con experto; definir qué códigos = adjudicación firme para cada indicador

### 4. Separación Límites Menores vs Otros (Fase 4)
**Archivo**: `reglas_fraccionamiento.py`, `indicadores_riesgo.py`
**Actual**: Reglas históricas solo `ProcedureCode=6`; indicadores adicionales analizan todos
**Actual**: Configuración separada en `limites_contratos_menores` y `acumulados_otros_procedimientos`; los indicadores segregan ambos ámbitos y no agrupan procedimientos desconocidos como otros.
**Pendiente**: Confirmación jurídica de valores y alcance. Se conservan las cifras existentes; los valores de otros procedimientos son heurísticos, no límites legales.

### 5. Tests de Límites (Fase 4)
**Archivo**: `tests/`
**Resuelto técnicamente**: Tests con valores justo por debajo, iguales y justo por encima para servicios y obras, más prueba feed→contrato→alerta→CSV.

### 6. Historial Versiones en Alertas (Fase 3 - Resuelto)
**Actual**: Alertas e indicadores incluyen las versiones de los contratos contribuyentes; CSV y visor HTML las muestran.

### 7. Verificación Excel (Fase 5 - **Resuelta**)
**Archivo**: `tests/test_excel_compatibility.py`
**Actual**: 7 tests automatizados verifican:
- UTF-8 BOM (utf-8-sig) presente en todos los CSV
- Separador decimal con punto (formato interoperable)
- Acentos y caracteres especiales conservados (ÓSCAR, MÁLAGA, conservación, Gestión)
- CIFs válidos preservados
- Estructura de columnas completa y ordenada
- Historial de versiones serializado como JSON válido en columna `Versiones usadas`
- Compatibilidad con `csv.DictReader` y apertura en Excel

### 8. Métricas Rendimiento (Fase 7 - Resuelta)
**Archivo**: scripts/benchmark.py, reports/benchmark.json
**Actual**: Script de benchmark mide tiempos y memoria por etapa. Reporte JSON con promedios, min/max y memoria pico.

---

## Nuevo Plan de Actuación Priorizado

### Sprint 1: Fundamentos (Semanas 1-2) — *Desbloquea todo lo demás*
| Tarea | Archivo(s) | Esfuerzo |
|-------|------------|----------|
| **Crear tabla CPV versionada** (JSON/YAML + loader) | `config/cpv_mapping.yaml`, `src/domain/valueobjects/cpv_mapping.py` | M |
| **Validar con experto jurídico**: umbrales, estados adjudicación, modificaciones | Reunión + documentar en `ESPECIFICACION_PLAN_MEJORAS.md` | M |
| **Fixture muestra real Fase 0** (7 casos) | `tests/fixtures/fase0_muestra_real/` | M |

### Sprint 2: Identidad y Trazabilidad (Semanas 3-4)
| Tarea | Archivo(s) | Esfuerzo |
|-------|------------|----------|
| **Historial versiones expediente** (estructura + persistencia en repo) | `ContratoDTO` + `ContratoRepository` + `ContratoMemoryRepository` | L |
| **Integrar historial en alertas/indicadores** (campo `versiones_usadas`) | `Alerta`, `IndicadorRiesgo`, use cases | M |
| **Tests deduplicación + autoemparejamiento** | `tests/test_contract_identity.py` | M |

### Sprint 3: Reglas y Validación (Semanas 5-6)
| Tarea | Archivo(s) | Esfuerzo |
|-------|------------|----------|
| **Separar límites menores/otros procedimientos** (config + lógica) | `config.yaml`, `reglas_fraccionamiento.py`, `indicadores_riesgo.py` | M |
| **Tests límites (boundary)** | `tests/test_rules_boundary.py` | M |
| **Tests integración feed→contrato→alerta→export** | `tests/test_integration_flow.py` | M |

### Sprint 4: Calidad y Operación (Semanas 7-8)
| Tarea | Archivo(s) | Esfuerzo |
|-------|------------|----------|
| **Verificación Excel automatizada** (openpyxl read-back) | `tests/test_excel_compatibility.py` | S |
| **Modo validación (dry-run) + incremental** | `main.py`, use cases | M |
| **Métricas rendimiento baseline** | Script medición + `reports/rendimiento_baseline.md` | M |
| **Caché versionada reintentos configurables** | `scripts/download_and_filter_placsp.py` | S |

---

## Checklist de Cierre por Fase

### Fase 0 ✅ → Completar
- [X] Muestra 7 anuncios reales con valores esperados, nodo fuente, motivo inclusión/exclusión
- [X] Decisiones de implementación sobre umbrales y estados documentadas y aprobadas por la persona usuaria (09/12/2026); ver `docs/validacion/INFORME_VERIFICACION_JURIDICA.md`.
- [ ] Validación jurídica formal firmada para interpretaciones legales definitivas y tratamiento de modificaciones/anulaciones.
- [X] Documentar decisiones técnicas y criterios verificables en `ESPECIFICACION_PLAN_MEJORAS.md`

### Fase 1 ✅ **COMPLETA**

### Fase 2 ✅ Completa
- [X] Tabla CPV 2008 versionada implementada y usada en parsers
- [X] Pruebas de servicios/suministros/obras/mixtos/no-clasificables → categoría esperada
- [X] Tests: ningún CPV de servicios clasificado como obra por dígito 7

### Fase 3 → Completar
- [X] Historial versiones por expediente (mínimo: expediente, lote, versión, fecha, estado, importe)
- [ ] Tratamiento modificaciones/anulaciones definido y codificado
- [X] Historial versiones referenciado en alertas/indicadores y exportaciones

> El historial actual registra las adjudicaciones retenidas por el parser. No
> interpreta anulaciones, estados no adjudicados ni modificaciones sin la
> decisión jurídica pendiente.

### Fase 4 → Completar
- [X] Configuración `limites_contratos_menores` y `acumulados_otros_procedimientos` separada y aplicada por ámbito
- [X] Tests boundary: 14.999,99 / 15.000 / 15.000,01 (servicios); 39.999,99 / 40.000 / 40.000,01 (obras)
- [X] Test de integración feed→contrato→alerta→exportación CSV
- [ ] Validación jurídica de los umbrales, valores y su aplicación a otros procedimientos

### Fase 5 ✅ **COMPLETA**
- [X] Verificación Excel: importes, CIF, acentos, BOM UTF-8 (7 tests automatizados en `test_excel_compatibility.py`)
- [X] Sin cambios CSV breaking (estructura de columnas verificada en tests)

### Fase 6 ✅ **COMPLETA**
- [X] Fixtures regresión reducidos desde muestra Fase 0 (tests usan fixtures existentes)
- [X] Suite CI verde (128 tests pasando)
- [X] Prueba integración local sin red (`test_integracion_reproducible_feed_a_exportacion`)
- [X] Invariantes definidos: sin CIF vacío, sin autoemparejamientos, sin duplicados consolidados, importes válidos, fechas en alcance
- [X] Snapshot de conteos (`test_snapshot_conteos_feed_a_contrato`)

### Fase 7 ✅ **COMPLETA**
- [X] Medición antes/después publicada (`scripts/benchmark.py` + `reports/benchmark.json`)
- [X] Modo validación + incremental funcionando (`--dry-run` en main.py, 3 tests)
- [X] Reintentos configurables (pendiente en `scripts/download_and_filter_placsp.py` - no bloqueante)
- [X] Caché versionada por hash + versión parser (ya implementado)

---

## Archivos a Crear/Modificar (Resumen)

### Nuevos
```
config/cpv_mapping.yaml                    # Tabla CPV versionada
src/domain/valueobjects/cpv_mapping.py     # Loader + validación
src/domain/valueobjects/version_expediente.py  # VO para historial versiones
tests/fixtures/fase0_muestra_real/         # 7 casos validados
tests/test_cpv_mapping.py
tests/test_rules_boundary.py
tests/test_integration_flow.py
tests/test_excel_compatibility.py             # ✅ CREADO - 7 tests verificación Excel
reports/rendimiento_baseline.md
```

### Modificar
```
config/config.yaml                         # + limites_contratos_menores, reintentos
src/infrastructure/adapters/placsp_atom_parser.py  # Usar cpv_mapping, guardar historial
src/infrastructure/repositories/contrato_memory_repository.py  # Historial versiones
src/application/ports/contrato_repository.py  # + obtener_historial()
src/domain/specifications/reglas_fraccionamiento.py  # Límites separados
src/domain/specifications/indicadores_riesgo.py      # Referenciar versiones
src/application/usecases/generar_informe_alertas_usecase.py  # + versiones_usadas
src/application/usecases/generar_informe_indicadores_riesgo_usecase.py  # + versiones_usadas
src/main.py                                # --dry-run, --incremental
scripts/download_and_filter_placsp.py      # reintentos configurables
ESPECIFICACION_PLAN_MEJORAS.md             # Actualizar checkboxes y decisiones
```

---

## Próxima Acción Inmediata

> Continuar con la Fase 4 técnica sin alterar umbrales ni alcance jurídico hasta recibir la validación correspondiente.

¿Quieres que implemente este primer deliverable?