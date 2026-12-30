<img src="assets/iconos/core.svg" width="64" alt="Icono de core">

# Acciones y workflows de CI

Automatización compartida de mis repositorios públicos: comprobaciones escritas una vez y llamadas desde cada CI. La lógica vive aquí; cada repositorio conserva su workflow de CI y sus permisos.

> **Resumen (2026-12-30).** Catorce acciones (enlaces, documentación, .NET, Gitleaks, baseline de sshd, publicación de imagen, prueba de interfaz, SAST, escaneo, regla de rama, versión de plataforma, comprobación de línea base, identidad y formato de commits), tres workflows reutilizables —compilación .NET, comprobaciones y sitio estático— y la capa de identidad —CSS, plantilla, shell y menú— que consumen las webs. Versionado por etiqueta; los consumidores fijan la referencia.

## Acciones

### `check-links`

Valida que los enlaces relativos de Markdown y HTML apunten a un archivo que existe y, cuando llevan `#`, a un titular o `id` real. Ignora enlaces absolutos, correo y esquemas como `data:`.

```yaml
- uses: lanuzalorenzo/core/actions/check-links@v1.4
  with:
    root: .
    skip: src,dist
```

| Entrada | Por defecto | Qué hace |
|---|---|---|
| `root` | `.` | Directorio que se revisa, relativo al workspace. |
| `skip` | vacío | Directorios que no se recorren, separados por comas. |

También se puede ejecutar a mano:

```bash
python3 actions/check-links/check_links.py .
python3 actions/check-links/check_links.py docs --skip generado
```

### `check-docs`

Comprueba la cabecera de marca del `README.md` —`<img>` con `width="64"`, el SVG en `assets/iconos/` y la descripción en `assets/iconos/README.md`— y los estados declarados en los documentos: forma canónica `> **Estado:** <estado> (AAAA-MM-DD).`, uno de los cinco estados editoriales con su evidencia o condición, y los estados de decisión de ADR (`Propuesta`, `Aceptada`, `Sustituida`), que no se tratan como madurez.

```yaml
- uses: lanuzalorenzo/core/actions/check-docs@v1.13
  with:
    root: .
    skip: tests/fixtures
```

| Entrada | Por defecto | Qué hace |
|---|---|---|
| `root` | `.` | Directorio que se revisa, relativo al workspace. |
| `skip` | vacío | Directorios que no se recorren, separados por comas. |

También se puede ejecutar a mano:

```bash
python3 actions/check-docs/check_docs.py .
python3 actions/check-docs/check_docs.py . --skip tests/fixtures
```

### `dotnet`

Restaura, compila en Release, verifica el formato y ejecuta las pruebas. Publica el `.trx` como artefacto.

```yaml
- uses: lanuzalorenzo/core/actions/dotnet@v1.4
  with:
    solution: EcommerceApi.sln
```

| Entrada | Por defecto | Qué hace |
|---|---|---|
| `solution` | `EcommerceApi.sln` | Solución o proyecto que se compila. |
| `dotnet-version` | `10.0.x` | SDK que se instala. |
| `run-format` | `true` | Verifica el formato con `dotnet format`. |
| `results-path` | `tests/**/TestResults/*.trx` | Resultados que se publican. |

### `gitleaks`

Escanea el historial completo del repositorio y falla si encuentra una credencial. Requiere que el job haga el `checkout` con `fetch-depth: 0`; si el clon es superficial, la acción falla en vez de dar un verde falso. Aplica el `.gitleaks.toml` que el consumidor tenga en la raíz, si lo hay.

```yaml
- uses: actions/checkout@v7
  with:
    fetch-depth: 0

- uses: lanuzalorenzo/core/actions/gitleaks@v1.4
```

La versión de Gitleaks va fijada en la acción: los consumidores no la declaran.

### `check-sshd-baseline`

Avisa cuando un `Dockerfile` instala `sshd` sobre una base musl —Alpine y sus derivados— y no desactiva la autenticación por contraseña. No construye la imagen: lee el archivo, igual que `check-links` lee Markdown.

Se referencia con `@v1.4`, igual que `check-links`, `dotnet` y `gitleaks`.

