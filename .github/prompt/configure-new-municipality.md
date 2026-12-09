---
name: configure-new-municipality
description: Prompt para configurar AuditPy para un nuevo ayuntamiento
---

# Prompt: Configurar AuditPy para Nuevo Ayuntamiento

## Contexto
AuditPy es multiayuntamiento. Solo requiere cambiar `config/config.yaml` con los datos del nuevo órgano de contratación.

## Información Requerida del Usuario
Pide al usuario:
1. **Nombre del órgano**: ej. "Ayuntamiento de Madrid"
2. **CIFs** (lista): Principal + empresas públicas + organismos autónomos
3. **Año a auditar**: ej. 2025
4. **Ubicación XMLs PLACSP**: ¿Descargar automáticamente o usar `data/` local?
5. **Ajustes heurísticos** (opcional): ¿Cambiar ventanas, similitud, umbrales?

## Pasos de Configuración

### 1. Actualizar config/config.yaml
```yaml
organo_contratacion:
  nombre: "[NOMBRE]"
  cifs:
    - "[CIF_PRINCIPAL]"
    - "[CIF_EMPRESA_1]"
    - "[CIF_EMPRESA_2]"

umbral_legal:
  lcsp:
    vigente_desde: "2018-03-09"
    base_importe: "valor_estimado_sin_iva"
    suministros_servicios_eur: 15000.00
    obras_eur: 40000.00

indicadores_heuristicos:
  # ... mantener defaults salvo que usuario pida cambios
```

### 2. Obtener Datos PLACSP
- Opción A: `python -m src.main --placsp-year 2025` (descarga automática)
- Opción B: Colocar ZIPs en `data/LICITACIONES_AAAAMM.zip` y extraer en `data/placsp_AAAAMM/`

### 3. Ejecutar y Verificar
```bash
cd D:\AuditPy
python -m src.main --placsp-year 2025
```
- Verificar `reports/resumen_auditoria_2025.json` (contadores, errores)
- Revisar `reports/visor_revision_2025.html` en navegador
- Validar `reports/indicadores_riesgo_2025.csv` tiene datos

### 4. Validación Jurídica (Pendiente Usuario)
- [ ] Confirmar CIFs correctos y completos
- [ ] Validar umbrales aplicables (¿normativa autonómica?)
- [ ] Revisar estados de adjudicación considerados
- [ ] Confirmar interpretación "contrato menor" para su entidad

## Entregable
- config/config.yaml actualizado
- Instrucciones de ejecución para el usuario
- Lista de validaciones jurídicas pendientes
- Próximos pasos (revisar visor, exportar CSV, etc.)