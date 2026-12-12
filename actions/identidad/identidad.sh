#!/usr/bin/env bash
# Descarga el paquete de identidad de core en la etiqueta fijada y comprueba
# sus huellas. Se usa desde la acción compuesta `identidad` y desde los scripts
# locales de los consumidores, con el mismo contrato.
#
#   VERSION=identidad-v2.2.0 DESTINO=_identidad REPO=lanuzalorenzo/core \
#     bash identidad.sh
#
# Sale 0 si la etiqueta es la última publicada, descarga y verifica; 1 si la
# fijada es anterior a la última, no existe, falta un archivo o una huella no
# cuadra. `ultima.sh` debe estar junto a este script.

set -euo pipefail

VERSION="${INPUT_VERSION:-${VERSION:-}}"
DESTINO="${INPUT_DESTINO:-${DESTINO:-_identidad}}"
REPO="${INPUT_REPO:-${REPO:-lanuzalorenzo/core}}"
RAIZ="${WORKSPACE:-$PWD}"

if [[ ! "$VERSION" =~ ^identidad-v[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
  echo "identidad: versión inválida '$VERSION'; se espera identidad-vX.Y.Z" >&2
  exit 1
fi

aqui="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
ultima_script="$aqui/ultima.sh"
if [ ! -f "$ultima_script" ]; then
  echo "identidad: falta ultima.sh junto a identidad.sh; descarga ambos del mismo commit" >&2
  exit 1
fi

# Una sola consulta sirve para saber si la etiqueta fijada existe y cuál es la
# última publicada. Comparar evita que un consumidor quede una versión por
# detrás sin que el CI lo diga.
refs="$(git ls-remote --tags "https://github.com/$REPO" 'refs/tags/identidad-v*')" || {
  echo "identidad: no se pudieron consultar las etiquetas de $REPO" >&2
  exit 1
}
ultima="$(printf '%s\n' "$refs" | bash "$ultima_script")" || {
  echo "identidad: $REPO no tiene ninguna etiqueta identidad-vX.Y.Z publicada" >&2
  exit 1
}
if printf '%s\n' "$refs" | awk -v ref="refs/tags/$VERSION" '$2 == ref { encontrada = 1 } END { exit !encontrada }'; then
  if [ "$VERSION" != "$ultima" ]; then
    echo "identidad: $VERSION está desactualizada; la última etiqueta publicada es $ultima." >&2
    echo "identidad: sube identidad.version a ${ultima#identidad-v} y re-sincroniza el paquete." >&2
    exit 1
  fi
fi

# Se descarga por el commit de la etiqueta y no por su nombre: raw.githubusercontent
# cachea el 404 de una etiqueta recién creada para rutas sueltas. Si la etiqueta
# es anotada, ls-remote devuelve el objeto tag; se prefiere su commit pelado.
refs="$(git ls-remote --tags "https://github.com/$REPO" \
  "refs/tags/$VERSION" "refs/tags/$VERSION^{}")"
commit="$(printf '%s\n' "$refs" \
  | sed -n 's/^\([0-9a-f]\{40\}\)[[:space:]]*refs\/tags\/.*\^{}$/\1/p' \
  | head -n1)"
if [ -z "$commit" ]; then
  commit="$(printf '%s\n' "$refs" | awk 'NF {print $1; exit}')"
fi
if [ -z "$commit" ]; then
  echo "identidad: la etiqueta $VERSION no existe en $REPO" >&2
  exit 1
fi

base="https://raw.githubusercontent.com/$REPO/$commit/identidad"
temporal="$(mktemp -d)"
trampa() { rm -rf "$temporal"; }
trap trampa EXIT

for fichero in identidad.css plantilla.tpl shell.py menu.js marca-tile.svg SHA256SUMS VERSION LEEME.md; do
  curl -sSfL --retry 3 --connect-timeout 10 --max-time 60 \
    "$base/$fichero" -o "$temporal/$fichero" || {
    echo "identidad: no se pudo descargar $fichero de $VERSION" >&2
    exit 1
  }
done

(cd "$temporal" && sha256sum -c SHA256SUMS --quiet) || {
  echo "identidad: las huellas de $VERSION no cuadran" >&2
  exit 1
}

# El destino no puede salir del workspace: `rm -rf` sobre una ruta arbitraria
# del sistema borraría fuera del checkout.
if [[ "$DESTINO" = /* ]]; then
  echo "identidad: el destino debe ser relativo al workspace" >&2
  exit 1
fi
raiz_real="$(cd "$RAIZ" && pwd)"
destino="$(realpath -m -- "$raiz_real/$DESTINO")"
case "$destino" in
  "$raiz_real"/*) ;;
  *)
    echo "identidad: el destino $DESTINO queda fuera del workspace" >&2
    exit 1
    ;;
esac
rm -rf "$destino"
mkdir -p "$(dirname "$destino")"
mv "$temporal" "$destino"
trap - EXIT

echo "identidad: $VERSION instalada en $DESTINO"
