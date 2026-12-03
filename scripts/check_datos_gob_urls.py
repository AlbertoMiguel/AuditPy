import yaml
import urllib.request
from urllib.error import HTTPError, URLError

cfg_path = 'config/config.yaml'
with open(cfg_path, 'r', encoding='utf-8') as f:
    cfg = yaml.safe_load(f)

dg = cfg.get('fuentes_externas', {}).get('datos_gob', {})
template = dg.get('ruta_csv_template')
if not template:
    print('No hay plantilla ruta_csv_template en config/config.yaml')
    raise SystemExit(1)

for year in [2024, 2025, 2026]:
    url = template.replace('[ANO]', str(year))
    try:
        req = urllib.request.Request(url, method='HEAD')
        with urllib.request.urlopen(req, timeout=10) as resp:
            print(f'{year}: {url} -> {resp.status}')
    except HTTPError as e:
        print(f'{year}: {url} -> HTTP {e.code}')
    except URLError as e:
        print(f'{year}: {url} -> URL Error {e.reason}')
    except Exception as e:
        print(f'{year}: {url} -> Error {e}')
