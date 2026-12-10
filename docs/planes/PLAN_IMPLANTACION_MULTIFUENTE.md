# Plan de implantación de capacidades multifuente en AuditPy

## Objetivo

Ampliar AuditPy para permitir el cotejo entre múltiples fuentes oficiales de contratación pública sin modificar el comportamiento actual del análisis basado en PLACSP.

La incorporación de nuevas fuentes debe realizarse de forma incremental y
entregar un resultado útil y verificable en cada paso, manteniendo:

- separación entre ingestión y análisis;
- trazabilidad completa del origen de los datos;
- independencia entre conectores;
- ausencia de impacto sobre las reglas actuales;
- capacidad de auditoría y revisión humana.

La finalidad inicial es comparar publicaciones entre fuentes, no alimentar directamente el motor de alertas existente.

El alcance de cada incremento es una entidad, un conjunto de datos y un
periodo acotado. Las prioridades posteriores son una cola de candidatos, no
una promesa de implementar todos los portales.

---

# Principio rector

La complejidad principal no está en descargar datos de nuevos portales.

La complejidad está en garantizar que dos registros de distintas fuentes representan realmente el mismo objeto administrativo:

- expediente;
- lote;
- anuncio;
- adjudicación;
- formalización;
- modificación.

Por este motivo:

- las nuevas fuentes no deben incorporarse directamente al motor actual;
- la fase inicial debe centrarse exclusivamente en cotejo y trazabilidad;
- la ausencia de un registro en un portal no demuestra que el contrato no
  exista;
- los registros de fuentes distintas se almacenan y presentan por separado;
- cualquier integración futura con el sistema de indicadores deberá aprobarse explícitamente en una fase posterior.

---

# Fase 0. Validación del piloto y línea base

## Alcance

Preparar el piloto de la **Comunidad de Madrid**, sin modificar código:

- confirmar el conjunto de datos concreto del Portal de Contratación Pública
  de la Comunidad de Madrid y cómo se obtiene;
- verificar formato, documentación técnica, licencia/condiciones, cobertura,
  frecuencia y posibles límites de acceso;
- comprobar si el portal es origen, espejo o agregador de los registros que
  también aparecen en PLACSP;
- seleccionar una muestra candidata localizable en ambos lados; el cotejo
  campo por campo se realiza como primer entregable de la Fase 1;
- guardar una línea base de los resultados actuales de PLACSP para usarla en
  las regresiones.

**No confundir:** este piloto es el portal autonómico
`contratos-publicos.comunidad.madrid`, no el portal de datos abiertos del
Ayuntamiento de Madrid. Son publicadores y conjuntos de datos diferentes.

## Entregable y puerta de decisión

Entregar una ficha de viabilidad del conjunto, una muestra candidata y una
decisión continuar/detener. Solo se continúa si existe acceso permitido y
reproducible, campos suficientes para una comparación y una relación con
PLACSP documentada. Si el conjunto no permite cotejo, se detiene el piloto y
se revisa el alcance con la persona usuaria; no se sustituye automáticamente
por otro portal ni se amplía a más comunidades.

---

# Fase 1. Piloto A: cotejo Comunidad de Madrid ↔ PLACSP

## Objetivo

Probar un recorrido vertical pequeño sobre el conjunto aprobado en la Fase 0:
obtención, conservación de procedencia, cotejo de una muestra y un informe
independiente. No se presupone que los datos autonómicos se publiquen
posteriormente en PLACSP ni que ambas publicaciones sean independientes.

Cada fuente conserva su registro original. El resultado es una comparación
observable, no una resolución de cuál fuente tiene razón.

No se modifican reglas existentes.

No se mezclan registros.

No se alteran indicadores.

---

## Prioridad A — piloto inicial (solo Comunidad de Madrid)

### Comunidad de Madrid

Portal:

https://contratos-publicos.comunidad.madrid/

Motivos:

- Portal autonómico consolidado.
- Candidato para validar un conector autonómico y procedencia.
- El conjunto, formato y disponibilidad se confirman en la Fase 0 antes de
  iniciar implementación.

---

## Prioridad B — siguiente paso (Generalitat de Catalunya)

### Generalitat de Catalunya

