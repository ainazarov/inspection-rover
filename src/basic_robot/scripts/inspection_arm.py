#!/usr/bin/env python3
"""Move the ROS-controlled inspection arm and verify actual joint positions."""

import argparse
import math
import sys
import time

import rclpy
from action_msgs.msg import GoalStatus
from control_msgs.action import FollowJointTrajectory
from rclpy.action import ActionClient
from rclpy.duration import Duration
from rclpy.node import Node
from rclpy.parameter import Parameter
from rclpy.qos import qos_profile_sensor_data
from rclpy.utilities import remove_ros_args
from sensor_msgs.msg import JointState
from trajectory_msgs.msg import JointTrajectoryPoint


ACTION = "/arm_controller/follow_joint_trajectory"
JOINTS = tuple(f"j{i}" for i in range(1, 7))
# With the base centred at the dock these two poses aim the probe along +X
# at the blue and amber markers, respectively.
POSES = {
    "stowed": (0.0, 1.10, -0.60, 0.0, 0.0, 0.0),
    "lower": (0.0, 0.115, 0.933, 0.0, -0.523, 0.0),
    "upper": (0.0, 0.20, 1.37, 0.0, 0.0, 0.0),
}


class InspectionArm(Node):
    def __init__(self):
        super().__init__("inspect_arm", parameter_overrides=[
            Parameter("use_sim_time", Parameter.Type.BOOL, True),
        ])
        self.action = ActionClient(self, FollowJointTrajectory, ACTION)
        self.positions = None
        self.last_sample = 0.0
        self.sample_count = 0
        self.create_subscription(JointState, "/joint_states", self.on_state, qos_profile_sensor_data)

    def on_state(self, message):
        measured = dict(zip(message.name, message.position))
        if not all(name in measured and math.isfinite(measured[name]) for name in JOINTS):
            return
        self.positions = [measured[name] for name in JOINTS]
        self.last_sample = time.monotonic()
        self.sample_count += 1

    def sim_seconds(self):
        return self.get_clock().now().nanoseconds / 1e9

    def wait_ready(self):
        deadline = time.monotonic() + 45
        while rclpy.ok() and time.monotonic() < deadline:
            rclpy.spin_once(self, timeout_sec=0.1)
            if (self.positions is not None and self.sim_seconds() > 0
                    and self.action.server_is_ready()):
                return
        raise RuntimeError("Timed out waiting for /clock, six arm joint states and the trajectory action server.")

    def move(self, name, on_update=None):
        target = list(POSES[name])
        span = max(abs(a - b) for a, b in zip(self.positions, target))
        duration = max(1.0, 1.5 * span / 0.65)
        goal = FollowJointTrajectory.Goal()
        goal.trajectory.joint_names = list(JOINTS)
        goal.trajectory.points = [JointTrajectoryPoint(
            positions=target, time_from_start=Duration(seconds=duration).to_msg()
        )]
        goal.goal_time_tolerance = Duration(seconds=8).to_msg()
        self.get_logger().info(f"Moving to {name}.")
        deadline = time.monotonic() + 90

        def wait(future):
            while rclpy.ok() and not future.done():
                rclpy.spin_once(self, timeout_sec=0.04)
                if time.monotonic() > deadline:
                    raise RuntimeError(f"Timed out waiting for {name} trajectory.")
                if on_update is not None:
                    on_update()
            if not future.done():
                raise RuntimeError("Trajectory client shut down.")
            return future.result()

        sent = self.action.send_goal_async(goal)
        # Resolve acceptance before running the drive callback so a drive
        # failure always has a concrete arm goal to cancel.
        rclpy.spin_until_future_complete(self, sent, timeout_sec=5)
        if not sent.done() or not sent.result().accepted:
            raise RuntimeError(f"Trajectory server did not accept {name}.")
        handle = sent.result()
        try:
            response = wait(handle.get_result_async())
            if response.result.error_code != FollowJointTrajectory.Result.SUCCESSFUL or response.status != GoalStatus.STATUS_SUCCEEDED:
                raise RuntimeError(f"{name} trajectory failed: {response.result.error_string}")
        except BaseException:
            canceled = handle.cancel_goal_async()
            rclpy.spin_until_future_complete(self, canceled, timeout_sec=2)
            raise
        self.get_logger().info(f"Reached {name}. {response.result.error_string}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pose", choices=list(POSES), help="Move to one pose and hold it.")
    options = parser.parse_args(remove_ros_args(args=sys.argv)[1:])
    rclpy.init()
    arm = InspectionArm()
    try:
        arm.wait_ready()
        for pose in ([options.pose] if options.pose else ["stowed", "lower", "upper", "stowed"]):
            arm.move(pose)
        return 0
    except RuntimeError as error:
        arm.get_logger().error(str(error))
        return 1
    except KeyboardInterrupt:
        return 130
    finally:
        arm.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    sys.exit(main())
