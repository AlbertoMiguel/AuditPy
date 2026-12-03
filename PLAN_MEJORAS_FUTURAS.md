# Plan de Mejoras Futuras - AuditPy

Mejoras técnicas y funcionales pendientes tras completar las Fases 0-7.
La validación jurídica se deja al final como paso dependiente de personas externas.

---

## Estado Resumido (Noviembre 2026)

| Fase | Estado | Comentario |
|------|--------|------------|
| **Fase 8** | Completada | Reintentos, incremental, caché, --limpiar-cache |
| **Fase 9** | Completada | Versiones completas, modificaciones, comparativa |
| **Fase 10** | Completada | CPV ampliado, JSON, SQLite, multi-año |
| **Fase 11** | Completada | Dashboard, notificaciones, filtros |
| **Fase 12** | Completada | Performance, regresión, cobertura |
| **Fase 13** | Bloqueada | Validación jurídica (dependiente de externos) |

---

## Gaps Críticos Identificados

### 1. Reintentos Hardcoded (Fase 8)
**Archivo**: `scripts/download_and_filter_placsp.py`
**Actual**: No hay reintentos configurables; un fallo de red aborta el lote.
**Necesario**: Backoff exponencial con parámetros en `config.yaml`.

### 2. Modo Incremental Sin Implementar (Fase 8)
**Archivo**: `src/main.py` (flag `--incremental` definido pero sin lógica)
**Actual**: Siempre reprocesa todos los meses.
**Necesario**: Saltar meses con SHA-256 + versión parser coincidente.

### 3. Historial de Versiones Incompleto (Fase 9)
**Archivo**: `src/domain/valueobjects/version_expediente.py`, `contrato_memory_repository.py`
**Actual**: Solo mantiene la versión seleccionada; no guarda cadena completa de estados.
**Necesario**: Historial completo v1→v2→v3 con motivo de cambio.

### 4. CPV Limitado (Fase 10)
**Archivo**: `config/cpv_mapping.yaml`
**Actual**: Solo divisiones con mapeo explícito; mezclas quedan desconocidas.
**Necesario**: Mapeo completo divisiones 1-99 + categoría "mixto".

### 5. Sin Exportación JSON/SQLite (Fase 10)
**Archivo**: `src/infrastructure/repositories/`
**Actual**: Solo CSV y HTML.
**Necesario**: Exportador JSON + repositorio SQLite implementando `ContratoRepository`.

### 6. Sin Dashboard Interactivo (Fase 11)
**Archivo**: `exportador_visor_indicadores_riesgo_html.py`
**Actual**: Visor básico con búsqueda y pestañas.
**Necesario**: Filtros avanzados, gráficos, paginación.

### 7. Sin Tests de Performance (Fase 12)
**Archivo**: `tests/`
**Actual**: Benchmark sobre fixture pequeño (0.042s).
**Necesario**: Fixtures sintéticos 10K-1M, límites de aceptación.

---

## Plan de Actuación Priorizado

### Sprint 1: Operación (Semanas 1-2)
| Tarea | Archivo(s) | Esfuerzo |
|-------|------------|----------|
| **Reintentos configurables** (backoff exponencial) | `config/config.yaml`, `scripts/download_and_filter_placsp.py` | S |
| **Modo incremental** (SHA-256 + versión parser) | `src/main.py`, `scripts/download_and_filter_placsp.py` | M |
| **Caché persistente** (contratos extraídos por hash) | `src/infrastructure/repositories/`, `src/main.py` | M |

### Sprint 2: Datos y Clasificación (Semanas 3-4)
| Tarea | Archivo(s) | Esfuerzo |
|-------|------------|----------|
| **CPV ampliado** (divisiones 1-99 + mixto) | `config/cpv_mapping.yaml`, `src/domain/valueobjects/cpv_mapping.py` | M |
| **Exportación JSON** (estructura anidada) | `src/infrastructure/repositories/exportador_json.py` | M |
| **Repositorio SQLite** (implementa ContratoRepository) | `src/infrastructure/repositories/contrato_sqlite_repository.py` | L |
| **Multi-año** (`--placsp-years 2024,2025`) | `src/main.py`, `scripts/download_and_filter_placsp.py` | M |

