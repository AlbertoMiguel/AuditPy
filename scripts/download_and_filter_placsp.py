"""Descarga un ZIP de la PLACSP, extrae XMLs, filtra contratos."""

import itertools
import json
import logging
import sys
import time
import zipfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import List, Optional
from xml.etree import ElementTree as ET

from rich.console import Console, Group
from rich.live import Live
from rich.progress import Progress, SpinnerColumn, BarColumn, TextColumn, TimeElapsedColumn, MofNCompleteColumn
from rich.logging import RichHandler
from rich.panel import Panel
from rich.text import Text

_console = Console()
_rich_progress = None
_rich_tasks: dict = {}
_display_state = {
    "feed_atom": "",
    "procesando_xml": "",
    "parseando_atom": "",
    "warnings_count": 0,
    "errors_count": 0,
}
_live: Live | None = None

_log_file = Path(__file__).resolve().parents[1] / "logs" / "auditpy.log"
_log_file.parent.mkdir(parents=True, exist_ok=True)

_file_handler = logging.FileHandler(str(_log_file), encoding="utf-8")
_file_handler.setLevel(logging.DEBUG)
_file_handler.setFormatter(logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s"))

class AuditPyHandler(RichHandler):
    def emit(self, record):
        super().emit(record)
        msg = self.format(record)
        if record.levelno >= logging.WARNING:
            if record.levelno >= logging.ERROR:
                _display_state["errors_count"] += 1
            else:
                _display_state["warnings_count"] += 1
        # Update fixed lines
        if "Feed ATOM procesado" in msg:
            parts = msg.split("Feed ATOM procesado:")
            if len(parts) > 1:
                _display_state["feed_atom"] = parts[1].strip().split(";")[0].strip()
        elif "Procesando XML" in msg:
            parts = msg.split("Procesando XML:")
            if len(parts) > 1:
                _display_state["procesando_xml"] = parts[1].strip()
        elif "Parseando ATOM PLACSP" in msg:
            parts = msg.split("Parseando ATOM PLACSP:")
            if len(parts) > 1:
                _display_state["parseando_atom"] = parts[1].strip()
        _update_live()

_console_handler = AuditPyHandler(console=_console, rich_tracebacks=True, show_path=False)
_console_handler.setLevel(logging.WARNING)

_root_logger = logging.getLogger()
_root_logger.setLevel(logging.DEBUG)
for _existing_handler in tuple(_root_logger.handlers):
    if (
        isinstance(_existing_handler, logging.StreamHandler)
        and not isinstance(_existing_handler, logging.FileHandler)
        and _existing_handler is not _console_handler
    ):
        _root_logger.removeHandler(_existing_handler)
if _file_handler not in _root_logger.handlers:
    _root_logger.addHandler(_file_handler)
if _console_handler not in _root_logger.handlers:
    _root_logger.addHandler(_console_handler)
logger = logging.getLogger("download_and_filter_placsp")

CHUNK_SIZE = 1024 * 64
ATOM_PARSER_VERSION = "5"

_SPINNER = itertools.cycle(["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"])


def _get_progress() -> Progress:
    global _rich_progress
    if _rich_progress is None:
        _rich_progress = Progress(
            SpinnerColumn(),
            TextColumn("[bold blue]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            MofNCompleteColumn(),
            TimeElapsedColumn(),
            console=_console,
            transient=False,
        )
    return _rich_progress


def _progress_bar(desc: str, done: int, total: int, width: int = 40):
    progress = _get_progress()
    if desc not in _rich_tasks:
        task_id = progress.add_task(desc, total=total if total > 0 else None)
        _rich_tasks[desc] = task_id
    task_id = _rich_tasks[desc]
    if total > 0:
        progress.update(task_id, completed=done, total=total)
    else:
        progress.update(task_id, completed=done)
    _update_live()


def _build_display():
    lines = [
        f"Feed ATOM procesado: {_display_state['feed_atom'] or '-'}",
        f"Procesando XML: {_display_state['procesando_xml'] or '-'}",
        f"Parseando ATOM PLACSP: {_display_state['parseando_atom'] or '-'}",
        f"Warnings: {_display_state['warnings_count']}",
        f"Errors: {_display_state['errors_count']}",
    ]
    text = Text("\n".join(lines))
    if _rich_progress is not None and _rich_progress.tasks:
        tasks_table = _rich_progress.make_tasks_table(_rich_progress.tasks)
        return Panel(Group(text, tasks_table), title="AuditPy", border_style="blue")
    return Panel(text, title="AuditPy", border_style="blue")

def _start_live():
    global _live
    if _live is None:
        _live = Live(_build_display(), console=_console, refresh_per_second=4)
        _live.start()

def _update_live():
    if _live is not None:
        _live.update(_build_display())

def _finish_progress(desc: str):
    global _rich_progress
    if _rich_progress is not None and desc in _rich_tasks:
        task_id = _rich_tasks.pop(desc)
        _rich_progress.update(task_id, visible=False)
    if not _rich_tasks and _rich_progress is not None:
        _rich_progress = None
    _update_live()


def _stop_live():
    global _live
    if _live is not None:
        _live.stop()
        _live = None


def _sha256_file(path: Path) -> str:
    import hashlib
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(CHUNK_SIZE), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _es_menor_elegible(contrato) -> bool:
    if not getattr(contrato, "es_contrato_menor", False):
        return False
    if getattr(contrato, "cbc_total_amount", None) is None:
        return False
    try:
        datetime.fromisoformat(str(contrato.cbc_issue_date)[:10])
    except (ValueError, TypeError):
        return False
    return True


def download_file_stream(url: str, dest: Path, timeout: int = 60, progress_desc: str = "",
                        max_retries: int = 3, retry_delay: float = 2.0, backoff_factor: float = 2.0):
    import socket
    import time as _time
    from urllib.request import urlopen, Request

    logger.info(f"Descargando {url} -> {dest}")
    last_exception = None
    for attempt in range(1, max_retries + 1):
        try:
            if attempt > 1:
                delay = retry_delay * (backoff_factor ** (attempt - 2))
                logger.info("Reintento %s/%s para %s tras %.1fs", attempt, max_retries, url, delay)
                _time.sleep(delay)
            if dest.exists():
                try:
                    dest.unlink()
                except Exception:
                    pass

            req = Request(url, headers={'User-Agent': 'AuditPy-Agent/1.0'})
            max_total = timeout * 4
            start = _time.time()
            empty_reads = 0
            max_empty_reads = 5
            with urlopen(req, timeout=timeout) as resp, open(dest, 'wb') as out:
                try:
                    resp.fp._sock.settimeout(timeout)
                except Exception:
                    pass
                total_raw = resp.headers.get('Content-Length')
                total = int(total_raw) if total_raw and total_raw.isdigit() else 0
                downloaded = 0
                if progress_desc:
                    _progress_bar(progress_desc, downloaded, total)
                while True:
                    if _time.time() - start > max_total:
                        raise TimeoutError(f"Descarga supero el tiempo maximo ({max_total}s) para {url}")
                    try:
                        chunk = resp.read(CHUNK_SIZE)
                    except socket.timeout:
                        empty_reads += 1
                        if empty_reads >= max_empty_reads:
                            raise
                        continue
                    if not chunk:
                        empty_reads += 1
                        if empty_reads >= max_empty_reads:
                            logger.warning("Chunks vacios repetidos en %s", url)
                            break
                        continue
                    empty_reads = 0
                    out.write(chunk)
                    downloaded += len(chunk)
                    if progress_desc:
                        _progress_bar(progress_desc, downloaded, total)
            if attempt > 1:
                logger.info("Descarga exitosa en intento %s para %s", attempt, url)
            return
        except Exception as e:
            last_exception = e
            logger.error("Error descargando %s (intento %s/%s): %s", url, attempt, max_retries, e)
            try:
                if dest.exists():
                    dest.unlink()
            except Exception:
                pass
            if attempt == max_retries:
                logger.error("Se agotaron los %s intentos para %s", max_retries, url)
                raise
    if last_exception:
        raise last_exception


def extract_zip(zip_path: Path, extract_to: Path):
    extract_to.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, 'r') as zf:
        zf.extractall(extract_to)


def process_xml_file(path, ano=None):
    from src.infrastructure.repositories.contrato_memory_repository import ContratoMemoryRepository
    repo = ContratoMemoryRepository()
    path = Path(path)
    _display_state["procesando_xml"] = str(path)
    _display_state["parseando_atom"] = str(path) if path.suffix.lower() == '.atom' else ""
    _update_live()
    try:
        if path.suffix.lower() == '.atom':
            from src.infrastructure.adapters.configuracion_impl import ConfiguracionImpl
            config = ConfiguracionImpl()
            cifs = set(config.obtener_cifs_organo())
            from src.infrastructure.adapters.placsp_atom_parser import PlacspAtomParser
            parser = PlacspAtomParser(cifs, ano or 2025)
            for contrato in parser.parsear_streaming(str(path)):
                repo.guardar(contrato)
        else:
            from src.infrastructure.adapters.xml_stream_parser import XMLStreamParser
            parser = XMLStreamParser()
            for contrato in parser.parsear_streaming(str(path)):
                repo.guardar(contrato)
    except Exception as e:
        logger.error("Error procesando %s: %s", path, e)
    return repo


def merge_repos(repos: list) -> any:
    from src.infrastructure.repositories.contrato_memory_repository import ContratoMemoryRepository
    merged = ContratoMemoryRepository()
    for repo in repos:
        for c in repo.obtener_todos():
            merged.guardar(c)
    return merged


def export_auditoria(repo, config, out_name='auditoria_alcorcon_contratos.csv'):
    import csv
    reportes = Path(config.obtener_ruta_reportes() if hasattr(config, 'obtener_ruta_reportes') else './reports')
    reportes.mkdir(parents=True, exist_ok=True)
    ruta = reportes / out_name
    contratos = repo.obtener_todos()
    # Determine columns from first contract
    if contratos:
        first = contratos[0]
        if hasattr(first, '__dict__'):
            columns = list(first.__dict__.keys())
        else:
            columns = list(first.keys()) if hasattr(first, 'keys') else []
    else:
        columns = []
    with open(ruta, 'w', newline='', encoding='utf-8-sig') as f:
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction='ignore')
        writer.writeheader()
        for c in contratos:
            if hasattr(c, '__dict__'):
                writer.writerow(c.__dict__)
            else:
                writer.writerow(c)
    logger.info("Contratos exportados a: %s", ruta)
    return ruta


