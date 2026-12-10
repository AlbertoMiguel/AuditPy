"""Descarga un ZIP de la PLACSP, extrae XMLs, filtra contratos."""

import itertools
import json
import logging
import shutil
import time
import zipfile
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from rich.console import Console, Group
from rich.live import Live
from rich.progress import Progress, SpinnerColumn, BarColumn, TextColumn, TimeElapsedColumn, MofNCompleteColumn
from rich.logging import RichHandler
from rich.panel import Panel
from rich.text import Text

from ...application.ports.configuracion_port import ConfiguracionPort
from ...application.ports.placsp_pipeline_port import PlacspPipelinePort
from ...application.ports.contrato_repository import ContratoRepository
from ...application.ports.xml_parser_port import XMLParserPort
from ..repositories.contrato_memory_repository import ContratoMemoryRepository
from ..repositories.exportador_resumen_placsp import exportar_resumen_ejecucion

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

PROJECT_ROOT = Path(__file__).resolve().parents[3]
_log_file = PROJECT_ROOT / "logs" / "auditpy.log"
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

    if max_retries < 1:
        raise ValueError("max_retries debe ser al menos 1")

    logger.info(f"Descargando {url} -> {dest}")
    last_exception = None
    for attempt in range(1, max_retries + 1):
        try:
            if attempt > 1:
                delay = retry_delay * (backoff_factor ** (attempt - 2))
                logger.info("Reintento %s/%s para %s tras %.1fs", attempt, max_retries, url, delay)
                _time.sleep(delay)
            if dest.exists():
                dest.unlink()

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
            if dest.exists():
                dest.unlink()
            if attempt == max_retries:
                logger.error("Se agotaron los %s intentos para %s", max_retries, url)
                raise
    if last_exception:
        raise last_exception


def extract_zip(zip_path: Path, extract_to: Path):
    extract_to.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, 'r') as zf:
        zf.extractall(extract_to)


def _source_manifest_matches(
    manifest_path: Path,
    signature: dict[str, object],
) -> bool:
    if not manifest_path.is_file():
        return False
    try:
        cached_signature = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("Manifiesto de extracción inválido %s: %s", manifest_path, exc)
        return False
    if not isinstance(cached_signature, dict):
        logger.warning("Manifiesto de extracción inválido %s", manifest_path)
        return False
    return all(
        cached_signature.get(key) == signature[key]
        for key in ("size", "mtime_ns", "zip_sha256")
    )


def _write_source_manifest(
    manifest_path: Path,
    signature: dict[str, object],
) -> None:
    temporary_path = manifest_path.with_name(f"{manifest_path.name}.tmp")
    temporary_path.write_text(
        json.dumps(signature),
        encoding="utf-8",
    )
    temporary_path.replace(manifest_path)


def _prepare_extraction(
    zip_path: Path,
    extract_dir: Path,
    yyyymm: str,
    signature: dict[str, object],
) -> Path:
    manifest_path = extract_dir / ".auditpy_source.json"
    if _source_manifest_matches(manifest_path, signature):
        cached_signature = json.loads(manifest_path.read_text(encoding="utf-8"))
        if cached_signature != signature:
            _write_source_manifest(manifest_path, signature)
        return extract_dir

    if extract_dir.exists() and any(extract_dir.iterdir()):
        extract_dir = (
            PROJECT_ROOT
            / "data"
            / "placsp_cache"
            / f"{yyyymm}_{signature['zip_sha256'][:16]}"
        )
        manifest_path = extract_dir / ".auditpy_source.json"
        if _source_manifest_matches(manifest_path, signature):
            cached_signature = json.loads(manifest_path.read_text(encoding="utf-8"))
            if cached_signature != signature:
                _write_source_manifest(manifest_path, signature)
            return extract_dir

    if extract_dir.exists():
        shutil.rmtree(extract_dir)
    extract_dir.mkdir(parents=True, exist_ok=True)
    extract_zip(zip_path, extract_dir)
    _write_source_manifest(manifest_path, signature)
    return extract_dir


def process_xml_file(
    path: str | Path,
    ano: int | None = None,
    *,
    config: ConfiguracionPort | None = None,
    atom_parser: XMLParserPort | None = None,
) -> ContratoMemoryRepository:
    repo = ContratoMemoryRepository()
    path = Path(path)
    _display_state["procesando_xml"] = str(path)
    _display_state["parseando_atom"] = str(path) if path.suffix.lower() == '.atom' else ""
    _update_live()
    try:
        if path.suffix.lower() == '.atom':
            if atom_parser is None:
                from src.infrastructure.adapters.configuracion_impl import ConfiguracionImpl
                from src.infrastructure.adapters.placsp_atom_parser import PlacspAtomParser

                config = config or ConfiguracionImpl()
                atom_parser = PlacspAtomParser(
                    set(config.obtener_cifs_organo()),
                    ano or 2025,
                )
            parser = atom_parser
            for contrato in parser.parsear_streaming(str(path)):
                repo.guardar(contrato)
        else:
            from src.infrastructure.adapters.xml_stream_parser import XMLStreamParser

            parser = XMLStreamParser(
                encoding=config.obtener_encoding() if config is not None else "utf-8"
            )
            for contrato in parser.parsear_streaming(str(path)):
                repo.guardar(contrato)
    except Exception as e:
        raise RuntimeError(f"No se pudo procesar el archivo PLACSP {path}") from e
    return repo


