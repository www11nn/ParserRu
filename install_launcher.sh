#!/bin/bash
set -euo pipefail

if [[ "$(uname -s)" != Darwin ]]; then
  echo 'Установщик предназначен для macOS.' >&2
  exit 1
fi
project="$HOME/PriceMonitor"
python="$project/.venv/bin/python"
assets="$(cd "$(dirname "$0")" && pwd)"
appdir="$HOME/Applications"
app="$appdir/ПарсерРу.app"
[[ -x "$python" && -f "$project/desktop.py" ]] || { echo 'Не найдены desktop.py или виртуальное окружение PriceMonitor.' >&2; exit 1; }
[[ -f "$assets/PriceMonitor.icns" ]] || { echo 'Не найдена иконка.' >&2; exit 1; }
"$python" -c 'import webview, flask' || { echo 'Не установлены зависимости приложения.' >&2; exit 1; }
mkdir -p "$appdir"
tmp="$(mktemp -d "$appdir/.pricemonitor-build.XXXXXX")"
trap 'rm -rf "$tmp"' EXIT
/usr/bin/osacompile -o "$tmp/ПарсерРу.app" <<'APPLESCRIPT'
on run
    set projectPath to (POSIX path of (path to home folder)) & "PriceMonitor"
    set pythonPath to projectPath & "/.venv/bin/python"
    set scriptPath to projectPath & "/desktop.py"
    set logPath to projectPath & "/launcher.log"
    try
        do shell script "/bin/test -x " & quoted form of pythonPath & " && /bin/test -f " & quoted form of scriptPath
        do shell script "cd " & quoted form of projectPath & " && /usr/bin/nohup " & quoted form of pythonPath & " " & quoted form of scriptPath & " > " & quoted form of logPath & " 2>&1 < /dev/null &"
    on error errMsg
        display dialog "Не удалось запустить ПарсерРу: " & errMsg buttons {"OK"} default button "OK" with icon stop
    end try
end run
APPLESCRIPT
bundle="$tmp/ПарсерРу.app"
plist="$bundle/Contents/Info.plist"
cp "$assets/PriceMonitor.icns" "$bundle/Contents/Resources/PriceMonitor.icns"
set_key() {
  /usr/libexec/PlistBuddy -c "Set :$1 $2" "$plist" 2>/dev/null || /usr/libexec/PlistBuddy -c "Add :$1 string $2" "$plist"
}
set_key CFBundleIconFile PriceMonitor.icns
set_key CFBundleName ПарсерРу
set_key CFBundleDisplayName ПарсерРу
set_key CFBundleIdentifier local.parserru.launcher
/usr/bin/codesign --force --sign - "$bundle"
if [[ -e "$app" ]]; then
  backup="$appdir/ParserRu-backup-$(date +%Y%m%d-%H%M%S).app"
  mv "$app" "$backup"
  echo "Старая оболочка сохранена: $backup"
fi
mv "$bundle" "$app"
/usr/bin/touch "$app"
echo "Готово: $app"
/usr/bin/open -R "$app"
