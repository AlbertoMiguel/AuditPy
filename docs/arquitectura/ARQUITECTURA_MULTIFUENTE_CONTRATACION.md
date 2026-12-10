# Diseño de arquitectura para múltiples fuentes de contratación

**Estado:** propuesta de diseño; no implementada.

## 1. Objetivo e invariantes

Preparar AuditPy para ingerir y cotejar publicaciones procedentes de distintos
portales sin rediseñar el motor actual ni alterar el comportamiento PLACSP.
Esta propuesta no cambia reglas, umbrales, clasificaciones normativas ni
heurísticas.

Invariantes:

- El recorrido PLACSP actual permanece intacto; ninguna fuente adicional se
  activa por defecto.
- Un conector nuevo se activa explícitamente; no se mezcla silenciosamente con
  PLACSP ni con los informes actuales.
- Se conserva la observación original de cada fuente y se registran por
  separado las proyecciones normalizadas y los cotejos.
- Una diferencia entre publicaciones es evidencia que requiere revisión, no
  una conclusión jurídica.
- No se emparejan registros por similitud aproximada ni se sobrescriben datos
  de una fuente con datos de otra.

## 2. Arquitectura propuesta

Separar la ingestión en dos etapas y mantener el análisis existente como una
tercera etapa opcional:

1. **Adquisición:** un conector específico del protocolo obtiene una descarga,
   respuesta API o documento. Expone su identidad de fuente, alcance,
   metadatos de recuperación y referencia al contenido original.
2. **Lectura y proyección:** un parser específico del formato y del esquema
   convierte cada registro en una observación con campos opcionales. Cada
   valor normalizado mantiene referencia al campo y valor originales, además
   de la transformación aplicada. Los campos cuya semántica no se haya
   verificado quedan como dato original o no disponible.
3. **Análisis/cotejo:** el flujo actual sigue usando su contrato PLACSP sin
   cambios. Un flujo futuro de cotejo compara observaciones en un componente
   separado y conserva las dos procedencias; no necesita consolidarlas en una
   única entidad ni ejecutar las reglas actuales sobre fuentes no validadas.

Contratos de aplicación que conviene introducir cuando se implemente:

- Un **puerto de fuente** para obtener lotes de registros, con resultados y
  errores explícitos por fuente.
- Un **envoltorio de registro de origen** que transporte contenido original,
  identificadores nativos y metadatos de procedencia.
- Una **observación contractual normalizada**, distinta de `ContratoDTO` y de
  la entidad de dominio actual. Debe representar solamente hechos con
  semántica documentada, aceptar campos ausentes y retener los códigos
  originales.
- Un **registro de relación/cotejo** independiente que apunte a las
  observaciones de ambas fuentes, identifique la evidencia usada y permita
  estados como pendiente de revisión, confirmado, descartado o no evaluable.

La adquisición debe ser reutilizable por protocolo (por ejemplo, descarga
HTTP, API CKAN, API REST o ficheros locales), mientras que el mapeo debe ser
específico del conjunto de datos y su versión. No conviene crear un esquema
universal de configuración que presuponga que todas las APIs paginan, filtran
o expresan los contratos del mismo modo.

### Identidad, persistencia y cotejo

- La identidad de almacenamiento de una observación debe estar acotada al
  espacio de nombres de origen, por ejemplo
  `(source_id, dataset_id, source_record_id)`. Un identificador de expediente
  no se considera globalmente único por defecto.
- Las republicaciones o actualizaciones conservan versiones observadas; no se
  reemplaza el registro anterior sin historial.
- Los registros de dos fuentes no se deduplican ni fusionan durante la
  ingestión. El cotejo se almacena como relación aparte.
- Solo se propone confirmar automáticamente una relación cuando la semántica
  y el espacio de nombres del identificador estén documentados y sean
  compatibles. Los demás casos quedan para revisión manual; no se incorpora
  coincidencia difusa ni una nueva puntuación.
- Una futura comparación debe mostrar, campo por campo, el valor de cada
  fuente, su procedencia y la razón por la que se comparan. Importes, fechas,
  estados y códigos de procedimiento no se consideran equivalentes por tener
  nombres parecidos.

## 3. Metadatos de origen y transformaciones

Cada lote de adquisición debería registrar como mínimo:

| Grupo | Metadatos propuestos |
|---|---|
| Fuente | `source_id` estable, plataforma, publicador y órgano/entidad contratante cuando se conozca |
| Conjunto | `dataset_id`, URL de catálogo, versión del esquema y periodo de cobertura declarado |
| Recuperación | fecha/hora UTC de obtención, URL solicitada, URL final, tipo de contenido, código HTTP y referencia de paginación/consulta |
| Integridad | hash del fichero o respuesta conservada, tamaño y referencia de almacenamiento |
| Herramientas | versión del conector, parser y mapeo usados |
| Condiciones | licencia/condiciones de reutilización y atribución requerida, si constan |

Cada registro debe conservar:

- identificadores nativos originales, cada uno con el sistema o espacio de
  nombres indicado;