| Entrada | Por defecto | Qué hace |
|---|---|---|
| `root` | `.` | Directorio o Dockerfile que se revisa, relativo al workspace. |
| `skip` | vacío | Directorios que no se recorren, separados por comas. |

Solo ve configuración declarada en el `Dockerfile`. Que exista una cuenta con `*` y otra con un hash real es estado de ejecución y no se deduce del archivo. Tampoco lee una configuración copiada con `COPY` ni comprueba que el `sshd_config` de la base incluya `sshd_config.d`.

También se puede ejecutar a mano:

```bash
python3 actions/check-sshd-baseline/check_sshd_baseline.py .
```

### `check-linea-base`

Lee la sección `## Línea base` del `AGENTS.md` y los workflows, y comprueba que lo exigido y lo declarado como `Validado` aparezca en el CI: Gitleaks, Dependabot con auto-merge, permisos mínimos, acciones fijadas a una versión, secretos sin valores escritos, enlaces cuando hay documentación, dependencias cuando hay manifiestos y `sast`, contenedor, IaC, SCA o ruleset cuando se declaran. No consulta la API de GitHub ni ejecuta el CI: lee archivos.

```yaml
- uses: actions/checkout@v7
- uses: lanuzalorenzo/core/actions/check-linea-base@v1.9
  with:
    root: .
    workflow: .github/workflows/ci.yml,.github/workflows/dependabot-auto-merge.yml
```

| Entrada | Por defecto | Qué hace |
|---|---|---|
| `root` | `.` | Raíz del repositorio, relativa al workspace. |
| `agents` | `AGENTS.md` | `AGENTS.md` que contiene `## Línea base`, relativo a la raíz. |
| `workflow` | vacío | Workflows separados por comas, relativos a la raíz. Vacío revisa todos los de `.github/workflows`. |

Devuelve en `findings` el número de hallazgos; cada uno sale como `ERROR LBnnn` con archivo y línea. Los estados y el formato de la sección se describen en [`actions/check-linea-base/README.md`](actions/check-linea-base/README.md). Si `workflow` no está vacío, esa lista es también el conjunto sobre el que se calculan las comprobaciones globales: incluye todos los workflows relevantes, no solo uno. Las comprobaciones de YAML son textuales y no sustituyen al CI ni al revisor.

```bash
python3 actions/check-linea-base/check_linea_base.py --root .
```

### `container-publish`

Construye la imagen con Buildx y la publica en el registro, o la deja en el daemon local con `load`, adjuntando procedencia al publicar. La mecánica es común; qué imagen se publica y con qué credenciales lo decide el consumidor, que declara `packages: write` en su workflow.

| Entrada | Por defecto | Qué hace |
|---|---|---|
| `image` | obligatorio | Nombre dentro del registro, sin el registro delante. |
| `registry` | `ghcr.io` | Registro de destino. |
| `context` | `.` | Directorio de contexto. |
| `dockerfile` | `Dockerfile` | Ruta del Dockerfile. |
| `push` | `true` | En `false` solo construye. |
| `load` | `false` | Carga la imagen en el daemon local. Solo con `push` en `false` y una sola plataforma. |
| `provenance` | `mode=max` | Procedencia de Buildx; se desactiva sola cuando `push` es `false`. |
| `platforms` | `linux/amd64` | Plataformas separadas por comas. |
| `build-args` | vacío | Argumentos, uno por línea. |
| `secrets` | vacío | Secretos de BuildKit, `id=valor`, uno por línea. |
| `cache-from` | vacío | Origen de caché. |
| `cache-to` | vacío | Destino de caché. |
| `username` | vacío | Usuario del registro. Sin usuario ni contraseña no hay login. |
| `password` | vacío | Contraseña o token. |

Publica dos etiquetas, la del `ref` y `sha-<corto>`. Al publicar devuelve el `digest`; en todos los casos devuelve la etiqueta del `ref` en `tag`. Con `load` en `true`, esa etiqueta queda en el daemon local para inspeccionar o escanear la imagen en el mismo job; `push` tiene que ser `false` y la construcción de una sola plataforma. `load` no está en `v1.4`, `v1.5` ni `v1.6`: llega con `v1.7`.

