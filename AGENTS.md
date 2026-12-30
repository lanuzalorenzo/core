# Convenciones de core

Automatización compartida de CI: acciones y workflows que los demás repositorios públicos llaman. La lógica vive aquí; cada consumidor conserva su workflow de CI y sus permisos. Este repositorio no guarda secretos ni datos de los repos que lo usan.

## Seguridad

La línea base de los repos públicos se aplica aquí sin excepción: Gitleaks sobre el historial completo en CI, Dependabot con auto-merge de parche y minor para cada ecosistema que el repositorio use, política de eventos cuando un workflow use `pull_request_target`, permisos mínimos en cada workflow y `main` con rama y pull request.

- No guardes secretos, credenciales ni datos de los repos consumidores. Los ejemplos usan valores ficticios.
- **Sin rutas locales ni repos privados:** no se añaden rutas locales del equipo (prefijos de directorio personal o `~`) ni menciones o enlaces a repositorios privados en archivos nuevos, modificados o commits nuevos; en documentos, scripts y evidencias se usan rutas relativas al clon o variables. El historial completo se revisa antes de abrir o publicar un cambio y la exposición histórica se documenta sin reescribir para ocultar errores.
- Un workflow declara sus permisos: `contents: read` por defecto; escritura solo en el job que la necesita.
- Las comprobaciones de seguridad no se relajan para que un cambio pase.

## Estados

El `README.md` abre con `Resumen (AAAA-MM-DD)`: es un índice y no declara madurez. El estado vive en cada artefacto que lo tenga, como los runbooks de `docs/`.

## Estructura

- `actions/<nombre>/`: acción compuesta (`action.yml`), con la lógica en sus pasos o en un script propio si lo hay.
- `.github/workflows/`: workflows reutilizables (`workflow_call`) —`checks`, `dotnet` y `sitio-estatico`—, `selftest.yml`, `commit-format.yml` y `dependabot-auto-merge.yml`.
- `actions/commit-format/`: la acción que valida el formato y el idioma de los títulos de PR y de los commits; su workflow consumidor es `commit-format.yml`.
- `tests/fixtures/`: casos que deben pasar y fallar. Un ancla inexistente tiene que devolver código 1; los casos de `commit-format` están en `tests/fixtures/commit-format/casos.json`.
- `docs/`: guías operativas; crear un repositorio, en `docs/crear-un-repositorio.md`; abrir uno privado, en `docs/publicar-un-repositorio.md`, y versiones y dependencias, en `docs/versiones-y-dependencias.md`.
- `docs/adr/`: decisiones estructurales de la plataforma compartida; la primera, `docs/adr/0001-plataforma-y-dependencias.md`.
- `assets/iconos/`: icono del repositorio, con sus valores en línea.
- `identidad/`: la capa de identidad —CSS, plantilla, shell, menú y baldosa— con su `VERSION`, huellas, preview y ejemplo; se versiona con su propia etiqueta, `identidad-vX.Y.Z`. Los consumidores no la guardan: la descargan con `actions/identidad` en una carpeta ignorada y la construyen con `sitio-estatico.yml`.

## Verificación

```bash
python3 actions/check-links/check_links.py . --skip tests/fixtures
python3 actions/check-links/check_links.py tests/fixtures/ok
python3 actions/check-links/check_links.py tests/fixtures/broken   # debe salir 1
python3 actions/check-docs/check_docs.py tests/fixtures/docs/ok
python3 tests/test_check_docs.py
python3 actions/check-sshd-baseline/check_sshd_baseline.py tests/fixtures/sshd/ok
python3 actions/check-sshd-baseline/check_sshd_baseline.py tests/fixtures/sshd/broken   # debe salir 1
python3 tests/test_actions.py
python3 tests/test_commit_format.py
python3 tests/test_regla_rama.py
python3 tests/test_check_linea_base.py
python3 tests/test_identidad.py
python3 tests/test_ultima_etiqueta.py
python3 identidad/verificar.py
python3 identidad/preview.py --check
python3 -m compileall -q actions identidad
python3 actions/check-platform/check_platform.py tests/fixtures/plataforma/ok
python3 actions/check-platform/check_platform.py tests/fixtures/plataforma/broken   # debe salir 1
python3 actions/check-platform/check_platform.py tests/fixtures/plataforma/vacio    # debe salir 1
GITHUB_WORKSPACE="$PWD" START_SCRIPT=tests/fixtures/e2e/start.sh WAIT_URLS=http://127.0.0.1:8099/ WORKING_DIRECTORY=tests/fixtures/e2e TEST_COMMAND="node check.mjs" bash actions/browser-e2e/browser_e2e.sh
gitleaks detect --source . --redact --exit-code 2
```

