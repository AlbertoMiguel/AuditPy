"""Adapter para leer datasets desde datos.gob.es (CSV/JSON).

Soporta CSV con columnas mínimas: id,cif,amount,date,object,cpv,tipo
y JSON como lista de objetos con campos equivalentes.
"""

import logging
import csv
import json
from typing import Iterator
from pathlib import Path
from ...application.models.contrato_dto import ContratoDTO
from ...application.ports.xml_parser_port import XMLParserPort
from urllib.request import urlopen
from io import StringIO, BytesIO
from urllib.error import HTTPError
from html.parser import HTMLParser
import re

logger = logging.getLogger(__name__)


class DatosGobParser(XMLParserPort):
    def __init__(self, ruta: str):
        self.ruta = ruta

    def parsear_streaming(self, ruta_archivo: str = None) -> Iterator[ContratoDTO]:
        ruta = ruta_archivo or self.ruta
        logger.info(f"DatosGobParser: parseando {ruta}")
        # Soporta rutas locales y URLs HTTP(S)
        try:
            if str(ruta).startswith('http://') or str(ruta).startswith('https://'):
                try:
                    resp = urlopen(ruta)
                    content_type = resp.headers.get('Content-Type', '')
                    raw = resp.read()
                except HTTPError as he:
                    # Intentar resolver catálogo de datos.gob.es a JSON de metadatos
                    logger.warning(f"Error HTTP inicial accediendo a datos.gob: {he}")
                    posible = self._intentar_resolver_catalogo(ruta)
                    if posible:
                        ruta = posible
                        resp = urlopen(ruta)
                        content_type = resp.headers.get('Content-Type', '')
                        raw = resp.read()
                    else:
                        raise
                text = None
                # Intentar detectar JSON
                if 'application/json' in content_type or raw.strip().startswith(b'{') or raw.strip().startswith(b'['):
                    data = json.loads(raw.decode('utf-8'))
                    items = data if isinstance(data, list) else data.get('results', data)
                    for obj in items:
                        try:
                            cpv_codes = [obj.get('cpv')] if obj.get('cpv') else []
                            importe = float(str(obj.get('amount', '0')).replace(',', '.'))
                            yield ContratoDTO(
                                id=str(obj.get('id', '')),
                                cbc_company_id=obj.get('cif', ''),
                                cbc_total_amount=importe,
                                cbc_issue_date=obj.get('date', ''),
                                cbc_contract_object=obj.get('object', ''),
                                cpv_codes=cpv_codes,
                                tipo_contrato=obj.get('tipo', '')
                            )
                        except Exception as e:
                            logger.debug(f"Error parseando objeto JSON datos.gob: {e}")
                    return
                # Si no es JSON, tratar como CSV/text
                try:
                    text = raw.decode('utf-8')
                except Exception:
                    text = raw.decode('latin-1')
                # Si es HTML, intentar extraer enlace .csv y volver a descargar
                if content_type.startswith('text/html') or text.strip().startswith('<'):
                    enlace_csv = self._buscar_csv_en_html(text, base_url=ruta)
                    if enlace_csv:
                        try:
                            resp2 = urlopen(enlace_csv)
                            raw = resp2.read()
                            try:
                                text = raw.decode('utf-8')
                            except Exception:
                                text = raw.decode('latin-1')
                        except Exception as e:
                            logger.warning(f"No se pudo descargar enlace CSV detectado: {e}")
                reader = csv.DictReader(StringIO(text))
                for row in reader:
                    try:
                        cpv_codes = [row.get('cpv', '').strip()] if row.get('cpv') else []
                        importe = float(row.get('amount', '0').replace(',', '.'))
                        yield ContratoDTO(
                            id=row.get('id') or '',
                            cbc_company_id=row.get('cif') or '',
                            cbc_total_amount=importe,
                            cbc_issue_date=row.get('date') or '',
                            cbc_contract_object=row.get('object') or '',
                            cpv_codes=cpv_codes,
                            tipo_contrato=row.get('tipo') or ''
                        )
                    except Exception as e:
                        logger.debug(f"Error parseando fila datos.gob desde URL: {e}")
                return
            else:
                p = Path(ruta)
                if not p.exists():
                    logger.warning(f"Archivo datos.gob no encontrado: {ruta}")
                    return

                if p.suffix.lower() == '.csv':
                    with p.open('r', encoding='utf-8') as f:
                        reader = csv.DictReader(f)
                        for row in reader:
                            try:
                                cpv_codes = [row.get('cpv', '').strip()] if row.get('cpv') else []
                                importe = float(row.get('amount', '0').replace(',', '.'))
                                yield ContratoDTO(
                                    id=row.get('id') or '',
                                    cbc_company_id=row.get('cif') or '',
                                    cbc_total_amount=importe,
                                    cbc_issue_date=row.get('date') or '',
                                    cbc_contract_object=row.get('object') or '',
                                    cpv_codes=cpv_codes,
                                    tipo_contrato=row.get('tipo') or ''
                                )
                            except Exception as e:
                                logger.debug(f"Error parseando fila datos.gob: {e}")
                elif p.suffix.lower() == '.json':
                    with p.open('r', encoding='utf-8') as f:
                        data = json.load(f)
                        for obj in data:
                            try:
                                cpv_codes = [obj.get('cpv')] if obj.get('cpv') else []
                                importe = float(str(obj.get('amount', '0')).replace(',', '.'))
                                yield ContratoDTO(
                                    id=str(obj.get('id', '')),
                                    cbc_company_id=obj.get('cif', ''),
                                    cbc_total_amount=importe,
                                    cbc_issue_date=obj.get('date', ''),
                                    cbc_contract_object=obj.get('object', ''),
                                    cpv_codes=cpv_codes,
                                    tipo_contrato=obj.get('tipo', '')
                                )
                            except Exception as e:
                                logger.debug(f"Error parseando objeto JSON datos.gob: {e}")
                else:
                    logger.warning(f"Formato no soportado para datos.gob: {p.suffix}")
                    return
        except Exception as e:
            logger.warning(f"Error accediendo a datos.gob: {e}")
            return

    def _intentar_resolver_catalogo(self, ruta: str) -> str | None:
        """Si la ruta apunta al catálogo, intenta consultar la API 'apidata' para obtener recursos descargables."""
        try:
            # Extraer último segmento y limpiar extensiones
            last = ruta.rstrip('/').split('/')[-1]
            last = re.sub(r"\.(csv|jsonld|json)$", '', last)
            api = f"https://datos.gob.es/apidata/catalog/dataset/{last}"
            logger.info(f"DatosGobParser: intentando resolver catálogo via {api}")
            resp = urlopen(api)
            raw = resp.read()
            data = json.loads(raw.decode('utf-8'))
            # Buscar URLs en el JSON
            candidates = []
            def buscar(obj):
                if isinstance(obj, dict):
                    for k, v in obj.items():
                        if isinstance(v, str) and (v.endswith('.csv') or 'download' in k.lower() or v.startswith('http')):
                            candidates.append(v)
                        else:
                            buscar(v)
                elif isinstance(obj, list):
                    for item in obj:
                        buscar(item)
            buscar(data)
            # devolver la primera candidata que apunte a CSV
            for c in candidates:
                if isinstance(c, str) and c.endswith('.csv'):
                    return c
            # fallback: devolver primera URL absoluta encontrada
            for c in candidates:
                if isinstance(c, str) and c.startswith('http'):
                    return c
        except Exception as e:
            logger.debug(f"No se pudo resolver catálogo datos.gob vía apidata: {e}")
        return None

    def _buscar_csv_en_html(self, html_text: str, base_url: str = '') -> str | None:
        """Buscar el primer enlace a fichero .csv en un HTML y devolver URL absoluta si es posible."""
        # Búsqueda simple de hrefs que terminen en .csv
        pattern = re.compile(r'href=["\']([^"\']+\.csv)["\']', re.IGNORECASE)
        m = pattern.search(html_text)
        if m:
            href = m.group(1)
            if href.startswith('http'):
                return href
            # construir URL relativa básica
            if base_url:
                if base_url.endswith('/') and href.startswith('/'):
                    return base_url.rstrip('/') + href
                elif not base_url.endswith('/') and not href.startswith('/'):
                    return base_url + '/' + href
                else:
                    return base_url + href
        return None
