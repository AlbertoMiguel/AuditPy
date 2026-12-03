---
name: ddd-hexagonal-architecture
description: Skill para arquitectura DDD + Hexagonal en AuditPy
---

# Skill: DDD + Hexagonal Architecture en AuditPy

## Capas y Responsabilidades

### 1. Domain (Núcleo) - `src/domain/`
**Regla**: Cero dependencias externas. Solo librería estándar Python.

```
entities/           # Identidad + comportamiento
  Contrato          # Datos + métodos dominio (es_menor, categoria, etc.)
  Adjudicatario     # Agrupa contratos, cálculos acumulados
  OrganoContratacion # Auditor, CIFs, configuración

valueobjects/       # Inmutables, validación en __post_init__
  CIF               # Validación formato español
  Importe           # Decimal, 2 decimales, moneda EUR
  Fecha             # ISO 8601, validación
  NormalizadorTexto # Sin deps: quita acentos, stop-words ES, Jaccard

exceptions/         # DomainExceptions específicas
specifications/     # Reglas de negocio encapsuladas
  ReglasFraccionamiento     # 3 reglas históricas
  IndicadoresRiesgo         # Indicadores adicionales
```

### 2. Application - `src/application/`
**Orquesta el flujo**, no contiene lógica de negocio.

```
ports/              # Interfaces (ABC) - Contratos
  ConfiguracionPort      # obtener_cifs_organo(), obtener_umbrales()
  ContratoRepository     # guardar(), obtener_todos(), obtener_por_cif()
  XmlParserPort          # parsear_streaming(ruta_xml)

usecases/           # Casos de uso (uno por flujo)
  AnalizarXmlUseCase              # Parsear + validar + guardar
  GenerarInformeAlertasUseCase    # Aplicar 3 reglas + exportar
  GenerarInformeIndicadoresRiesgoUseCase # Indicadores adicionales
```

### 3. Infrastructure - `src/infrastructure/`
**Implementaciones concretas** de los puertos.

```
adapters/
  XMLStreamParser          # implementa XmlParserPort (lxml.iterparse)
  PlacspAtomParser         # Parser feeds ATOM + enlace detalle
  ConfiguracionImpl        # implementa ConfiguracionPort (YAML)

repositories/
  ContratoMemoryRepository # implementa ContratoRepository (en memoria)
  ExportadorCSV            # Alertas históricas
  ExportadorIndicadoresRiesgoCSV  # Indicadores adicionales
  ExportadorVisorIndicadoresRiesgoHTML # Visor autónomo
```

## Inversión de Dependencias
```
Domain ← Application → Infrastructure
         ↑              ↑
         └── Ports (ABC) ← Adapters/Repositories
```

- Domain **no conoce** Application ni Infrastructure
- Application **define** Ports (interfaces)
- Infrastructure **implementa** Ports
- main.py **compone** (Dependency Injection manual)

## Patrones Clave

### Value Object (Inmutable)
```python
@dataclass(frozen=True, slots=True)
class Importe:
    valor: Decimal
    moneda: str = "EUR"
    
    def __post_init__(self):
        if self.valor < 0:
            raise ValueError("Importe no puede ser negativo")
        object.__setattr__(self, 'valor', self.valor.quantize(Decimal('0.01')))
```

### Entity (Identidad)
```python
@dataclass
class Contrato:
    id: str
    cif_organo: str
    # ... campos
    def es_menor(self, umbral: Decimal) -> bool: ...
```

### Specification (Regla)
```python
class ReglaProximidadUmral:
    def __init__(self, config: IndicadoresHeuristicos): ...
    def evaluar(self, contrato: Contrato) -> Optional[Alerta]: ...
```

### Use Case (Orquestación)
```python
class AnalizarXmlUseCase:
    def __init__(self, parser: XmlParserPort, repo: ContratoRepository, config: ConfiguracionPort):
        self.parser = parser
        self.repo = repo
        self.config = config
    
    def ejecutar(self, ruta_xml: str) -> ResultadoAnalisis:
        for datos in self.parser.parsear_streaming(ruta_xml):
            # validar, crear entidad, guardar
```

## Testing
- Mock ports (ABC) para tests unitarios de use cases
- Domain tests: puros, sin mocks
- Infrastructure tests: con datos reales XML
- Integration tests: flujo completo main.py