Portal:

https://contractaciopublica.cat/

Motivos:

- Alto volumen de expedientes.
- Ecosistema de contratación muy activo.
- Amplia diversidad de órganos de contratación.
- Se aborda solo después de aceptar el piloto A y se escoge un conjunto de
  datos concreto mediante la misma puerta de viabilidad.

---

## Prioridad C — expansión regional recomendada

### Gobierno Vasco

https://www.contratacion.euskadi.eus/

### Xunta de Galicia

https://www.contratosdegalicia.gal/

### Junta de Andalucía

https://juntadeandalucia.es/temas/contratacion-publica.html

### Comunidad Valenciana

https://contratacion.gva.es/

---

## Prioridad D — validación de modelos de integración

### Castilla y León

https://contratacion.jcyl.es/web/es/contratacion-administrativa.html

Interés especial:

El portal de Castilla y León indica que los anuncios y perfiles de contratante
se publican a través de PLACSP; esta relación y una muestra concreta deben
confirmarse antes de usarlo como conector.

Puede servir para validar sincronización o sindicación. Si solo se consulta el
mismo registro de PLACSP mediante una vista distinta, no cuenta como una
segunda fuente independiente.

---

### Navarra

Portal de Contratación de Navarra

### Aragón

Portal de Contratación de Aragón

### Región de Murcia

Portal de Contratación de la Región de Murcia

### Asturias

Portal de Contratación del Principado de Asturias

---

## Prioridad E — incorporación progresiva

### Canarias

### Cantabria

### Extremadura

### La Rioja

### Castilla-La Mancha

### Illes Balears

---

## Resultado esperado

```text
Fuente autonómica y PLACSP
        ↓
Observaciones originales separadas
        ↓
Relación de cotejo con evidencia
        ↓
Informe independiente y revisable
```

## Incrementos que entregan valor

1. **Muestra manual:** una ficha del conjunto y una comparación de una muestra
   pequeña, con los campos y límites observados. Permite decidir si merece la
   pena automatizar.
2. **Ingesta reproducible:** un conector optativo del conjunto aprobado que
   conserva respuestas/ficheros y sus metadatos sin incorporarlos al
   repositorio ni a las reglas actuales.
3. **Informe mínimo de cotejo:** presenta ambos registros y sus referencias,
   con estados técnicos explícitos. Cada etapa deja artefactos utilizables
   aunque no se continúe con la siguiente.

El informe distinguirá:

- **coincidencia confirmada:** relación revisada o identificador común cuyo
  espacio de nombres y alcance estén documentados;
- **discrepancia observada:** valores distintos, sin atribuirles por sí solos
  una explicación o relevancia jurídica;
- **sin correspondencia encontrada en el alcance consultado:** no significa
  que el contrato no exista;
- **no evaluable:** no hay campos suficientes o no se puede establecer una
  relación fiable.

Una explicación de la discrepancia solo se registra como tal cuando una
persona la documenta. No se asigna automáticamente una categoría de riesgo.

## Criterios de salida del piloto A

- Conjunto, formato, condiciones de acceso y relación con PLACSP documentados.
- Muestra pequeña revisada manualmente con expediente/objeto/fase identificados
  en ambos lados, o limitación de cotejo explicada.
- Cada valor del informe se puede rastrear a su registro y campo originales.
- La ingesta y comparación distinguen cero resultados, error, resultado parcial
  y fuente no disponible.
- Los conectores no escriben en el repositorio de análisis ni modifican
  alertas, indicadores o exportaciones PLACSP.
- La CI ejecuta pruebas offline con fixtures locales y conserva las pruebas
  existentes de PLACSP; las pruebas que consulten portales no son requisito de
  la suite habitual.

---

# Fase 2. Cotejo aislado de empresas públicas y entidades instrumentales

## Objetivo

Validar coherencia entre portales propios de entidades públicas y los datos publicados en PLACSP.

Esta fase continúa siendo exclusivamente observacional.

No altera el análisis actual.

No se inicia hasta resolver los pasos A y B de la Fase 1 (aceptados o cerrados
con una decisión documentada). No es necesario implementar toda la cola
regional C–E para evaluar un piloto empresarial. Se incorpora **una entidad y
un perfil cada vez**; la lista es una cola de candidatos, no un lote de
conectores.

