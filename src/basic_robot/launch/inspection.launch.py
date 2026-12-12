"""Launch the Gazebo inspection bay and the live ROS representation of the rover."""

import math
import os
from pathlib import Path
import runpy
import tempfile
import xml.etree.ElementTree as ET

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument, EmitEvent, ExecuteProcess, OpaqueFunction,
    RegisterEventHandler, SetEnvironmentVariable,
)
from launch.conditions import IfCondition
from launch.event_handlers import OnProcessExit, OnShutdown
from launch.events import Shutdown
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def setup(context):
    share = Path(get_package_share_directory("basic_robot"))
    start_x = float(LaunchConfiguration("start_x").perform(context))
    if not math.isfinite(start_x):
        raise ValueError("start_x must be finite")

    build_model = runpy.run_path(str(share / "scripts" / "inspection_model.py"))["build_model"]
    sdf_text, urdf_text = build_model(share)
    rover = ET.fromstring(sdf_text).find("model")
    pose = rover.find("pose")
    if pose is None:
        pose = ET.SubElement(rover, "pose")
    pose.text = f"{start_x} 0 0.11 0 0 0"
    world = ET.parse(share / "worlds" / "inspection.sdf")
    world.find("world").append(rover)

    # Embed the complete rover before starting the server. This also avoids a
    # startup race between the ArduPilot sensor callbacks and a spawn service.
    run_dir = tempfile.TemporaryDirectory(prefix="inspection-")
    world_path = Path(run_dir.name) / "inspection.sdf"
    world.write(world_path, encoding="utf-8", xml_declaration=True)
    gazebo = ExecuteProcess(
        cmd=["gz", "sim", "-s", "-r", "-v", "3", str(world_path)],
        name="inspection_gazebo", output="screen",
    )
    gazebo_gui = ExecuteProcess(
        cmd=["gz", "sim", "-g", "-v", "3"], name="inspection_gazebo_gui",
        condition=IfCondition(LaunchConfiguration("gui")), output="screen",
    )
    resource_path = os.pathsep.join(filter(None, [
        str(share / "models"), str(share.parent), os.environ.get("GZ_SIM_RESOURCE_PATH"),
    ]))

    arm_topics = [
        f"/inspection/arm/j{joint}/command@std_msgs/msg/Float64]gz.msgs.Double"
        for joint in range(1, 7)
    ]
    bridge = Node(
        package="ros_gz_bridge", executable="parameter_bridge", name="inspection_bridge",
        arguments=[
            "/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock",
            "/inspection/joint_states@sensor_msgs/msg/JointState[gz.msgs.Model",
            "/inspection/odom@nav_msgs/msg/Odometry[gz.msgs.Odometry",
            "/inspection/tf@tf2_msgs/msg/TFMessage[gz.msgs.Pose_V",
            *arm_topics,
        ],
        remappings=[("/inspection/joint_states", "/joint_states"), ("/inspection/tf", "/tf")],
        output="screen",
    )
    controller = Node(
        package="basic_robot", executable="inspection_trajectory_server",
        parameters=[{"use_sim_time": True}], output="screen",
    )
    state = Node(
        package="robot_state_publisher", executable="robot_state_publisher",
        parameters=[{"robot_description": ParameterValue(urdf_text, value_type=str), "use_sim_time": True}],
        output="screen",
    )
    rviz = Node(
        package="rviz2", executable="rviz2", name="inspection_rviz",
        arguments=["-d", str(share / "rviz" / "inspection.rviz")],
        parameters=[{"use_sim_time": True}],
        condition=IfCondition(LaunchConfiguration("rviz")), output="screen",
    )

    def cleanup(context):
        run_dir.cleanup()

    return [
        SetEnvironmentVariable("GZ_SIM_RESOURCE_PATH", resource_path),
        SetEnvironmentVariable("GZ_IP", os.environ.get("GZ_IP") or "127.0.0.1"),
        RegisterEventHandler(OnShutdown(on_shutdown=[OpaqueFunction(function=cleanup)])),
        RegisterEventHandler(OnProcessExit(
            target_action=gazebo,
            on_exit=[EmitEvent(event=Shutdown(reason="Gazebo exited"))],
        )),
        gazebo, gazebo_gui, bridge, controller, state, rviz,
    ]


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument("gui", default_value="true", description="Open the Gazebo GUI."),
        DeclareLaunchArgument("rviz", default_value="true", description="Open the live TF view."),
        DeclareLaunchArgument("start_x", default_value="-0.75",
                              description="Starting X position in metres. Dock centre is 0."),
        OpaqueFunction(function=setup),
    ])
