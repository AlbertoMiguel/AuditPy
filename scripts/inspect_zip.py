#!/usr/bin/env python3
"""Inspecciona un ZIP mensual de PLACSP y muestra resumen útil para depuración.

Uso: python scripts/inspect_zip.py YYYYMM

Salida:
- Existencia del ZIP, tamaño
- Lista de entradas (primeras N)
- Número de ficheros .xml
- Conteo de elementos <ContractDocument> por XML (muestra primeros M)
- Búsqueda de CIFs (desde config) dentro de los primeros K XMLs (coincidencias)
"""
import sys
from pathlib import Path
import zipfile
import logging
from lxml import etree

# Añadir ruta proyecto
PROJECT_ROOT = Path(__file__).resolve().parents[1]
import sys as _sys
if str(PROJECT_ROOT) not in _sys.path:
    _sys.path.insert(0, str(PROJECT_ROOT))

from src.infrastructure.adapters.configuracion_impl import ConfiguracionImpl
from src.utils.normalizers import normalize_cif

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger('inspect_zip')

def inspect_zip(yyyymm: str, sample_files: int = 5, max_contracts_check: int = 200):
    zip_path = Path('data') / f'LICITACIONES_{yyyymm}.zip'
    if not zip_path.exists():
        print(f'ZIP no encontrado: {zip_path}')
        return 2

    print(f'ZIP encontrado: {zip_path} ({zip_path.stat().st_size} bytes)')

    with zipfile.ZipFile(zip_path, 'r') as z:
        namelist = z.namelist()
        print(f'Total entradas en ZIP: {len(namelist)}')
        samples = namelist[:sample_files]
        print('Primeras entradas:')
        for s in samples:
            print(' -', s)

        xml_files = [n for n in namelist if n.lower().endswith('.xml')]
        print(f'Ficheros XML encontrados: {len(xml_files)}')

        # cargar CIFs desde config
        config = ConfiguracionImpl('config/config.yaml')
        cifs = config.obtener_cifs_organo()
        cifs_norm = [c.lower() for c in cifs if c]

        # revisar primeros XMLs y contar ContractDocument
        to_check = xml_files[:sample_files]
        for xf in to_check:
            print(f'-- Inspeccionando {xf} --')
            with z.open(xf) as fh:
                try:
                    # parse iterparse counting ContractDocument
                    context = etree.iterparse(fh, events=('end',), recover=True)
                    count = 0
                    matched_cif = []
                    for event, elem in context:
                        tag = elem.tag
                        nombre = tag.split('}')[-1] if '}' in tag else tag
                        if nombre == 'ContractDocument':
                            count += 1
                            # buscar CIFs en texto del elemento (simple)
                            text = etree.tostring(elem, encoding='utf-8', method='text').decode('utf-8').lower()
                            for cif in cifs_norm:
                                if cif in text and cif not in matched_cif:
                                    matched_cif.append(cif)
                            # evitar gasto excesivo
                            if count >= max_contracts_check:
                                break
                        # limpiar
                        elem.clear()
                        while elem.getprevious() is not None:
                            del elem.getparent()[0]
                    try:
                        context.close()
                    except Exception:
                        pass
                    print(f'  ContractDocument count: {count}')
                    if matched_cif:
                        print(f'  CIFs encontrados dentro del XML: {matched_cif}')
                except Exception as e:
                    print(f'  Error parseando {xf}: {e}')

    return 0


def main():
    if len(sys.argv) < 2:
        print('Uso: python scripts/inspect_zip.py YYYYMM')
        sys.exit(1)
    yyyymm = sys.argv[1]
    sys.exit(inspect_zip(yyyymm))


if __name__ == '__main__':
    main()
