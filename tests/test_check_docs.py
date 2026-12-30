#!/usr/bin/env python3
"""Prueba `check-docs` contra la fixture y variantes de cabecera y estado.

No sale a Internet: ejecuta el script de la acción sobre copias temporales de
la fixture y fija el contrato de `action.yml`.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ACTION = ROOT / "actions" / "check-docs"
SCRIPT = ACTION / "check_docs.py"
FIXTURE = ROOT / "tests" / "fixtures" / "docs" / "ok"
errors: list[str] = []


def require(condition: bool, message: str) -> None:
    if not condition:
        errors.append(message)


def run(root: Path, *extra: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(root), *extra],
        capture_output=True,
        text=True,
        check=False,
    )


def variant(name: str, mutate, expected: str, *extra: str) -> None:
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp) / "repo"
        shutil.copytree(FIXTURE, root)
        mutate(root)
        result = run(root, *extra)
        require(
            result.returncode == 1,
            f"{name}: se esperaba 1 y llegó {result.returncode}\n{result.stdout}{result.stderr}",
        )
        output = result.stdout + result.stderr
        require(
            expected in output,
            f"{name}: no aparece «{expected}» en la salida\n{output}",
        )


def check_contract() -> None:
    body = (ACTION / "action.yml").read_text(encoding="utf-8")
    for nombre, defecto in (("root", '"."'), ("skip", '""')):
        match = re.search(
            rf"^  {re.escape(nombre)}:\n((?:(?:    .*)?\n)*)", body, re.MULTILINE
        )
        block = match.group(1) if match else ""
        require(bool(block), f"action.yml: falta la entrada {nombre}")
        require(
            f"default: {defecto}" in block,
            f"action.yml: {nombre} debe tener por defecto {defecto}",
        )
    require(
        "check_docs.py" in body and "github.action_path" in body,
        "action.yml: debe ejecutar check_docs.py desde github.action_path",
    )


def check_ok() -> None:
    result = run(FIXTURE)
    require(
        result.returncode == 0,
        f"ok: se esperaba 0 y llegó {result.returncode}\n{result.stdout}{result.stderr}",
    )
    require("OK:" in result.stdout, f"ok: falta el resumen\n{result.stdout}")

    adr = FIXTURE / "docs" / "adr" / "0001-demo.md"
    original = adr.read_text(encoding="utf-8")
    for estado in ("Propuesta", "Aceptada", "Sustituida"):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "repo"
            shutil.copytree(FIXTURE, root)
            (root / "docs" / "adr" / "0001-demo.md").write_text(
                original.replace("Propuesta", estado), encoding="utf-8"
            )
            result = run(root)
            require(
                result.returncode == 0,
                f"ADR {estado}: se esperaba 0 y llegó {result.returncode}\n{result.stderr}",
            )

    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp) / "repo"
        shutil.copytree(FIXTURE, root)
        (root / "docs" / "notas.md").write_text(
            "# Notas\n\n"
            "> **Estado actual:** se revisa aparte.\n\n"
            "```markdown\n"
            "> **Estado:** Terminado (2026-12-30)\n"
            "```\n",
            encoding="utf-8",
        )
        result = run(root)
        require(
            result.returncode == 0,
            f"texto y vallas: se esperaba 0 y llegó {result.returncode}\n{result.stderr}",
        )


def check_variantes() -> None:
    def sin_width(root: Path) -> None:
        readme = root / "README.md"
        readme.write_text(
            readme.read_text(encoding="utf-8").replace(' width="64"', ""),
            encoding="utf-8",
        )

    def sin_img(root: Path) -> None:
        (root / "README.md").write_text("# Demo\n", encoding="utf-8")

    def sin_svg(root: Path) -> None:
        (root / "assets" / "iconos" / "demo.svg").unlink()

    def sin_descripcion(root: Path) -> None:
        (root / "assets" / "iconos" / "README.md").write_text("  \n", encoding="utf-8")

    def guia_con(texto: str):
        def mutate(root: Path) -> None:
            (root / "docs" / "guia.md").write_text(texto, encoding="utf-8")
        return mutate

    variant("sin width", sin_width, 'width="64"')
    variant("sin img", sin_img, "no abre con <img>")
    variant("sin svg", sin_svg, "no existe assets/iconos/demo.svg")
    variant("sin descripción", sin_descripcion, "assets/iconos/README.md está vacío")
    variant(
        "estado fuera de contrato",
        guia_con("# Guía\n\n> **Estado:** Implementado (2026-12-30).\n"),
        "fuera del contrato",
    )
    variant(
        "forma no canónica",
        guia_con(
            "# Guía\n\n**Estado:** Validado (2026-12-30) https://example.invalid/run/1\n"
        ),
        "forma no canónica",
    )
    variant(
        "Validado sin evidencia",
        guia_con("# Guía\n\n> **Estado:** Validado (2026-12-30).\n"),
        "Validado sin evidencia",
    )
    variant(
        "Parcial sin falta",
        guia_con("# Guía\n\n> **Estado:** Parcial (2026-12-30). Todo listo.\n"),
        "Parcial sin falta explícita",
    )
    variant(
        "Diseño sin condición",
        guia_con("# Guía\n\n> **Estado:** Diseño (2026-12-30). Es una idea.\n"),
        "Diseño sin condición",
    )
    variant(
        "Runbook sin ejecución",
        guia_con("# Guía\n\n> **Estado:** Runbook preparado (2026-12-30). Listo.\n"),
        "Runbook sin estado de ejecución",
    )
    variant(
        "estado ilegible",
        guia_con("# Guía\n\n> **Estado:** Terminado (2026-12-30).\n"),
        "estado ilegible",
    )
    variant(
        "prefijo que no es estado",
        guia_con("# Guía\n\n> **Estado:** Parcialmente (2026-12-30).\n"),
        "estado ilegible",
    )
    variant(
        "decisión fuera de ADR",
        guia_con("# Guía\n\n> **Estado:** Aceptada · 2026-12-30\n"),
        "fuera del contrato",
    )

    def plantilla_rota(root: Path) -> None:
        (root / "docs" / "plantilla-rota.md").write_text(
            "# Plantilla\n\n> **Estado:** Terminado (2026-12-30)\n", encoding="utf-8"
        )

    variant("plantilla con estado ilegible", plantilla_rota, "estado ilegible")

    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp) / "repo"
        shutil.copytree(FIXTURE, root)
        (root / "docs" / "rota").mkdir()
        (root / "docs" / "rota" / "otra.md").write_text(
            "# Otra\n\n> **Estado:** Terminado (2026-12-30)\n", encoding="utf-8"
        )
        result = run(root, "--skip", "docs/rota")
        require(
            result.returncode == 0,
            f"skip: se esperaba 0 y llegó {result.returncode}\n{result.stderr}",
        )
        result = run(root)
        require(
            result.returncode == 1,
            f"sin skip: se esperaba 1 y llegó {result.returncode}",
        )


def main() -> int:
    check_contract()
    check_ok()
    check_variantes()
    if errors:
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        print(f"Fallo: {len(errors)} comprobación(es) de check-docs.", file=sys.stderr)
        return 1
    print("OK: check-docs cumple su contrato, la fixture y sus variantes.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
