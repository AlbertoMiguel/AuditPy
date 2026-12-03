#!/usr/bin/env python3
"""Extrae la URL de descarga del dataset 'Plataforma de Contratación del Sector Público'
 desde el catálogo JSON-LD de datos.gob.es.

Busca distribuciones con campos como 'downloadURL', 'contentUrl', 'accessURL' y prioriza
archivos .zip, luego .xml, con preferencia por aquellos que contienen el año objetivo.

Uso: python scripts/extract_placsp_download_url.py [catalog_url] [ano]
"""
import sys
import json
import re
import time
from urllib.request import urlopen
from urllib.error import URLError, HTTPError

CATALOG_DEFAULT = 'https://datos.gob.es/apidata/catalog/dataset.jsonld'
TARGET_KEYWORDS = [
    'plataforma de contrataci', 'placsp', 'plataforma de contratación',
    'plataforma de contratacion del sector publico', 'plattform'  # fallback
]
TARGET_DATASET_ID = 'a12002994'  # known identifier candidate


def fetch(url, timeout=30, retries=3, backoff=1.0):
    last_exc = None
    for i in range(retries):
        try:
            with urlopen(url, timeout=timeout) as resp:
                return resp.read()
        except (HTTPError, URLError) as e:
            last_exc = e
            time.sleep(backoff * (i + 1))
    raise last_exc


def walk_collect(obj, predicate):
    found = []
    if isinstance(obj, dict):
        if predicate(obj):
            found.append(obj)
        for v in obj.values():
            found.extend(walk_collect(v, predicate))
    elif isinstance(obj, list):
        for it in obj:
            found.extend(walk_collect(it, predicate))
    return found


def str_contains_any(s: str, keywords):
    s2 = s.lower()
    for k in keywords:
        if k in s2:
            return True
    return False


def extract_urls_from_distribution(dist: dict):
    urls = []
    if not isinstance(dist, dict):
        return urls
    # common fields
    for key in ('downloadURL', 'contentUrl', 'contentURL', 'url', 'accessURL', 'sameAs', '@id'):
        v = dist.get(key)
        if isinstance(v, str) and v:
            urls.append(v)
    # nested resources
    for k, v in dist.items():
        if isinstance(v, str) and v.lower().endswith(('.zip', '.xml', '.csv', '.jsonld')):
            urls.append(v)
        elif isinstance(v, dict):
            urls.extend(extract_urls_from_distribution(v))
        elif isinstance(v, list):
            for it in v:
                if isinstance(it, str) and it.lower().endswith(('.zip', '.xml', '.csv')):
                    urls.append(it)
                elif isinstance(it, dict):
                    urls.extend(extract_urls_from_distribution(it))
    return urls


def score_candidate(url: str, year: str | None):
    url_low = url.lower()
    score = 0
    if url_low.endswith('.zip'):
        score += 50
    if url_low.endswith('.xml'):
        score += 40
    if url_low.endswith('.csv'):
        score += 30
    if year and year in url_low:
        score += 20
    # prefer https
    if url_low.startswith('https://'):
        score += 5
    return score


def find_placsp_dataset(catalog: dict):
    # Candidate by identifier
    candidates = []
    # Search nodes whose any string value contains keywords or dataset id
    def predicate(node: dict):
        try:
            for v in node.values():
                if isinstance(v, str):
                    if TARGET_DATASET_ID in v.lower():
                        return True
                    if str_contains_any(v, TARGET_KEYWORDS):
                        return True
        except Exception:
            pass
        return False
    nodes = walk_collect(catalog, predicate)
    # remove duplicates
    seen = set()
    for n in nodes:
        ident = id(n)
        if ident not in seen:
            seen.add(ident)
            candidates.append(n)
    return candidates


def main():
    catalog_url = sys.argv[1] if len(sys.argv) > 1 else CATALOG_DEFAULT
    ano = sys.argv[2] if len(sys.argv) > 2 else None
    print(f'Consultando catálogo: {catalog_url}')
    try:
        raw = fetch(catalog_url)
    except Exception as e:
        print(f'Error descargando catálogo: {e}')
        sys.exit(1)
    try:
        catalog = json.loads(raw.decode('utf-8'))
    except Exception as e:
        print(f'Error parseando JSON-LD: {e}')
        sys.exit(1)

    datasets = find_placsp_dataset(catalog)
    if not datasets:
        print('No se encontró un nodo de dataset PLACSP por palabras clave; buscando recursos globales...')
        # fallback: collect any distributions in catalog
        distributions = walk_collect(catalog, lambda n: True)
    else:
        print(f'Encontrados {len(datasets)} nodos candidatos para PLACSP')
        # prioritize first candidate
        distributions = []
        for d in datasets:
            # common keys: distribution, hasPart, distribution
            for key in ('distribution', 'hasPart', 'distribution', 'resource', 'distributionOf'):
                val = d.get(key)
                if val:
                    if isinstance(val, list):
                        distributions.extend(val)
                    else:
                        distributions.append(val)
            # some nodes may have url directly
            for k in d.keys():
                if 'url' in k.lower() and isinstance(d.get(k), str):
                    distributions.append({k: d.get(k)})

    # collect candidates
    candidates = []
    for dist in distributions:
        urls = extract_urls_from_distribution(dist)
        for u in urls:
            candidates.append(u)

    # also search entire catalog for any URLs if none found
    if not candidates:
        all_nodes = walk_collect(catalog, lambda n: True)
        for n in all_nodes:
            urls = extract_urls_from_distribution(n)
            for u in urls:
                candidates.append(u)

    # deduplicate
    unique = []
    for c in candidates:
        if c not in unique:
            unique.append(c)
    candidates = unique

    if not candidates:
        print('No se encontraron URLs de recursos en el catálogo.')
        sys.exit(1)

    # score and pick best
    best = None
    best_score = -1
    for c in candidates:
        s = score_candidate(c, ano)
        if s > best_score:
            best_score = s
            best = c
    print('Candidatos encontrados:')
    for c in candidates[:20]:
        print(' -', c)
    print('\nMejor candidato:', best)
    # salida
    print(best)

if __name__ == '__main__':
    main()
