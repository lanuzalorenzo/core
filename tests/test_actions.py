#!/usr/bin/env python3
"""Comprueba el contrato de las acciones `sast` y `scan` sin dependencias externas.

No sustituye a ejecutarlas en un consumidor: fija las entradas, los umbrales y
las versiones fijadas para que un cambio accidental no relaje el escaneo.
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
errors = []


def read(action):
    return (ROOT / "actions" / action / "action.yml").read_text(encoding="utf-8")


def read_script(action, nombre):
    return (ROOT / "actions" / action / nombre).read_text(encoding="utf-8")


def input_block(body, name):
    match = re.search(
        rf"^  {re.escape(name)}:\n((?:(?:    .*)?\n)*)", body, re.MULTILINE
    )
    return match.group(1) if match else ""


def input_default(body, name):
    match = re.search(r"^    default: (.+)$", input_block(body, name), re.MULTILINE)
    return match.group(1).strip().strip('"').strip("'") if match else None


def require(condition, message):
    if not condition:
        errors.append(message)


def check_common(action, body):
    require("using: composite" in body, f"{action}: la acción no es compuesta")


def check_pins(action, body):
    for line in body.splitlines():
        stripped = line.strip()
        if not stripped.startswith("uses:"):
            continue
        ref = stripped.split("uses:", 1)[1].strip()
        require("@" in ref, f"{action}: '{ref}' no fija una versión")
        require(
            not ref.endswith(("@main", "@master")),
            f"{action}: '{ref}' apunta a una rama móvil",
        )


def check_sast(body):
    require(
        re.search(r"^  languages:\n(?:    .*\n)*    required: true", body, re.MULTILINE)
        is not None,
        "sast: 'languages' debe ser obligatorio",
    )
    require(
        input_default(body, "queries") == "security-extended",
        "sast: 'queries' debe valer security-extended",
    )
    require(
        input_default(body, "upload") == "true",
        "sast: 'upload' debe valer true",
    )
    normalized = re.sub(r"\s+", " ", body)
    condicion = (
        "inputs.upload == 'true' && github.event.repository.visibility == 'public' "
        "&& ((github.event_name != 'pull_request' "
        "&& github.event_name != 'pull_request_target') || "
        "(github.event.pull_request.head.repo.full_name == github.repository "
        "&& github.actor != 'dependabot[bot]' "
        "&& github.event.pull_request.user.login != 'dependabot[bot]'))"
    )
    require(
        f"upload: ${{{{ {condicion} && 'always' || 'never' }}}}" in normalized,
        "sast: la subida debe activarse solo en repositorios públicos y eventos que permiten subir, incluido pull_request_target",
    )
    require(
        f"upload-database: ${{{{ {condicion} }}}}" in normalized,
        "sast: la base de datos tampoco se sube cuando no hay permiso de escritura, incluido pull_request_target",
    )
    analyze = None
    lines = body.splitlines()
    for index, line in enumerate(lines):
        if line.strip() == "- name: Analizar y publicar con CodeQL":
            step_lines = []
            for siguiente in lines[index + 1 :]:
                if siguiente.strip().startswith("- "):
                    break
                step_lines.append(siguiente)
            analyze = "\n".join(step_lines)
            break
    require(analyze is not None, "sast: falta el paso de análisis de CodeQL")
    if analyze is not None:
        require(
            re.search(r"^\s*if:", analyze, re.MULTILINE) is None,
            "sast: el análisis no debe omitirse con un `if:` cuando upload es false",
        )
    for ref in (
        "github/codeql-action/init@v4",
        "github/codeql-action/autobuild@v4",
        "github/codeql-action/analyze@v4",
    ):
        require(ref in body, f"sast: falta {ref}")


def check_scan(body):
    expected = {
        "scan-type": "fs",
        "severity": "CRITICAL,HIGH",
        "exit-code": "1",
        "ignore-unfixed": "true",
        "upload": "true",
    }
    for name, value in expected.items():
        require(
            input_default(body, name) == value,
            f"scan: '{name}' debe valer {value}",
        )
    require(
        "aquasecurity/trivy-action@v0.36.0" in body,
        "scan: falta aquasecurity/trivy-action@v0.36.0",
    )
    require("version: 'v0.76.0'" in body, "scan: Trivy debe ir fijado en v0.76.0")
    require(
        re.search(r'TRIVY_SKIP_CHECK_UPDATE:\s*["\']?true["\']?', body) is not None,
        "scan: los checks de configuración deben viajar con el binario fijado",
    )
    normalized = re.sub(r"\s+", " ", body)
    require(
        'if [[ "$SCAN_TYPE" == "image" ]]; then ignore_unfixed="$IGNORE_UNFIXED" '
        'skip_dirs="" elif [[ "$SCAN_TYPE" == "config" ]]; then '
        'ignore_unfixed="false" skip_dirs=""' in normalized,
        "scan: solo fs debe reenviar skip-dirs",
    )
    require(
        "github/codeql-action/upload-sarif@v4" in body,
        "scan: falta la publicación del SARIF",
    )
    require(
        "if: always()" in body,
        "scan: la publicación del SARIF debe ejecutarse con always()",
    )
    require(
        "trivy-${SCAN_TYPE}.sarif" in body,
        "scan: el SARIF por defecto debe llamarse trivy-<scan-type>.sarif",
    )
    require(
        "category=${CATEGORY:-trivy-${SCAN_TYPE}}" in body,
        "scan: la categoría por defecto debe ser trivy-<scan-type>",
    )
    require(
        "scan-type image exige image-ref" in body,
        "scan: un escaneo de imagen sin image-ref debe fallar",
    )


def check_regla_rama(body, script):
    require(
        input_default(body, "repo") == "${{ github.repository }}",
        "regla-rama: 'repo' debe usar github.repository por defecto",
    )
    for nombre in ("checks", "token"):
        require(
            re.search(
                rf"^  {re.escape(nombre)}:\n((?:(?:    .*)?\n)*?)    required: true",
                body,
                re.MULTILINE,
            )
            is not None,
            f"regla-rama: '{nombre}' debe ser obligatorio",
        )
    for tipo in (
        '"deletion"',
        '"non_fast_forward"',
        '"pull_request"',
        '"required_status_checks"',
        '"required_linear_history"',
    ):
        require(tipo in script, f"regla-rama: falta la regla {tipo}")
    require(
        '"allowed_merge_methods": ["squash"]' in script,
        "regla-rama: la fusión debe limitarse a squash",
    )
    require(
        '"bypass_actors": []' in script,
        "regla-rama: nadie debe saltarse la regla",
    )
    require(
        '"strict_required_status_checks_policy": True' in script,
        "regla-rama: la rama debe estar actualizada",
    )
    require(
        "se niega a aplicarla" in script,
        "regla-rama: sin checks debe negarse a aplicar la regla",
    )
    require(
        '"~DEFAULT_BRANCH"' in script,
        "regla-rama: la regla debe apuntar a la rama por defecto",
    )
    for nombre in ("estandar", "sin-contenedor"):
        require(
            input_default(body, nombre) == "false",
            f"regla-rama: '{nombre}' debe estar desactivado por defecto",
        )
    for nombre in ("sast", "sca", "container-security"):
        require(
            f'"{nombre}"' in script,
            f"regla-rama: falta el check estándar {nombre}",
        )
    require(
        "--estandar" in body and "--sin-contenedor" in body,
        "regla-rama: la acción debe reenviar el estándar y su excepción",
    )


def check_commit_format(body, script, workflow):
    require(
        re.search(
            r"^  event-name:\n((?:(?:    .*)?\n)*?)    required: true",
            body,
            re.MULTILINE,
        )
        is not None,
        "commit-format: 'event-name' debe ser obligatorio",
    )
    for nombre in ("pr-title", "before-sha", "after-sha"):
        require(
            input_default(body, nombre) == "",
            f"commit-format: '{nombre}' debe estar vacío por defecto",
        )
    for nombre in ("EVENT_NAME", "PR_TITLE", "BEFORE_SHA", "AFTER_SHA"):
        require(
            f"{nombre}: ${{{{ inputs." in body,
            f"commit-format: falta reenviar la entrada en {nombre}",
        )
    require(
        'python3 "${{ github.action_path }}/commit_format.py"' in body,
        "commit-format: la acción debe ejecutar commit_format.py",
    )
    for tipo in ('"feat"', '"fix"', '"docs"', '"refactor"', '"test"', '"chore"'):
        require(tipo in script, f"commit-format: falta el tipo {tipo}")
    require(
        r"\([a-z0-9][a-z0-9-]*\)" in script,
        "commit-format: el scope debe ser obligatorio",
    )
    require(
        "looks_spanish" in script,
        "commit-format: debe detectar resúmenes en castellano",
    )
    require(
        "EVENT_NAME" in script and '"pull_request"' in script,
        "commit-format: en pull_request debe validar el título",
    )
    require(
        "cat-file" in script and ".." in script,
        "commit-format: en push debe distinguir el rango del force push",
    )
    require(
        "name: Commit format" in workflow,
        "commit-format: el workflow debe publicar el check Commit format",
    )
    require(
        "uses: ./actions/commit-format" in workflow
        or "uses: lanuzalorenzo/core/actions/commit-format@" in workflow,
        "commit-format: el workflow debe llamar a la acción",
    )
    require(
        "fetch-depth: 0" in workflow,
        "commit-format: el workflow necesita el historial completo",
    )
    require(
        "pull_request:" in workflow and "push:" in workflow,
        "commit-format: el workflow debe cubrir pull_request y push a main",
    )
    require(
        "workflow_dispatch:" in workflow and "pr-title:" in workflow,
        "commit-format: el workflow debe admitir workflow_dispatch con pr-title",
    )
    require(
        "github.event_name == 'workflow_dispatch' && 'pull_request' || github.event_name" in workflow,
        "commit-format: workflow_dispatch debe validar como pull_request",
    )
    require(
        "inputs.pr-title" in workflow,
        "commit-format: workflow_dispatch debe usar el título reenviado",
    )
    require(
        "Invalid event" in script and "AFTER_SHA" in script,
        "commit-format: el script debe rechazar eventos y push sin AFTER_SHA",
    )


def main():
    sast = read("sast")
    scan = read("scan")

    check_common("sast", sast)
    check_common("scan", scan)
    check_pins("sast", sast)
    check_pins("scan", scan)
    check_sast(sast)
    check_scan(scan)

    regla = read("regla-rama")
    check_common("regla-rama", regla)
    check_pins("regla-rama", regla)
    check_regla_rama(regla, read_script("regla-rama", "regla_rama.py"))

    formato = read("commit-format")
    check_common("commit-format", formato)
    check_pins("commit-format", formato)
    check_commit_format(
        formato,
        read_script("commit-format", "commit_format.py"),
        (ROOT / ".github" / "workflows" / "commit-format.yml").read_text(
            encoding="utf-8"
        ),
    )

    if errors:
        for error in errors:
            print(f"FALLO: {error}")
        return 1
    print("Contrato de sast, scan, regla-rama y commit-format: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
