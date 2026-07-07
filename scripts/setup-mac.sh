#!/bin/bash
# SciTalk Lab — instalación en macOS (ejecutar una sola vez):
#   bash scripts/setup-mac.sh
set -e
cd "$(dirname "$0")/.."

echo "==> [1/4] Ollama"
if ! command -v ollama >/dev/null 2>&1 && [ ! -x /opt/homebrew/bin/ollama ] && [ ! -x /usr/local/bin/ollama ]; then
    if command -v brew >/dev/null 2>&1; then
        brew install ollama
    else
        echo "No se encontró Homebrew. Opciones:"
        echo "  a) Instala Homebrew:  https://brew.sh"
        echo "  b) O descarga Ollama: https://ollama.com/download y vuelve a ejecutar este script"
        exit 1
    fi
fi
OLLAMA="$(command -v ollama || echo /opt/homebrew/bin/ollama)"
[ -x "$OLLAMA" ] || OLLAMA=/usr/local/bin/ollama

echo "==> [2/4] Arrancando el servidor de Ollama"
if ! curl -s --max-time 2 http://localhost:11434/api/tags >/dev/null; then
    nohup "$OLLAMA" serve >/dev/null 2>&1 &
    sleep 3
fi

echo "==> [3/4] Descargando el modelo llama3.2 (~2 GB, solo la primera vez)"
"$OLLAMA" pull llama3.2

echo "==> [4/4] Entorno de Python"
PY=""
for cand in python3.12 python3.11 python3.13 python3.10; do
    if command -v "$cand" >/dev/null 2>&1; then PY="$cand"; break; fi
done
if [ -z "$PY" ]; then
    if command -v python3 >/dev/null 2>&1 && python3 -c 'import sys; sys.exit(0 if (3,10) <= sys.version_info < (3,14) else 1)'; then
        PY=python3
    else
        echo "Se necesita Python 3.10–3.13. Instálalo con:  brew install python@3.12"
        exit 1
    fi
fi
echo "    usando $($PY --version)"
if [ ! -x .venv/bin/python ]; then
    "$PY" -m venv .venv
fi
.venv/bin/pip install --upgrade pip -q
.venv/bin/pip install -r requirements.txt

echo ""
echo "✅ Listo. Para abrir la app:   bash scripts/run-mac.sh"
echo "   (la primera vez que uses el micrófono se descargará el modelo de voz, ~460 MB)"
