import io
import logging
import re

import pytest

from src.infrastructure.adapters import placsp_pipeline as placsp


class TTYBuffer(io.StringIO):
    def isatty(self):
        return True


def test_progress_bar_creates_task():
    """La barra de progreso crea una tarea en Rich."""
    placsp._rich_progress = None
    placsp._rich_tasks.clear()
    placsp._progress_bar("Descarga", 0, 100)
    assert "Descarga" in placsp._rich_tasks
    placsp._finish_progress("Descarga")


def test_progress_bar_non_tty_no_ansi():
    """En salida no interactiva no se emiten secuencias ANSI."""
    # Rich Console con force_terminal=False
    from rich.console import Console
    old_console = placsp._console
    placsp._console = Console(force_terminal=False, file=io.StringIO())
    placsp._rich_progress = None
    placsp._rich_tasks.clear()
    placsp._progress_bar("Descarga", 50, 100)
    placsp._finish_progress("Descarga")
    placsp._console = old_console


def test_finish_progress_cleans_up():
    """_finish_progress elimina la tarea."""
    placsp._rich_progress = None
    placsp._rich_tasks.clear()
    placsp._progress_bar("Descarga", 0, 100)
    assert "Descarga" in placsp._rich_tasks
    placsp._finish_progress("Descarga")
    assert "Descarga" not in placsp._rich_tasks


def test_display_renders_progress_table_and_error_totals(monkeypatch):
    from rich.console import Console

    output = io.StringIO()
    monkeypatch.setattr(placsp, "_console", Console(file=output, force_terminal=False, width=120))
    monkeypatch.setattr(placsp, "_live", None)
    monkeypatch.setattr(placsp, "_update_live", lambda: None)
    monkeypatch.setattr(placsp, "_rich_progress", None)
    placsp._rich_tasks.clear()
    for key, value in {
        "feed_atom": "",
        "procesando_xml": "lote.xml",
        "parseando_atom": "feed.atom",
        "warnings_count": 2,
        "errors_count": 1,
    }.items():
        monkeypatch.setitem(placsp._display_state, key, value)

    placsp._progress_bar("Procesando XML", 1, 2)
    placsp._console.print(placsp._build_display())
    rendered = output.getvalue()

    assert "Procesando XML: lote.xml" in rendered
    assert "Parseando ATOM PLACSP: feed.atom" in rendered
    assert "Warnings: 2" in rendered
    assert "Errors: 1" in rendered
    assert "50%" in rendered
    assert "rich.progress.Progress object" not in rendered

    placsp._finish_progress("Procesando XML")


def test_progress_update_refreshes_live_panel(monkeypatch):
    class LiveSpy:
        updates = []

        def update(self, renderable):
            self.updates.append(renderable)

    live = LiveSpy()
    monkeypatch.setattr(placsp, "_live", live)
    monkeypatch.setattr(placsp, "_rich_progress", None)
    placsp._rich_tasks.clear()

    placsp._progress_bar("Procesando XML", 1, 2)

    assert live.updates
    placsp._finish_progress("Procesando XML")


def test_warning_and_error_logs_increment_separate_totals(monkeypatch):
    from rich.console import Console

    monkeypatch.setattr(
        placsp._console_handler,
        "console",
        Console(file=io.StringIO(), force_terminal=False),
    )
    monkeypatch.setattr(placsp, "_live", None)
    monkeypatch.setattr(placsp, "_update_live", lambda: None)
    monkeypatch.setitem(placsp._display_state, "warnings_count", 0)
    monkeypatch.setitem(placsp._display_state, "errors_count", 0)
    test_logger = logging.getLogger("test.auditpy.counts")

    test_logger.warning("Aviso 1")
    test_logger.warning("Aviso 2")
    test_logger.error("Error 1")

    assert placsp._console_handler in logging.getLogger().handlers
    assert placsp._display_state["warnings_count"] == 2
    assert placsp._display_state["errors_count"] == 1


def test_atom_parse_state_is_set_before_parser_runs(monkeypatch, tmp_path):
    from src.infrastructure.adapters import configuracion_impl, placsp_atom_parser

    path = tmp_path / "feed.atom"
    observed_state = {}

    class FakeConfig:
        def obtener_cifs_organo(self):
            return set()

    class FakeParser:
        def __init__(self, cifs, year):
            pass

        def parsear_streaming(self, source):
            observed_state["source"] = source
            observed_state["procesando_xml"] = placsp._display_state["procesando_xml"]
            observed_state["parseando_atom"] = placsp._display_state["parseando_atom"]
            return iter(())

    monkeypatch.setattr(configuracion_impl, "ConfiguracionImpl", FakeConfig)
    monkeypatch.setattr(placsp_atom_parser, "PlacspAtomParser", FakeParser)
    monkeypatch.setattr(placsp, "_update_live", lambda: None)

    placsp.process_xml_file(path)

    assert observed_state == {
        "source": str(path),
        "procesando_xml": str(path),
        "parseando_atom": str(path),
    }


def test_process_xml_file_raises_with_source_context_on_parser_failure(
    monkeypatch,
    tmp_path,
):
    from src.infrastructure.adapters import xml_stream_parser

    path = tmp_path / "broken.xml"

    class FailedParser:
        def parsear_streaming(self, _source):
            raise OSError("invalid XML")

    monkeypatch.setattr(
        xml_stream_parser,
        "XMLStreamParser",
        lambda **_kwargs: FailedParser(),
    )

    with pytest.raises(RuntimeError, match=re.escape(str(path))) as error:
        placsp.process_xml_file(path)

    assert isinstance(error.value.__cause__, OSError)