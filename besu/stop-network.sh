#!/usr/bin/env bash
# Останов узлов Besu, запущенных start-network.sh
cd "$(dirname "$0")"
for f in data/node*/pid; do
  [ -f "$f" ] && kill "$(cat "$f")" 2>/dev/null || true
  rm -f "$f"
done
# На Windows процессы java запускаются через besu.bat — завершаем их по имени окна/командной строке.
if command -v taskkill >/dev/null 2>&1; then
  powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"name='java.exe'\" | Where-Object { \$_.CommandLine -like '*besu*' } | ForEach-Object { Stop-Process -Id \$_.ProcessId -Force }" 2>/dev/null || true
fi
echo "Узлы остановлены."
