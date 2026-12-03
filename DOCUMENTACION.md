# AuditPy - Sistema de Auditoría Fiscal de Contratación Pública

## Descripción General

**AuditPy** es un sistema modular para analizar datos de contratación pública y
generar indicios explicables para revisión humana. Sus alertas no determinan
fraccionamiento ilícito, fraude ni ilegalidad. El sistema analiza fuentes XML
CODICE/PLACSP y conserva la procedencia de los registros.

## Características Principales

### 1. **Arquitectura DDD + Hexagonal**
- Separación clara entre capas de dominio, aplicación e infraestructura
- Puertos y adaptadores para máxima flexibilidad
- Sin acoplamiento con detalles técnicos

### 2. **Procesamiento XML Eficiente**
- Streaming con `lxml.etree.iterparse` (NO carga completo en memoria)
- Optimizado para archivos PLACSP grandes
- Manejo robusto de XMLs corruptos

### 3. **Tres indicadores heurísticos de revisión**

#### **Indicador 1: Proximidad al umbral**
Marca importes en bandas de proximidad configurables:
suministros/servicios, 14.000–14.999,99 EUR; obras, 38.000–39.999,99 EUR.
No son umbrales legales.

#### **Indicador 2: Coincidencia temporal y de objeto**
Señala grupos de revisión según ventana configurable, similitud de objeto,
prefijo CPV y suma heurística. No concluye fraccionamiento.

#### **Indicador 3: Acumulación anual**
Señala acumulados por adjudicatario, año y categoría por encima de valores
heurísticos configurables; no concluye una infracción.

### 4. **Indicadores adicionales**

El informe separado `indicadores_riesgo_<año>.csv` presenta posibles patrones de
fraccionamiento por órgano, concentración de adjudicaciones, ofertas escasas,
importes frente a umbrales, campos incompletos y secuencias de fechas. Cada
fila incluye estado, evidencia, configuración, limitaciones y las URLs de los
anuncios de origen disponibles. Se utiliza el enlace de detalle que publica el
feed ATOM en vez de la URL de sindicación; si falta, se conserva el ID original
como respaldo. Modificaciones,
prórrogas económicas y pagos quedan como no evaluables cuando faltan series o
datos comparables. Los valores son indicadores para revisión humana, no
conclusiones jurídicas.

La ejecución también crea `visor_revision_<año>.html` (y el genérico
`visor_revision.html`). Se puede abrir directamente en el navegador: es un
archivo autónomo sin servidor ni recursos externos. Separa indicios, resultados
sin hallazgos y no evaluables en pestañas con contadores de filas; todos los
registros de `expediente_incompleto` se presentan además en una pestaña propia,
independientemente de su estado. Permite buscar y muestra evidencia,
configuración, limitaciones y enlaces a los anuncios fuente que existan. Cada
desplegable presenta los contratos relacionados en una tabla con una fila por
contrato. Los contadores son filas de indicadores, no expedientes únicos.

El indicador de fraccionamiento se cataloga en dos subreglas: **3.1** cuando
cada valor estimado individual está bajo la referencia y el total la supera;
**3.2** cuando se cumple lo mismo, pero falta al menos un valor estimado y se
usa como aproximación el importe adjudicado reportado, indicando que la base
IVA del dato debe verificarse. Si un importe individual
alcanza el umbral, no se genera un indicio 3.1/3.2. Ambas subreglas requieren
órgano identificable, similitud de CPV/objeto y proximidad temporal configurada.
La numeración 3.1/3.2 pertenece a este indicador de riesgo y no a la Regla 3
histórica de acumulado anual.

En PLACSP ATOM, `TenderResult/StartDate` se trata como fecha de inicio publicada
y las fechas de `ProcurementProject/PlannedPeriod` se mantienen como periodo
planificado. No se toma el primer `EndDate` de cualquier parte del anuncio:
los plazos de presentación o disponibilidad no son fechas de fin contractual.
La ejecución efectiva y su fecha de fin no se infieren de esos campos. Los
registros sin órgano identificable se conservan, pero no se atribuyen ni se
agrupan con órganos conocidos; sus indicadores por registro muestran el órgano
vacío y la limitación.