```yaml
- uses: lanuzalorenzo/core/actions/container-publish@v1.7
  with:
    image: owner/app
    push: false
    load: true
```

### `sast`

Inicializa CodeQL con las consultas de seguridad extendidas, compila el proyecto y publica el SARIF. En un repositorio privado, en PRs desde un fork o en PRs de Dependabot analiza sin subir resultados. El consumidor concede `security-events: write` solo cuando el repositorio es público y va a subir; si sus paquetes vienen de un registro privado, añade `packages: read`.

```yaml
permissions:
  actions: read
  contents: read
  security-events: write

steps:
  - uses: actions/checkout@v7
  - uses: lanuzalorenzo/core/actions/sast@v1.6
    with:
      languages: csharp
```

| Entrada | Por defecto | Qué hace |
|---|---|---|
| `languages` | obligatorio | Lenguajes de CodeQL separados por comas. |
| `queries` | `security-extended` | Paquete de consultas. |
| `category` | vacío | Categoría del análisis; vacío deja `/language:<lenguaje>`. |
| `dotnet-version` | `10.0.x` | SDK que se instala cuando se analiza C#; vacío no lo instala. |
| `upload` | `true` | Publica el SARIF en code scanning; solo se activa en repositorios públicos y queda inactivo en PRs desde forks y de Dependabot (también en `pull_request_target`). |

### `scan`

Ejecuta Trivy sobre dependencias (`fs`), una imagen (`image`) o infraestructura como código (`config`), falla cuando hay hallazgos en el umbral y publica el SARIF. El consumidor concede `security-events: write` cuando `upload` es `true`.

```yaml
- uses: lanuzalorenzo/core/actions/scan@v1.6
  with:
    scan-type: image
    image-ref: ecommerce-api:${{ github.sha }}
```

| Entrada | Por defecto | Qué hace |
|---|---|---|
| `scan-type` | `fs` | `fs`, `image` o `config`. |
| `scan-ref` | `.` | Ruta que se escanea en `fs` y `config`. |
| `image-ref` | vacío | Imagen que se escanea; obligatoria en `image`. |
| `severity` | `CRITICAL,HIGH` | Severidades que cuentan como hallazgo. |
| `exit-code` | `1` | Código de salida cuando se supera el umbral. |
| `ignore-unfixed` | `true` | Omite vulnerabilidades sin corrección en `fs` e `image`. |
| `skip-dirs` | `**/.git` | Directorios omitidos en `fs`. |
| `trivyignores` | vacío | Archivo de excepciones; vacío deja el `.trivyignore` que exista. |
| `output` | `trivy-<scan-type>.sarif` | Ruta del SARIF, relativa al workspace. |
| `category` | `trivy-<scan-type>` | Categoría con la que se publica. |
| `upload` | `true` | Publica el SARIF en code scanning. |

El SARIF se limita a las severidades del umbral: los hallazgos por debajo de `severity` no se publican. Con `scan-type: fs` el consumidor restaura y compila antes, para que Trivy encuentre los manifiestos de dependencias. `trivyignores` y `output` se resuelven respecto al workspace.

### `browser-e2e`

Arranca los servicios del consumidor, espera a que las URLs respondan y ejecuta la prueba de interfaz en el navegador que instala. La prueba —qué se comprueba, a qué ancho y con qué datos— sigue siendo del consumidor; la mecánica —instalar, esperar, lanzar y recoger los registros si falla— es la misma en todos.

```yaml
- uses: lanuzalorenzo/core/actions/browser-e2e@v1.5
  with:
    working-directory: tests/e2e
    start-script: tests/e2e/start.sh
    wait-urls: http://localhost:5094/health, http://localhost:5077/
```

