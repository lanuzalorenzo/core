#!/usr/bin/env bash
# Elige la última etiqueta identidad-vX.Y.Z de una lista `git ls-remote`.
#
# Uso:
#   git ls-remote --tags https://github.com/lanuzalorenzo/core 'refs/tags/identidad-v*' \
#     | bash ultima.sh
#
# Imprime la etiqueta mayor por versión —no alfabética— y sale 0. Si la entrada
# no trae ninguna `identidad-vX.Y.Z` válida, sale 1 sin imprimir nada. Ignora
# las líneas `^{}` que acompañan a las etiquetas anotadas. Requiere GNU sort
# (`sort -V`), disponible en Linux y en los runners de Actions.

set -euo pipefail

ultima="$(sed -n 's#^[0-9a-f]\{40\}[[:space:]]*refs/tags/\(identidad-v[0-9]\+\.[0-9]\+\.[0-9]\+\)$#\1#p' \
  | sort -V | tail -n1)"

if [ -z "$ultima" ]; then
  exit 1
fi

printf '%s\n' "$ultima"
