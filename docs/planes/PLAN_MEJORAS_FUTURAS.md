# Plan de mejoras futuras de AuditPy

**Revisado:** 4 de diciembre de 2026

**Estado:** propuesta; ninguna tarea de este plan se considera iniciada.

## Objetivo

Mejorar la corrección y fiabilidad operativa del flujo de análisis antes de
añadir nuevas capacidades funcionales. El plan prioriza la semántica del modo
incremental, las decisiones que requieren validación jurídica y la cobertura
de componentes que actualmente no forman parte del recorrido principal de la
CLI.

## Estado de partida verificado

- El proyecto está separado en dominio, aplicación e infraestructura; incluye
  un test AST que comprueba reglas de dependencias entre capas.
- El pipeline PLACSP tiene reintentos configurables, descarga con timeout,
  extracción mensual y manifiestos que registran tamaño, fecha de modificación,
  SHA-256 del ZIP y versión del parser.
- `--incremental` y `modo_incremental` existen, pero la rama que omitiría meses
  sin cambios está desactivada. El flujo sigue procesando los anuncios para
  reconstruir el repositorio en memoria; no hay una caché persistente validada
  de contratos procesados que permita omitirlo sin perder resultados.
- La condición actual de reutilización del manifiesto compara tamaño, fecha y
  SHA-256, pero no incluye `parser_version`; la política de invalidación debe
  corregirse antes de apoyar resultados en esa caché.
- `--dry-run` evita las exportaciones finales de auditoría, alertas,
  indicadores y visor. En PLACSP, el pipeline todavía escribe el resumen de
  ejecución; por tanto, hoy no equivale a una ejecución sin escrituras.
- Existe un módulo para exportar alertas a JSON y otro para persistencia
  SQLite, pero no están conectados al flujo principal de `src/main.py`. El
  contrato de tipos del módulo SQLite aún debe verificarse antes de considerarlo
  una opción soportada.
- La última ejecución completa disponible pasó 152 tests. Su reporte de
  cobertura indicó cobertura parcial del pipeline y ninguna ejecución de los
  módulos JSON y SQLite; las cifras deben usarse como diagnóstico, no como
  objetivo global automático.
- La interpretación jurídica de umbrales, estados de adjudicación, campos
  económicos y ámbito de aplicación requiere revisión externa.

## Fase 1 — Definir y corregir los modos de operación

**Prioridad:** alta.

**Estado:** pendiente.

- [ ] Decidir y documentar qué garantiza `--incremental`: mismo resultado que
  un procesamiento completo, con menor trabajo solo cuando la entrada y las
  condiciones de procesamiento no han cambiado.
- [ ] Diseñar la persistencia de contratos procesados por mes, o decidir
  explícitamente retirar/deprecar el modo incremental si su coste o complejidad
  no se justifica.
- [ ] Definir una clave de caché que considere, como mínimo, SHA-256 de la
  fuente, versión del parser, versión del formato persistido y huella de la
  configuración relevante.
- [ ] Guardar resultados de caché de forma atómica y marcar un mes como válido
  solo cuando la descarga, extracción y parseo hayan terminado correctamente.
- [ ] Invalidar la caché ante cambios en fuente, parser, configuración o formato;
  no reutilizar resultados parciales ni manifiestos inválidos.
- [ ] Asegurar que un fallo de un mes no produzca un resultado de éxito
  incompleto ni evite reprocesarlo en la ejecución siguiente.
- [ ] Aclarar el alcance de `--dry-run`: o bien hacerlo sin escrituras,
  incluyendo el resumen PLACSP, o bien cambiar su descripción para indicar qué
  artefactos sí puede escribir.
- [ ] Añadir tests de equivalencia entre ejecución completa e incremental,
  invalidación de caché, fallo parcial, reintento y semántica de `--dry-run`.

**Criterios de aceptación**

- [ ] Una ejecución incremental válida produce los mismos contratos, alertas,
  indicadores y contadores que una ejecución completa con las mismas fuentes.
- [ ] Cambios de fuente, parser o configuración invalidan la caché afectada.
- [ ] Ningún mes incompleto o fallido se omite en la siguiente ejecución.
- [ ] El comportamiento de `--dry-run` está descrito y probado sin
  ambigüedades.

## Fase 2 — Validar las reglas de dominio pendientes

**Prioridad:** alta; requiere revisión de una persona experta.

**Estado:** bloqueada hasta disponer de validación.

- [ ] Confirmar la interpretación y vigencia de los umbrales por tipo de
  entidad, contrato y periodo.
- [ ] Revisar qué estados y códigos de procedimiento permiten cada indicador,
  y cómo tratar anulaciones, modificaciones y adjudicaciones no firmes.
- [ ] Validar la semántica fiscal y el uso de valor estimado, importe neto,
  importe bruto y otras bases económicas publicadas.
- [ ] Documentar fuente, fecha de vigencia, alcance y responsable de cada
  decisión.
- [ ] Mantener como heurística o no evaluable cualquier decisión que no haya
  sido validada; no convertirla silenciosamente en una regla legal.
- [ ] Añadir casos de prueba para los límites y estados una vez aprobadas las
  decisiones.

**Criterios de aceptación**

- [ ] Cada decisión normativa tiene respaldo y alcance documentados.
- [ ] La especificación, configuración, código y tests coinciden con las
  decisiones aprobadas.
- [ ] Las salidas siguen identificando indicios como elementos de revisión, no
  como conclusiones jurídicas.

## Fase 3 — Probar rutas operativas y adaptadores no integrados

**Prioridad:** media-alta.

**Estado:** pendiente.

- [ ] Añadir tests deterministas de reintentos y backoff sin depender de la red
  ni de esperas reales.
