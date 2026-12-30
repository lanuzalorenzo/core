#!/usr/bin/env python3
"""Comprueba la cabecera de marca y los estados declarados en la documentación.

Dos controles sobre un repositorio:

- el README abre con su SVG a 64 px en `assets/iconos/` y describe el icono en
  `assets/iconos/README.md`;
- cada cabecera de estado usa la forma única
  `> **Estado:** <estado> (AAAA-MM-DD).`, declara uno de los cinco estados
  editoriales con su evidencia o condición, o uno de los estados de decisión
  de un ADR (`Propuesta`, `Aceptada`, `Sustituida`), que no son madurez.

No usa red y no modifica nada.

Uso:
    python3 check_docs.py <directorio> [--skip <directorio>]...
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ESTADOS = ("Validado", "Parcial", "Runbook preparado", "Diseño", "Pendiente")
ESTADOS_DECISION = ("Propuesta", "Aceptada", "Sustituida")
ESTADOS_FUERA = ("Implementado",)

RE_SRC = re.compile(r'src="(assets/iconos/[^"]+\.svg)"')
RE_ESTADO = re.compile(
    r"^\s*(?:>\s*)?\*\*Estado(?:\s*\([^)]*\))?\s*[.:]?\s*\*\*\s*(.*)$", re.IGNORECASE
)
RE_ESTADO_CANONICO = re.compile(
    r"^\s*> \*\*(Estado:\*\*|Estado \([^)]*\)\.\*\*)", re.IGNORECASE
)
RE_ESTADO_BOLDO = re.compile(
    r"^\s*(?:>\s*)?\*\*Estado(?:\s*\([^)]*\))?\s*:\s*(.*?)\*\*\s*$", re.IGNORECASE
)
RE_CERCA = re.compile(r"^\s*(?:>\s*)?(`{3,}|~{3,})")
RE_FECHA = re.compile(r"\b20\d{2}-\d{2}-\d{2}\b")
RE_EVIDENCIA = re.compile(r"\]\([^)]+\)|https?://\S+|\brun \d+", re.IGNORECASE)
RE_FALTA = re.compile(
    r"\b(falta|faltan|pendiente|pendientes|sin\s|no se ha|no hay|"
    r"queda por|queda pendiente|no ejecutad)\b",
    re.IGNORECASE,
)
RE_VALIDAR = re.compile(
    r"\b(validar|validaría|validación|requiere|requieren|bloque|bloqueado|"
    r"despliegue|licencia|presupuesto|autorización|tenant)\b",
    re.IGNORECASE,
)
RE_RUNBOOK = re.compile(r"no ejecutad|sin ejecutar|pendiente", re.IGNORECASE)

IGNORAR_DIRS = {
    ".git", "node_modules", ".venv", "venv", "dist", "build", ".next",
    "vendor", "site-packages", "__pycache__", ".cache", "target", "_site",
}


def revisar_cabecera(raiz: Path, hallazgos: list[str]) -> None:
    readme = raiz / "README.md"
    if not readme.is_file():
        hallazgos.append("README.md: falta README.md")
        return

    primera = next(
        (
            linea.strip()
            for linea in readme.read_text(encoding="utf-8", errors="replace").splitlines()
            if linea.strip()
        ),
        "",
    )
    if not primera.startswith("<img"):
        hallazgos.append("README.md: el README no abre con <img>")
        return

    if 'width="64"' not in primera:
        hallazgos.append('README.md: la cabecera no fija width="64"')
    coincidencia = RE_SRC.search(primera)
    if not coincidencia:
        hallazgos.append("README.md: la cabecera no apunta a assets/iconos/<nombre>.svg")
    elif not (raiz / coincidencia.group(1)).is_file():
        hallazgos.append(f"README.md: no existe {coincidencia.group(1)}")

    descripcion = raiz / "assets" / "iconos" / "README.md"
    if not descripcion.is_file():
        hallazgos.append("README.md: falta assets/iconos/README.md")
    elif not descripcion.read_text(encoding="utf-8", errors="replace").strip():
        hallazgos.append("README.md: assets/iconos/README.md está vacío")


def estado_de(linea: str) -> str | None:
    """Devuelve el estado que abre la línea, no una mención posterior."""
    texto = linea.strip().lstrip("*").strip()
    for estado in (*ESTADOS, *ESTADOS_DECISION, *ESTADOS_FUERA):
        if re.match(rf"{re.escape(estado)}(?!\w)", texto, re.IGNORECASE):
            return estado
    return None


def es_adr(relativa: Path) -> bool:
    return "adr" in relativa.parent.parts or bool(re.match(r"^\d{4}-", relativa.name))


def estado_en_linea(linea: str) -> tuple[str | None, bool]:
    coincidencia = RE_ESTADO.match(linea)
    if coincidencia:
        return estado_de(coincidencia.group(1)), True
    bol = RE_ESTADO_BOLDO.match(linea)
    if bol:
        return estado_de(bol.group(1)), True
    return None, False


def bloque_de(lineas: list[str], indice: int) -> str:
    bloque = [lineas[indice]]
    for linea in lineas[indice + 1:indice + 9]:
        if not linea.strip():
            break
        bloque.append(linea)
    return "\n".join(bloque)


def revisar_documento(raiz: Path, ruta: Path) -> list[str]:
    hallazgos: list[str] = []
    try:
        texto = ruta.read_text(encoding="utf-8", errors="replace")
    except OSError as error:
        return [f"{ruta.relative_to(raiz)}:0 [no se pudo leer] {error}"]
    lineas = texto.splitlines()
    relativa_path = ruta.relative_to(raiz)
    relativa = relativa_path.as_posix()
    cerca: str | None = None
    for indice, linea in enumerate(lineas):
        marca = RE_CERCA.match(linea)
        if marca:
            valla = marca.group(1)
            if cerca is None:
                cerca = valla
            elif valla[0] == cerca[0] and len(valla) >= len(cerca):
                cerca = None
            continue
        if cerca is not None:
            continue

        estado, es_cabecera = estado_en_linea(linea)
        if not es_cabecera:
            continue

        def anotar(motivo: str, detalle: str, linea: int = indice + 1) -> None:
            hallazgos.append(f"{relativa}:{linea} [{motivo}] {detalle}")

        if estado is None:
            anotar(
                "estado ilegible",
                "usa `> **Estado:** <estado> (AAAA-MM-DD).` o cambia la etiqueta si no declara estado",
            )
            continue
        if estado in ESTADOS_DECISION:
            if es_adr(relativa_path):
                continue
            anotar(
                "estado fuera del contrato",
                "los estados de decisión (Propuesta, Aceptada, Sustituida) son solo para ADR",
            )
            continue
        if not RE_ESTADO_CANONICO.match(linea):
            anotar(
                "estado en forma no canónica",
                "usa `> **Estado:** <estado> (AAAA-MM-DD).`",
            )
        if estado in ESTADOS_FUERA:
            anotar(
                "estado fuera del contrato",
                "usa Validado, Parcial, Runbook preparado, Diseño o Pendiente; "
                "en ADR, Propuesta, Aceptada o Sustituida",
            )
        else:
            bloque = bloque_de(lineas, indice)
            cabecera = "\n".join(lineas[:min(len(lineas), indice + 25)])
            if not RE_FECHA.search(bloque) and not RE_FECHA.search(cabecera):
                anotar(f"{estado} sin fecha", "la cabecera no lleva YYYY-MM-DD")
            if estado == "Validado" and not RE_EVIDENCIA.search(cabecera):
                anotar("Validado sin evidencia", "la cabecera no enlaza evidencia ni cita un run")
            if estado == "Parcial" and not RE_FALTA.search(texto):
                anotar("Parcial sin falta explícita", "no dice qué falta para pasar a Validado")
            if estado in ("Diseño", "Pendiente") and not RE_VALIDAR.search(texto):
                anotar(
                    f"{estado} sin condición",
                    "no dice qué lo validaría ni qué lo bloquea",
                )
            if estado == "Runbook preparado" and not RE_RUNBOOK.search(texto):
                anotar(
                    "Runbook sin estado de ejecución",
                    "no declara que no se ha ejecutado",
                )
    return hallazgos


def omitida(ruta: Path, raiz: Path, omitir: list[str]) -> bool:
    relativa = ruta.relative_to(raiz).as_posix()
    partes = relativa.split("/")[:-1]
    if any(parte in IGNORAR_DIRS or parte.startswith(".") for parte in partes):
        return True
    return any(relativa == prefijo or relativa.startswith(prefijo + "/") for prefijo in omitir)


def documentos(raiz: Path, omitir: list[str]):
    for ruta in sorted(raiz.rglob("*.md")):
        if not ruta.is_file() or omitida(ruta, raiz, omitir):
            continue
        relativa = ruta.relative_to(raiz)
        if any(parte in ("plantillas", "templates") for parte in relativa.parts[:-1]):
            continue
        yield ruta


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Comprueba la cabecera de marca y los estados de la documentación."
    )
    parser.add_argument("root", help="directorio del repositorio")
    parser.add_argument(
        "--skip",
        action="append",
        default=[],
        metavar="DIR",
        help="directorio a omitir, relativo a la raíz; se puede repetir",
    )
    args = parser.parse_args()

    raiz = Path(args.root).resolve()
    if not raiz.is_dir():
        print(f"No es un directorio: {raiz}", file=sys.stderr)
        return 2
    omitir = [item.strip("/") for item in args.skip if item.strip("/")]

    hallazgos: list[str] = []
    revisar_cabecera(raiz, hallazgos)
    revisados = 0
    for ruta in documentos(raiz, omitir):
        revisados += 1
        hallazgos.extend(revisar_documento(raiz, ruta))

    if hallazgos:
        for hallazgo in hallazgos:
            print(hallazgo, file=sys.stderr)
        print(
            f"Fallo: {len(hallazgos)} hallazgo(s) en la cabecera o en los estados "
            f"de {revisados} documento(s).",
            file=sys.stderr,
        )
        return 1

    print(
        f"OK: cabecera de README y estados de {revisados} documento(s) conformes."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