---

## Prioridad A — piloto empresarial (solo RTVE)

Primer candidato de esta fase; su viabilidad se valida con una muestra real
antes de programar un conector.

### RTVE

Portal:

https://licitaciones.rtve.es/

Motivos:

- Portal/perfil identificado y publicaciones que se deben contrastar con
  PLACSP a nivel de registro.
- Buen caso de estudio del sector público empresarial.
- Verificar si ambos canales contienen publicaciones independientes o si uno
  replica al otro; la entidad no implica por sí sola un protocolo distinto.

---

## Prioridad B — siguiente cola empresarial

### ADIF

Portal:

https://contratacion.adif.es/

Motivos:

- Elevado volumen contractual.
- Infraestructuras y obras.

---

### RENFE

Portal:

https://www.renfe.com/es/es/grupo-renfe/perfil-del-contratante

Motivos:

- Contratación recurrente.
- Publicación en múltiples canales.

---

### Correos

Portal corporativo:

https://www.correos.es/

### AENA

Portal:

https://contratacion.aena.es/

### Puertos del Estado y Autoridades Portuarias

Portal:

https://www.puertos.es/

---

## Prioridad C

### Tragsa

### Tragsatec

### SEPES

### ENAIRE

### Empresas públicas autonómicas relevantes

Según disponibilidad de información pública y documentación técnica.

---

## Resultado esperado

```text
Portal entidad
        ↓
Expediente publicado
        ↓
Localización en PLACSP
        ↓
Comparación
        ↓
Informe independiente
```

## Criterios de salida por entidad

- Se confirma el portal, conjunto y órgano concretos; una página institucional
  general no basta para justificar un conector.
- Se verifica manualmente una muestra en el portal de la entidad y en PLACSP,
  incluida la procedencia e independencia de las publicaciones.
- El conector, los fixtures y el informe son optativos y no alteran las salidas
  del flujo vigente.
- Se continúa con otra entidad solo si la anterior deja una integración
  mantenible y una necesidad de cotejo demostrada.

---

# Fase 3. Capa de cotejo, procedencia e integración continua

## Objetivo

Endurecer y generalizar la capa mínima iniciada con el piloto, solo después de
que dos fuentes hayan demostrado qué capacidades son realmente comunes. No se
construye de antemano una plataforma genérica para todos los portales.

Esta capa no modifica los indicadores existentes.

---

## Requisitos

Toda comparación debe conservar:

```text
source_id y dataset_id
identificador nativo y su espacio de nombres
URL de consulta, de registro y referencia al original
fecha de obtención y fecha de publicación/modificación (separadas)
versión de esquema, conector y mapeo
campo/ruta y valor original
valor proyectado, transformación aplicada y versión
hash del contenido o referencia a la captura
estado del lote y resultado del cotejo
```

La identidad local de almacenamiento se acota a
`(source_id, dataset_id, source_record_id)`. No se deduplican ni fusionan
registros entre fuentes. El vínculo de cotejo conserva referencias a ambas
observaciones.

---

## Tipos de resultado

### Relación confirmada

La identidad del registro se ha confirmado mediante un identificador común
compatible o revisión humana. Esto no implica que todos sus campos coincidan.

### Diferencia explicable

La diferencia se debe a:

- fechas distintas;
- fases distintas;
- publicación diferida;
- representaciones distintas del mismo dato.

La causa se registra como explicación revisada por una persona; el sistema no
la infiere automáticamente.

### Discrepancia pendiente de revisión

Se observan valores distintos y falta revisión humana. No expresa gravedad ni
riesgo jurídico.

### No evaluable

Datos insuficientes.

El estado de recuperación de cada fuente (correcto, cero registros verificado,
parcial, no disponible o error) se registra por separado del resultado del
cotejo.

---

## Riesgos que deben controlarse

### Falsos emparejamientos

No asumir que un identificador local es único entre fuentes.

La identidad de cada observación debe incorporar fuente, conjunto e
identificador nativo. Una clave de cotejo entre fuentes solo se considera
confirmada si su namespace y significado son compatibles; si no, queda
pendiente de revisión.