| Entrada | Por defecto | Qué hace |
|---|---|---|
| `working-directory` | `.` | Directorio de la prueba, con su `package.json`. |
| `start-script` | obligatorio | Arranca los servicios desde la raíz del workspace y sigue en primer plano mientras duren. Se cierra al terminar la prueba, con sus procesos hijos. |
| `wait-urls` | vacío | URLs que deben responder antes de lanzar la prueba, separadas por comas. |
| `test-command` | `npm test` | Comando de la prueba, ejecutado en `working-directory`. |
| `install-command` | `npm ci` | Instalación de las dependencias de la prueba. |
| `node-version` | `22` | Versión de Node. |
| `browser` | `chromium` | Navegador de Playwright. |
| `install-browser` | `true` | Instala el navegador con sus dependencias; en `false` usa el que ya haya. |
| `timeout-seconds` | `180` | Espera máxima de cada URL. |

La auditoría de las dependencias de la prueba y su umbral se quedan en el repositorio que la escribe, como el resto de la revisión de dependencias. La acción no sube artefactos: cuando la prueba falla, escribe las últimas cincuenta líneas del arranque en la salida del job —el lanzador no debe imprimir secretos— y deja que el consumidor decida qué guardar. Si el lanzador termina antes de que una URL responda, falla en el acto, sin esperar el tiempo máximo.

La etiqueta `v1.5` incluye esta acción. La verificación de este repositorio prueba la mecánica —arranque, espera, códigos y limpieza— con un servicio mínimo; el navegador y el recorrido real se prueban en un consumidor antes de dar la etiqueta por buena.

### `regla-rama`

Aplica la regla de rama que comparten los repositorios públicos: un ruleset `main` con pull request obligatoria —sin aprobaciones exigidas, porque el propietario es uno—, los checks del consumidor en estricto, historial lineal, sin borrado, sin force push, sin bypass y solo squash.

Existe porque la regla vivía en la cabeza de quien abría el repositorio: dos repositorios acabaron con protección clásica y otro con la buena, y nadie lo notó hasta comparar. Los checks los pone el consumidor, que es lo único que cambia entre repositorios.

```yaml
- uses: lanuzalorenzo/core/actions/regla-rama@v1.12
  with:
    checks: |
      Compilación, formato y pruebas (.NET 10)
      Detección de secretos (historial completo)
    token: ${{ secrets.REGLAS_TOKEN }}
```

| Entrada | Por defecto | Qué hace |
|---|---|---|
| `repo` | `${{ github.repository }}` | Repositorio al que se aplica. |
| `checks` | obligatorio | Un check por línea. Sin checks la acción falla: una regla que no exige nada no protege. |
| `estandar` | `false` | Exige los tres checks de seguridad del estándar: `sast`, `sca` y `container-security`. |
| `sin-contenedor` | `false` | Acepta la excepción documentada de un repositorio sin contenedor, como la biblioteca NuGet; omite `container-security` y exige `estandar`. |
| `token` | obligatorio | Token con administración del repositorio. El `GITHUB_TOKEN` del workflow no puede cambiar reglas. |

`estandar` y `sin-contenedor` están disponibles desde `v1.12`; los consumidores que sigan en `@v1.12` no deben pasarlos.

Los repositorios generados desde plantilla aplican `estandar: true` para que el ruleset no se quede sin los checks de seguridad. La comprobación reconoce tanto el identificador del job (`sast`, `sca`, `container-security`) como su nombre visible en el workflow. Un check de contenedor que mencione Trivy no satisface `sca`: ese hueco es solo para los checks de dependencias, como «Dependencias (Trivy)». `ll-nuget` no tiene contenedor y usa `sin-contenedor: true`, la excepción que documenta la guía de alta.

Es idempotente: si el ruleset `main` existe, lo reemplaza con esta forma exacta. Se puede ejecutar a mano, sin workflow, que es como se aplica al abrir un repositorio privado:

```bash
python3 actions/regla-rama/regla_rama.py --repo lanuzalorenzo/comicteca \
  --check "Compilación, formato y pruebas (.NET 10)" \
  --check "Detección de secretos (historial completo)"

python3 actions/regla-rama/regla_rama.py --repo lanuzalorenzo/comicteca --listar
```

`--comprobar` imprime el cuerpo sin tocar GitHub. `--listar` enseña las reglas activas con sus checks y su lista de bypass.

### `check-platform`

Comprueba que la familia de plataforma siga al `TargetFramework`: los paquetes que publica el propio .NET, las imágenes `mcr.microsoft.com/dotnet/*` y el SDK de `global.json` y del CI. Si no encuentra el destino, falla: una puerta que no puede comprobar no da verde.

