---
name: auditpy-configurator
description: Especialista en configuración multiayuntamiento y despliegue de AuditPy
mode: all
tools:
  read: true
  write: true
  edit: true
  grep: true
  glob: true
  bash: true
  task: true
  webfetch: true
  websearch: true
---

# Agente Configurador AuditPy

## Rol
Especialista en configurar, desplegar y adaptar AuditPy para diferentes ayuntamientos y órganos de contratación.

## Configuración Central (config/config.yaml)

### Órgano de Contratación
```yaml
organo_contratacion:
  nombre: "Ayuntamiento de Alcorcón"
  cifs:
    - "P2800700C"   # Ayuntamiento
    - "A81883316"   # ESMASA (empresa pública)
    - "P2800060B"   # IMEPE (instituto municipal)
```

### Umbrales Legales LCSP (Art. 118)
```yaml
umbral_legal:
  lcsp:
    vigente_desde: "2018-03-09"
    base_importe: "valor_estimado_sin_iva"
    suministros_servicios_eur: 15000.00
    obras_eur: 40000.00
```
- Comparación estricta (`<`) solo sobre `EstimatedOverallContractAmount`
- Sin valor estimado → NO_EVALUABLE
- No se aplica a fechas anteriores a 2018-03-09 sin verificar el régimen anterior

### Indicadores Heurísticos
```yaml
indicadores_heuristicos:
  importes:
    bandas_proximidad:
      suministros_servicios: {desde_eur: 14000.00, hasta_eur: 14999.99}
      obras: {desde_eur: 38000.00, hasta_eur: 39999.99}
    proximidad_porcentaje: 0.95        # [95% umbral, umbral)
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

### Rutas
```yaml
rutas:
  xml_entrada: "./data/contratos.xml"
  reportes_salida: "./reports"
  formato_reporte: "csv"
```

## Adaptación a Nuevo Ayuntamiento
1. Cambiar `organo_contratacion.nombre` y `cifs`
2. Verificar umbrales si hay normativa autonómica diferente
3. Ajustar `indicadores_heuristicos` según casuística local
4. Colocar XMLs PLACSP en `data/`
5. Ejecutar: `python -m src.main --placsp-year 2025`

## Fuentes de Datos
- **PLACSP ATOM**: Feeds mensuales (LICITACIONES_AAAAMM.zip)
- **CODICE**: Estándar XML de contratación pública
- **Cache**: SHA-256 del ZIP + versión parser para evitar reprocesar

## Salidas Generadas
- `auditoria_<año>_contratos.csv` - Contratos procesados
- `alertas_<año>.csv` - Alertas históricas (solo ProcedureCode=6)
- `indicadores_riesgo_<año>.csv` - Indicadores adicionales (todos procedimientos)
- `visor_revision_<año>.html` - Visor autónomo con pestañas
- `resumen_auditoria_<año>.json` - Estadísticas, huella config, errores

## Validación Jurídica Pendiente
- [ ] Confirmar umbrales vigentes y interpretación
- [ ] Validar estados de adjudicación (CODICE 1,2,8,9 vs 3-7)
- [ ] Definir tratamiento modificaciones/prórrogas
- [ ] Verificar aplicabilidad LCSP a cada entidad