### Sprint 3: Identidad Avanzada (Semanas 5-6)
| Tarea | Archivo(s) | Esfuerzo |
|-------|------------|----------|
| **Historial completo versiones** (v1→v2→v3) | `version_expediente.py`, `contrato_memory_repository.py` | L |
| **Modificaciones/prórrogas** (ContractExtension, umbral cambio) | `placsp_atom_parser.py`, `indicadores_riesgo.py` | L |
| **Comparativa entre periodos** (deltas + informe HTML) | `usecases/`, `exportador_visor_indicadores_riesgo_html.py` | M |

### Sprint 4: Visualización (Semanas 7-8)
| Tarea | Archivo(s) | Esfuerzo |
|-------|------------|----------|
| **Dashboard interactivo** (filtros, gráficos Chart.js, PDF) | `exportador_visor_indicadores_riesgo_html.py` | L |
| **Notificaciones** (webhook + email SMTP) | `src/infrastructure/adapters/notificador.py`, `config/config.yaml` | M |
| **Búsqueda/filtrado avanzado** (rango fecha, importe, órgano, proveedor) | `exportador_visor_indicadores_riesgo_html.py` | M |

### Sprint 5: Testing Avanzado (Semanas 9-10)
| Tarea | Archivo(s) | Esfuerzo |
|-------|------------|----------|
| **Tests performance** (fixtures 10K-1M, límites aceptación) | `tests/test_performance.py`, `scripts/generar_fixtures.py` | M |
| **Tests regresión anomalías** (SD17-24B02, CPV 7, etc.) | `tests/test_regression_anomalias.py` | M |
| **Cobertura 90%** (pytest-cov, identificar ramas sin cobertura) | `pytest.ini`, `tests/` | M |

---

## Checklist de Cierre por Fase

### Fase 8 → Completar
- [x] Reintentos configurables con backoff exponencial
- [x] Modo incremental implementado (SHA-256 + versión parser)
- [x] Caché persistente de contratos extraídos
- [x] Comando `--limpiar-cache`

### Fase 9 → Completar
- [x] Historial completo de versiones (cadena v1→v2→v3)
- [x] Indicador de modificaciones significativas
- [x] Informe comparativo entre periodos (HTML)

### Fase 10 → Completar
- [x] CPV ampliado (divisiones 1-99 + mixto)
- [x] Exportación JSON (estructura anidada)
- [x] Repositorio SQLite (implementa ContratoRepository)
- [x] Multi-año en un solo análisis

### Fase 11 → Completar
- [x] Dashboard interactivo (filtros, gráficos, PDF)
- [x] Notificaciones (webhook + email)
- [x] Búsqueda/filtrado avanzado en visor

### Fase 12 → Completar
- [x] Tests performance (10K-1M contratos)
- [x] Tests regresión anomalías reales
- [x] Cobertura de código ≥90%

### Fase 13 → Bloqueada (dependiente de externos)
- [ ] Confirmación de umbrales vigentes
- [ ] Validación de estados de adjudicación
- [ ] Tratamiento de modificaciones y anulaciones
- [ ] Aplicabilidad de umbrales a otras entidades
- [ ] Interpretación de campos fiscales

---

## Archivos a Crear/Modificar (Resumen)

### Nuevos
```
scripts/benchmark.py                           # ✅ CREADO
scripts/generar_fixtures.py                    # Fixtures sintéticos
src/infrastructure/adapters/notificador.py      # Webhook + email
src/infrastructure/repositories/exportador_json.py
src/infrastructure/repositories/contrato_sqlite_repository.py
tests/test_performance.py
tests/test_regression_anomalias.py
reports/benchmark.json                         # ✅ CREADO
```

### Modificar
```
config/config.yaml                             # + reintentos, CPV ampliado
src/main.py                                    # + --incremental, --placsp-years
scripts/download_and_filter_placsp.py           # + reintentos, caché, incremental
src/domain/valueobjects/version_expediente.py   # + cadena versiones
src/infrastructure/repositories/contrato_memory_repository.py  # + historial completo
src/infrastructure/adapters/placsp_atom_parser.py  # + ContractExtension
src/domain/specifications/indicadores_riesgo.py  # + modificación_significativa
src/infrastructure/repositories/exportador_visor_indicadores_riesgo_html.py  # + dashboard
config/cpv_mapping.yaml                        # + divisiones 1-99
pytest.ini                                     # + cobertura 90%
```

---

## Próxima Acción Inmediata

> **Implementar reintentos configurables** (Sprint 1, tarea 1) — desbloquea modo incremental y caché persistente.

¿Quieres que implemente este primer deliverable?