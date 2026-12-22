#!/bin/bash
set -euo pipefail
src="$(cd "$(dirname "$0")" && pwd)"
root="$HOME/PriceMonitor"
mkdir -p "$root"
if [[ "$src" == "$root" ]]; then echo 'Распакуйте архив в Downloads, отдельно от рабочей папки.' >&2; exit 1; fi
if [[ ! -x "$root/.venv/bin/python" ]]; then
  python3 -m venv "$root/.venv"
fi
py="$root/.venv/bin/python"
if ! "$py" -c 'import flask, flask_wtf, bs4, webview' 2>/dev/null; then
  "$py" -m pip install -r "$src/requirements.txt"
fi
"$py" "$src/install_project.py" "$root"
cd "$root"
if [[ "$(uname -s)" == Darwin && ! -d "$HOME/Applications/ПарсерРу.app" ]]; then
  bash install_launcher.sh
fi
echo 'ПарсерРу готов. Откройте приложение из Finder или выполните .venv/bin/python desktop.py'
