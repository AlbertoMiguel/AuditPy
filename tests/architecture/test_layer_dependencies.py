"""Comprueba la dirección permitida de dependencias entre capas."""

import ast
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SRC_ROOT = PROJECT_ROOT / "src"


def _module_name(path: Path) -> str:
    parts = path.relative_to(PROJECT_ROOT).with_suffix("").parts
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def _imported_modules(node: ast.Import | ast.ImportFrom, package_name: str) -> set[str]:
    if isinstance(node, ast.Import):
        return {alias.name for alias in node.names}

    if node.level:
        package_parts = package_name.split(".")
        base_parts = package_parts[: len(package_parts) - node.level + 1]
        if node.module:
            base_parts.extend(node.module.split("."))
        base = ".".join(base_parts)
    else:
        base = node.module or ""

    imported = {base} if base else set()
    for alias in node.names:
        imported.add(f"{base}.{alias.name}" if base else alias.name)
    return imported


def _is_or_is_within(module_name: str, package: str) -> bool:
    return module_name == package or module_name.startswith(f"{package}.")


def _violates_layer_rule(source_module: str, imported_module: str) -> bool:
    forbidden_scripts = _is_or_is_within(imported_module, "scripts") or _is_or_is_within(
        imported_module, "src.scripts"
    )

    if _is_or_is_within(source_module, "src.domain"):
        return forbidden_scripts or any(
            _is_or_is_within(imported_module, package)
            for package in (
                "src.application",
                "src.infrastructure",
                "src.main",
            )
        )

    if _is_or_is_within(source_module, "src.application"):
        return forbidden_scripts or any(
            _is_or_is_within(imported_module, package)
            for package in ("src.infrastructure", "src.main")
        )

    if _is_or_is_within(source_module, "src.infrastructure"):
        if forbidden_scripts or _is_or_is_within(imported_module, "src.main"):
            return True
        if _is_or_is_within(imported_module, "src.application"):
            return not any(
                _is_or_is_within(imported_module, package)
                for package in ("src.application.ports", "src.application.models")
            )

    if _is_or_is_within(source_module, "src.utils"):
        return forbidden_scripts or any(
            _is_or_is_within(imported_module, package)
            for package in (
                "src.application",
                "src.infrastructure",
                "src.main",
            )
        )

    if source_module == "src.main":
        return forbidden_scripts

    return False


def test_relative_imports_are_resolved_to_absolute_module_names():
    node = ast.parse("from ...application.models.alerta import Alerta").body[0]

    assert isinstance(node, ast.ImportFrom)
    assert "src.application.models.alerta" in _imported_modules(
        node, "src.infrastructure.repositories"
    )


def test_layer_policy_rejects_outward_dependencies():
    forbidden = (
        ("src.domain.entities.contrato", "src.application.usecases.generar_alertas"),
        (
            "src.application.usecases.analizar_xml",
            "src.infrastructure.adapters.xml_parser",
        ),
        (
            "src.infrastructure.repositories.exportador_csv",
            "src.application.usecases.alertas",
        ),
        (
            "src.infrastructure.adapters.placsp_pipeline",
            "scripts.download_and_filter_placsp",
        ),
        ("src.main", "scripts.download_and_filter_placsp"),
    )
    allowed = (
        (
            "src.infrastructure.repositories.exportador_csv",
            "src.application.ports.contrato_repository",
        ),
        (
            "src.infrastructure.repositories.exportador_csv",
            "src.application.models.alerta",
        ),
        ("src.application.usecases.analizar_xml", "src.domain.entities.contrato"),
    )

    assert all(_violates_layer_rule(source, imported) for source, imported in forbidden)
    assert not any(_violates_layer_rule(source, imported) for source, imported in allowed)


def test_source_imports_follow_hexagonal_dependency_direction():
    violations = []
    for path in sorted(SRC_ROOT.rglob("*.py")):
        module_name = _module_name(path)
        package_name = (
            module_name if path.name == "__init__.py" else module_name.rpartition(".")[0]
        )
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                for imported_module in _imported_modules(node, package_name):
                    if _violates_layer_rule(module_name, imported_module):
                        violations.append(
                            f"{path.relative_to(PROJECT_ROOT)} imports {imported_module}"
                        )

    assert not violations, "Invalid layer dependencies:\n" + "\n".join(violations)