def _exportar_resumen_ejecucion(year, config, config_path, **kwargs):
    import json
    from pathlib import Path
    reportes = Path(config.obtener_ruta_reportes() if hasattr(config, 'obtener_ruta_reportes') else './reports')
    reportes.mkdir(parents=True, exist_ok=True)
    summary_path = reportes / f"resumen_{year}.json"
    summary = {"year": year, "config": str(config_path)}

    atom_parser = kwargs.get("atom_parser")
    repo = kwargs.get("repo")

    stats = getattr(atom_parser, "estadisticas", {}) or {}
    entries_without = stats.get("entradas_codigo_procedimiento_no_informado", 0)
    entries_unrecognized = stats.get("entradas_codigo_procedimiento_no_reconocido", 0)

    retained_without = 0
    retained_unrecognized = 0
    if repo is not None:
        for c in repo.obtener_todos():
            code = getattr(c, "codigo_procedimiento", "")
            status = getattr(c, "estado_codigo_procedimiento", "")
            if not code:
                retained_without += 1
            elif status == "no_reconocido":
                retained_unrecognized += 1

    procedure_code_counts = {
        "entries_without_code": entries_without,
        "entries_with_unrecognized_code": entries_unrecognized,
        "retained_records_without_code": retained_without,
        "retained_records_with_unrecognized_code": retained_unrecognized,
    }

    records_retained = repo.obtener_count() if repo is not None and hasattr(repo, "obtener_count") else (len(repo.obtener_todos()) if repo is not None else 0)

    minor_eligible = 0
    if repo is not None:
        for c in repo.obtener_todos():
            if getattr(c, "es_contrato_menor", False):
                minor_eligible += 1

    warnings = kwargs.get("warnings", [])
    if not warnings:
        if minor_eligible == 0:
            warnings = ["No se encontraron contratos menores elegibles"]
        elif records_retained == 0:
            warnings = ["No se encontraron contratos elegibles"]

    summary["procedure_code_counts"] = procedure_code_counts
    summary["records_retained"] = records_retained
    summary["minor_contracts_eligible"] = minor_eligible
    summary["warnings"] = warnings

    for k, v in kwargs.items():
        if k not in ("repo", "atom_parser", "warnings") and not hasattr(v, "obtener_todos"):
            try:
                json.dumps(v)
                summary[k] = v
            except (TypeError, ValueError):
                pass

    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    logger.info("Resumen de ejecucion guardado en %s", summary_path)
    return summary_path