La referencia general configurable `umbral_legal.lcsp` aplica desde
2020-02-06 una comparación estricta (`<`) sobre el valor estimado sin IVA:
obras, 40.000 EUR; suministros/servicios, 15.000 EUR. La regla de comparación
usa solo `EstimatedOverallContractAmount`; si falta ese dato, queda no
evaluable y no se sustituye por importe adjudicado ni bruto. Los periodos
anteriores quedan sin clasificación automática porque no hay una tabla
histórica verificada. La semántica fiscal del campo de origen y el régimen
aplicable a cada entidad/expediente requieren validación independiente.

`indicadores_heuristicos.proximidad_porcentaje: 0.95` calcula
`[0,95 × umbral, umbral)`: 14.250–menos de 15.000 EUR y 38.000–menos de
40.000 EUR para repeticiones. Es una heurística distinta de las bandas fijas.
Acumulados, ventana, similitud, prefijo CPV, concentración, licitadores y
repeticiones solo activan alertas explicables. Se prefiere valor estimado en
heurísticas monetarias; si falta, se muestran los importes adjudicados
reportados con su base y limitaciones, no como una comparación legal.

### 5. **Normalización de Texto Avanzada**
- Eliminación de acentos
- Conversión a minúsculas
- Eliminación de stop-words españoles
- Comparación de similitud por Jaccard
- **Sin dependencias externas**

### 6. **Alta Configurabilidad**
Todo parametrizable en `config/config.yaml`:
```yaml
- CIFs del órgano a auditar (multiayuntamiento)
- Umbrales económicos
- Ventana temporal de fraccionamiento
- Rutas de entrada/salida
- Codificación XML
```

## Estructura del Proyecto

```
AuditPy/
├── config/
│   └── config.yaml              # Configuración parametrizada
├── data/
│   └── contratos_ejemplo.xml    # XML de entrada (CODICE)
├── reports/
│   └── alertas.csv              # Alertas generadas
├── src/
│   ├── domain/                  # Lógica de negocio pura
│   │   ├── entities/            # Contrato, Adjudicatario, OrganoContratacion
│   │   ├── valueobjects/        # CIF, Importe, Fecha, NormalizadorTexto
│   │   ├── exceptions/          # Excepciones del dominio
│   │   └── specifications/      # Reglas de fraccionamiento
│   ├── application/             # Casos de uso y puertos
│   │   ├── usecases/            # AnalizarXmlUseCase, GenerarAlertasUseCase
│   │   └── ports/               # Interfaces de adaptadores
│   ├── infrastructure/          # Adaptadores
│   │   ├── adapters/            # XMLStreamParser, ConfiguracionImpl
│   │   └── repositories/        # ContratoMemoryRepository, ExportadorCSV
│   └── main.py                  # Punto de entrada
├── tests/
│   └── test_normalizacion.py    # Tests unitarios
├── requirements.txt
└── README.md
```

## Instalación y Ejecución

### Requisitos
- Python 3.10+
- pyyaml
- lxml

### Instalación

```bash
# Clonar o descargar el proyecto
cd d:\AuditPy

# Instalar dependencias
pip install -r requirements.txt
```

### Ejecución

```bash
# Desde Windows PowerShell o CMD
cd d:\AuditPy
python -m src.main

# O desde cualquier directorio
python -m src.main -c d:\AuditPy\config\config.yaml
```

## Ejemplo de Salida

### Ejecución
```
Sistema de Auditoría Fiscal - Inicio
Cargando configuración...
Ruta XML: ./data/contratos_ejemplo.xml
Iniciando parseo streaming de: ./data/contratos_ejemplo.xml
Contratos procesados: 6
Generando alertas...
Alertas detectadas: 5
Alertas exportadas a: ./reports/alertas.csv (5 registros)
Proceso completado exitosamente
```

### Reporte CSV Generado

