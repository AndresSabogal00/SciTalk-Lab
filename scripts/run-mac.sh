#!/bin/bash
# SciTalk Lab — abrir la app en macOS:  bash scripts/run-mac.sh
cd "$(dirname "$0")/.."
if [ ! -x .venv/bin/python ]; then
    echo "Primero ejecuta la instalación:  bash scripts/setup-mac.sh"
    exit 1
fi
exec .venv/bin/python main.py