@dataclass
class ResultadoEjecucionAnual:
    repositorio: any
    errores: list
    resumen_path: any


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def run_year(year: int, config_path: str = 'config/config.yaml') -> ResultadoEjecucionAnual:

    from src.infrastructure.adapters.configuracion_impl import ConfiguracionImpl
    _start_live()
    today = time.localtime()
    last_month = max(1, today.tm_mon - 1) if year == today.tm_year else 12
    config = ConfiguracionImpl(config_path)
    resolved_config_path = Path(config_path)
    if not resolved_config_path.is_absolute():
        resolved_config_path = PROJECT_ROOT / resolved_config_path

    from src.infrastructure.adapters.placsp_atom_parser import PlacspAtomParser
    from src.infrastructure.adapters.xml_stream_parser import XMLStreamParser
    atom_parser = PlacspAtomParser(set(config.obtener_cifs_organo()), year)
    collected_repos = []
    failed_files: list = []
    failed_months: list = []
    files_found = 0
    files_processed = 0
    source_manifests: dict = {}

    month_info = {}
    for month in range(1, last_month + 1):
        yyyymm = f"{year}{month:02d}"
        month_info[month] = {
            "yyyymm": yyyymm,
            "zip_url": f"https://contrataciondelsectorpublico.gob.es/sindicacion/sindicacion_643/licitacionesPerfilesContratanteCompleto3_{yyyymm}.zip",
            "zip_dest": PROJECT_ROOT / "data" / f"LICITACIONES_{yyyymm}.zip",
            "extract_dir": PROJECT_ROOT / "data" / f"placsp_{yyyymm}",
        }

    to_download = [m for m, info in month_info.items()
                   if not info["zip_dest"].exists() or info["zip_dest"].stat().st_size == 0]

    max_retries = getattr(config, "obtener_max_reintentos", lambda: 3)()
    retry_delay = getattr(config, "obtener_retry_delay", lambda: 2.0)()
    backoff_factor = getattr(config, "obtener_backoff_factor", lambda: 2.0)()
    timeout = getattr(config, "obtener_timeout_descarga", lambda: 60)()
    modo_incremental = getattr(config, "obtener_modo_incremental", lambda: True)()

    if to_download:
        max_workers = min(6, len(to_download))
        logger.info("Descargando %s meses; concurrencia=%s", len(to_download), max_workers)
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {
                executor.submit(download_file_stream, month_info[m]["zip_url"], month_info[m]["zip_dest"],
                                timeout=timeout, progress_desc=f"Descarga {month_info[m]['yyyymm']}",
                                max_retries=max_retries, retry_delay=retry_delay, backoff_factor=backoff_factor): m
                for m in to_download
            }
            for future in concurrent.futures.as_completed(futures):
                m = futures[future]
                try:
                    future.result()
                except Exception as exc:
                    failed_months.append(month_info[m]["yyyymm"])
                    logger.error("Fallo descarga mes %s: %s", month_info[m]["yyyymm"], exc)

    months_with_zip = [m for m, info in month_info.items()
                       if info["zip_dest"].exists() and info["zip_dest"].stat().st_size > 0]

    for completed, month in enumerate(months_with_zip, 1):
        info = month_info[month]
        zip_path = info["zip_dest"]
        extract_dir = info["extract_dir"]
        zip_stat = zip_path.stat()
        signature = {
            "size": zip_stat.st_size,
            "mtime_ns": zip_stat.st_mtime_ns,
            "zip_sha256": _sha256_file(zip_path),
            "parser_version": ATOM_PARSER_VERSION,
        }
        source_manifests[info["yyyymm"]] = signature
        manifest_path = extract_dir / ".auditpy_source.json"

        try:
            cached_inputs = extract_dir.exists() and any(
                child.suffix.lower() in {".atom", ".xml"}
                for child in extract_dir.rglob("*") if child.is_file()
            )
            cache_matches = False
            if cached_inputs and manifest_path.exists():
                cached_signature = json.loads(manifest_path.read_text(encoding="utf-8"))
                cache_matches = all(cached_signature.get(k) == signature[k] for k in ("size", "mtime_ns", "zip_sha256"))
                if cache_matches and cached_signature != signature:
                    manifest_path.write_text(json.dumps(signature), encoding="utf-8")
            elif cached_inputs and extract_dir.stat().st_mtime_ns >= zip_stat.st_mtime_ns:
                logger.warning("Reutilizando extraccion heredada sin manifiesto: %s", extract_dir)
                manifest_path.write_text(json.dumps(signature), encoding="utf-8")
                cache_matches = True

            if False and modo_incremental and cache_matches and cached_inputs:
                logger.info("Modo incremental: omitiendo %s (ZIP sin cambios)", info["yyyymm"])
                _progress_bar("Progreso meses", completed, len(months_with_zip))
                continue

            if not cache_matches:
                if extract_dir.exists() and cached_inputs:
                    extract_dir = PROJECT_ROOT / "data" / "placsp_cache" / f"{info['yyyymm']}_{signature['zip_sha256'][:16]}_parser{ATOM_PARSER_VERSION}"
                    manifest_path = extract_dir / ".auditpy_source.json"
                if manifest_path.exists():
                    cached_signature = json.loads(manifest_path.read_text(encoding="utf-8"))
                    if cached_signature != signature:
                        raise RuntimeError(f"Manifiesto de cache no coincide: {manifest_path}")
                else:
                    extract_dir.mkdir(parents=True, exist_ok=True)
                    extract_zip(zip_path, extract_dir)
                    manifest_path.write_text(json.dumps(signature), encoding="utf-8")

            _progress_bar("Progreso meses", completed, len(months_with_zip))
        except Exception as exc:
            failed_months.append(info["yyyymm"])
            logger.exception("No se pudo preparar el ZIP %s: %s", zip_path, exc)
            _progress_bar("Progreso meses", completed, len(months_with_zip))
            continue

    from src.infrastructure.repositories.contrato_memory_repository import ContratoMemoryRepository
    merged = ContratoMemoryRepository()
    # Count total XML files for progress
    total_xml = 0
    for month in months_with_zip:
        extract_dir = month_info[month]["extract_dir"]
        if extract_dir.exists():
            total_xml += len(list(extract_dir.rglob("*.atom"))) + len(list(extract_dir.rglob("*.xml")))
    processed_xml = 0
    for completed, month in enumerate(months_with_zip, 1):
        info = month_info[month]
        extract_dir = info["extract_dir"]
        if not extract_dir.exists():
            continue
        for xml_file in extract_dir.rglob("*.atom"):
            try:
                repo = process_xml_file(xml_file, ano=year)
                for c in repo.obtener_todos():
                    merged.guardar(c)
                files_processed += 1
            except Exception as e:
                failed_files.append(str(xml_file))
                logger.error("Error procesando %s: %s", xml_file, e)
            processed_xml += 1
            _progress_bar("Procesando XML", processed_xml, total_xml)
        for xml_file in extract_dir.rglob("*.xml"):
            try:
                repo = process_xml_file(xml_file, ano=year)
                for c in repo.obtener_todos():
                    merged.guardar(c)
                files_processed += 1
            except Exception as e:
                failed_files.append(str(xml_file))
                logger.error("Error procesando %s: %s", xml_file, e)
            processed_xml += 1
            _progress_bar("Procesando XML", processed_xml, total_xml)

    summary_path = _exportar_resumen_ejecucion(
        year=year,
        config=config,
        config_path=resolved_config_path,
        repo=merged,
        atom_parser=atom_parser,
        files_found=files_found,
        files_processed=files_processed,
        failed_files=failed_files,
        failed_months=failed_months,
        source_manifests=source_manifests,
    )

    _stop_live()
    logger.info("Contratos validos para %s: %s", year, merged.obtener_count())
    return ResultadoEjecucionAnual(
        repositorio=merged,
        errores=failed_files + [f"Mes {m}" for m in failed_months],
        resumen_path=summary_path,
    )


def main():
    pass


if __name__ == "__main__":
    main()