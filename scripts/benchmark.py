#!/usr/bin/env python3
"""Script de medición de rendimiento para AuditPy (Fase 7).

Mide tiempos y memoria por etapa del pipeline:
- Parseo XML
- Deduplicación (repositorio)
- Reglas (alertas + indicadores)
- Exportación (CSV + HTML)

Uso:
    python scripts/benchmark.py [--placsp-year YEAR] [--iterations N]
"""

import argparse
import gc
import json
import time
import tracemalloc
from pathlib import Path
from datetime import datetime

PROJECT_ROOT = Path(__file__).resolve().parents[1]
import sys
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.infrastructure.adapters.configuracion_impl import ConfiguracionImpl
from src.infrastructure.adapters.placsp_atom_parser import PlacspAtomParser
from src.infrastructure.repositories.contrato_memory_repository import (
    ContratoMemoryRepository,
)
from src.application.usecases.generar_informe_alertas_usecase import (
    GenerarInformeAlertasUseCase,
)
from src.application.usecases.generar_informe_indicadores_riesgo_usecase import (
    GenerarInformeIndicadoresRiesgoUseCase,
)
from src.infrastructure.repositories.exportador_csv import ExportadorCSV
from src.infrastructure.repositories.exportador_indicadores_riesgo_csv import (
    ExportadorIndicadoresRiesgoCSV,
)
from src.infrastructure.repositories.exportador_visor_indicadores_riesgo_html import (
    ExportadorVisorIndicadoresRiesgoHTML,
)


def _medir_etapa(nombre: str, func, *args, **kwargs):
    """Mide tiempo y memoria de una etapa."""
    gc.collect()
    tracemalloc.start()
    inicio = time.perf_counter()
    resultado = func(*args, **kwargs)
    fin = time.perf_counter()
    current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return {
        "etapa": nombre,
        "tiempo_s": round(fin - inicio, 4),
        "memoria_actual_mb": round(current / 1024 / 1024, 2),
        "memoria_pico_mb": round(peak / 1024 / 1024, 2),
        "resultado": resultado,
    }


def benchmark_feed(feed_path: Path, cifs: set[str], year: int, tmp_dir: Path):
    """Ejecuta benchmark completo sobre un feed ATOM."""
    config = ConfiguracionImpl(str(PROJECT_ROOT / "config" / "config.yaml"))
    resultados = []

    # 1. Parseo
    r_parse = _medir_etapa(
        "parseo_xml",
        lambda: list(PlacspAtomParser(cifs, year).parsear_streaming(str(feed_path))),
    )
    contratos = r_parse["resultado"]
    r_parse["contratos"] = len(contratos)
    del r_parse["resultado"]
    resultados.append(r_parse)

    # 2. Deduplicación (guardar en repositorio)
    repo = ContratoMemoryRepository()

    def guardar_todos():
        for c in contratos:
            repo.guardar(c)
        return repo.obtener_count()

    r_dedup = _medir_etapa("deduplicacion", guardar_todos)
    r_dedup["contratos_vigentes"] = r_dedup["resultado"]
    del r_dedup["resultado"]
    resultados.append(r_dedup)

    # 3. Alertas
    r_alertas = _medir_etapa(
        "reglas_alertas",
        lambda: GenerarInformeAlertasUseCase(repo, config, periodo_anio=year).ejecutar(),
    )
    alertas = r_alertas["resultado"]
    r_alertas["alertas"] = len(alertas)
    del r_alertas["resultado"]
    resultados.append(r_alertas)

    # 4. Indicadores
    r_indicadores = _medir_etapa(
        "reglas_indicadores",
        lambda: GenerarInformeIndicadoresRiesgoUseCase(repo, config).ejecutar(),
    )
    indicadores = r_indicadores["resultado"]
    r_indicadores["indicadores"] = len(indicadores)
    del r_indicadores["resultado"]
    resultados.append(r_indicadores)

    # 5. Exportación CSV alertas
    r_exp_alertas = _medir_etapa(
        "exportacion_csv_alertas",
        lambda: ExportadorCSV().exportar(alertas, str(tmp_dir), "bench_alertas.csv"),
    )
    r_exp_alertas["archivo"] = r_exp_alertas["resultado"]
    del r_exp_alertas["resultado"]
    resultados.append(r_exp_alertas)

    # 6. Exportación CSV indicadores
    r_exp_ind = _medir_etapa(
        "exportacion_csv_indicadores",
        lambda: ExportadorIndicadoresRiesgoCSV().exportar(
            indicadores, str(tmp_dir), "bench_indicadores.csv"
        ),
    )
    r_exp_ind["archivo"] = r_exp_ind["resultado"]
    del r_exp_ind["resultado"]
    resultados.append(r_exp_ind)

    # 7. Exportación HTML
    r_exp_html = _medir_etapa(
        "exportacion_html",
        lambda: ExportadorVisorIndicadoresRiesgoHTML().exportar(
            indicadores, str(tmp_dir), "bench_visor.html", "bench_indicadores.csv"
        ),
    )
    r_exp_html["archivo"] = r_exp_html["resultado"]
    del r_exp_html["resultado"]
    resultados.append(r_exp_html)

    return resultados