```yaml
- uses: lanuzalorenzo/core/actions/check-platform@v1.8
  with:
    root: .
    skip: src,dist
```

| Entrada | Por defecto | Qué hace |
|---|---|---|
| `root` | `.` | Directorio que se revisa, relativo al workspace. |
| `skip` | vacío | Directorios que no se recorren, separados por comas. |

La regla y su motivo están en el [ADR-0001](docs/adr/0001-plataforma-y-dependencias.md); el procedimiento, en [`docs/versiones-y-dependencias.md`](docs/versiones-y-dependencias.md). Se puede ejecutar a mano:

```bash
python3 actions/check-platform/check_platform.py .
python3 actions/check-platform/check_platform.py tests/fixtures/plataforma/broken   # debe salir 1
```

### `identidad`

Descarga el paquete de identidad de la etiqueta fijada, lo deja en `_identidad/` —o en el directorio que se indique— y comprueba sus huellas. El consumidor ignora ese directorio en Git. Antes de descargar compara la etiqueta fijada con la última `identidad-v*` publicada: si la fijada es anterior, sale con código 1 y pide subir `identidad.version` y re-sincronizar.

```yaml
- uses: lanuzalorenzo/core/actions/identidad@v1.12
  with:
    version: identidad-v2.3.0
    destino: _identidad
```

| Entrada | Por defecto | Qué hace |
|---|---|---|
| `version` | obligatorio | Etiqueta del paquete, `identidad-vX.Y.Z`. |
| `destino` | `_identidad` | Directorio de destino, relativo al workspace. |
| `repo` | `lanuzalorenzo/core` | Repositorio dueño del paquete. |

La etiqueta no puede moverse: una versión publica un contenido. La misma descarga se hace en local con el script del consumidor, que lee su `identidad.version` y antepone `identidad-v`; ese script debe descargar `identidad.sh` y `ultima.sh` del mismo commit y comprobar las dos huellas fijadas en el propio script, porque el ejecutor busca `ultima.sh` a su lado y falla si no está. Publicar una etiqueta nueva pone en rojo a los consumidores que aún fijen la anterior: la subida de `identidad.version` va en el mismo lote que la etiqueta. La comprobación endurece el contrato sin cambiar entradas ni salidas, así que va en la serie `v1`.

### `commit-format`

Valida que el título de la pull request o los asuntos de los commits nuevos cumplan `type(scope): imperative summary in English`: tipos `feat`, `fix`, `docs`, `refactor`, `test`, `chore`, scope obligatorio en minúsculas y resumen en inglés. En `push` revisa los commits nuevos y, si el SHA anterior desapareció tras un force push, todo el historial alcanzable. Es la barrera remota común del formato de commits de los repositorios públicos.

```yaml
name: Commit format

on:
  pull_request:
    types: [opened, synchronize, reopened, edited]
  push:
    branches: [main]
  workflow_dispatch:
    inputs:
      pr-title:
        description: Título de la PR que se valida.
        required: true
        type: string

permissions:
  contents: read

jobs:
  commit-format:
    name: Commit format
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7
        with:
          fetch-depth: 0
          persist-credentials: false
      - uses: lanuzalorenzo/core/actions/commit-format@v1.12
        with:
          event-name: ${{ github.event_name == 'workflow_dispatch' && 'pull_request' || github.event_name }}
          pr-title: ${{ github.event_name == 'workflow_dispatch' && inputs.pr-title || github.event.pull_request.title }}
          before-sha: ${{ github.event.before }}
          after-sha: ${{ github.event.after }}
```

| Entrada | Por defecto | Qué hace |
|---|---|---|
| `event-name` | obligatorio | Tipo de evento de GitHub: en `pull_request` valida `pr-title`; en `push`, los commits del rango. |
| `pr-title` | vacío | Título de la pull request que se valida. |
| `before-sha` | vacío | SHA anterior del push; si no existe en el clon, se revisa todo el historial alcanzable. |
| `after-sha` | vacío | SHA nuevo del push. |

