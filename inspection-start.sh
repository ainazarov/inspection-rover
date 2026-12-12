#!/usr/bin/env bash
# Run from the ROS/Gazebo environment in a foreground terminal.
set -eo pipefail
ws="$(cd "$(dirname "$0")" && pwd)"
cd "$ws"
source install/setup.bash
export GZ_IP="${GZ_IP:-127.0.0.1}"
export GZ_SIM_SYSTEM_PLUGIN_PATH="$ws/build/inspection-plugin${GZ_SIM_SYSTEM_PLUGIN_PATH:+:$GZ_SIM_SYSTEM_PLUGIN_PATH}"
[[ -r "$ws/build/inspection-plugin/libArduPilotPlugin.so" ]] || {
    echo 'Build the ArduPilot Gazebo plugin first (see README.md).' >&2; exit 1;
}
mkdir -p sitl/inspection
echo "Opening Gazebo and RViz2. Simulation log: $ws/sitl/inspection/simulation.log"
setsid ros2 launch basic_robot inspection.launch.py "$@" </dev/null >sitl/inspection/simulation.log 2>&1 &
launch_pid=$!
stop_simulation() {
    # Gazebo creates additional process groups. Restrict cleanup to the session
    # started above so closing this demo also closes its two WSLg windows.
    pkill -TERM -s "$launch_pid" 2>/dev/null || true
    for ((attempt=0; attempt<40; ++attempt)); do
        pgrep -s "$launch_pid" >/dev/null || break
        sleep 0.1
    done
    pkill -KILL -s "$launch_pid" 2>/dev/null || true
    wait "$launch_pid" 2>/dev/null || true
}
trap stop_simulation EXIT
# The world and plugin must have loaded before starting the JSON backend.
for ((attempt=0; attempt<90; ++attempt)); do
    kill -0 "$launch_pid" 2>/dev/null || { wait "$launch_pid"; exit 1; }
    if gz service -l | grep -Fx /world/inspection/control >/dev/null; then
        ./sitl-start.sh
        exit $?
    fi
    sleep 1
done
echo "Timed out waiting for the Gazebo inspection world." >&2
exit 1
