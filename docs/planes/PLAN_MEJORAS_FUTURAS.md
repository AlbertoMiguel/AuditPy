# Plan de mejoras futuras de AuditPy

**Revisado:** 10 de diciembre de 2026

**Estado:** fases 1–3 y 5 completadas; Fase 4 configurada y pendiente de su
primera ejecución en CI; Fase 6 en investigación de fuentes, pendiente de
seleccionar y cotejar una muestra.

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
- `--incremental` se conserva temporalmente por compatibilidad, pero está
  obsoleta y no omite el reprocesamiento. Se reutiliza la extracción del ZIP
  solo si coincide el manifiesto de fuente; los archivos extraídos se vuelven
  a parsear en cada ejecución. No existe caché persistente de contratos.
- El manifiesto de extracción compara tamaño, fecha y SHA-256 del ZIP.
  `parser_version` se registra como metadato, pero no invalida los archivos
  extraídos porque el parser vuelve a procesarlos en cada ejecución.
- `--dry-run` evita las exportaciones finales de auditoría, alertas,
  indicadores y visor. En PLACSP, el pipeline puede descargar ZIP, actualizar
  la caché y sus manifiestos y escribir el resumen de ejecución.
- Existe un módulo para exportar alertas a JSON y otro para persistencia
  SQLite, pero no están conectados al flujo principal de `src/main.py`. El
  contrato de tipos del módulo SQLite aún debe verificarse antes de considerarlo
  una opción soportada.
- La última ejecución local completa pasó 171 tests en Python 3.14. La matriz
  CI de Python 3.10–3.14 queda configurada en la Fase 4; aún falta su primera
  ejecución remota para confirmar todos los intérpretes.
- Las decisiones de umbrales, estados e importes para el alcance configurado
  se aprobaron tras revisión experta; permanecen sin confirmar la lista CODICE
  por anuncio, el estado del XML local y el historial de anulaciones/modificaciones.

## Fase 1 — Definir y corregir los modos de operación

**Prioridad:** alta.

**Estado:** completada.

- [x] Decidir y documentar que `--incremental` está obsoleta, se acepta por
  compatibilidad y no omite el reprocesamiento; cada ejecución vuelve a parsear
  todos los XML disponibles.
- [x] Descartar por ahora la caché persistente de contratos procesados. La
  caché actual se limita a la extracción de ZIP y no evita el parseo.
- [x] Reutilizar una extracción solo cuando su manifiesto coincide con la
  fuente; no confiar en extracciones heredadas o incompletas sin manifiesto.
  Escribir el manifiesto de forma atómica después de extraer correctamente.
- [x] Usar la extracción correspondiente al ZIP actual y no procesar los meses
  cuya preparación haya fallado.
- [x] Definir `--dry-run` como omisión de informes finales; en PLACSP puede
  descargar y actualizar caché, manifiestos y resumen de ejecución.
- [x] Añadir tests de invalidación por cambios en el ZIP, rechazo de
  extracciones sin manifiesto, reintento, fallo parcial y semántica de
  `--dry-run`.

**Criterios de aceptación**

- [x] `--incremental` avisa que está obsoleta y no cambia el comportamiento:
  todos los XML extraídos se vuelven a procesar.
- [x] Un cambio de ZIP no reutiliza una extracción de otra fuente. La versión
  del parser se conserva en el manifiesto como metadato; no hay caché de
  resultados parseados que requiera invalidarla.
- [x] Los meses que no se pudieron preparar no se procesan y cualquier error
  parcial del pipeline produce un código de salida distinto de cero; una
  ejecución posterior vuelve a intentar preparar los ZIP.
- [x] El alcance de `--dry-run` está descrito y probado: omite informes finales,
  pero no promete una ejecución PLACSP sin escrituras.

## Fase 2 — Validar las reglas de dominio pendientes

**Prioridad:** alta; requiere revisión de una persona experta.

**Estado:** completada para el alcance aprobado por la persona usuaria el
09/12/2026. Las incertidumbres de fuente y los datos no evaluables se mantienen
explícitos en el [informe de verificación jurídica](../validacion/INFORME_VERIFICACION_JURIDICA.md).

- [x] Confirmar umbrales de 15.000/40.000 EUR, comparación estricta, valor
  estimado sin IVA y vigencia desde 2018-03-09 para las entidades configuradas.
- [x] Mantener `ProcedureCode=6` como criterio técnico, no como calificación
  jurídica automática.
- [x] Incluir los estados `1`, `2`, `8` y `9` en todos los indicadores actuales,
  conservando el código exacto y sin presentarlos como equivalentes jurídicos.
- [x] Excluir los códigos 3–7 conocidos como no adjudicados; conservar los
  códigos ausentes o no reconocidos como NO EVALUABLE.