El job debe llamarse `Commit format` para que el ruleset lo exija. El hook local `commit-msg` aplica el mismo criterio antes de crear el commit. El disparador `workflow_dispatch` permite que el auto-merge de Dependabot revalide el título ya normalizado a `chore(deps): bump ...`, porque cambiar el título con `GITHUB_TOKEN` no dispara `pull_request: edited`. Si GitHub crea una PR de reversión titulada `Revert "..."`, retitúlala con un tipo permitido (`fix` o `chore`, por ejemplo): `Revert` y `Merge` no son asuntos válidos.

## Workflows

### `sitio-estatico.yml`

Compone y publica un sitio estático: escanea secretos, comprueba la documentación, descarga la identidad, ejecuta el build del consumidor, comprueba enlaces y sube el directorio publicado a Pages. El consumidor conserva su disparador, su concurrencia y sus permisos. Si `version-file` fija una etiqueta anterior a la última publicada, el job falla con el mensaje de la acción y no llega a publicar.

```yaml
jobs:
  sitio:
    uses: lanuzalorenzo/core/.github/workflows/sitio-estatico.yml@v1.13
    permissions:
      actions: read
      contents: read
      pages: write
      id-token: write
    with:
      build: python3 scripts/build.py --check
      enlaces-skip: src
      enlaces-sitio: _site
      preparar: bash scripts/preparar-sitio.sh
      publicar: _site
```

| Entrada | Por defecto | Qué hace |
|---|---|---|
| `build` | obligatorio | Comando que construye y verifica el sitio. |
| `version-file` | `identidad.version` | Fichero con la versión `X.Y.Z` del paquete. |
| `docs-skip` | vacío | Directorios que no se revisan en la documentación, separados por comas. |
| `enlaces-skip` | vacío | Directorios del repositorio que no se revisan. |
| `enlaces-sitio` | vacío | Ruta del sitio generado sobre la que comprobar enlaces. |
| `preparar` | vacío | Comando que prepara el directorio de publicación. |
| `publicar` | vacío | Directorio que se publica; vacío desactiva Pages. |

### `checks.yml`

Workflow reutilizable con las comprobaciones de enlaces y de documentación. Acepta `root` y `skip`.

```yaml
jobs:
  checks:
    uses: lanuzalorenzo/core/.github/workflows/checks.yml@v1.13
    with:
      root: .
```

### `dotnet.yml`

Compila, verifica el formato y ejecuta las pruebas de una solución .NET. Publica el `.trx` como artefacto.

```yaml
jobs:
  build:
    uses: lanuzalorenzo/core/.github/workflows/dotnet.yml@v1.13
    with:
      solution: EcommerceApi.sln
```

| Entrada | Por defecto | Qué hace |
|---|---|---|
| `solution` | `EcommerceApi.sln` | Solución o proyecto que se compila. |
| `dotnet-version` | `10.0.x` | SDK que se instala. |
| `run-format` | `true` | Verifica el formato con `dotnet format`. |

Las tareas de seguridad que dependen del código, del umbral o de los permisos del consumidor se ejecutan con las acciones `sast` y `scan`; lo que cambia es qué se analiza, con qué umbral y quién concede `security-events: write`. La revisión de dependencias de un pull request sigue en su repositorio. El escaneo de secretos no depende del código: se centraliza aquí. La lectura estática de un `Dockerfile` tampoco: no construye ni usa credenciales. Construir y publicar una imagen es mecánica común y vive aquí; el consumidor decide qué imagen publica, con qué credenciales y qué permisos concede.

## Identidad

La cabecera, el pie, la navegación, los botones y los tokens de la marca viven en [`identidad/`](identidad/LEEME.md). Una web no guarda el paquete en Git: la acción `identidad` lo descarga en `_identidad/` desde la etiqueta fijada y comprueba sus huellas. El workflow `sitio-estatico.yml` reúne el alta de esa identidad, el build, los enlaces y la publicación en Pages; el consumidor solo aporta su comando de construcción y su directorio publicado. La preview compone una página con la propia plantilla:

```bash
python3 identidad/verificar.py
python3 identidad/preview.py --check
```

## Crear un repositorio

