# Inspection Rover

Drive a six-wheel Wild Thumper to an inspection panel in Gazebo. ArduPilot Rover
SITL receives steering and throttle from MAVProxy. ROS 2 moves a compact PUMA
arm to the blue and amber markers and checks its measured joint angles.
The white transverse line marks the docking position of the chassis centre.

[Watch the showcase (MP4)](docs/inspection-pass.mp4) · [Read the laboratory report (PDF, Russian)](docs/inspection-report.pdf)

[![Six-wheel rover pointing its probe at the inspection panel](docs/inspection-rover.png)](docs/inspection-pass.mp4)

In a live test the rover drove 0.75 m while unfolding its arm. At the stop check
its chassis centre was 3 mm from the docking line. A second test turned and
braked with the arm extended. Across 532 odometry samples, peak absolute roll
was 1.16° and peak absolute pitch was 1.88°.

## Build on Ubuntu 22.04

Use ROS 2 Humble and Gazebo Harmonic. Enable the Ubuntu, ROS 2 and Gazebo
package repositories for Jammy. Install the matching Humble/Harmonic bridge.
The paths below are relative to the root of this Git checkout.

```bash
git clone https://github.com/ainazarov/inspection-rover.git
cd inspection-rover
git submodule update --init --depth 1 3rdparty/ardupilot 3rdparty/ardupilot_gazebo
sudo apt install build-essential cmake pkg-config rapidjson-dev libgz-sim8-dev \
    gz-sim8-cli libgz-sim8-plugins libgz-rendering8-ogre2 libgz-physics7-dartsim \
    ros-humble-ros-base ros-humble-example-interfaces ros-humble-robot-state-publisher \
    ros-humble-ros-gzharmonic-bridge ros-humble-ros-gzharmonic-sim ros-humble-rviz2 \
    ros-humble-ament-lint-auto ros-humble-ament-lint-common ros-humble-control-msgs \
    ros-humble-trajectory-msgs python3-colcon-common-extensions \
    python3-venv tmux
source /opt/ros/humble/setup.bash
cmake -S tools/inspection-plugin -B build/inspection-plugin -DCMAKE_BUILD_TYPE=Release
cmake --build build/inspection-plugin --parallel 2
colcon build
source install/setup.bash
```

The plugin build compiles the pinned upstream ArduPilotPlugin against Harmonic.
For the flight controller, use an existing source build at
`3rdparty/ardupilot/build/sitl/bin/ardurover`, or install the official x86-64
Linux SITL release and MAVProxy as follows.

```bash
sitl_tools="$HOME/.local/share/inspection-sitl"
mkdir -p "$sitl_tools/bin"
curl -fL https://firmware.ardupilot.org/Rover/stable-4.7.3/SITL_x86_64_linux_gnu/ardurover \
    -o "$sitl_tools/bin/ardurover"
echo "612ad9af57ba0f1fe4240a9ba293a12a80b0b2963a1f792eb520126b6e2a5e4a  $sitl_tools/bin/ardurover" | sha256sum --check
chmod +x "$sitl_tools/bin/ardurover"
python3 -m venv "$sitl_tools/venv"
"$sitl_tools/venv/bin/pip" install 'MAVProxy==1.8.75' future
```

## Run the inspection

On native Ubuntu 22.04, run the commands below from the built workspace.
On WSL with a newer Ubuntu release, clone under your Linux home directory.
Run `sudo ./wsl-humble.sh --setup` from the checkout to install a Jammy
environment with Humble, Harmonic and WSLg support. Enter it with
`./wsl-humble.sh bash` and run the submodule, build and SITL setup steps above.
On the demonstration PC, `wsl -d Ubuntu-26.04 -u root -- robotics-jammy bash`
opens the configured workspace from PowerShell.

```bash
tmux new-session -s inspection-sitl './inspection-start.sh'
```

The launcher opens Gazebo and RViz2, waits for the inspection world, then runs
`sitl-start.sh` in the same terminal. The SITL backend loads both the Rover
defaults and `wildthumper.parm`. Wait for the MAVProxy vehicle heartbeat and
the estimator to initialize. To enter ROS commands, open a second Jammy
terminal in the workspace and run `source install/setup.bash`. For a repeatable
pass, run `ros2 run basic_robot inspection_pass` in this second terminal.
It operates the live MAVProxy console, deploys the arm on the approach and
uses chassis odometry to stop. Pass `--return-to-start` to reverse back after
inspection. Reattach to a detached console with `tmux attach -t inspection-sitl`.
Type `exit` at the MAVProxy prompt to close the simulation. The table below
shows the equivalent manual controls.

| Operator action | Command |
| --- | --- |
| Select manual driving in MAVProxy | `mode MANUAL` |
| Centre steering and throttle, then arm | `rc 1 1500`, `rc 3 1500`, `arm throttle` |
| Start a slow approach | `rc 3 1550` |
| Stop at the white line | `rc 3 1500` |
| Steer while driving, then centre | `rc 1 1570`, then `rc 1 1500` |
| Unfold toward the blue marker during approach | `ros2 run basic_robot inspect_arm --pose lower` |
| Point at the amber marker | `ros2 run basic_robot inspect_arm --pose upper` |
| Fold for travel | `ros2 run basic_robot inspect_arm --pose stowed` |
| Neutralize and disarm in MAVProxy | `rc 3 1500`, `disarm` |

### Model and grading checks

* **Build** — Use `colcon build` on a fresh checkout. The package installs its
  assets with CMake and resolves them through the ament package share.
* **Kinematics** — A fixed joint mounts the PUMA pedestal on `top_chassis_link`.
  The arm has six revolute joints and a coloured probe. Both the Gazebo and RViz
  descriptions are generated from the same link and joint frames. Use RViz's
  TF display or `ros2 run tf2_ros tf2_echo base_link tool_tip` to inspect the chain.
* **Physics** — The arm uses 40% of the reference PUMA's linear dimensions.
  Its links weigh 1.184 kg in total and its probe weighs 0.012 kg. Check spawn,
  steady stance, clearance, braking and a moving turn with the arm extended.
* **Control** — ArduPilot's JSON interface drives the six wheel actuators.
  Six Gazebo position controllers subscribe to ROS-to-Gazebo bridges on
  `/inspection/arm/j1/command` through `/inspection/arm/j6/command`. The arm
  program interpolates each move and checks the measured error before advancing.
  The public ROS 2 action is `/arm_controller/follow_joint_trajectory`
  (`control_msgs/action/FollowJointTrajectory`). Driving while unfolding
  demonstrates simultaneous control.
* **Visualization** — Gazebo publishes simulation time, joint states and chassis
  odometry. RViz2 displays the robot in the odometry frame. Inspect feedback
  with `ros2 topic echo --once /joint_states` and
  `ros2 topic echo --once /inspection/odom`.

## Course baseline

This project extends [asmaslov/ros2_ws](https://github.com/asmaslov/ros2_ws).
The original Wild Thumper, PUMA meshes and ROS 2 teaching packages are included
with their Git history. [Course examples](docs/course-examples.md)
