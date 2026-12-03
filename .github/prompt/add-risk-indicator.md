---
name: add-risk-indicator
description: Prompt para añadir nuevo indicador de riesgo en AuditPy
---

# Prompt: Añadir Nuevo Indicador de Riesgo

## Contexto
Los indicadores de riesgo se implementan en `src/domain/specifications/indicadores_riesgo.py` y se exportan via `ExportadorIndicadoresRiesgoCSV` y `ExportadorVisorIndicadoresRiesgoHTML`.

## Estructura de un Indicador

### 1. Definir en Dominio (`indicadores_riesgo.py`)
```python
@dataclass(frozen=True, slots=True)
class NuevoIndicadorConfig:
    parametro1: float
    parametro2: int
    # ... parámetros configurables

class NuevoIndicador:
    def __init__(self, config: NuevoIndicadorConfig): ...
    
    def evaluar(self, contratos: List[Contrato]) -> List[IndicadorRiesgo]:
        # Lógica pura, sin deps externas
        # Retorna lista de IndicadorRiesgo con:
        # - tipo: "NUEVO_INDICADOR"
        # - estado: INDICIO | SIN_HALLAZGOS | NO_EVALUABLE
        # - evidencia: dict con datos trazables
        # - configuracion_usada: dict
        # - limitaciones: list[str]
        # - urls_origen: list[str]
```

### 2. Registrar Configuración (`config/config.yaml`)
```yaml
indicadores_heuristicos:
  nuevo_indicador:
    parametro1: 0.5
    parametro2: 3
```

### 3. Cargar en Configuración (`configuracion_impl.py`)
```python
@dataclass
class IndicadoresHeuristicos:
    # ... existentes
    nuevo_indicador: NuevoIndicadorConfig
```

### 4. Integrar en Use Case (`generar_informe_indicadores_riesgo_usecase.py`)
```python
class GenerarInformeIndicadoresRiesgoUseCase:
    def __init__(self, ..., config: ConfiguracionPort):
        # ...
        self.nuevo_indicador = NuevoIndicador(config.indicadores_heuristicos.nuevo_indicador)
    
    def ejecutar(self) -> InformeIndicadoresRiesgo:
        # ...
        resultados_nuevo = self.nuevo_indicador.evaluar(contratos)
        todos_resultados.extend(resultados_nuevo)
```

### 5. Exportar (ya automático si usa `IndicadorRiesgo` estándar)
- CSV: `ExportadorIndicadoresRiesgoCSV` - añade columnas si evidencia nueva
- HTML: `ExportadorVisorIndicadoresRiesgoHTML` - nueva pestaña/filas automáticas

## Principios Obligatorios
- [ ] **Solo indicios** - Nunca concluir ilegalidad
- [ ] **Trazabilidad** - Cada fila: expediente(s), URL(s), base cálculo, config
- [ ] **Evaluabilidad** - Estados: INDICIO, SIN_HALLAZGOS, NO_EVALUABLE
- [ ] **Configurable** - Parámetros en YAML, no hardcoded
- [ ] **Separado** - No mezclar con alertas históricas (ProcedureCode=6)
- [ ] **Tests** - Unitarios para lógica, integración para flujo completo

## Ejemplos Existentes para Referencia
- `FraccionamientoIndicador` (3.1/3.2) - complejidad media
- `ConcentracionIndicador` - agrupación por proveedor/órgano/año
- `LicitadoresEscasosIndicador` - usa num licitadores cuando disponible
- `DatosParaUmbralesIndicador` - categorización y NO_EVALUABLE

## Entregable
1. Nuevo archivo o cambios en `indicadores_riesgo.py`
2. Config YAML actualizada
3. Tests unitarios (`tests/test_indicadores_riesgo.py` o similar)
4. Verificación: `python -m pytest` y ejecución manual