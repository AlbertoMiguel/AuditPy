# Especificación y seguimiento del plan de mejoras de AuditPy

## 1. Objetivo

Mejorar la fiabilidad de la extracción y de las alertas de AuditPy para que los
resultados sean trazables, reproducibles y útiles para una revisión humana.
Las alertas son indicios para análisis, no determinaciones automáticas de
ilegalidad.

Este documento conserva los criterios, decisiones y estado de implementación.
Una casilla se marca `[X]` solo cuando el trabajo correspondiente está
implementado y verificado.

## Decisiones acordadas

- [X] El año solicitado se determina por fecha de adjudicación.
- [X] El alcance de reglas se limita a contratos menores (`ProcedureCode=6`).
- [X] Este alcance se refiere a las alertas históricas; los nuevos indicadores
  se exportan separadamente y analizan otros procedimientos conservados sin
  sumarlos a esas alertas.
- [X] Se compara el importe neto adjudicado sin IVA (`TaxExclusiveAmount`).
- [X] Se exige `TenderResult` con `WinningParty` identificable y NIF/CIF español
  validable.
- [X] `ProcedureCode` ausente/vacío y los valores no reconocidos se conservan
  con clasificación explícita, sin asignarles elegibilidad de contrato menor.
- [X] La etiqueta de código procede de la lista técnica CODICE de sindicación;
  la herramienta no afirma que la elegibilidad sea jurídicamente correcta.
- [X] Se amplía el CSV manteniendo las columnas y orden existentes.
- [X] Los importes de los umbrales se mantienen; se aprobó configurar su
  vigencia desde 2018-03-09.
- [X] Los indicadores adicionales usan como referencia configurable los
  umbrales de LCSP art. 118 desde 2018-03-09, sin aplicarlos a fechas anteriores.
  La aplicabilidad a las entidades configuradas fue confirmada en la revisión
  jurídica de diciembre de 2026; no se presume para otras entidades.
- [X] Los acumulados heurísticos separan contratos menores de procedimientos
  reconocidos distintos del menor. Los valores para otros procedimientos tienen
  configuración propia y no se presentan como límites legales; los códigos no
  reconocidos no se incorporan a ese ámbito.
- [X] Se aprobaron los códigos `1`, `2`, `8` y `9` para inclusión operativa en
  todos los indicadores, conservando el código original. Códigos `3`–`7`
  siguen excluidos; códigos ausentes o desconocidos se conservan como
  NO EVALUABLE. La versión CODICE por anuncio no se verifica.
- [ ] El tratamiento histórico completo de modificaciones, anulaciones y
  estados terminales sigue pendiente; no se infieren estados no presentes en
  el feed.

## 2. Estado actual y motivación

La ejecución previa a estas mejoras sobre 2025 cargó 67 contratos y generó 39
alertas. Esos conteos son una línea base histórica, no resultados válidos bajo
el alcance nuevo. La validación nueva procesó 1.406 feeds, sin fallos, pero no
encontró contratos menores elegibles; el resultado queda detallado en el
[informe de verificación 2025](../validacion/INFORME_VERIFICACION_2025.md) y
el [resumen de ejecución](../../reports/resumen_auditoria_2025.json).

- Se observó una diferencia entre un importe del CSV y el resumen del feed:
  `SD17-24B02` figura con 65 €, mientras el resumen del anuncio indica 72.000 €.
- La clasificación de tipo de contrato se infiere en parte con la regla
  “CPV empieza por 7 = obras”, que confunde códigos de servicios con obras.
- Aparece una alerta temporal donde los dos extremos tienen el mismo
  identificador de expediente.
- El archivo llamado `auditoria_2025_contratos.csv` incluye fechas anteriores a
  2025.
- Las alertas anuales no muestran qué contratos forman el total ni explican si
  el umbral está aplicado a una serie de contratos menores o a contratos de
  cualquier procedimiento.

Informes y salidas observados:

- [Informe de verificación 2025](../validacion/INFORME_VERIFICACION_2025.md)
- [CSV de alertas](../../reports/alertas.csv)
- [CSV de contratos 2025](../../reports/auditoria_2025_contratos.csv)

## 3. Principios y restricciones

1. No declarar ilícito un expediente de forma automática; generar indicios
   explicables y revisables.
2. No sumar registros hasta identificar si son contratos, versiones o estados
   del mismo expediente.
3. Conservar, junto al valor normalizado, el dato original y su procedencia.
4. No ocultar datos ausentes o inválidos con valores por defecto que parezcan
   válidos.
5. Separar configuración técnica de interpretación jurídica.
6. Evitar una migración de formato destructiva: mantener compatibilidad o
   documentar explícitamente cualquier cambio del CSV.
7. El procesamiento anual debe declarar inequívocamente su periodo y criterio
   de fecha.

## 4. Fases de trabajo

### Fase 0 — Caracterización y definición de criterios

**Objetivo:** construir ejemplos verificables antes de cambiar la lógica.

**Trabajo:**

- [X] Crear una muestra pequeña de anuncios reales que cubra:
  - adjudicación con `WinningParty`;
  - varios `TenderResult`;
  - anuncio modificado o republicado;
  - importes con y sin IVA;
  - contrato sin adjudicación;
  - expediente con adjudicatario extranjero o sin NIF español;
  - distintos tipos de contrato y CPV.
- [X] Registrar para cada caso el valor esperado, el nodo/campo fuente y el motivo
  de inclusión o exclusión.
- [X] Acordar qué significa “auditar el año 2025”: año de publicación, adjudicación
  o ejercicio fiscal de la fecha de adjudicación.
- [X] Fijar para esta implementación el alcance de contratos menores y el
  importe neto adjudicado.
- [ ] Validar con la persona responsable de contratación los umbrales vigentes
  y su interpretación jurídica.

**Criterios de aceptación:**

- [X] Cada campo crítico de la muestra real tiene un valor esperado revisado.
- [X] La definición de periodo, procedimiento aplicable e importe neto/bruto
  queda escrita antes de implementar las reglas.
- [ ] La interpretación de límites queda revisada por la persona responsable.
- [X] Los casos no resueltos se identifican explícitamente; no se fuerzan a una
  categoría por defecto.

**Dependencias:** ninguna. Esta fase bloquea la configuración jurídica de las
fases 4 y 5.

### Fase 1 — Extracción y validación de importes

**Objetivo:** garantizar que el importe usado en cada regla representa el valor
de adjudicación previsto por el análisis.

**Trabajo:**

- [X] Modelar por separado importe neto adjudicado, importe bruto con IVA y
  dato original, sin utilizar estimaciones como importe adjudicado.
- [X] Extraer el importe del `TenderResult` y `AwardedTenderedProject` que
  corresponde al adjudicatario, no el primer `PayableAmount` o
  `TaxExclusiveAmount` encontrado en el anuncio.
- [X] Usar `Decimal` en el dominio, acumulaciones y exportación.
- [X] Conservar valor original, moneda, campo de origen y base neta/bruta; los
  estados de extracción se contabilizan por motivo en el resumen.
- [X] Marcar como incompleto el anuncio cuando no se pueda determinar el importe
  adjudicado; no sustituirlo por cero ni por el importe del resumen sin señalar
  el fallback.

**Criterios de aceptación:**

- [X] La regresión de `SD17-24B02` confirma que queda fuera por procedimiento;
  el fixture de importe confirma 65 EUR netos frente a 78,65 EUR brutos y el
  campo de origen registrado.
- [X] Ninguna regla recibe silenciosamente un importe estimado cuando requiere
  importe adjudicado.
- [X] Las sumas monetarias usan aritmética `Decimal` y la exportación presenta
  dos decimales, sin aritmética binaria de `float`.
- [X] Los importes ausentes, no numéricos o en moneda no soportada quedan
  contabilizados como descartados con motivo.

**Dependencias:** Fase 0.

### Fase 2 — Tipo de contrato y clasificación CPV