| Tipo Regla | Descripción | CIF | Importe (€) | Detalle |
|---|---|---|---|---|
| Indicador heurístico 1 - Proximidad al umbral | Contrato dentro de una banda configurable | P2800700C | 14,500.00 | Banda de proximidad; no límite legal |
| Indicador heurístico 2 - Coincidencia temporal y de objeto | Grupo para revisión humana | P2800700C | 26,800.00 | Evidencia, fechas, bases monetarias y similitud configurada |
| Indicador heurístico 3 - Acumulación anual | Total anual supera referencia heurística | P2800700C | 41,800.00 | No es una conclusión de fraccionamiento o ilegalidad |

## Configuración Multiayuntamiento

El sistema está diseñado para ser reutilizable con cualquier ayuntamiento. Solo cambia `config/config.yaml`:

```yaml
organo_contratacion:
  nombre: "Ayuntamiento de [Ciudad]"
  cifs:
    - "CIF_PRINCIPAL"
    - "CIF_EMPRESA_PUBLICA_1"
    - "CIF_EMPRESA_PUBLICA_2"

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

rutas:
  xml_entrada: "./data/contratos.xml"
  reportes_salida: "./reports"
  formato_reporte: "csv"
```

`proximidad_porcentaje: 0.95` define el intervalo heurístico
`[0,95 × umbral, umbral)`: 14.250–menos de 15.000 EUR y 38.000–menos de
40.000 EUR, usado para repeticiones. Las bandas fijas son otra alerta
configurable, no límites legales. La comparación legal es estricta (`<`),
usa solo `EstimatedOverallContractAmount` y se aplica desde el 2020-02-06;
si faltan valor estimado o fecha, o la fecha es anterior, queda no evaluable.
No se han configurado umbrales históricos verificados.

Las heurísticas de proximidad y agrupación prefieren el valor estimado; si falta,
pueden usar importe adjudicado neto reportado o importe genérico, indicando la
base y la limitación del IVA. Concentración usa importes adjudicados. Acumulados,
días, similitud de objeto, prefijo CPV, concentración, licitadores y repeticiones
solo activan alertas explicables para revisión humana.

## Características Técnicas

### Type Hints Estrictos
- Uso completo de type hints en Python 3.10+
- Dataclasses para objetos de valor
- ABC (Abstract Base Classes) para puertos

### Manejo de Excepciones
- Excepciones especializadas del dominio
- Logging estructurado en todos los niveles
- Recuperación robusta de errores XML

### Streaming XML
```python
# Procesamiento sin cargar en memoria
for event, elem in etree.iterparse(xml, events=('end',)):
    # Procesa elemento por elemento
    # Libera memoria automáticamente
```

### Normalización de Texto Avanzada
```python
normalizador = NormalizadorTexto()
texto_normalizado = normalizador.normalizar("CONTRATACIÓN de Servicios...")
# Resultado: "contratacion servicios"

son_similares = normalizador.son_similares(
    "Servicio de limpieza",
    "Limpieza de servicios",
    umbral=0.6
)  # True
```

## Extensiones Futuras

El sistema está preparado para:
1. Exportación a JSON/HTML (interfaz `Exportador`)
2. Base de datos SQLite (interfaz `ContratoRepository`)
3. APIs REST (integración con FastAPI)
4. Detección de anomalías con ML
5. Alertas en tiempo real
6. Dashboard web de análisis

## Cumplimiento Normativo

- ✅ Estándar CODICE PLACSP
- ✅ Legislación de contratación pública española
- ✅ Umbrales legales configurables
- ✅ Auditoría fiscalizable
- ✅ Privacidad de datos (no guarda datos sensibles)

## Licencia

Proyecto de código abierto - Auditoría Fiscal de Contratación Pública

## Autor

Arquitecto de Software Senior - Diseño y desarrollo completo

## Soporte

Para adaptaciones a otros ayuntamientos o consultas:
1. Modificar `config/config.yaml` con CIFs locales
2. Colocar XML PLACSP en `data/`
3. Ejecutar: `python -m src.main`
4. Revisar reportes en `reports/`
