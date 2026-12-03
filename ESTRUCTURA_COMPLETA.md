# ESTRUCTURA COMPLETA DEL PROYECTO AuditPy

## Árbol de Directorios

```
d:\AuditPy/
│
├── README.md                                    # Descripción del proyecto
├── DOCUMENTACION.md                            # Documentación completa
├── requirements.txt                            # Dependencias (pyyaml, lxml)
│
├── config/
│   └── config.yaml                            # Configuración centralizada (Alcorcón)
│
├── data/
│   ├── contratos_ejemplo.xml                  # XML CODICE de ejemplo
│   ├── LICITACIONES_<AAAAMM>.zip              # Fuentes mensuales PLACSP
│   └── placsp_<AAAAMM>/                       # Extracciones reutilizables
│
├── reports/
│   ├── auditoria_<año>_contratos.csv          # Contratos incluidos y procedencia
│   ├── alertas_<año>.csv                      # Alertas del año solicitado
│   ├── indicadores_riesgo_<año>.csv           # Indicadores y evaluabilidad
│   ├── visor_revision_<año>.html              # Visor con pestañas, incluidos expedientes incompletos
│   ├── alertas.csv                            # Salida compatible
│   └── resumen_auditoria_<año>.json           # Estadísticas y fallos del lote
│
├── src/
│   ├── __init__.py
│   ├── main.py                                # Punto de entrada (orquestación)
│   │
│   ├── domain/                                # ========== DOMINIO ==========
│   │   ├── __init__.py
│   │   ├── entities/
│   │   │   ├── __init__.py
│   │   │   ├── contrato.py                   # Entidad Contrato (DTO + lógica)
│   │   │   ├── adjudicatario.py              # Entidad Adjudicatario
│   │   │   └── organo_contratacion.py        # Entidad OrganoContratacion
│   │   ├── valueobjects/
│   │   │   ├── __init__.py
│   │   │   ├── cif.py                        # Value Object CIF (validación)
│   │   │   ├── importe.py                    # Value Object Importe
│   │   │   ├── fecha.py                      # Value Object Fecha
│   │   │   └── normalizador_texto.py         # Normalización SIN dependencias
│   │   ├── exceptions/
│   │   │   ├── __init__.py
│   │   │   └── domain_exceptions.py          # Excepciones del dominio
│   │   └── specifications/
│   │       ├── __init__.py
│   │       ├── reglas_fraccionamiento.py     # Las 3 reglas existentes
│   │       └── indicadores_riesgo.py         # Indicadores explicables y evaluabilidad
│   │
│   ├── application/                          # ========== APLICACIÓN ==========
│   │   ├── __init__.py
│   │   ├── ports/
│   │   │   ├── __init__.py
│   │   │   ├── configuracion_port.py         # Puerto: Configuración (ABC)
│   │   │   ├── contrato_repository.py        # Puerto: Repositorio (ABC)
│   │   │   └── xml_parser_port.py            # Puerto: Parser XML (ABC)
│   │   └── usecases/
│   │       ├── __init__.py
│   │       ├── analizar_xml_usecase.py       # Use Case 1: Parsear XML
│   │       ├── generar_informe_alertas_usecase.py  # Reglas históricas de menores
│   │       └── generar_informe_indicadores_riesgo_usecase.py
│   │
│   └── infrastructure/                       # ========== INFRAESTRUCTURA ==========
│       ├── __init__.py
│       ├── adapters/
│       │   ├── __init__.py
│       │   ├── xml_stream_parser.py          # Implementación: Parser XML (STREAMING)
│   │   ├── placsp_atom_parser.py         # Parser ATOM y enlace web de detalle
│       │   └── configuracion_impl.py         # Implementación: Config (YAML)
│       └── repositories/
│           ├── __init__.py
│           ├── contrato_memory_repository.py # Repositorio en memoria
│           ├── exportador_csv.py             # Exportador de alertas existentes
│           ├── exportador_indicadores_riesgo_csv.py
│           └── exportador_visor_indicadores_riesgo_html.py
│
└── tests/
    ├── test_normalizacion.py                 # Tests unitarios del normalizador
    ├── test_parser.py                        # Tests CODICE
    ├── test_contract_identity.py             # Identidad contractual y duplicados
    ├── test_placsp_atom_parser.py            # Extracción ATOM y clasificación
    ├── test_exportador_csv.py                # Exportación de evidencia
    ├── test_exportador_visor_indicadores_riesgo_html.py
    ├── test_main.py                           # Salida válida sin contratos elegibles
    ├── test_rules.py                         # Reglas de fraccionamiento
    ├── test_usecase_alertas.py               # Caso de uso de alertas
    └── test_atom_flow.py                     # Integración ATOM
```

El orquestador anual está en `scripts/download_and_filter_placsp.py`.

## Descripción de Componentes Clave

### DOMINIO (src/domain/)
**Lógica de negocio pura, sin dependencias externas**

