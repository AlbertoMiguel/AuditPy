# Plan de actuación: arquitectura hexagonal, DDD y tests

## Objetivo

Completar progresivamente la organización de AuditPy para que el código y los
tests reflejen los límites de dominio, aplicación, infraestructura e integración,
sin cambiar el comportamiento funcional ni hacer una reescritura global.

## Estado de partida

- La aplicación está bajo `src/domain`, `src/application` y
  `src/infrastructure`.
- Los tests ya están parcialmente organizados en `tests/domain`,
  `tests/infrastructure` y `tests/integration`.
- Algunos tests siguen en `tests/` porque construyen rutas a partir de
  `__file__`.
- La suite verificada en el estado actual es `python -m pytest -q`: **139
  tests pasan**.
- `src/domain/entities` no contiene entidades de negocio.
- `ContratoDTO` está definido en `src/application/ports/contrato_repository.py`
  y reúne datos usados en varias capas.
- `src/domain/valueobjects/cif.py` importa una utilidad desde `src/utils`.
- `src/main.py` compone dependencias y también gestiona opciones y flujo de
  ejecución; `scripts/download_and_filter_placsp.py` contiene parte del proceso
  PLACSP.
- [README](../../README.md) y
  [ESTRUCTURA_COMPLETA.md](../arquitectura/ESTRUCTURA_COMPLETA.md) describen
  elementos que no coinciden completamente con el código actual.
- Las dependencias de runtime se mantienen en `requirements.txt`; pytest y
  pytest-cov están en `requirements-dev.txt`.

## Reglas para ejecutar el plan

- [ ] Completar una fase y ejecutar sus checks antes de empezar la siguiente.
- [ ] Mantener el comportamiento público de CLI, informes y formatos de salida,
  salvo que un cambio se acuerde explícitamente.
- [ ] Añadir o adaptar tests para cada cambio de comportamiento interno que
  pueda afectar resultados, límites entre capas o rutas de ejecución.
- [ ] No mover tests o fixtures hasta comprobar que sus rutas no dependen de la
  ubicación actual del fichero.
- [ ] No eliminar compatibilidad ni DTOs antiguos hasta migrar y verificar
  todos sus consumidores.
- [ ] Mantener los cambios acotados; no introducir frameworks, capas o
  dependencias sin una necesidad demostrada.

## Fase 1 — Estabilizar el descubrimiento y las rutas de tests

**Objetivo:** permitir que los tests se organicen en subdirectorios sin depender
de su ubicación o del directorio desde el que se ejecuta pytest.

- [x] Revisar los tests que usan `Path(__file__)`, `sys.path`, rutas relativas
  al directorio actual o recursos del repositorio.
- [x] Elegir una única estrategia para resolver la raíz del proyecto y los
  fixtures compartidos. Preferir helpers/fixtures de pytest antes que repetir
  cálculos de rutas en cada test.
- [x] Comprobar la configuración de `pytest.ini`; conservar el descubrimiento
  recursivo de `test_*.py` bajo `tests/`.
- [x] Verificar por separado que las rutas a `config/`, `data/` y fixtures
  sigan apuntando a los mismos recursos.
- [x] Ejecutar tanto la suite completa como tests individuales desde la raíz
  del repositorio.
- [x] Confirmar que los tests no dependen accidentalmente del orden de
  ejecución.

**Criterios de aceptación**

- [x] `python -m pytest -q` descubre y ejecuta todos los tests esperados.
- [x] Los tests que leen datos del proyecto funcionan sin importar su nueva
  ubicación dentro de `tests/`.
- [x] No se cambia el contenido de fixtures ni los resultados esperados como
  efecto de la reorganización.

## Fase 2 — Completar la estructura de tests por capa

**Objetivo:** que la ubicación de cada test indique qué límite o comportamiento
verifica.

Estructura objetivo, ajustable si el contenido real de los tests lo justifica:

```text
tests/
├── domain/
│   ├── entities/
│   ├── specifications/
│   └── valueobjects/
├── application/
│   └── usecases/
├── infrastructure/
│   ├── adapters/
│   └── repositories/
├── integration/
└── fixtures/
```

- [x] Clasificar cada test según la unidad que verifica, no únicamente por los
  imports que contiene.
- [x] Mover tests de reglas y value objects a `domain/`.
- [x] Mover tests de casos de uso a `application/usecases/`.
- [x] Mover tests de parsers y configuración concreta a
  `infrastructure/adapters/`.
- [x] Mover tests de repositorios y exportadores a
  `infrastructure/repositories/`.
- [x] Mantener en `integration/` los tests que ejercitan varias capas o un flujo
  completo.
- [x] Situar fixtures junto al ámbito que los usa o en `tests/fixtures/` si son
  compartidos; ajustar sus referencias como parte del mismo cambio.
