"""La capa de identidad se verifica como cualquier otro artefacto de core.

Ejecuta el mismo contrato que el CI —versión, huellas, preview y ejemplo— y
comprueba que las rutas de fallo fallan: una huella manipulada y un contenido
cambiado sin subir la versión ya etiquetada.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def ejecutar(script: Path, *argumentos: str, cwd: Path | None = None) -> tuple[int, str]:
    resultado = subprocess.run(
        [sys.executable, str(script), *argumentos],
        cwd=cwd or RAIZ,
        capture_output=True,
        text=True,
        check=False,
    )
    return resultado.returncode, resultado.stdout + resultado.stderr


class IdentidadTest(unittest.TestCase):
    def comprobar(self, script: Path, *argumentos: str) -> None:
        codigo, salida = ejecutar(script, *argumentos)
        self.assertEqual(codigo, 0, msg=salida)

    def test_version_huellas_y_preview(self) -> None:
        self.comprobar(RAIZ / "identidad/verificar.py")

    def test_preview_se_compone(self) -> None:
        self.comprobar(RAIZ / "identidad/preview.py", "--check")

    def test_ejemplo_consume_el_paquete(self) -> None:
        self.comprobar(RAIZ / "identidad/ejemplo/build.py", "--check")


class ShellNavTest(unittest.TestCase):
    """Los puntos de extensión de la nav: acciones, segundo árbol y menú."""

    def setUp(self) -> None:
        sys.path.insert(0, str(RAIZ / "identidad"))
        from shell import Sitio  # noqa: PLC0415

        self.sitio = Sitio(perfil="local", recursos="")

    def test_accion_sin_override_es_un_boton(self) -> None:
        html = self.sitio.nav_html(
            [{"accion": "Buscar", "datos": {"abrir-busqueda": ""}}]
        )
        self.assertIn('<button type="button" class="nav-accion"', html)
        self.assertIn("data-abrir-busqueda", html)
        self.assertIn(">Buscar</button>", html)
        self.assertNotIn("<a ", html)
        # Sin panel que controlar no se anuncia una expansión que no existe.
        self.assertNotIn("aria-expanded", html)
        self.assertNotIn("aria-controls", html)

    def test_accion_enlaza_el_panel(self) -> None:
        html = self.sitio.nav_html(
            [
                {
                    "accion": "Temario",
                    "aria": "Abrir el temario",
                    "aria_controls": "arbol",
                    "datos": {"abrir-arbol": ""},
                }
            ]
        )
        self.assertIn('aria-label="Abrir el temario"', html)
        self.assertIn('aria-controls="arbol"', html)
        self.assertIn('aria-expanded="false"', html)
        self.assertIn("data-abrir-arbol", html)

    def test_la_accion_no_hereda_el_grupo(self) -> None:
        html = self.sitio.nav_html(
            [
                {"grupo": "Recursos"},
                ("temario.html", "Temario"),
                {"accion": "Buscar"},
            ]
        )
        self.assertLess(html.index('aria-label="Recursos"'), html.index("Temario</a>"))
        self.assertLess(html.index("Temario</a>"), html.index("</div>"))
        # El grupo se cierra antes del botón: la acción queda fuera.
        self.assertLess(html.index("</div>"), html.index("<button"))

    def test_grupo_sin_enlaces_no_emite_caja(self) -> None:
        html = self.sitio.nav_html(
            [{"grupo": "Recursos"}, {"accion": "Buscar"}]
        )
        self.assertNotIn("site-nav-group", html)

    def test_arbol_oculto_por_defecto(self) -> None:
        html = self.sitio.arbol_html(
            {"id": "arbol", "etiqueta": "Temario", "html": "<ul></ul>"}
        )
        self.assertIn('class="site-arbol"', html)
        self.assertIn('id="arbol"', html)
        self.assertIn('aria-label="Temario"', html)
        self.assertIn(" hidden>", html)
        self.assertIn("data-cerrar-arbol", html)
        self.assertLess(html.index("data-cerrar-arbol"), html.index("<ul></ul>"))

    def test_sin_arbol_no_emite_nav(self) -> None:
        self.assertEqual(self.sitio.arbol_html(None), "")

    def test_pagina_coloca_el_arbol_tras_la_cabecera(self) -> None:
        html = self.sitio.pagina(
            titulo="Prueba",
            contenido="<p>cuerpo</p>",
            nav=[
                {
                    "accion": "Temario",
                    "aria_controls": "arbol",
                    "datos": {"abrir-arbol": ""},
                }
            ],
            arbol={"id": "arbol", "html": "<ul></ul>"},
        )
        self.assertLess(html.index("</header>"), html.index('class="site-arbol"'))
        self.assertLess(html.index('class="site-arbol"'), html.index("<main"))

    def test_menu_js_declara_los_enganches_de_teclado(self) -> None:
        """La fuente declara el contrato; el comportamiento se mide en la preview."""
        js = (RAIZ / "identidad/menu.js").read_text(encoding="utf-8")
        for pieza in (
            '"Abrir menú"',
            '"Cerrar menú"',
            "data-abrir-arbol",
            "data-cerrar-arbol",
            "aria-controls",
            "aria-expanded",
            "hidden",
            "sr-only",
            '"Tab"',
            'panel.querySelector("a[href]")',
            "stopPropagation",
            "offsetParent",
            "is-open",
            "cerrarMenu",
        ):
            self.assertIn(pieza, js)


class ShellMarcoTest(unittest.TestCase):
    """El marco: contenido o cuerpo, inicio y puntos de extensión."""

    def setUp(self) -> None:
        sys.path.insert(0, str(RAIZ / "identidad"))
        from shell import Sitio  # noqa: PLC0415

        self.sitio = Sitio(perfil="publica", recursos="")

    def test_contenido_se_envuelve_en_el_main(self) -> None:
        html = self.sitio.pagina(titulo="T", contenido="<p>texto</p>")
        self.assertIn('<main id="contenido">\n<p>texto</p>\n    </main>', html)

    def test_cuerpo_sustituye_el_main_y_es_excluyente(self) -> None:
        html = self.sitio.pagina(
            titulo="T",
            cuerpo='    <main id="contenido"><p>propio</p></main>',
            inicio="/",
        )
        self.assertEqual(html.count("<main"), 1)
        self.assertIn('<main id="contenido"><p>propio</p></main>', html)
        with self.assertRaises(TypeError):
            self.sitio.pagina(titulo="T", contenido="a", cuerpo="b")

    def test_inicio_por_defecto_respeta_la_portada(self) -> None:
        portada = self.sitio.pagina(titulo="T", contenido="x", actual="index.html")
        self.assertIn('class="wordmark" href="#inicio"', portada)
        detalle = self.sitio.pagina(titulo="T", contenido="x", actual="api.html")
        self.assertIn('class="wordmark" href="index.html"', detalle)

    def test_puntos_de_extension_se_colocan(self) -> None:
        html = self.sitio.pagina(
            titulo="T",
            contenido="x",
            head_extra='<meta name="extra" content="1">',
            antes_cabecera='<div class="banda"></div>',
            atributos_cuerpo=' class="propia"',
            scripts='<script src="mio.js"></script>',
        )
        self.assertLess(html.index('name="extra"'), html.index("<header"))
        self.assertLess(html.index("<body"), html.index('class="banda"'))
        self.assertLess(html.index('class="banda"'), html.index("<header"))
        self.assertIn('<body class="propia">', html)
        self.assertLess(html.index("</footer>"), html.index('src="mio.js"'))


class TokensYComponentesTest(unittest.TestCase):
    """La capa global expone los tokens y componentes del rediseño."""

    def setUp(self) -> None:
        self.css = (RAIZ / "identidad/identidad.css").read_text(encoding="utf-8")

    def test_tokens_de_superficie_estado_y_sistema(self) -> None:
        for token in (
            "--surface-hover", "--surface-selected", "--state-ok", "--state-warn",
            "--state-info", "--state-neutral", "--state-valid", "--state-partial",
            "--state-design", "--state-pending", "--state-ok-bg", "--state-warn-bg",
            "--state-info-bg", "--state-neutral-bg", "--scrim", "--text-label",
            "--text-meta", "--text-body", "--text-field", "--text-title",
            "--text-section", "--text-page", "--text-display", "--space-1",
            "--space-8", "--radius-0", "--radius-label", "--radius-pill",
            "--radius-circle", "--target-min", "--target-action", "--focus-width",
            "--focus-offset", "--duration-color", "--duration-panel", "--ease",
        ):
            self.assertIn(token, self.css, msg=f"falta {token}")

    def test_componentes_reutilizables(self) -> None:
        for clase in (
            ".ui-card", ".ui-card-interactive", ".ui-field", ".ui-input", ".ui-error",
            ".ui-notice", ".ui-notice-warn", ".ui-notice-ok", ".ui-badge",
            ".ui-badge-solid", ".ui-dialog", ".ui-dialog::backdrop", ".ui-empty",
            ".ui-skeleton", ".button-danger", ".button-plain",
        ):
            self.assertIn(clase, self.css, msg=f"falta {clase}")

    def test_impresion_hereda_alias_y_fondos(self) -> None:
        impresion = self.css.split("@media print", 1)[1].split("@media", 1)[0]
        for token in ("--surface-hover", "--state-ok", "--state-warn-bg", "--scrim"):
            self.assertIn(token, impresion, msg=f"falta {token} en impresión")


class IdentidadFalloTest(unittest.TestCase):
    def copiar(self, destino: Path) -> Path:
        paquete = destino / "identidad"
        shutil.copytree(
            RAIZ / "identidad",
            paquete,
            ignore=shutil.ignore_patterns("__pycache__", "preview"),
        )
        return paquete

    def test_huella_manipulada_falla(self) -> None:
        with tempfile.TemporaryDirectory() as temporal:
            paquete = self.copiar(Path(temporal))
            css = paquete / "identidad.css"
            css.write_text(css.read_text(encoding="utf-8") + "\n.x { color: red; }\n", encoding="utf-8")
            codigo, salida = ejecutar(paquete / "verificar.py")
            self.assertEqual(codigo, 1, msg=salida)
            self.assertIn("SHA256SUMS", salida)

    def test_contenido_cambiado_sin_subir_version_falla(self) -> None:
        if shutil.which("git") is None:
            self.skipTest("git no está disponible")
        with tempfile.TemporaryDirectory() as temporal:
            raiz = Path(temporal)
            paquete = self.copiar(raiz)
            git = ["git", "-c", "user.name=test", "-c", "user.email=test@example.org"]
            subprocess.run(["git", "init", "-q"], cwd=raiz, check=True)
            subprocess.run(["git", "add", "-A"], cwd=raiz, check=True)
            subprocess.run([*git, "commit", "-qm", "paquete"], cwd=raiz, check=True)
            version = (paquete / "VERSION").read_text(encoding="utf-8").strip()
            subprocess.run([*git, "tag", f"identidad-v{version}"], cwd=raiz, check=True)
            css = paquete / "identidad.css"
            css.write_text(css.read_text(encoding="utf-8") + "\n.y { color: red; }\n", encoding="utf-8")
            codigo, salida = ejecutar(paquete / "verificar.py", "--update")
            self.assertEqual(codigo, 1, msg=salida)
            self.assertIn("VERSION", salida)


if __name__ == "__main__":
    unittest.main()