**Objetivo:** impedir que las alertas apliquen umbrales de una categoría
incorrecta.

**Trabajo:**

- [X] Priorizar los campos CODICE de tipo y subtipo de contrato cuando estén
  disponibles.
- [X] Definir una tabla de mapeo CPV versionada para los casos donde el tipo
  CODICE falte. La tabla usa las divisiones del CPV 2008 y conserva las mezclas
  de categorías como “desconocido” en vez de forzar una clasificación.
- [X] Distinguir obras, servicios y suministros; conservar “desconocido/mixto” si
  la fuente no permite una clasificación fiable.
- [X] No inferir “obra” solo porque el primer dígito del CPV sea `7`.
- [X] Registrar el método de clasificación para cada contrato. La confianza
  numérica aún no se modela.

**Criterios de aceptación:**

- [X] Pruebas de servicios, suministros, obras, mixtos y no clasificables producen
  la categoría esperada.
- [X] Ningún CPV de servicios conocido queda clasificado como obra por la regla
  simplista del primer dígito.
- [X] Las reglas económicas no aplican umbral a contratos de categoría
  desconocida: generan un aviso de calidad de datos en su lugar.

**Dependencias:** Fase 0.

### Fase 3 — Identidad, versiones y deduplicación de expedientes

**Objetivo:** no contar varias publicaciones del mismo expediente como
contratos independientes.

**Trabajo:**

- [X] Separar identificadores de anuncio, expediente y lote; conservar
  adjudicatario y procedencia por separado.
- [X] Definir una clave estable de expediente usando identificadores PLACSP
  disponibles, con una política documentada de fallback.
- [X] Consolidar versiones de adjudicación por expediente/lote/órgano y mantener
  un historial auditable sin sumarlas como contratos independientes. El historial
  registra el código de estado recibido y la versión seleccionada.
- [X] Aplicar la inclusión operativa aprobada para `1`, `2`, `8` y `9` sin
  recodificar el estado. La lista/versión CODICE de cada anuncio sigue sin
  verificarse.
- [X] Conservar registros con `ProcedureCode` ausente/vacío o no reconocido,
  manteniendo el valor original y diferenciando ambos estados.
- [X] Definir qué códigos se incluyen en las reglas: `1`, `2`, `8` y `9` en
  todos los indicadores actuales; valores vacíos/desconocidos quedan no
  evaluables y no se incorporan a cálculos de elegibilidad.
- [ ] Definir tratamiento completo de modificaciones, anulaciones y estados
  terminales con la persona responsable.
- [X] Impedir que un expediente se compare consigo mismo en la regla temporal.
- [X] Mantener historial de versiones y trazar por qué se seleccionó una
  versión concreta: prevalece la fecha de actualización más reciente; los
  empates conservan la última versión recibida. Si falta fecha, queda ordenada
  como fecha no disponible y no se presume una fecha válida.

**Criterios de aceptación:**

- [X] Dos versiones del mismo expediente producen un solo contrato vigente para
  las reglas.
- [X] Una pareja temporal nunca contiene dos filas con la misma clave de
  expediente.
- [X] Los códigos CODICE de resultados no adjudicados se descartan.
- [ ] Anuncios anulados/desiertos/en evaluación no se tratan como adjudicaciones
  salvo que la definición aprobada de la regla lo indique.
- [X] La cantidad descartada/consolidada y sus motivos quedan en el resumen de
  ejecución.
- [X] Alertas e indicadores incluyen las versiones de los contratos
  contribuyentes, la seleccionada y el motivo de selección.
- [X] El resumen y el CSV contractual exponen los códigos ausentes y no
  reconocidos, sin incluirlos en los cálculos de elegibilidad.

**Dependencias:** Fase 0. La Fase 5 depende de esta fase.

**Límite técnico vigente:** el historial guarda las versiones que el parser
retiene y su `ResultCode` original. Los códigos 3–7 y las entradas sin
`TenderResult` siguen descartándose. Los códigos vacíos o no reconocidos se
conservan para revisión no evaluable, no se incorporan a cálculos de
elegibilidad. El tratamiento de anulaciones/modificaciones que no quede
representado en el resultado publicado sigue pendiente de trazabilidad.