El procedimiento para dar de alta un repositorio —qué pieza usar, licencia y titular, generación, CI, comprobaciones y primer push— está en [`docs/crear-un-repositorio.md`](docs/crear-un-repositorio.md). Un repositorio nace de una plantilla o de un esqueleto con la línea base, no de una copia de otro.

## Publicar un repositorio

El procedimiento para pasar un repositorio de privado a público —historial, licencia, datos, metadatos, línea base, protección y enlaces— está en [`docs/publicar-un-repositorio.md`](docs/publicar-un-repositorio.md). Las acciones de este repositorio son la parte mecánica de esa línea base.

## Versiones y dependencias

El criterio sobre la versión de .NET, las actualizaciones mayores y las dependencias directas y transitivas está en el [ADR-0001](docs/adr/0001-plataforma-y-dependencias.md); el procedimiento, en [`docs/versiones-y-dependencias.md`](docs/versiones-y-dependencias.md).

## Verificación

```bash
python3 actions/check-links/check_links.py . --skip tests/fixtures
python3 actions/check-links/check_links.py tests/fixtures/ok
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
GITHUB_WORKSPACE="$PWD" START_SCRIPT=tests/fixtures/e2e/start.sh \
  WAIT_URLS=http://127.0.0.1:8099/ WORKING_DIRECTORY=tests/fixtures/e2e \
  TEST_COMMAND="node check.mjs" bash actions/browser-e2e/browser_e2e.sh
```

El workflow `selftest.yml` repite las comprobaciones de enlaces y documentación sobre el repositorio y las fixtures, ejecuta `tests/test_check_docs.py` y la fixture `docs/ok` por la acción, el contrato de `sast`, `scan`, `regla-rama` y `commit-format`, la prueba de comportamiento de `regla-rama` y la de `commit-format` con sus casos válidos e inválidos, analiza el repositorio con `sast` con subida (`sast`) y sin subida (`sast-sin-subida`), prueba las fixtures de `check-linea-base` y la acción contra la fixture completa, exige que `broken/` devuelva código 1, hace lo mismo con `broken-usepam/`, `broken-apk-options/` y `scan/config/broken`, prueba la acción de interfaz contra un servicio mínimo, comprueba que una URL que no responde devuelve 1, verifica la capa de identidad —versión, huellas, preview y ejemplo— con su contrato de fallo, descarga la última etiqueta publicada con `actions/identidad` y exige el fallo de una anterior y de una inexistente. `compileall` es una comprobación local de sintaxis; el workflow no la ejecuta.

## Versionado

- `v1.13` añade la acción `check-docs`; `v1.12` añade la acción `commit-format` y las entradas `estandar` y `sin-contenedor` en `regla-rama`; `v1.11` añade a `identidad` la comprobación de que la etiqueta fijada es la última publicada; `v1.10` añade la acción `identidad` y el workflow `sitio-estatico`; `v1.9` añade `check-linea-base`; `v1.8`, `check-platform`; `v1.7`, `regla-rama` y `load` en `container-publish`; `v1.6`, `sast` y `scan`; `v1.5`, `browser-e2e`. Los consumidores fijan una etiqueta y Dependabot la sube; para fijar por seguridad, usa el SHA del commit.
- La capa de identidad usa su propia serie, `identidad-vX.Y.Z`. `identidad-v2.3.0` añade los tokens operativos cerrados, los componentes `ui-*` y las utilidades de estado; `identidad-v2.2.1` coloca el botón «Cerrar» del árbol al principio en móvil; `identidad-v2.2.0` añade el marco de página (`.frame`), los puntos de extensión de la plantilla —`cuerpo`, `head_extra`, `antes_cabecera`, `atributos_cuerpo` y `scripts`— y la nav que aporta el consumidor; `identidad-v2.1.0` añadió las acciones de nav y el segundo árbol, y `identidad-v2.0.0` la trajo desde la web. No comparte la serie `v1.x` de las acciones ni la bloquea: un cambio incompatible de la capa sube su mayor, no el de las acciones.
- Un cambio incompatible abre `v2`; no se mueve una etiqueta publicada.

Licencia: MIT.