- URL de detalle del registro, si existe, distinta de la URL del conjunto o
  de la petición;
- referencia al contenido original y al lote de descarga;
- valores originales de importe, moneda, base tributaria, fecha, estado,
  órgano, adjudicatario, expediente, lote y códigos publicados;
- para cada valor proyectado: ruta/campo de origen, valor original,
  transformación y versión de la transformación.

La fecha de publicación o modificación que comunica el portal no sustituye a
la fecha de obtención de AuditPy. Ambas deben guardarse con significado
distinto. Si el origen solo ofrece un PDF o un registro sin fecha fiable, esa
limitación se conserva y no se rellena con una inferencia.

## 4. Inventario de portales y entidades potenciales

La clase de entidad y la plataforma de publicación son dimensiones distintas:
una universidad, fundación o empresa pública puede publicar en PLACSP, en una
plataforma autonómica o en un portal propio. Por eso el catálogo debe registrar
ambas y no asignar un conector por tipo de entidad legal.

| Tipo de entidad/publicación | Canal posible | Consideraciones |
|---|---|---|
| Administración General del Estado, organismos autónomos, entidades gestoras y organismos públicos | PLACSP o perfil institucional | Identificar el órgano concreto; no confundir entidad matriz con órgano de contratación |
| Comunidades autónomas | Plataforma autonómica, PLACSP o publicación sindicada | Puede haber esquemas, catálogos, cobertura y calendarios propios |
| Entidades locales | Perfil en plataforma común, portal municipal o catálogo de datos abiertos | Datos de contratación pueden estar en documentos separados del portal de datos abiertos |
| Universidades públicas, fundaciones públicas y consorcios | Perfil alojado en plataforma común o portal institucional | La unidad contratante y el identificador de entidad pueden variar por campus, centro o consorcio |
| Empresas públicas, sociedades mercantiles y sector público empresarial | Perfil de contratación, portal corporativo o catálogo agregado | Verificar qué sociedad contrata y qué entidad publica; no asumir que el grupo y la filial son intercambiables |
| Fuentes sindicadas/agregadas (por ejemplo, catálogos estatales o europeos) | API de catálogo, descarga CSV/JSON/XML o feed | Pueden reproducir datos del perfil original con retrasos, campos omitidos o cambios de formato |
| Transparencia y datos abiertos | API, CSV, XLSX, JSON, XML, HTML o PDF | El formato y la licencia deben comprobarse para cada conjunto; la presencia de una API de catálogo no implica que exista una API de registros |

**RTVE** es un candidato de entidad para un piloto por el ejemplo aportado. Antes
de implementarlo hay que confirmar si el perfil y los datos de interés se
obtienen directamente de PLACSP o de un canal propio. Si el perfil se sirve
desde PLACSP, es una nueva entidad/filtro, no necesariamente un nuevo conector.
Otros candidatos deben seleccionarse por disponibilidad de muestras y
documentación, no solo por su tipología institucional.

## 5. Acoplamientos actuales a PLACSP

La revisión del código muestra límites que conviene respetar durante la
extensión:

| Área | Acoplamiento actual |
|---|---|
| Entrada/CLI | [`src/main.py`](../../src/main.py) selecciona el pipeline anual con `--placsp-year`/`--all-year`; sin esos argumentos usa un XML local. La composición e informes llaman explícitamente PLACSP y nombran salidas por año. |
| Puerto de ingestión | [`placsp_pipeline_port.py`](../../src/application/ports/placsp_pipeline_port.py) modela una ejecución anual PLACSP, no una fuente genérica con dataset, consulta o cursor. |
| Descarga y caché | [`placsp_pipeline.py`](../../src/infrastructure/adapters/placsp_pipeline.py) construye URLs mensuales fijas, descarga ZIP, conserva rutas `placsp_YYYYMM` y selecciona parser por extensión. El manifiesto de extracción describe la huella del ZIP, no una procedencia multiportal completa. |
| Parseo | [`placsp_atom_parser.py`](../../src/infrastructure/adapters/placsp_atom_parser.py) interpreta feed ATOM/CODICE y campos/códigos de ese perfil. [`xml_stream_parser.py`](../../src/infrastructure/adapters/xml_stream_parser.py) busca documentos y nombres de campo CODICE, aunque su interfaz sea XML genérica. |
| Modelo de entrada | [`contrato_dto.py`](../../src/application/models/contrato_dto.py) usa nombres de transporte CODICE/UBL (`cbc_*`) y no contiene `source_id` ni fecha de obtención. Incluye algunos datos de origen (`url_origen`, `archivo_origen`, campo de importe y clasificación), pero no un registro general de transformaciones. |
| Modelo de dominio y mapeo | [`contrato.py`](../../src/domain/entities/contrato.py) mantiene una proyección analítica y solo retiene parte de la procedencia. [`contrato_mapper.py`](../../src/application/mappers/contrato_mapper.py) no propaga todos los metadatos del DTO, como `archivo_origen` y `campo_importe_origen`. |
| Consolidación | [`contrato_memory_repository.py`](../../src/infrastructure/repositories/contrato_memory_repository.py) consolida por expediente/lote/adjudicatario/órgano, sin incluir fuente. [`contrato_sqlite_repository.py`](../../src/infrastructure/repositories/contrato_sqlite_repository.py) declara `id` como clave primaria. Reutilizarlos para mezclar fuentes puede colisionar o fusionar observaciones distintas. |
| Códigos e informes | [`estado_adjudicacion.py`](../../src/domain/valueobjects/estado_adjudicacion.py), los mapeos de procedimiento y los exportadores actuales contienen semántica/nombres ligados a la publicación PLACSP. No deben ampliarse para acomodar códigos de otro catálogo sin una tarea y validación separadas. |
| Adaptadores experimentales | Existe un único `XMLParserPort` que devuelve `ContratoDTO`. `TEDParser` delega en el parser CODICE; `PerfilContratanteParser`, `PortalApiParser` y `DatosGobParser` presuponen campos o formatos concretos; `AgregadorParser` combina salidas sin metadatos de fuente. La búsqueda de referencias en `src/` no encontró estos parsers conectados a `main.py`; `obtener_fuentes_externas()` expone configuración, pero no se consume en el recorrido actual. No constituyen aún una abstracción multiportal lista para producción. |