def merge_repos(repos: Sequence[ContratoRepository]) -> ContratoRepository:
    merged = ContratoMemoryRepository()
    for repo in repos:
        for c in repo.obtener_todos():
            merged.guardar(c)
    return merged


@dataclass
class ResultadoEjecucionAnual:
    repositorio: ContratoRepository
    errores: list[str]
    resumen_path: Path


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
    atom_parser = PlacspAtomParser(set(config.obtener_cifs_organo()), year)
    failed_files: list[str] = []
    failed_months: list[str] = []
    failure_details: list[dict[str, str]] = []
    files_found = 0
    files_processed = 0
    source_manifests: dict[str, dict[str, object]] = {}
    prepared_months: list[int] = []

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
                    failed_month = month_info[m]["yyyymm"]
                    failed_months.append(failed_month)
                    failure_details.append(
                        {"stage": "download", "month": failed_month, "error": str(exc)}
                    )
                    logger.error("Fallo descarga mes %s: %s", failed_month, exc)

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

        try:
            info["extract_dir"] = _prepare_extraction(
                zip_path,
                extract_dir,
                info["yyyymm"],
                signature,
            )
            prepared_months.append(month)
            _progress_bar("Progreso meses", completed, len(months_with_zip))
        except Exception as exc:
            failed_months.append(info["yyyymm"])
            failure_details.append(
                {
                    "stage": "extraction",
                    "month": info["yyyymm"],
                    "path": str(zip_path),
                    "error": str(exc),
                }
            )
            logger.exception("No se pudo preparar el ZIP %s: %s", zip_path, exc)
            _progress_bar("Progreso meses", completed, len(months_with_zip))
            continue

    merged = ContratoMemoryRepository()
    # Count total XML files for progress
    total_xml = 0
    for month in prepared_months:
        extract_dir = month_info[month]["extract_dir"]
        if extract_dir.exists():
            total_xml += len(list(extract_dir.rglob("*.atom"))) + len(list(extract_dir.rglob("*.xml")))
    processed_xml = 0
    files_found = total_xml
    for completed, month in enumerate(prepared_months, 1):
        info = month_info[month]
        extract_dir = info["extract_dir"]
        if not extract_dir.exists():
            continue
        for xml_file in extract_dir.rglob("*.atom"):
            try:
                repo = process_xml_file(
                    xml_file,
                    ano=year,
                    config=config,
                    atom_parser=atom_parser,
                )
                for c in repo.obtener_todos():
                    merged.guardar(c)
                files_processed += 1
            except Exception as e:
                failed_files.append(str(xml_file))
                failure_details.append(
                    {
                        "stage": "parsing",
                        "path": str(xml_file),
                        "error": str(e),
                    }
                )
                logger.error("Error procesando %s: %s", xml_file, e)
            processed_xml += 1
            _progress_bar("Procesando XML", processed_xml, total_xml)
        for xml_file in extract_dir.rglob("*.xml"):
            try:
                repo = process_xml_file(
                    xml_file,
                    ano=year,
                    config=config,
                    atom_parser=atom_parser,
                )
                for c in repo.obtener_todos():
                    merged.guardar(c)
                files_processed += 1
            except Exception as e:
                failed_files.append(str(xml_file))
                failure_details.append(
                    {
                        "stage": "parsing",
                        "path": str(xml_file),
                        "error": str(e),
                    }
                )
                logger.error("Error procesando %s: %s", xml_file, e)
            processed_xml += 1
            _progress_bar("Procesando XML", processed_xml, total_xml)

    summary_path = exportar_resumen_ejecucion(
        year=year,
        config=config,
        config_path=resolved_config_path,
        repo=merged,
        atom_parser=atom_parser,
        files_found=files_found,
        files_processed=files_processed,
        failed_files=failed_files,
        failed_months=failed_months,
        failure_details=failure_details,
        source_manifests=source_manifests,
    )

    _stop_live()
    logger.info("Contratos validos para %s: %s", year, merged.obtener_count())
    return ResultadoEjecucionAnual(
        repositorio=merged,
        errores=failed_files + [f"Mes {m}" for m in failed_months],
        resumen_path=summary_path,
    )


class PlacspPipelineAdapter(PlacspPipelinePort):
    """Adaptador que ejecuta el pipeline PLACSP de infraestructura."""

    def ejecutar(
        self,
        year: int,
        config_path: str,
    ) -> ResultadoEjecucionAnual:
        return run_year(year, config_path)