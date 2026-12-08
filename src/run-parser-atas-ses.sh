#!/usr/bin/env bash
# Roda um dos dois scripts, de qualquer diretório:
#   run-parser-atas-ses.sh extrai    [argumentos de extrai_codigo_ses.py]
#   run-parser-atas-ses.sh investiga [argumentos de investiga_atas.py]
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd -- "$SCRIPT_DIR/.." && pwd)"

case "${1:-}" in
  extrai) MODULO="parser_atas_ses.extrai_codigo_ses" ;;
  investiga) MODULO="parser_atas_ses.investiga_atas" ;;
  *) echo "Uso: $0 extrai|investiga [argumentos]" >&2; exit 2 ;;
esac
shift

# Prefere o Python do .venv do repositório, que tem as dependências instaladas.
if [ -x "$REPO_DIR/.venv/bin/python" ]; then
  PYTHON="$REPO_DIR/.venv/bin/python"
elif [ -x "$REPO_DIR/.venv/Scripts/python.exe" ]; then
  PYTHON="$REPO_DIR/.venv/Scripts/python.exe"
elif command -v python3 >/dev/null 2>&1; then
  PYTHON="python3"
else
  PYTHON="python"
fi

SRC="$SCRIPT_DIR"
# No WSL, o Python do Windows (.exe) não abre caminhos /mnt/c/...; converte para C:\...
if [[ "$PYTHON" == *.exe ]] && command -v wslpath >/dev/null 2>&1; then
  SRC="$(wslpath -w "$SRC")"
fi

PYTHONPATH="$SRC" PYTHONIOENCODING=utf-8 exec "$PYTHON" -m "$MODULO" "$@"
