#!/usr/bin/env python3
"""Prueba `actions/identidad/ultima.sh` sin red.

Lee la salida de `git ls-remote` desde una fixture: elige la etiqueta mayor por
versión —no por orden alfabético ni de entrada— e ignora las líneas `^{}` de las
etiquetas anotadas. Falla cuando no hay ninguna `identidad-vX.Y.Z` válida.
"""

from __future__ import annotations

import subprocess
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "actions" / "identidad" / "ultima.sh"
FIXTURES = RAIZ / "tests" / "fixtures" / "identidad"


def ejecutar(fixture: Path) -> tuple[int, str]:
    with fixture.open("rb") as entrada:
        resultado = subprocess.run(
            ["bash", str(SCRIPT)],
            stdin=entrada,
            capture_output=True,
            text=True,
            check=False,
        )
    return resultado.returncode, resultado.stdout.strip()


class UltimaEtiquetaTest(unittest.TestCase):
    def test_elige_la_mayor_por_version(self) -> None:
        codigo, salida = ejecutar(FIXTURES / "refs.txt")
        self.assertEqual(codigo, 0)
        self.assertEqual(salida, "identidad-v2.10.0")

    def test_sin_etiquetas_validas_falla(self) -> None:
        codigo, salida = ejecutar(FIXTURES / "vacio.txt")
        self.assertEqual(codigo, 1)
        self.assertEqual(salida, "")


if __name__ == "__main__":
    unittest.main()
