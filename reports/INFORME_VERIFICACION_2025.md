# Informe de verificación funcional - PLACSP 2025

## Ejecución actual

El 24 de noviembre de 2026 se volvió a procesar el año completo con el parser
v4 mediante `python -m src.main --placsp-year 2025`.

- Fuentes mensuales disponibles: **12/12**.
- Feeds ATOM encontrados y procesados: **1.406/1.406**.
- Archivos y meses fallidos: **0**.
- Registros conservados tras deduplicación: **377**.
- Duplicados detectados: **627** (616 versiones reemplazadas y 11 ignoradas).
- Contratos menores elegibles y alertas históricas: **0**.
- Indicadores exportados: **279 filas**: 271 `INDICIO`, 3 `SIN_HALLAZGOS`
  y 5 `NO_EVALUABLE`. Las filas no equivalen a contratos distintos.

Ninguno de los 377 registros retenidos tiene `ProcedureCode=6`; por eso el CSV
de alertas históricas queda vacío. Esto no demuestra que no existan otros
riesgos: se informan en el CSV separado de indicadores.

En el visor, los **192** registros de `expediente_incompleto` se agrupan en
una pestaña propia, independientemente de su estado; las otras pestañas quedan
en 79 indicios, 3 resultados sin hallazgos y 5 no evaluables. Se conserva la
etiqueta de estado en cada ficha. Esta separación es solo de presentación: no
cambia el filtro por órgano ni las reglas de evaluación. Los anuncios con
órgano ausente o no identificable se conservan; una posible atribución a
Córdoba requiere revisar ese registro y sus datos de origen por separado.

## Resultados de indicadores

| Regla | Resultado |
|---|---|
| Posible fraccionamiento 3.1 | **2 indicios**: todos los valores estimados individuales están bajo el umbral y el total del grupo lo supera. |
| Posible fraccionamiento 3.2 | **Sin hallazgos**: 190 registros comparables; ninguno con importe adjudicado usado como aproximación cumplió el criterio individual. |
| Concentración | **Sin hallazgos** en 8 ámbitos comparables (órgano, año y categoría). |
| Repetición próxima al umbral | **Sin hallazgos** entre 10 registros bajo umbral con órgano y adjudicatario identificables. |
| Licitadores escasos | **57 indicios** de una oferta publicada. |
| Importe bajo umbral | **20 indicios** descriptivos; 10 no tienen órgano identificable. |
| Datos para umbrales | **1 no evaluable**; 3 registros no tienen categoría contractual conocida. |
| Expediente incompleto | **192 indicios**, incluidos 186 registros sin órgano identificable. |
| Fechas | **No evaluable** para la secuencia completa; no quedaron indicios tras corregir el alcance de `EndDate`. |
| Modificaciones e incrementos | **No evaluable**: no hay historial comparable; los nodos `ContractExtension` no prueban una prórroga ejercida. |
| Pagos y ejecución | **No evaluable**: el feed ATOM no contiene facturas ni pagos. |

## Corrección de fechas y comprobación de la fuente

En un anuncio real se comprobó que el `EndDate` seleccionado anteriormente
estaba bajo `TenderingProcess/DocumentAvailabilityPeriod` y también aparecía
bajo `TenderingProcess/TenderSubmissionDeadlinePeriod`; no era el fin de
ejecución del contrato. Por eso se dejó de tomar el primer `EndDate` global del
anuncio.

El parser ahora extrae `TenderResult/StartDate` como inicio publicado y
`ProcurementProject/PlannedPeriod/StartDate`/`EndDate` como periodo planificado.
En los 377 registros exportados hay 248 inicios publicados, 16 pares completos
de periodo planificado y ninguna fecha de fin de ejecución validada. Los 16
pares planificados no mostraron secuencias incompatibles. Como faltan fechas de
formalización y fin real, la ejecución efectiva y su continuidad siguen sin
poder evaluarse.

## Catalogación del posible fraccionamiento

Las subreglas se exportan en una columna independiente y no son las reglas
históricas de contrato menor:

- **3.1:** todos los importes individuales proceden de valor estimado, cada uno
  es estrictamente inferior al umbral de su categoría y la suma supera ese
  umbral.
- **3.2:** el mismo criterio individual y agregado, pero al menos un valor
  estimado falta y se sustituye por importe adjudicado neto como aproximación.
- Si algún importe individual alcanza o supera el umbral, el grupo no se
  cataloga como 3.1/3.2.

Ambas subreglas exigen órgano válido, categoría, similitud CPV/objeto y ventana
temporal configurada. Los **2 indicios 3.1** comprobados cumplen el límite
individual. Son heurísticas de priorización; no acreditan fraccionamiento ni
evalúan unidad funcional, necesidad o expediente completo.

## Atribución y datos incompletos

**186 de 377 registros** no tienen órgano identificable. Se conservan para
revisión, se informan como `NO_EVALUABLE` para atribución y no participan en
agrupaciones por órgano. Los indicadores por registro que pueden calcularse
sin órgano muestran ese campo vacío y advierten que no se atribuyen al órgano
auditado.

De las 192 filas de expediente incompleto, 175 solo carecen de órgano; 9
carecen además de adjudicatario, 5 de adjudicatario, 2 de tipo contractual
además de órgano y 1 de tipo contractual. También se reporta explícitamente
cuando una regla evaluada no encuentra hallazgos, en vez de omitir esa
categoría porque otra regla sí generó indicios.

## Ficheros y comprobaciones

- [Contratos conservados](./auditoria_2025_contratos.csv) — 377 registros.
- [Alertas históricas](./alertas_2025.csv) — solo cabecera.
- [Indicadores de riesgo](./indicadores_riesgo_2025.csv) — 279 filas; 271 incluyen
  al menos una URL (273 enlaces HTTP(S) en total).
- [Visor de revisión](./visor_revision_2025.html) — pestañas, búsqueda,
  navegación por teclado y tablas desplegables con una fila por contrato
  vinculado, incluido su enlace al anuncio.
- [Resumen de ejecución](./resumen_auditoria_2025.json) — parser v4, fuentes,
  deduplicación, cobertura y errores.

## Actualización de enlaces

Las URLs de sindicación devolvían un error de certificado al abrirlas. Se
extrajeron los enlaces de detalle publicados en las entradas ATOM y se
actualizaron las URLs de los 377 contratos y los 273 enlaces de 271 filas de
indicadores, cubriendo 297 anuncios únicos. No se repitió el análisis anual;
los conteos de indicadores no cambian. El parser queda en versión 5 para usar
esos enlaces en ejecuciones futuras. El resumen JSON conserva la versión 4
correspondiente al procesamiento anual original.
Un registro carece de `ContractFolderID`; su campo `Expediente` conserva como
texto el ID ATOM antiguo, pero el enlace de origen asociado ya apunta a la
página de detalle.

Suite: **56 pruebas superadas**. `python -m compileall -q src scripts tests`:
correcto. Los resultados son indicios para revisión humana, no conclusiones de
fraccionamiento, fraude o ilegalidad. La aplicabilidad de umbrales y la
interpretación jurídica de estados y anuncios requieren validación
especializada.