```
contrato.py                  - Entidad Contrato (datos + métodos de dominio)
adjudicatario.py            - Entidad Adjudicatario (agrupación de contratos)
organo_contratacion.py      - Entidad OrganoContratacion (auditor)

cif.py                      - Value Object: CIF validado
importe.py                  - Value Object: Importe en euros
fecha.py                    - Value Object: Fecha ISO 8601
normalizador_texto.py       - SIN dependencias externas:
                              * Elimina acentos
                              * Stop-words español
                              * Similitud Jaccard

reglas_fraccionamiento.py   - 3 Reglas de negocio:
                              * Regla 1: El Límite
                              * Regla 2: Grupos temporales similares
                              * Regla 3: Acumulado anual por adjudicatario y categoría

domain_exceptions.py        - Excepciones especializadas
```

### APLICACIÓN (src/application/)
**Orquestación, casos de uso, puertos**

```
PUERTOS (interfaces):
  configuracion_port.py     - ABC: obtener_cifs_organo(), obtener_umbrales()...
  contrato_repository.py    - ABC: guardar(), obtener_todos(), obtener_por_cif()
  xml_parser_port.py        - ABC: parsear_streaming(ruta_xml)

CASOS DE USO:
  analizar_xml_usecase.py   - AnalizarXmlUseCase: Leer XML + validar CIF
  generar_informe_alertas_usecase.py - GenerarInformeAlertasUseCase: 
                               Aplicar 3 reglas + generar alertas
```

### INFRAESTRUCTURA (src/infrastructure/)
**Adaptadores: implementaciones concretas de puertos**

```
ADAPTADORES:
  xml_stream_parser.py       - XMLStreamParser: iterparse (NO carga todo en memoria)
  placsp_atom_parser.py      - PlacspAtomParser: parsea adjudicaciones ATOM y
                               registra motivos de inclusión/exclusión
  configuracion_impl.py      - ConfiguracionImpl: Lee config.yaml

REPOSITORIOS:
  contrato_memory_repository.py - En memoria (para tests/demo)
  exportador_csv.py          - Exporta alertas a CSV
```

Alcance de alertas existentes PLACSP:
  * Año por fecha de adjudicación.
  * Solo `ProcedureCode=6` se marca elegible para las alertas históricas.
  * ProcedureCode ausente/vacío o no reconocido se conserva con estado
    explícito y no se suma a los cálculos de contratos menores.
  * La categoría contractual (TypeCode/CPV) es independiente del estado del
    código de procedimiento.
  * Los códigos reconocidos se basan en la lista técnica CODICE 2.07 de
    sindicación; su elegibilidad normativa requiere validación externa.
  * `TaxExclusiveAmount` en EUR se conserva como importe adjudicado neto; el
    valor estimado se mantiene por separado.
  * CODICE `TypeCode` tiene prioridad; CPV usa la división como respaldo.
  * El resultado son indicios revisables, no conclusiones jurídicas.

Los indicadores nuevos se calculan separadamente sobre los registros
conservados, incluidos procedimientos reconocidos no menores. La comparación
con la referencia general LCSP usa exclusivamente
`EstimatedOverallContractAmount`, con comparación estricta (`<`), desde
2020-02-06; si falta valor estimado queda no evaluable. No se aplican
retrospectivamente. Las heurísticas monetarias prefieren valor estimado y, si
falta, declaran el uso aproximado del importe adjudicado neto o reportado.
Bandas, acumulados, concentración y similitud son parámetros heurísticos
configurables, no umbrales de infracción.
Modificaciones y pagos se marcan no evaluables si faltan historia comparativa
o datos de ejecución suficientes.

## Flujo de Datos

```
config.yaml
    ↓
main.py ← Orquestación
    ↓
[1] AnalizarXmlUseCase
    ├─ Lee XML con XMLStreamParser (STREAMING)
    ├─ Valida CIF con dominio/valueobjects/cif.py
    ├─ Guarda en ContratoMemoryRepository
    └─ Retorna: 6 contratos procesados
    ↓
[2] GenerarInformeAlertasUseCase
    ├─ Obtiene contratos menores elegibles del repositorio
    ├─ Aplica indicador heurístico de proximidad
    ├─ Aplica indicador heurístico de coincidencia temporal/objeto
    ├─ Aplica indicador heurístico de acumulación anual
    └─ Retorna alertas explicables con expedientes, fuentes y bases monetarias
    ↓
ExportadorCSV
    ├─ Conserva las columnas de alerta existentes
    └─ Añade periodo, categoría, expedientes y trazabilidad
    ↓
[3] GenerarInformeIndicadoresRiesgoUseCase
    ├─ Evalúa concentración, importes, calidad y cronología
    ├─ Expone evidencia, configuración y limitaciones
    └─ Marca reglas sin datos suficientes como NO_EVALUABLE
    ↓
ExportadorIndicadoresRiesgoCSV
    ├─ Produce indicadores_riesgo_<año>.csv con URLs de origen
    └─ No cambia alertas.csv
    ↓
ExportadorVisorIndicadoresRiesgoHTML
    └─ Produce visor_revision_<año>.html autónomo, sin recursos externos;
       agrupa expediente_incompleto en su propia pestaña y muestra contratos
       relacionados en tablas de una fila por contrato
```

