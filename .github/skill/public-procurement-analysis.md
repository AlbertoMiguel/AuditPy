---
name: public-procurement-analysis
description: Skill para análisis de contratación pública española (LCSP, PLACSP, CODICE)
---

# Skill: Análisis Contratación Pública España

## Marco Normativo

### LCSP (Ley 9/2017) - Art. 118 Umbrales
| Categoría | Umbral (sin IVA) | Vigente desde |
|-----------|------------------|---------------|
| Suministros/Servicios | 15.000 EUR | 2018-03-09 |
| Obras | 40.000 EUR | 2018-03-09 |

**Regla**: Comparación estricta (`<`) sobre `EstimatedOverallContractAmount` (valor estimado)
- Sin valor estimado → NO_EVALUABLE
- No se sustituye por importe adjudicado
- No aplicar estos umbrales a fechas anteriores a 2018-03-09 sin verificar el régimen anterior

### Procedimientos (ProcedureCode - CODICE 2.07)
| Código | Descripción | Elegible Menor |
|--------|-------------|----------------|
| 6 | Contrato menor | ✅ SÍ |
| 1 | Abierto | ❌ NO |
| 2 | Restringido | ❌ NO |
| 8 | Negociado sin publicidad | ❌ NO* |
| 9 | Negociado con publicidad | ❌ NO* |
| vacío/ausente | Sin clasificar | ⚠️ CONSERVAR |

*Solo para alertas históricas; indicadores adicionales analizan todos.

### Resultado de adjudicación (TenderResult/ResultCode)
- Los indicadores actuales incluyen operativamente los códigos `1`, `2`, `8` y `9`.
- Se conserva el código original; no se deben presentar como etapas jurídicas equivalentes.
- Los códigos `3`–`7` se excluyen como resultados no adjudicados según TenderResultCode v2.09.
- Resultados ausentes o no reconocidos se conservan como NO EVALUABLE. La lista/versión declarada por cada anuncio no se valida.
- El parser XML local no extrae `ResultCode`; no inferirlo desde otros campos.

### Tipo de Contrato (TypeCode / CPV)
- **Prioridad**: TypeCode CODICE (campos oficiales)
- **Fallback**: CPV división (primeros 2 dígitos)
- **NO inferir** "obra" solo porque CPV empiece por 7
- **Conservar** "desconocido/mixto" si no clasificado fiable

## Fuentes de Datos

### PLACSP ATOM
- Feeds mensuales: `LICITACIONES_AAAAMM.zip`
- Entradas `ContractAwardNotice` (adjudicaciones)
- Enlace detalle en `link[@rel='alternate']` (preferido sobre URL sindicación)
- `TenderResult/StartDate` = inicio publicado
- `ProcurementProject/PlannedPeriod` = periodo planificado

### CODICE (Estándar XML)
- Namespaces UBL 2.1 + extensiones eForms
- `ContractFolderID` = identificador expediente
- `TenderResult` con `WinningParty` = adjudicatario
- `TaxExclusiveAmount` = importe neto adjudicado (EUR)
- `EstimatedOverallContractAmount` = valor estimado

## Indicadores Heurísticos (3 Principales)

### 1. Proximidad al Umbral
- Bandas fijas: 14.000-14.999,99€ (servicios), 38.000-39.999,99€ (obras)
- Banda porcentual: [95% umbral, umbral) = 14.250-<15.000€ / 38.000-<40.000€
- **No son límites legales**, solo alertas de revisión

### 2. Coincidencia Temporal y Objeto
- Ventana: 90 días (configurable)
- Similitud objeto: Jaccard ≥ 0.6 (normalizado: sin acentos, minúsculas, stop-words ES)
- Prefijo CPV: 4 dígitos
- Suma heurística supera referencia
- **Requiere**: 2+ expedientes DISTINTOS, mismo órgano, misma categoría

### 3. Acumulación Anual
- Por adjudicatario + año + categoría
- Suma importes adjudicados netos
- Supera referencia heurística (15.000€ servicios, 40.000€ obras)
- **No concluye** fraccionamiento

## Indicadores Adicionales (Separados)

### Fraccionamiento 3.1 / 3.2
| Subregla | Criterio |
|----------|----------|
| 3.1 | Todos valores estimados < umbral, suma > umbral |
| 3.2 | Igual pero ≥1 valor estimado faltante → usa importe adjudicado neto como aprox. |
| Exclusión | Si algún importe individual ≥ umbral → no 3.1/3.2 |

**Requisitos**: Órgano válido, categoría, similitud CPV/objeto, ventana temporal

### Concentración
- Proveedor con ≥50% importe adjudicado en órgano/año/categoría
- Mínimo 3 adjudicaciones
- Máximo 1 licitador (cuando dato disponible)

### Otros
- Importes bajo umbral y repeticiones próximas
- Campos esenciales ausentes (CIF, adjudicatario, tipo, fechas)
- Secuencias fechas incompatibles (adjudicación → formalización → inicio)
- Modificaciones/prórrogas/pagos → NO_EVALUABLE (falta histórico)

## Evaluabilidad
Cada indicador tiene estado:
- **INDICIO**: Se cumple criterio, requiere revisión
- **SIN_HALLAZGOS**: Evaluado, no cumple criterio
- **NO_EVALUABLE**: Faltan datos para evaluar

## Principios Éticos/Metodológicos
1. **Indicios, no conclusiones** - Nunca "fraccionamiento ilícito"
2. **Trazabilidad** - Expediente, URL origen, base cálculo, configuración
3. **Transparencia** - Mostrar NO_EVALUABLE, no ocultar
4. **Revisión humana** - Sistema prioriza, persona decide
5. **Configurable** - Umbrales, ventanas, similitud en YAML