- [x] Usar el valor estimado solo para la comparación legal; mantener los
  importes adjudicados como aproximaciones heurísticas identificadas.
- [x] Documentar alcance, fuentes, aprobación y limitaciones. Los casos sin
  versión CODICE comprobable, sin estado en XML local o sin historial de
  modificaciones/anulaciones no se interpretan jurídicamente.
- [x] Añadir y ejecutar pruebas dirigidas de umbrales, fechas y estados.

**Criterios de aceptación**

- [x] Cada decisión aprobada tiene respaldo y alcance documentados.
- [x] La especificación, configuración, código y tests coinciden con las
  decisiones aprobadas.
- [x] Las salidas siguen identificando indicios como elementos de revisión, no
  como conclusiones jurídicas.

## Fase 3 — Probar rutas operativas y adaptadores no integrados

**Prioridad:** media-alta.

**Estado:** completada.

- [x] Añadir tests deterministas de reintentos y backoff sin depender de la red
  ni de esperas reales.
- [x] Probar la invalidación de manifiestos, ZIP corruptos, errores de
  extracción y fallos de parseo; comprobar que el resumen conserva el contexto
  del fallo.
- [x] Definir y probar el contrato del exportador JSON: contenido, serialización
  de versiones, codificación y errores de escritura.
- [x] Definir y probar el contrato de `ContratoSQLiteRepository`, incluyendo
  escritura, lectura, limpieza, cierre y reconstrucción del tipo de dato
  esperado.
- [x] Corregir y probar las importaciones y tipos del repositorio SQLite:
  `ContratoDTO` se importa desde el puerto de aplicación y se reconstruyen
  importes e historiales tipados.
- [x] Mantener JSON y SQLite como componentes opcionales documentados; no se
  integran en la CLI al no tener consumidores en el flujo actual.
- [x] Revisar cobertura por comportamiento crítico y ramas de error; fijar
  objetivos solo después de acordar qué rutas deben estar cubiertas.

**Criterios de aceptación**

- [x] Descarga, caché, extracción y procesamiento tienen tests focalizados para
  éxito y fallos relevantes.
- [x] Los adaptadores JSON y SQLite tienen contratos de uso y tests, o quedan
  explícitamente fuera del producto soportado.
- [x] La cobertura no se incrementa con pruebas triviales que no validen
  comportamiento observable.

## Fase 4 — Reproducibilidad en CI y dependencias

**Prioridad:** media.

**Estado:** configurada; pendiente primera ejecución en GitHub Actions.

- [x] Definir Python 3.10–3.14 como rango de soporte y configurar su matriz de
  pruebas en la integración continua.
- [x] Configurar CI para instalar dependencias y ejecutar `python -m pytest -q`,
  incluidos los tests de arquitectura.
- [x] Separar dependencias de ejecución (`requirements.txt`) y desarrollo
  (`requirements-dev.txt`); no añadir herramientas de calidad sin reglas
  acordadas.
- [x] Confirmar que la documentación de instalación coincide con la
  configuración real de CI.

**Criterios de aceptación**

- [x] La CI queda configurada para validar en cada cambio la suite y las reglas
  de arquitectura.
- [ ] El rango de Python declarado está documentado y probado en CI. La primera
  ejecución remota aún está pendiente; localmente solo está disponible Python
  3.14.
- [x] Las dependencias opcionales de desarrollo no se instalan como
  dependencias de runtime.

## Fase 5 — Aclarar contratos de datos y utilidades

**Prioridad:** baja; ejecutar solo si reduce acoplamiento real.

**Estado:** completada; se separó el modelo de transporte del puerto y se
documentaron los usos compartidos y de compatibilidad de `src/utils/`.

- [x] Revisar `ContratoDTO`: sus consumidores incluyen parsers, casos de uso,
  mappers y repositorios, por lo que se ubicó como modelo en
  `src/application/models/contrato_dto.py`, separado del puerto de persistencia.
- [x] Definir qué utilidades de `src/utils/` son compartidas y cuáles son
  wrappers de compatibilidad; evitar convertir el paquete en una capa de
  dependencias sin límites claros.
- [x] Mantener los imports anteriores de `ContratoDTO` y
  `src.utils.normalizers.normalize_cif` mediante reexportaciones/wrapper
  cubiertos por pruebas; no se retiran imports públicos.

**Criterios de aceptación**

- [x] Los tipos de entrada, dominio y persistencia tienen responsabilidades
  comprensibles y no duplican reglas de negocio.
- [x] Las dependencias entre capas siguen pasando el test de arquitectura.
- [x] No se rompe compatibilidad sin una decisión explícita.

## Fase 6 — Explorar el cotejo con portales de transparencia

**Prioridad:** baja; iniciar solo después de estabilizar las fases prioritarias.

**Estado:** investigación inicial de fuentes completada; falta seleccionar la
fuente de prueba y ejecutar un cotejo manual.

