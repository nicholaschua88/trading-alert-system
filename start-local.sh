#!/usr/bin/env bash
set -euo pipefail

project_dir="$(cd "$(dirname "$0")" && pwd)"
python_bin="$project_dir/.venv/bin/python"
pid_file="$project_dir/.northstar-local.pid"

if [[ ! -x "$python_bin" ]]; then
  python_bin="python3"
fi

cleanup() {
  kill "$api_pid" "$ui_pid" 2>/dev/null || true
  rm -f "$pid_file"
}
trap cleanup EXIT INT TERM

echo "$$" > "$pid_file"

"$python_bin" "$project_dir/api_server.py" &
api_pid=$!
npm --prefix "$project_dir/ui" run dev &
ui_pid=$!

echo "Northstar dashboard: http://localhost:3000"
echo "Local API: http://127.0.0.1:8000"
wait