En el flujo anual, el orquestador gestiona fuentes mensuales y una caché ligada
al SHA-256 del ZIP y a la versión del parser. Los fallos de descarga y
procesamiento se devuelven explícitamente y se registran en el resumen JSON.
el resumen separa las entradas sin ProcedureCode, con código no reconocido y
los registros de ambos estados que se conservaron. El CSV contractual incluye
los campos de valor estimado, número de ofertas y fechas publicadas disponibles.

## Archivos de Ejemplo

### XML de Entrada (data/contratos_ejemplo.xml)
- 6 contratos CODICE
- 3 CIFs diferentes (Alcorcón, ESMASA, IMEPE)
- Rangos de 12.300€ a 39.000€
- Fechas 2024 (para demostrar todas las reglas)

### Config YAML (config/config.yaml)
```yaml
organo_contratacion:
  cifs:
    - P2800700C   (Ayuntamiento)
    - A81883316   (ESMASA)
    - P2800060B   (IMEPE)

umbral_legal:
  lcsp:
    vigente_desde: "2020-02-06"
    base_importe: "valor_estimado_sin_iva"
    suministros_servicios_eur: 15000.00
    obras_eur: 40000.00

indicadores_heuristicos:
  importes:
    bandas_proximidad:
      suministros_servicios: {desde_eur: 14000.00, hasta_eur: 14999.99}
      obras: {desde_eur: 38000.00, hasta_eur: 39999.99}
    proximidad_porcentaje: 0.95
    repeticiones_minimas: 2
  acumulado_anual:
    suministros_servicios_eur: 15000.00
    obras_eur: 40000.00
  fraccionamiento:
    dias_ventana: 90
    similitud_objeto_minima: 0.6
    prefijo_cpv: 4
  concentracion:
    proporcion_minima: 0.5
    adjudicaciones_minimas: 3
    max_licitadores: 1
```

### Salida (reports/alertas.csv)
```
Tipo Regla,Descripción,CIF,CIF Válido,Importe (€),Objeto,Adjudicatario,
CIF Adjudicatario,Detalle,Periodo,Categoría,Expedientes,URLs origen,
Importes adjudicados reportados (EUR),Base de cálculo declarada
```

La comparación de la referencia LCSP es estricta (`<`) y utiliza solo
`EstimatedOverallContractAmount`; sin valor estimado o con fecha anterior al
2020-02-06, queda no evaluable. Las bandas fijas de proximidad son heurísticas.
`proximidad_porcentaje: 0.95` cubre el intervalo `[0,95 × umbral, umbral)`;
para servicios/suministros, 14.250–menos de 15.000 EUR, y para obras,
38.000–menos de 40.000 EUR. Los acumulados, días, similitud de objeto,
prefijos CPV, concentración, licitadores y repeticiones activan alertas de
revisión, nunca conclusiones automáticas.

## Principios de Diseño Implementados

✅ **DDD (Domain-Driven Design)**
   - Entidades vs Value Objects
   - Especificaciones (reglas)
   - Lenguaje ubicuo (términos negocio)

✅ **Hexagonal (Puertos & Adaptadores)**
   - Puertos = Interfaces abstractas
   - Adaptadores = Implementaciones concretas
   - Inversión de dependencias

✅ **Clean Architecture**
   - Independencia de frameworks
   - Testeable
   - Mantenible

✅ **Type Hints Estrictos**
   - Python 3.10+ type hints
   - Dataclasses para VO
   - ABC para puertos

✅ **Sin Dependencias Externas en Dominio**
   - Normalización de texto manual
   - Entidades puras
   - Lógica reutilizable

## Scalabilidad & Reusabilidad

**Multiayuntamiento:**
- Cambiar `config.yaml` → sistema listo para otro municipio
- CIFs, umbrales, rutas: todo parametrizado

**Extensible:**
- Agregar ReglaFraccionamientoPorProveedor → Extender ReglaAnualNatural
- Agregar ExportadorJSON → Nuevo adaptador
- Agregar BaseDatos → Nuevo repositorio
- API REST → Envolver usecases

**Testing:**
- Mock de XMLParser
- Mock de Configuracion
- Tests unitarios independientes

El resultado anual se acompaña de `resumen_auditoria_<año>.json` con el periodo,
la base económica, versión del parser, huella de configuración, volúmenes de
fuentes/ficheros y contadores de inclusión, descarte y errores.

## Próximas Mejoras (Posibles)

- [ ] SQLite Repository
- [ ] JSON/HTML Exporters
- [ ] API REST FastAPI
- [ ] Dashboard Web
- [ ] ML Anomaly Detection
- [ ] Alertas Real-Time
- [ ] Comparativa histórica