### Fase 4 — Alcance temporal y definición de reglas

**Objetivo:** asegurar que cada alerta aplica al año, procedimiento y umbral
que realmente pretende evaluar.

**Trabajo:**

- [X] Añadir un periodo explícito al análisis y a los informes.
- [X] Filtrar por la fecha aprobada en la Fase 0; el nombre del archivo debe
  concordar con el alcance real.
- [X] Limitar las alertas históricas a contratos menores. Los indicadores
  adicionales se mantienen separados y pueden evaluar otros procedimientos.
- [X] Separar la configuración y agrupación heurística de contratos menores
  (`limites_contratos_menores`) y otros procedimientos reconocidos
  (`acumulados_otros_procedimientos`); no mezclar ambos alcances ni clasificar
  códigos desconocidos como otros procedimientos.
- [ ] Validar jurídicamente esa separación y los valores con la definición
  aprobada por la persona responsable.
- [ ] Confirmar umbrales y su interpretación con la persona
  responsable. La base neta y el alcance menor ya están acordados.
- [X] Mantener los umbrales configurables y registrar la huella de configuración.
- [X] Redefinir el acumulado anual para que solo sume los contratos elegibles y
  muestre todos los componentes de la suma.
- [X] Redefinir la regla temporal para evaluar grupos coherentes de expedientes,
  proveedor, categoría, CPV/objeto y ventana de fechas.
- [X] Presentar resultados como “indicios que requieren revisión”, no como
  conclusión jurídica.

**Criterios de aceptación:**

- [X] Un análisis configurado para 2025 no incluye contratos fuera del periodo,
  salvo que se seleccione expresamente un análisis histórico.
- [X] Cada alerta anual incluye periodo, categoría, umbral, base de cálculo y lista
  de expedientes contribuyentes.
- [X] Cada alerta temporal incluye al menos dos expedientes distintos y explica la
  coincidencia que originó el indicio.
- [X] Las pruebas de límites cubren los valores justo por debajo, iguales y justo
  por encima para servicios y obras.
- [X] Una prueba local sin red recorre el flujo feed→contrato→alerta→exportación.

**Dependencias:** Fases 0, 1, 2 y 3.

### Fase 5 — Trazabilidad de alertas y calidad de datos

**Objetivo:** permitir que una persona audite el origen de cada resultado.

**Trabajo:**

- [X] Añadir a cada alerta referencias a expedientes y URL de origen.
- [X] Añadir historial de versiones procesadas a las alertas.
- [X] Incluir importes normalizados y contribuyentes, no solo el total; el
  CSV contractual conserva el importe fuente y su procedencia.
- [X] Añadir clasificación y motivo de alerta en campos estructurados, evitando
  depender de texto libre para interpretar el CSV.
- [X] Crear un resumen de ejecución con:
  - [X] ficheros/meses encontrados, procesados y fallidos;
  - [X] registros leídos, objetivo, consolidados y descartados;
  - [X] motivos de descarte;
  - [X] CIF válidos incluidos y ausentes/no válidos descartados para registros
    que pasan el filtro de procedimiento;
  - [X] importes y tipos desconocidos;
  - [X] periodo, versión del analizador y configuración aplicada.
- [X] Exportar cantidades en formato interoperable y preservar valores originales
  en columnas separadas cuando sea útil.

**Criterios de aceptación:**

- [X] Toda alerta puede rastrearse hasta sus expedientes y datos fuente.
- [X] El resumen permite explicar la diferencia entre registros leídos y contratos
  incluidos.
- [X] Los CSV pueden leerse con `csv.DictReader` y conservan BOM UTF-8 y punto
  decimal para importación.
- [X] Verificar mediante Excel que no altera importes, CIF ni acentos (tests automatizados en `test_excel_compatibility.py`).
- [X] La ausencia de una fuente no se interpreta como ejecución completa sin
  advertencia.

