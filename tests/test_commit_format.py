#!/usr/bin/env python3
"""Prueba el comportamiento de commit-format con casos que pasan y fallan.

Ejecuta la acción como la ejecutaría el workflow: en pull_request valida el
título de la PR y en push valida el rango de commits o todo el historial
alcanzable si el SHA anterior desapareció tras un force push.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "actions" / "commit-format" / "commit_format.py"
CASES = ROOT / "tests" / "fixtures" / "commit-format" / "casos.json"
spec = importlib.util.spec_from_file_location("commit_format", SCRIPT)
assert spec is not None and spec.loader is not None
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

errors: list[str] = []


def require(condition: bool, message: str) -> None:
    if not condition:
        errors.append(message)


def run(env: dict[str, str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    full_env = os.environ.copy()
    full_env.update(env)
    return subprocess.run(
        [sys.executable, str(SCRIPT)],
        cwd=cwd,
        env=full_env,
        text=True,
        capture_output=True,
    )


def git(repo: Path, *args: str) -> str:
    res = subprocess.run(
        ["git", "-C", str(repo), *args],
        text=True,
        capture_output=True,
        check=True,
    )
    return res.stdout.strip()


def commit(repo: Path, subject: str) -> str:
    git(
        repo,
        "-c", "user.name=Prueba",
        "-c", "user.email=prueba@example.invalid",
        "commit", "--allow-empty", "--quiet", "-m", subject,
    )
    return git(repo, "rev-parse", "HEAD")


def main() -> int:
    for case in json.loads(CASES.read_text(encoding="utf-8")):
        subject = case["subject"]
        expected = bool(case["valid"])
        require(
            module.valid(subject) is expected,
            f"valid({subject!r}) debía ser {expected}: {case.get('why', '')}",
        )

    pr_ok = run({"EVENT_NAME": "pull_request", "PR_TITLE": "feat(api): add endpoint"})
    require(pr_ok.returncode == 0, f"PR válida debería salir 0:\n{pr_ok.stderr}")

    pr_bad = run({"EVENT_NAME": "pull_request", "PR_TITLE": "docs(plan): actualizar guía"})
    require(pr_bad.returncode == 1, "PR en castellano debería salir 1")
    require("Invalid commit subject" in pr_bad.stderr, "PR inválida debe explicar el asunto")

    pr_empty = run({"EVENT_NAME": "pull_request", "PR_TITLE": ""})
    require(pr_empty.returncode == 1, "PR sin título debería salir 1")

    unsupported = run({"EVENT_NAME": "workflow_dispatch"})
    require(unsupported.returncode == 2, "evento no soportado debería salir 2")
    require("Invalid event" in unsupported.stderr, "evento no soportado debe explicarse")

    missing_after = run({"EVENT_NAME": "push", "BEFORE_SHA": "", "AFTER_SHA": ""})
    require(missing_after.returncode == 2, "push sin AFTER_SHA debería salir 2")
    require("AFTER_SHA" in missing_after.stderr, "push sin AFTER_SHA debe explicarse")

    temp = Path(tempfile.mkdtemp(prefix="commit-format-"))
    try:
        git(temp, "init", "--quiet")
        first = commit(temp, "feat(api): add endpoint")
        second = commit(temp, "docs(plan): actualizar guía")
        third = commit(temp, "fix(api): handle range")

        ok_range = run(
            {"EVENT_NAME": "push", "BEFORE_SHA": second, "AFTER_SHA": third},
            cwd=temp,
        )
        require(ok_range.returncode == 0, f"rango válido debería salir 0:\n{ok_range.stderr}")

        bad_range = run(
            {"EVENT_NAME": "push", "BEFORE_SHA": first, "AFTER_SHA": second},
            cwd=temp,
        )
        require(bad_range.returncode == 1, "rango con asunto inválido debería salir 1")

        before_missing = "deadbeef" * 5
        force_push = run(
            {"EVENT_NAME": "push", "BEFORE_SHA": before_missing, "AFTER_SHA": third},
            cwd=temp,
        )
        require(
            force_push.returncode == 1,
            "force push sin SHA anterior debe revisar todo el historial y fallar",
        )
        require(
            "Validated 0 subject(s)." not in force_push.stdout,
            "el force push debe revisar más de un commit",
        )

        fresh = run(
            {
                "EVENT_NAME": "push",
                "BEFORE_SHA": "0" * 40,
                "AFTER_SHA": third,
            },
            cwd=temp,
        )
        require(fresh.returncode == 1, "push inicial con historial inválido debería salir 1")
    finally:
        shutil.rmtree(temp)

    if errors:
        for error in errors:
            print(f"FALLO: {error}", file=sys.stderr)
        return 1
    print("commit-format: casos válidos, inválidos, PR, push y force push OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