El dominio recibe algunos campos comunes y por eso puede mantenerse estable.
El riesgo está en afirmar que dos valores de fuentes distintas tienen la misma
semántica antes de proyectarlos a ese dominio.

## 6. Riesgos y límites

- **Identificadores:** el mismo expediente puede existir en varias entidades;
  un identificador de anuncio puede tener otro espacio de nombres, o no
  existir. Los identificadores de órgano y adjudicatario pueden variar entre
  sistemas.
- **Granularidad:** una fuente puede publicar expediente, lote, anuncio,
  adjudicación o contrato formalizado como registros separados; otra puede
  resumirlos en una fila.
- **Semántica:** bases de importe con o sin IVA, moneda, importes estimados,
  licitados o adjudicados, significado de estados y tipos de fecha pueden
  diferir.
- **Cobertura e historia:** los portales pueden excluir contratos menores,
  registros antiguos, modificaciones, anulaciones o ciertos organismos; una
  descarga actual no necesariamente reproduce el estado publicado en una fecha
  anterior.
- **Duplicación/sindicación:** una misma licitación puede aparecer en el perfil
  y en uno o más agregadores. La coincidencia no demuestra independencia de
  fuentes.
- **Cambios técnicos:** APIs no versionadas, autenticación, paginación, límites
  de frecuencia, enlaces caducados y cambios de esquema pueden interrumpir una
  descarga.
- **Formatos documentales:** PDF/HTML pueden requerir extracción manual u OCR;
  tablas partidas, errores de lectura o ausencia de campos producen resultados
  incompletos.
- **Publicación y reutilización:** licencias, atribución, datos personales,
  términos de acceso y conservación de documentos deben evaluarse para cada
  fuente.
- **Empresas públicas y entidades complejas:** la pertenencia al sector
  público no determina por sí sola el canal, el órgano responsable, el alcance
  de los datos o la comparabilidad entre filiales.

## 7. Incorporación gradual sin afectar PLACSP

1. Fijar una línea base de tests y salidas PLACSP antes de tocar código.
2. Validar acceso, formato, licencia, cobertura y una muestra del **Portal de
   Contratación Pública de la Comunidad de Madrid**
   (`contratos-publicos.comunidad.madrid`). No confundirlo con el conjunto de
   datos abiertos del Ayuntamiento de Madrid: son publicadores distintos.
3. Implementar como piloto A un conector optativo para un solo conjunto
   aprobado, con fixtures locales, procedencia y una comparación independiente
   de la muestra. No integrar esos registros en el repositorio de análisis ni
   en las reglas actuales.
4. Integrar cada cambio en CI con pruebas offline y exigir que, para la misma
   entrada y configuración PLACSP, sigan iguales los registros, alertas,
   indicadores y exportaciones vigentes.
5. Si el piloto A supera sus criterios, incorporar Catalunya como paso B. El
   segundo conector sirve para comprobar qué partes son realmente comunes.
   Tras resolver A y B, los candidatos regionales C–E y el piloto empresarial
   RTVE se abordan uno por uno, con puertas de viabilidad propias.
6. Generalizar la capa de cotejo solo a partir de necesidades observadas en
   esos conectores. Cada informe conserva ambas fuentes y sus referencias; no
   sustituye ni cambia los informes PLACSP.

La primera implementación debería reutilizar código solo cuando el
comportamiento sea realmente común (por ejemplo, lectura HTTP o cálculo de
hash). El parser, la identidad de origen y el mapeo deben permanecer
específicos. Un cambio futuro a la proyección de dominio o a las reglas se
tramitaría aparte de esta capacidad de ingestión.

El orden, las puertas de decisión y los entregables incrementales están
detallados en el [plan de implantación multifuente](../planes/PLAN_IMPLANTACION_MULTIFUENTE.md).