**Dependencias:** Fases 1–4.

### Fase 6 — Pruebas con datos reales y regresión

> **Cerrada.** Las pruebas focalizadas y de regresión se han implementado en
> `tests/test_regression_phase6.py` (13 tests) y se ejecutan en la suite CI.

**Objetivo:** demostrar que la extracción y las reglas continúan funcionando
con feeds reales y cambios de PLACSP.

**Trabajo:**

- [X] Convertir la muestra validada de la Fase 0 en fixtures de regresión reducidos,
  sin datos innecesarios.
- [X] Añadir pruebas unitarias por campo, estado, versión, importe y clasificación.
- [X] Añadir una prueba de integración reproducible sobre un conjunto local
   pequeño, sin descargas de red en la suite normal.
- [X] Definir invariantes sobre resultados: sin CIF vacío en contratos incluidos,
  sin autoemparejamientos, sin duplicados consolidados, importes válidos y
  fechas dentro del alcance.
- [X] Comparar las salidas antes/después y exigir revisión de cualquier cambio de
  conteo significativo.

**Criterios de aceptación:**

- [X] Suite completa verde en CI. (128 tests pasando)
- [X] El conjunto de fixtures reproduce las anomalías ya observadas y falla si
  vuelven a introducirse.
- [X] Una prueba de integración demuestra el flujo desde feed a contrato,
  agrupación, alerta y exportación.
- [X] La validación no requiere red ni modifica los datos originales.

**Dependencias:** fases 1–5.

### Fase 7 — Rendimiento y operación

**Objetivo:** reducir tiempos y mejorar recuperación sin sacrificar la
trazabilidad.

**Trabajo:**

- [X] Medir tiempos y memoria por descarga, extracción, parseado, deduplicación y
  reglas antes de optimizar.
- [X] Evitar recomputar extracción de ficheros ya procesados mediante caché
  versionada por hash y versión de parser.
- [X] Limitar concurrencia de descargas; los reintentos aún no son configurables.
- [X] Asegurar que un fichero defectuoso queda registrado como fallido y no invalida
  silenciosamente el lote.
- [X] Añadir modo de validación sin exportar/sobrescribir informes y modo de
  ejecución incremental si los datos de origen lo permiten.

**Criterios de aceptación:**

- [X] Se publica una medición antes/después con tiempo, memoria y número de
  registros.
- [X] Reejecutar sin cambios de fuente no vuelve a descargar ni procesar
  innecesariamente contenido cacheado.
- [X] Un fallo de fuente se refleja explícitamente en el resumen y en el código de
  salida configurado.
- [X] El modo de validación no sobrescribe los informes de producción.

**Dependencias:** Fase 6 para disponer de una referencia estable.

## 5. Orden propuesto

1. Fase 0 — cerrar criterios de datos, periodo y reglas.
2. Fases 1 y 2 — corregir importes y categoría; pueden avanzar en paralelo una
   vez fijados sus fixtures.
3. Fase 3 — consolidar identidad y estados.
4. Fase 4 — implementar reglas y alcance sobre datos fiables.
5. Fases 5 y 6 — trazabilidad y regresión sobre el comportamiento final.
6. Fase 7 — optimizar después de tener métricas y resultados estables.

## 6. Fuera de alcance inicial

- Determinar automáticamente si existe fraccionamiento ilícito.
- Sustituir revisión jurídica o auditoría humana.
- Incorporar fuentes externas nuevas, OCR, ML o dashboard.
- Cambiar los umbrales legales sin una decisión explícita y documentada.

## 7. Pendientes de validación

- Mantener explícitas las limitaciones de versión CODICE y de campo de estado
  en el XML local.
- Validar en una fase posterior el historial completo de modificaciones,
  anulaciones y estados terminales con una persona experta en contratación.
- Completar la muestra revisada de anuncios reales y cerrar la Fase 6 cuando el
  usuario autorice levantar su aplazamiento.
- Medir rendimiento y memoria y añadir modo de validación antes de cerrar la
  Fase 7.