- [ ] Probar la invalidación de manifiestos, ZIP corruptos, errores de
  extracción y fallos de parseo; comprobar que el resumen conserva el contexto
  del fallo.
- [ ] Definir y probar el contrato del exportador JSON: contenido, serialización
  de versiones, codificación y errores de escritura.
- [ ] Definir y probar el contrato de `ContratoSQLiteRepository`, incluyendo
  escritura, lectura, limpieza, cierre y reconstrucción del tipo de dato
  esperado.
- [ ] Corregir y probar las importaciones y tipos del repositorio SQLite: el
  módulo actualmente importa `ContratoDTO` desde `src.domain.entities.contrato`,
  donde ese DTO no está definido.
- [ ] Decidir si JSON y SQLite se integran en la CLI, se documentan como
  componentes opcionales o se retiran si no tienen consumidores.
- [ ] Revisar cobertura por comportamiento crítico y ramas de error; fijar
  objetivos solo después de acordar qué rutas deben estar cubiertas.

**Criterios de aceptación**

- [ ] Descarga, caché, extracción y procesamiento tienen tests focalizados para
  éxito y fallos relevantes.
- [ ] Los adaptadores JSON y SQLite tienen contratos de uso y tests, o quedan
  explícitamente fuera del producto soportado.
- [ ] La cobertura no se incrementa con pruebas triviales que no validen
  comportamiento observable.

## Fase 4 — Reproducibilidad en CI y dependencias

**Prioridad:** media.

**Estado:** pendiente.

- [ ] Definir las versiones de Python que el proyecto se compromete a soportar
  y probarlas en la integración continua.
- [ ] Configurar CI para instalar dependencias y ejecutar `python -m pytest -q`,
  incluidos los tests de arquitectura.
- [ ] Separar dependencias de ejecución y desarrollo cuando se defina el
  formato de empaquetado; no añadir herramientas de calidad sin reglas
  acordadas.
- [ ] Confirmar que la documentación de instalación coincide con la
  configuración real de CI.

**Criterios de aceptación**

- [ ] La CI valida en cada cambio la suite y las reglas de arquitectura.
- [ ] El rango de Python declarado está probado y documentado.
- [ ] Las dependencias opcionales de desarrollo no se instalan como
  dependencias de runtime.

## Fase 5 — Aclarar contratos de datos y utilidades

**Prioridad:** baja; ejecutar solo si reduce acoplamiento real.

**Estado:** pendiente.

- [ ] Revisar `ContratoDTO` en `src/application/ports/contrato_repository.py` y
  separar el modelo de datos del contrato de persistencia solo si los
  consumidores actuales lo justifican.
- [ ] Definir qué utilidades de `src/utils/` son compartidas y cuáles son
  wrappers de compatibilidad; evitar convertir el paquete en una capa de
  dependencias sin límites claros.
- [ ] Mantener imports de compatibilidad durante cualquier migración pública y
  retirarlos solo con pruebas y documentación de migración.

**Criterios de aceptación**

- [ ] Los tipos de entrada, dominio y persistencia tienen responsabilidades
  comprensibles y no duplican reglas de negocio.
- [ ] Las dependencias entre capas siguen pasando el test de arquitectura.
- [ ] No se rompe compatibilidad sin una decisión explícita.

## Fase 6 — Explorar el cotejo con portales de transparencia

**Prioridad:** baja; iniciar solo después de estabilizar las fases prioritarias.

**Estado:** pendiente.

- [ ] Identificar qué portal o portales se quieren cotejar y qué conjuntos de
  datos publican; no asumir que existe una interfaz común entre portales.
- [ ] Verificar que el acceso a los datos es público y documentado, y determinar
  si hay API, descarga estructurada o condiciones de uso y límites de consulta.
- [ ] Definir una estrategia de correspondencia que priorice identificadores de
  expediente o anuncio y especifique criterios secundarios cuando falten.
- [ ] Acordar qué campos se comparan, por ejemplo órgano, proveedor, fechas e
  importes, teniendo en cuenta sus definiciones y posibles diferencias.
- [ ] Probar el cotejo con una muestra revisada manualmente antes de decidir si
  se integra como fuente recurrente.
- [ ] Presentar coincidencias, discrepancias y casos no evaluables con la
  procedencia de cada dato; no sobrescribir silenciosamente los datos de origen
  ni tratar una discrepancia como prueba de irregularidad.
- [ ] Mantener pruebas reproducibles con datos de ejemplo; no depender de
  consultas de red en la suite habitual.

**Criterios de aceptación**

- [ ] Hay al menos una fuente objetivo con acceso, formato y alcance
  documentados.
- [ ] La estrategia de correspondencia y sus limitaciones se prueban con una
  muestra revisada manualmente.
- [ ] Cada cotejo conserva la procedencia y distingue coincidencias,
  discrepancias y resultados no evaluables.
- [ ] La integración no altera los datos de origen ni genera conclusiones
  jurídicas a partir de discrepancias.

## Orden recomendado y dependencias

1. Acordar primero el contrato de `--incremental` y `--dry-run` (Fase 1).
2. Solicitar en paralelo la validación externa de reglas y campos (Fase 2);
   mantenerla bloqueada hasta recibir decisiones verificables.
3. Cubrir los comportamientos existentes y los adaptadores opcionales (Fase 3).
4. Automatizar las verificaciones en CI y formalizar el soporte de Python
   (Fase 4).
5. Revisar DTOs y utilidades solo cuando haya evidencia de acoplamiento que
   justifique el cambio (Fase 5).
6. Explorar el cotejo con portales de transparencia una vez estabilizadas las
   rutas operativas y definidos los datos que se quieren contrastar (Fase 6).

No se deben activar atajos incrementales, alterar umbrales ni ampliar la
clasificación legal antes de satisfacer sus criterios de aceptación.
