#!/usr/bin/env python3
"""Descarga el catálogo JSON-LD de datos.gob.es, busca el dataset a12002994,
extrae el recurso CSV (preferentemente con el año indicado), lo descarga a ./data/
 y actualiza config/config.yaml para usar la copia local.

Uso: python scripts/fetch_and_use_datos_gob_catalog.py [catalog_url] [ano]
Si no se proporcionan argumentos, usa valores por defecto.
"""
import sys
import json
import yaml
import urllib.request
from urllib.error import HTTPError, URLError
from pathlib import Path

CATALOG_DEFAULT = 'https://datos.gob.es/apidata/catalog/dataset.jsonld'
DATA_DIR = Path('data')
CONFIG_PATH = Path('config/config.yaml')
TARGET_DATASET_ID = 'a12002994'


def recursive_collect_csvs(obj, found=None):
    if found is None:
        found = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, str) and v.lower().endswith('.csv'):
                found.append(v)
            else:
                recursive_collect_csvs(v, found)
    elif isinstance(obj, list):
        for it in obj:
            recursive_collect_csvs(it, found)
    return found


def find_dataset_nodes(obj, predicate):
    results = []
    if isinstance(obj, dict):
        try:
            if any(predicate(str(v)) for v in obj.values() if not isinstance(v, (dict, list))):
                results.append(obj)
        except Exception:
            pass
        for v in obj.values():
            results.extend(find_dataset_nodes(v, predicate))
    elif isinstance(obj, list):
        for it in obj:
            results.extend(find_dataset_nodes(it, predicate))
    return results


def main():
    catalog_url = sys.argv[1] if len(sys.argv) > 1 else CATALOG_DEFAULT
    ano = sys.argv[2] if len(sys.argv) > 2 else None
    if not ano:
        # intentar leer config para ano por defecto
        try:
            cfg = yaml.safe_load(CONFIG_PATH.read_text(encoding='utf-8'))
            ano = str(cfg.get('fuentes_externas', {}).get('datos_gob', {}).get('ano', 2025))
        except Exception:
            ano = '2025'
    print(f"Usando catálogo: {catalog_url} (ano {ano})")

    try:
        with urllib.request.urlopen(catalog_url, timeout=30) as resp:
            raw = resp.read()
    except Exception as e:
        print(f"Error descargando catálogo: {e}")
        sys.exit(1)

    try:
        catalog = json.loads(raw.decode('utf-8'))
    except Exception as e:
        print(f"Error parseando JSON-LD del catálogo: {e}")
        sys.exit(1)

    # Buscar nodos que mencionen TARGET_DATASET_ID
    nodes = find_dataset_nodes(catalog, lambda s: TARGET_DATASET_ID in s.lower())
    print(f"Nodos encontrados que contienen '{TARGET_DATASET_ID}': {len(nodes)}")

    candidates = []
    for n in nodes:
        candidates.extend(recursive_collect_csvs(n, []))

    # Si no encontramos en los nodos específicos, buscar en todo el catálogo
    if not candidates:
        print("No se encontraron CSVs asociados al dataset por id; buscando en todo el catálogo...")
        candidates = recursive_collect_csvs(catalog, [])

    # Filtrar y priorizar por año
    chosen = None
    if candidates:
        for c in candidates:
            if ano and str(ano) in c:
                chosen = c
                break
        if not chosen:
            chosen = candidates[0]

    if not chosen:
        print("No se encontró ningún recurso CSV en el catálogo.")
        sys.exit(1)

    print(f"Recurso CSV elegido: {chosen}")
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    local_path = DATA_DIR / f"datos_gob_{TARGET_DATASET_ID}_{ano}.csv"
    try:
        with urllib.request.urlopen(chosen, timeout=60) as resp, open(local_path, 'wb') as out:
            out.write(resp.read())
        print(f"CSV descargado a: {local_path}")
    except Exception as e:
        print(f"Error descargando CSV elegido: {e}")
        sys.exit(1)

    # Actualizar config/config.yaml: establecer fuentes_externas.datos_gob.ruta = local_path
    try:
        cfg = yaml.safe_load(CONFIG_PATH.read_text(encoding='utf-8'))
        if 'fuentes_externas' not in cfg:
            cfg['fuentes_externas'] = {}
        if 'datos_gob' not in cfg['fuentes_externas']:
            cfg['fuentes_externas']['datos_gob'] = {}
        cfg['fuentes_externas']['datos_gob']['ruta'] = str(local_path)
        CONFIG_PATH.write_text(yaml.safe_dump(cfg, sort_keys=False, allow_unicode=True), encoding='utf-8')
        print(f"config/config.yaml actualizado para usar {local_path}")
    except Exception as e:
        print(f"Error actualizando config/config.yaml: {e}")
        sys.exit(1)

    # Ejecutar pipeline principal
    print("Ejecutando pipeline principal con el CSV descargado...")
    import subprocess
    r = subprocess.run([sys.executable, '-m', 'src.main'])
    sys.exit(r.returncode)

if __name__ == '__main__':
    main()