`selftest.yml` repite las comprobaciones de enlaces, de documentación y de sshd, ejecuta `tests/test_check_docs.py` y la fixture `docs/ok` por la acción, el contrato de `sast`, `scan` y `commit-format`, analiza el repositorio con `sast` con subida (`sast`) y sin subida (`sast-sin-subida`), prueba el comportamiento de `regla-rama` y de `commit-format` con casos válidos e inválidos, prueba las fixtures de `check-linea-base` y la acción contra la fixture completa, construye la imagen de prueba sin publicarla, prueba la acción de interfaz contra un servicio mínimo, verifica la capa de identidad —versión, huellas, preview y ejemplo— con su contrato de fallo, descarga la última etiqueta publicada con `actions/identidad` y exige el fallo de una anterior y de una inexistente, escanea secretos y exige que un ancla inexistente, cada uno de los tres Dockerfiles abiertos y la fixture `scan/config/broken` devuelvan 1. Un cambio en `check-docs`, en `dotnet`, en `check-platform`, en `sast`, en `scan`, en `browser-e2e`, en `check-linea-base`, en `commit-format` o en la publicación se prueba en un repositorio consumidor antes de etiquetar.

## Contrato

- Los consumidores fijan una etiqueta; la última publicada es `v1.13` y no se mueve. Un cambio incompatible abre `v2`. `check-links` entró con `v1`; `dotnet`, con `v1.1`; `gitleaks`, con `v1.2`; `check-sshd-baseline` y `container-publish`, con `v1.3`, y `load` en `container-publish` desde `v1.7`; `browser-e2e`, con `v1.5`; `sast` y `scan`, con `v1.6`; `regla-rama`, con `v1.7`; `check-platform`, con `v1.8`; `check-linea-base`, con `v1.9`; `identidad` y el workflow `sitio-estatico`, con `v1.10`, la comprobación de la última etiqueta de identidad, con `v1.11`, `commit-format` junto con `estandar` y `sin-contenedor` en `regla-rama`, con `v1.12`, y `check-docs`, con `v1.13`. La capa de identidad usa su propia serie, `identidad-vX.Y.Z`, y no comparte la de las acciones; `identidad-v2.2.0` añade el marco y los puntos de extensión que necesitan sus consumidores.
- El workflow hace `checkout` y llama a la acción; no dupliques pasos entre ambos.
- La mecánica común, igual para todos los consumidores, vive aquí: comprobar enlaces y documentación, compilar y probar .NET, escanear secretos, leer un `Dockerfile`, construir y publicar una imagen, ejecutar CodeQL y ejecutar Trivy sobre dependencias, imagen o IaC. El consumidor aporta lo suyo: qué solución compila, qué imagen publica, en qué registro, con qué credenciales, qué lenguajes analiza, qué ruta o imagen escanea, con qué umbral y si publica el SARIF. La decisión y el permiso son suyos: `sast` y `scan` solo necesitan `security-events: write` cuando van a subir el SARIF. El procedimiento no se duplica.
- Un cambio de acción se prueba en un repositorio consumidor antes de dar la etiqueta por buena.

## Commits

Formato: `type(scope): imperative summary in English`. Tipos: `feat`, `fix`, `docs`, `refactor`, `test`, `chore`. Scopes: `ci`, `actions`, `deps`, `docs`, `identidad`, `repo`. Asunto imperativo, conciso y en inglés. El título de la PR y el commit de squash siguen el mismo formato; Dependabot se normaliza a `chore(deps): bump ...`. Los cambios entran por rama y pull request; `main` exige los checks del repositorio y rama actualizada. No hagas push directo. La acción `commit-format` es la barrera remota que aplica este formato en el título de la PR y en los commits de `main`, y el hook local `commit-msg` es el aviso temprano en cada clon. Si GitHub crea una PR de reversión titulada `Revert "..."`, retitúlala con un tipo permitido (`fix` o `chore`): `Revert` y `Merge` no son asuntos válidos.

Licencia: MIT.
