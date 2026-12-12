#!/usr/bin/env bash
# Launch the JSON Rover backend and leave the operator in its MAVProxy console.
set -euo pipefail
ws="$(cd "$(dirname "$0")" && pwd)"
sitl_tools="${XDG_DATA_HOME:-$HOME/.local/share}/inspection-sitl"
rover="${ARDUROVER_BIN:-$ws/3rdparty/ardupilot/build/sitl/bin/ardurover}"
[[ -x "$rover" ]] || rover="${ARDUROVER_BIN:-$sitl_tools/bin/ardurover}"
mavproxy="${MAVPROXY_BIN:-$(command -v mavproxy.py || true)}"
mavproxy="${mavproxy:-$sitl_tools/venv/bin/mavproxy.py}"
if [[ ! -x "$rover" || ! -x "$mavproxy" ]]; then
    echo "Install the Rover SITL executable and MAVProxy as described in README.md." >&2
    exit 1
fi
default_file="$ws/3rdparty/ardupilot/Tools/autotest/default_params/rover.parm"
[[ -f "$default_file" ]] || { echo "Initialize the ardupilot submodule first." >&2; exit 1; }
mkdir -p "$ws/sitl/inspection"
cd "$ws/sitl/inspection"
"$rover" --model JSON --speedup 1 --slave 0 --home 47.840640,10.619944,740,90 \
    --defaults "$default_file,$ws/wildthumper.parm" \
    --serial0 tcp:0:wait > ardurover.log 2>&1 &
rover_pid=$!
trap 'kill "$rover_pid" 2>/dev/null || true; wait "$rover_pid" 2>/dev/null || true' EXIT
"$mavproxy" --master=tcp:127.0.0.1:5760 --retries=40 --cmd="set requireexit True" \
    --out=udp:127.0.0.1:14550 --out=udp:127.0.0.1:14551 "$@"
