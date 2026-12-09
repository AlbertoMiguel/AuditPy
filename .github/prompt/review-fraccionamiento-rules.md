---
name: review-fraccionamiento-rules
description: Prompt para revisar y mejorar reglas de fraccionamiento
---

# Prompt: Revisar Reglas de Fraccionamiento

## Contexto
Estás revisando las especificaciones de fraccionamiento en `src/domain/specifications/reglas_fraccionamiento.py` e `indicadores_riesgo.py`.

## Tarea
Analiza las reglas actuales y propón mejoras basándote en:
1. **docs/planes/ESPECIFICACION_PLAN_MEJORAS.md** - Fases 1-4 (importes, CPV, identidad, alcance temporal)
2. **docs/validacion/INFORME_VERIFICACION_2025.md** - Resultados reales y problemas detectados
3. Principios: indicios explicables, no conclusiones; trazabilidad completa

## Puntos a Revisar

### Reglas Históricas (Alertas Contratos Menores)
- [ ] Regla 1: Proximidad al umbral - ¿bandas y % correctos?
- [ ] Regla 2: Coincidencia temporal/objeto - ¿ventana 90d, Jaccard 0.6, CPV 4 dígitos?
- [ ] Regla 3: Acumulación anual - ¿solo contratos elegibles? ¿muestra componentes?

### Indicadores Adicionales (Indicadores Riesgo)
- [ ] Fraccionamiento 3.1/3.2 - ¿valor estimado vs adjudicado bien diferenciado?
- [ ] Concentración - ¿≥50%, ≥3 adjudicaciones, ≤1 licitador?
- [ ] Importes bajo umbral / repeticiones
- [ ] Campos esenciales ausentes
- [ ] Secuencias fechas / modificaciones / pagos

### Problemas Detectados (Verificación 2025)
- [ ] SD17-24B02: 65€ vs 72.000€ en resumen feed
- [ ] CPV empieza por 7 ≠ obra (servicios confundidos)
- [ ] Alerta temporal con mismo expediente en ambos extremos
- [ ] auditoria_2025_contratos.csv incluye fechas < 2025
- [ ] Alertas no muestran contratos que forman el total

## Entregable
1. Lista de issues encontrados con referencia a archivo:línea
2. Propuesta de cambios concretos (código o configuración)
3. Tests de regresión sugeridos
4. Actualización de docs/planes/ESPECIFICACION_PLAN_MEJORAS.md si procede