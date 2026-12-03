---
name: xml-stream-parsing
description: Skill para parsing XML streaming con lxml.iterparse en AuditPy
---

# Skill: XML Streaming Parsing (lxml.iterparse)

## Propósito
Procesar archivos XML grandes (PLACSP/CODICE) sin cargarlos completamente en memoria.

## Implementación en AuditPy
**Archivo**: `src/infrastructure/adapters/xml_stream_parser.py`

### Patrón Básico
```python
from lxml import etree

def parsear_streaming(ruta_xml: str) -> Iterator[dict]:
    context = etree.iterparse(ruta_xml, events=('end',), tag='Contract')
    for event, elem in context:
        contrato = extraer_datos_contrato(elem)
        yield contrato
        elem.clear()  # Liberar memoria
        while elem.getprevious() is not None:
            del elem.getparent()[0]
```

### Consideraciones Clave
1. **Event 'end'**: Procesar cuando el elemento está completo
2. **Tag específico**: Filtrar solo elementos relevantes (`Contract`, `ContractAwardNotice`)
3. **elem.clear()**: Liberar memoria del elemento procesado
4. **Limpieza ancestros**: Eliminar nodos previos para evitar acumulación

### Namespaces CODICE/PLACSP
```python
NS = {
    'cac': 'urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2',
    'cbc': 'urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2',
    'ext': 'urn:oasis:names:specification:ubl:schema:xsd:CommonExtensionComponents-2',
    'efac': 'http://data.europa.eu/p27/eforms-ubl-extension-aggregate-components/1',
    'efbc': 'http://data.europa.eu/p27/eforms-ubl-extension-basic-components/1',
}
```

### Extracción Robusta
```python
def extraer_texto(elem, xpath: str, ns: dict) -> Optional[str]:
    resultado = elem.xpath(xpath, namespaces=ns)
    return resultado[0].text if resultado else None

def extraer_decimal(elem, xpath: str, ns: dict) -> Optional[Decimal]:
    texto = extraer_texto(elem, xpath, ns)
    if texto:
        try:
            return Decimal(texto.replace(',', ''))
        except InvalidOperation:
            return None
    return None
```

### Manejo de Errores
- Capturar `XMLSyntaxError` por archivo corrupto
- Registrar posición y continuar con siguiente elemento
- Contar errores en resumen de ejecución

## Uso en AuditPy
- `XMLStreamParser` implementa `XmlParserPort` (ABC)
- Usado por `AnalizarXmlUseCase`
- Procesa 1.406 feeds ATOM en ~minutos
- Cache por SHA-256 del ZIP + versión parser