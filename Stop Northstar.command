#!/usr/bin/env bash
set -u

project_dir="$(cd "$(dirname "$0")" && pwd)"
pid_file="$project_dir/.northstar-local.pid"

if [[ ! -f "$pid_file" ]]; then
  echo "Northstar is not running (no PID file found)."
  exit 0
fi

read -r server_pid < "$pid_file"
if [[ -z "${server_pid:-}" ]] || ! kill -0 "$server_pid" 2>/dev/null; then
  rm -f "$pid_file"
  echo "Northstar was already stopped."
  exit 0
fi

kill -TERM "$server_pid"
for _ in {1..10}; do
  kill -0 "$server_pid" 2>/dev/null || break
  sleep 1
done

if kill -0 "$server_pid" 2>/dev/null; then
  kill -KILL "$server_pid"
fi
rm -f "$pid_file"
echo "Northstar has stopped."