def main():
    parser = argparse.ArgumentParser(description="Benchmark de rendimiento AuditPy")
    parser.add_argument("--feed", type=str, help="Ruta a un feed ATOM (.atom)")
    parser.add_argument("--placsp-year", type=int, help="Año PLACSP (usa datos en data/)")
    parser.add_argument("--iterations", type=int, default=1, help="Número de iteraciones")
    parser.add_argument("--output", type=str, default="reports/benchmark.json", help="Archivo de salida")
    args = parser.parse_args()

    if args.feed:
        feed_path = Path(args.feed)
        cifs = {"P2800700C", "A81883316", "P2800060B", "A80453863"}
        year = args.placsp_year or 2025
    elif args.placsp_year:
        # Buscar primer feed disponible
        data_dir = PROJECT_ROOT / "data" / f"placsp_{args.placsp_year}01"
        feeds = list(data_dir.glob("*.atom")) if data_dir.exists() else []
        if not feeds:
            # Buscar en cualquier directorio placsp_*
            for d in sorted((PROJECT_ROOT / "data").glob("placsp_*")):
                feeds = list(d.glob("*.atom"))
                if feeds:
                    break
        if not feeds:
            print("No se encontraron feeds ATOM en data/")
            return 1
        feed_path = feeds[0]
        cifs = {"P2800700C", "A81883316", "P2800060B", "A80453863"}
        year = args.placsp_year
    else:
        # Usar fixture de Fase 0
        feed_path = PROJECT_ROOT / "tests" / "fixtures" / "fase0_muestra_real" / "01_winner_neto_bruto.atom"
        cifs = {"Q2827004I"}
        year = 2025

    if not feed_path.exists():
        print(f"Feed no encontrado: {feed_path}")
        return 1

    tmp_dir = PROJECT_ROOT / "reports" / "benchmark_tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    all_results = []
    for i in range(args.iterations):
        print(f"Iteración {i + 1}/{args.iterations}...")
        resultados = benchmark_feed(feed_path, cifs, year, tmp_dir)
        all_results.append(resultados)

    # Calcular promedios
    etapas = [r["etapa"] for r in all_results[0]]
    promedios = []
    for etapa in etapas:
        tiempos = [r[etapa_idx]["tiempo_s"] for r in all_results for etapa_idx, e in enumerate(r) if e["etapa"] == etapa]
        memorias = [r[etapa_idx]["memoria_pico_mb"] for r in all_results for etapa_idx, e in enumerate(r) if e["etapa"] == etapa]
        promedios.append({
            "etapa": etapa,
            "tiempo_promedio_s": round(sum(tiempos) / len(tiempos), 4),
            "tiempo_min_s": round(min(tiempos), 4),
            "tiempo_max_s": round(max(tiempos), 4),
            "memoria_pico_promedio_mb": round(sum(memorias) / len(memorias), 2),
            "memoria_pico_max_mb": round(max(memorias), 2),
        })

    # Totales
    total_tiempo = sum(p["tiempo_promedio_s"] for p in promedios)
    total_memoria = max(p["memoria_pico_max_mb"] for p in promedios)

    report = {
        "timestamp": datetime.now().isoformat(),
        "feed": str(feed_path),
        "iteraciones": args.iterations,
        "etapas": promedios,
        "total_tiempo_promedio_s": round(total_tiempo, 4),
        "memoria_pico_max_mb": total_memoria,
        "contratos": all_results[0][0].get("contratos", 0),
    }

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    # Imprimir resumen
    print("\n" + "=" * 60)
    print("BENCHMARK DE RENDIMIENTO - AuditPy")
    print("=" * 60)
    print(f"Feed: {feed_path.name}")
    print(f"Iteraciones: {args.iterations}")
    print(f"Tiempo total promedio: {total_tiempo:.4f}s")
    print(f"Memoria pico máxima: {total_memoria:.2f} MB")
    print()
    print(f"{'Etapa':<30} {'Tiempo (s)':<12} {'Memoria pico (MB)':<18}")
    print("-" * 60)
    for p in promedios:
        print(f"{p['etapa']:<30} {p['tiempo_promedio_s']:<12} {p['memoria_pico_max_mb']:<18}")
    print("=" * 60)
    print(f"Reporte guardado en: {output_path}")

    # Limpiar temp
    import shutil
    shutil.rmtree(tmp_dir, ignore_errors=True)

    return 0


if __name__ == "__main__":
    sys.exit(main())