- [x] Revisar `test_parser.py` y `test_parser2.py` de la raíz: no están bajo el
  `testpaths` actual y parecen scripts exploratorios. Decidir explícitamente si
  se conservan como scripts, se renombran o se convierten en tests reales; no
  tratarlos como tests ejecutados sin verificarlo.

**Decisión sobre los scripts exploratorios**

Los dos ficheros de la raíz no contienen tests recogidos por pytest. Se han
conservado como utilidades exploratorias, trasladándolos a `scripts/` y
renombrándolos como `inspect_codice_contracts.py` y
`debug_contract_document_parser.py`. No se han convertido en tests, ya que el
segundo contiene código de depuración y una extracción incompleta, no
comportamiento verificable con aserciones.

Al validar el primero, `inspect_codice_contracts.py` falla al invocar
`context.close()`, atributo que `lxml.etree.iterparse` no ofrece en el entorno
actual. Es un fallo previo al movimiento y queda fuera del alcance estructural
de esta fase; no se modificó el contenido del script.

**Criterios de aceptación**

- [x] Los tests están en carpetas coherentes con su propósito.
- [x] No quedan rutas relativas rotas ni tests omitidos involuntariamente.
- [x] `python -m pytest -q` mantiene cobertura de todos los tests anteriores.

## Fase 3 — Definir y proteger los límites de arquitectura

**Objetivo:** reducir el acoplamiento entre el dominio, los DTOs de aplicación
y los mecanismos de infraestructura.

- [x] Documentar el modelo conceptual de contrato: identidad, atributos
  esenciales, reglas e invariantes que pertenecen al dominio.
- [x] Decidir qué conceptos necesitan entidad o value object y cuáles son solo
  datos de transporte; no convertir automáticamente cada campo del DTO en un
  objeto de dominio.
- [x] Diseñar un tipo de dominio explícito para los datos que realmente
  participan en las reglas, y definir el mapeo desde los formatos externos.
- [x] Migrar una regla/caso de uso cada vez al nuevo modelo; mantener
  temporalmente adaptadores de compatibilidad si todavía hay consumidores del
  DTO actual.
- [x] Evitar que el dominio importe tipos de aplicación o infraestructura.
- [x] Revisar `src/domain/valueobjects/cif.py` y `src/utils/normalizers.py` para
  ubicar la normalización de CIF en una capa coherente sin duplicar lógica.
- [x] Añadir tests de dominio que creen el modelo de dominio directamente, sin
  depender de parsers, repositorios ni ficheros de configuración reales.

**Decisiones de modelado**

- `Contrato` es una proyección de dominio para evaluar riesgos, no una copia del
  DTO ni el registro completo del feed. `id` conserva el identificador de
  origen; las reglas agrupan por expediente/lote, órgano, proveedor y periodo
  según cada indicador, sin asumir que el identificador externo sea una clave
  universal del negocio.
- Los importes ausentes siguen siendo `None`, nunca cero. Para la revisión se
  prioriza valor estimado, importe adjudicado neto y, por último, importe
  adjudicado reportado. El importe bruto y los metadatos de transporte no se
  propagan porque las reglas no los usan.
- `Decimal` representa importes y `VersionExpediente` conserva el concepto de
  versión como value object; los datos de identificación y clasificación
  siguen siendo valores simples. La conversión de DTO a dominio se concentra
  en `contrato_desde_dto`.
- CIF se normaliza en el value object `CIF`; `normalize_cif` permanece como
  wrapper de compatibilidad y no mantiene una segunda implementación.

**Criterios de aceptación**

- [x] Las reglas de dominio reciben tipos explícitos y no necesitan `getattr` o
  estructuras genéricas para los datos esenciales.
- [x] No hay dependencias de `domain` hacia `application` o `infrastructure`.
- [x] La conversión de datos externos a dominio está probada y no altera los
  resultados existentes.
- [x] Las reglas e invariantes principales se pueden probar sin I/O.

## Fase 4 — Aislar casos de uso y composición de dependencias

**Objetivo:** conservar `main.py` como punto de entrada/composición y evitar
que los casos de uso dependan de detalles concretos.

- [x] Identificar qué lógica de `src/main.py` es composición y qué lógica es
  interfaz CLI, coordinación de aplicación o salida de informes.
- [x] Mantener la creación de adaptadores concretos en el punto de composición;
  pasar dependencias a los casos de uso mediante puertos.
- [x] Separar el análisis de argumentos CLI de la lógica invocable por tests y
  otros adaptadores, preservando las opciones existentes.
- [x] Revisar el acoplamiento entre `main.py` y
  `scripts/download_and_filter_placsp.py`.
- [x] Definir límites para descarga, caché, procesamiento y exportación PLACSP;
  ubicar cada responsabilidad en aplicación o infraestructura según su
  naturaleza.
