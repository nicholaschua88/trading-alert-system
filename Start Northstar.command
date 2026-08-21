#!/usr/bin/env bash
set -u

project_dir="$(cd "$(dirname "$0")" && pwd)"
pid_file="$project_dir/.northstar-local.pid"
log_file="$project_dir/northstar-local.log"

if [[ -f "$pid_file" ]]; then
  read -r running_pid < "$pid_file"
  if [[ -n "${running_pid:-}" ]] && kill -0 "$running_pid" 2>/dev/null; then
    echo "Northstar is already running (PID $running_pid)."
    [[ "${NORTHSTAR_NO_OPEN:-0}" == "1" ]] || open "http://localhost:3000"
    exit 0
  fi
fi

nohup "$project_dir/start-local.sh" > "$log_file" 2>&1 &
server_pid=$!
echo "$server_pid" > "$pid_file"

echo "Starting Northstar…"
for _ in {1..30}; do
  if curl -fsS --max-time 1 "http://localhost:3000" >/dev/null 2>&1; then
    echo "Northstar is ready at http://localhost:3000"
    [[ "${NORTHSTAR_NO_OPEN:-0}" == "1" ]] || open "http://localhost:3000"
    exit 0
  fi
  if ! kill -0 "$server_pid" 2>/dev/null; then
    echo "Northstar failed to start. See: $log_file"
    exit 1
  fi
  sleep 1
done

echo "Northstar is still starting. See: $log_file"
exit 1