### Fuentes identificadas para una prueba

- **PLACSP:** su página oficial de [datos abiertos](https://contrataciondelestado.es/wps/portal/plataforma/datos_abiertos/!ut/p/z1/04_Sj9CPykssy0xPLMnMz0vMAfIjo8zinYItLBydDB0NDIxDLQwczQIDnS1dDIwMLI31wwkpiAJKG-AAjgZA_VFgJabGziZhXmEBZsGe7gYGnh5uLj6hhqYG7kZmUAV4zCjIjTDIdFRUBAD_nKPx/dz/d5/L2dJQSEvUUt3QS80TmxFL1o2XzhONThBQjFBME83OUQwUTNGOTQ2TlBQVDg3/)
  ofrece conjuntos XML/ATOM basados en CODICE; distingue las licitaciones de
  los contratos menores, que tienen un conjunto propio. Es la fuente de
  referencia para contrastar publicaciones de perfiles alojados en la
  plataforma.
- **Alcorcón (entidad configurada):** el
  [portal municipal de datos abiertos](https://datosabiertos.ayto-alcorcon.es/)
  responde a la API CKAN, pero la búsqueda pública `package_search?q=contrato`
  devolvió cero conjuntos. La página municipal de
  [información sobre contratos](https://www.ayto-alcorcon.es/es/transparencia/publicidad-activa/informacion-en-materia-de-contratos-concesiones-convenios-encargos-y-subvenciones)
  remite al Portal del Ciudadano; su [perfil del contratante](https://portalciudadano.ayto-alcorcon.es/portal/noEstatica.do?opc_id=271&ent_id=1&idioma=1)
  indica que los procedimientos iniciados desde el 9 de marzo de 2018 se
  publican en PLACSP. Hay además una publicación municipal descargable de
  [contratos menores de 2021 (PDF)](https://www.ayto-alcorcon.es/es/node/479)
  (523 KB). Es una posible muestra histórica para revisión manual, pero no se
  ha extraído ni verificado su esquema y no se ha demostrado que sea una fuente
  independiente de PLACSP.
- **Ayuntamiento de Madrid (prueba técnica estructurada, no misma entidad):**
  el conjunto oficial
  [Contratos menores](https://datos.madrid.es/dataset/300253-0-contratos-actividad-menores)
  ofrece recursos CSV/XLSX y licencia CC BY 4.0. El recurso CSV de 2024
  (`300253-2-contratos-actividad-menores-csv`) está disponible en CKAN
  DataStore; una consulta anónima indicó un total de 5.575 registros y expuso
  campos como número de expediente, órgano, objeto, tipo, proveedor, importes
  de licitación y
  adjudicación **con IVA**, y fechas de adjudicación e inscripción. La
  documentación oficial de la
  [Action API de CKAN 2.10](https://docs.ckan.org/en/2.10/api/) especifica las
  operaciones `package_search` y `datastore_search` y que se debe comprobar el
  campo `success` de la respuesta.

  **Consulta de ejemplo verificada:** buscar el expediente
  `105/2023/02969` en ese recurso mediante
  [`datastore_search`](https://datos.madrid.es/api/3/action/datastore_search?resource_id=300253-2-contratos-actividad-menores-csv&q=105%2F2023%2F02969&limit=5)
  devuelve una fila. Es una muestra reproducible para probar lectura y
  normalización de campos; no se ha confirmado que esa fila tenga una
  publicación correspondiente en PLACSP. Al ser del Ayuntamiento de Madrid,
  tampoco valida datos del Ayuntamiento de Alcorcón.

**Recomendación provisional:** usar Madrid solo para comprobar el acceso a una
API CKAN y el mapeo preliminar de campos. Para una prueba sustantiva de la
entidad configurada, priorizar una fila de la publicación de Alcorcón de 2021
y su publicación en PLACSP, una vez comprobado manualmente el PDF y localizado
el expediente en los datos PLACSP. No comparar importes con IVA incluido con
el valor estimado sin IVA ni deducir irregularidades de discrepancias.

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
2. Con las decisiones aprobadas de la Fase 2, continuar con la Fase 3;
   cualquier nueva entidad o fuente requiere validación de su propio alcance.
3. Cubrir los comportamientos existentes y los adaptadores opcionales (Fase 3).
4. Automatizar las verificaciones en CI y formalizar el soporte de Python
   (Fase 4).
5. Revisar DTOs y utilidades solo cuando haya evidencia de acoplamiento que
   justifique el cambio (Fase 5).
6. Explorar el cotejo con portales de transparencia una vez estabilizadas las
   rutas operativas y definidos los datos que se quieren contrastar (Fase 6).

No se deben activar atajos incrementales, alterar umbrales ni ampliar la
clasificación legal antes de satisfacer sus criterios de aceptación.