- [x] Migrar el flujo PLACSP en pasos pequeños, sin duplicar lógica entre
  `scripts/` y `src/`.
- [x] Mantener la política de errores explícita: registrar o devolver fallos
  con contexto útil, sin resultados de éxito ficticios.

**Decisiones de implementación**

- `parse_args` separa la lectura de opciones de `run_application`, que se puede
  invocar con fábricas y puertos sustitutos. `main` queda como entrada CLI y
  configura el logging solo al ejecutarse.
- `PlacspPipelinePort` define el límite de aplicación; `PlacspPipelineAdapter`
  realiza descarga, extracción/caché y procesamiento con adaptadores de
  infraestructura. `scripts/download_and_filter_placsp.py` queda como fachada
  de compatibilidad sin duplicar la implementación.
- La limpieza de caché es una operación de infraestructura y los exportadores
  de auditoría CSV y resumen JSON viven en `infrastructure/repositories/`.
  El parser compartido del pipeline recibe la configuración existente para
  conservar sus estadísticas y la codificación definida.
- Los fallos al procesar un fichero ya no se convierten en un repositorio vacío:
  se propagan con la ruta como contexto, el pipeline los incluye en su resultado
  y la CLI termina con código distinto de cero.

**Deuda conservada**

`--incremental` se conserva temporalmente por compatibilidad, pero está
obsoleta, avisa al usarse y no activa un salto del reprocesamiento. No hay una
caché persistente de contratos; los XML extraídos se vuelven a parsear en cada
ejecución.

**Criterios de aceptación**

- [x] Los casos de uso se pueden probar con dobles de sus puertos, sin invocar
  parsers, repositorios o servicios externos concretos.
- [x] Las opciones actuales de CLI y los formatos de salida siguen funcionando.
- [x] Los tests de integración cubren el ensamblado real de adaptadores y los
  errores importantes del flujo.

## Fase 5 — Alinear documentación y dependencias

**Objetivo:** que la documentación y la instalación describan la estructura
real y el modo soportado de validar el proyecto. Añadir también una prueba de
arquitectura que evite regresiones en la dirección de dependencias.

- [x] Actualizar el árbol y las descripciones de [README](../../README.md) y
  [ESTRUCTURA_COMPLETA.md](../arquitectura/ESTRUCTURA_COMPLETA.md) después de
  completar las fases anteriores.
- [x] Eliminar de la documentación referencias a módulos o entidades que no
  existan, o implementarlos solo si el alcance está aprobado.
- [x] Revisar `requirements.txt` y quitar declaraciones redundantes de
  dependencias de test.
- [x] Documentar un comando canónico para ejecutar tests desde la raíz.
- [x] Añadir `tests/architecture/test_layer_dependencies.py` usando AST y la
  biblioteca estándar, sin incorporar dependencias de arquitectura.
- [x] Comprobar que dominio no importe aplicación/infraestructura; aplicación
  no importe infraestructura; infraestructura solo consuma puertos/modelos de
  aplicación y no casos de uso; y ninguna capa importe `main.py` o `scripts/`.
- [x] Probar la resolución de imports relativos para evitar falsos negativos en
  la comprobación estática.
- [x] No añadir herramientas de formato, lint o tipos como requisito hasta
  acordar sus reglas y comprobar que son compatibles con el código actual.

**Decisiones de implementación**

- `Alerta` se ha ubicado en `application/models/`: los exportadores dependen
  del modelo de salida, no del módulo de un caso de uso. El caso de uso lo
  importa desde ese paquete, conservando el acceso al símbolo existente.
- El test de arquitectura analiza los imports de `src/` con AST. Permite a
  infraestructura depender de `application/ports` y `application/models`,
  pero no de casos de uso o mappers; también verifica la resolución de imports
  relativos y prueba explícitamente ejemplos permitidos y prohibidos.

**Criterios de aceptación**

- [x] Los árboles de directorios documentados coinciden con el repositorio.
- [x] La instalación y el comando de tests están descritos sin ambigüedad.
- [x] El test de arquitectura detecta imports que violen las reglas y pasa con
  las dependencias actuales.
- [x] No se añaden dependencias de runtime para resolver necesidades
  exclusivas de desarrollo.

## Validación final

- [x] Ejecutar `python -m pytest -q` desde la raíz y confirmar que toda la suite
  pasa.
- [x] Ejecutar tests representativos de cada ámbito individualmente.
- [x] Revisar los cambios para asegurar que no se modificaron salidas públicas,
  datos de ejemplo ni configuración de usuario de forma accidental.
- [x] Confirmar que los tests de integración no dejaron informes, cachés u
  otros artefactos inesperados en el árbol de trabajo.
- [x] Revisar `git diff --check` y resumir cambios, decisiones arquitectónicas
  y cualquier deuda que quede pendiente.