Ejemplo conceptual:

```text
(source_id, dataset_id, source_record_id)
```

### Cobertura incompleta

La ausencia en una fuente no implica inexistencia.

### Diferencias semánticas

No comparar automáticamente:

- valor estimado;
- adjudicación;
- formalización;
- importes con distinta base fiscal.

### Fallos de origen

Diferenciar claramente:

- sin registros;
- fuente no disponible;
- error parcial;
- descarga incompleta.

Los errores y resultados parciales se informan por fuente; no se convierten en
un resultado válido con cero registros.

## Integración continua en cada incremento

- Cada conector añade pruebas unitarias con fixtures locales que cubren el
  esquema documentado, los valores ausentes y errores relevantes.
- Las pruebas ordinarias no dependen de la disponibilidad de portales ni de
  credenciales; una prueba de conectividad puede ejecutarse aparte y de forma
  explícita.
- Cada cambio ejecuta la suite existente y las pruebas de arquitectura.
- Se compara el recorrido PLACSP antes/después con la misma entrada y
  configuración; deben permanecer iguales registros, alertas, indicadores y
  exportaciones existentes.
- Solo se generalizan helpers al existir al menos dos conectores que requieran
  realmente el mismo comportamiento.

---

# Fase 4. Evaluación de enriquecimiento futuro

## Objetivo

Analizar si alguna información obtenida mediante cotejo aporta valor suficiente para convertirse en capacidad estable dentro de AuditPy.

Esta fase sólo comienza tras estabilizar las fases 1, 2 y 3.

---

## Líneas de evaluación

### Cobertura

Qué fuentes aportan información adicional útil.

### Calidad

Completitud y consistencia.

### Trazabilidad

Capacidad de explicar el origen de cada dato.

### Utilidad analítica

Determinar si algún dato adicional justifica futuras funcionalidades.

El entregable es una recomendación de continuar, mantener la capacidad como
cotejo independiente o cerrar el experimento. No habilita por sí mismo el uso
de datos externos en indicadores o alertas.

---

# Restricciones generales

## No hacer en ninguna fase

- modificar indicadores existentes;
- modificar lógica jurídica;
- crear nuevas alertas;
- fusionar registros de distintas fuentes;
- sustituir información PLACSP;
- alterar resultados vigentes;
- interpretar una discrepancia automáticamente como incumplimiento o riesgo;
- convertir indisponibilidad, error parcial o cero resultados en una respuesta
  de éxito indistinguible;
- añadir llamadas de red obligatorias a la suite de pruebas habitual.

Cualquier propuesta futura para usar observaciones externas en el motor actual
requiere una decisión y validación separadas.

---

# Resultado esperado del proyecto

El primer resultado comprometido es un piloto acotado y trazable con la
Comunidad de Madrid, si supera la puerta de viabilidad. Después, cada paso se
aprueba por separado y añade una fuente o capacidad comprobada:

1. Una muestra manual y una ficha de viabilidad del piloto.
2. Un conector optativo y una captura reproducible del conjunto aprobado.
3. Un informe independiente que muestra ambos orígenes y limita sus
   conclusiones a la evidencia disponible.
4. Si el piloto se acepta, Catalunya como siguiente integración (B), seguida
   de los demás candidatos uno por uno, según prioridad y viabilidad.
5. Si se demuestra valor, un piloto independiente con una entidad pública
   empresarial, empezando por RTVE y sin asumir que su canal sea distinto de
   PLACSP.
6. La garantía de que el análisis y las salidas PLACSP existentes permanecen
   sin cambios.

La cobertura de todas las comunidades autónomas o empresas públicas es una
posibilidad futura, no un criterio de finalización de este plan.

Para cada conector, la puerta de aceptación exige: fuente/condiciones
documentadas, esquema y procedencia preservados, fixtures y pruebas offline,
muestra cotejada manualmente, errores explícitos y regresión PLACSP sin
cambios.

La arquitectura objetivo y los acoplamientos actuales se describen en
[ARQUITECTURA_MULTIFUENTE_CONTRATACION.md](../arquitectura/ARQUITECTURA_MULTIFUENTE_CONTRATACION.md).