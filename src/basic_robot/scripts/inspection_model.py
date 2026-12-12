#!/usr/bin/env python3
"""Build a mobile inspection rover from the course Wild Thumper and scaled PUMA.

build_model(package_share) returns (Gazebo SDF XML, RViz URDF XML). The URDF
is a display model derived from the exact link frames used in the simulation.
"""

import argparse
from math import radians
from pathlib import Path
import xml.etree.ElementTree as ET


PACKAGE_URI = "package://basic_robot/"
ROVER_URI = "model://wildthumper/"
ZERO_POSE = "0 0 0 0 0 0"


def add_arm_controllers(model):
    for index in range(1, 7):
        name = f"j{index}"
        controller = ET.SubElement(
            model, "plugin",
            filename="gz-sim-joint-position-controller-system",
            name="gz::sim::systems::JointPositionController",
        )
        ET.SubElement(controller, "joint_name").text = name
        ET.SubElement(controller, "topic").text = f"/inspection/arm/{name}/command"
        # Bounded position servo. Gazebo applies velocity commands in rad/s.
        ET.SubElement(controller, "use_velocity_commands").text = "true"
        ET.SubElement(controller, "cmd_max").text = "1.0"


def configure_rover(model):
    # The source SDF already requests feedback at joint/physics. Gazebo
    # Harmonic warns about the duplicate tag nested under ode.
    for ode in model.findall("joint/physics/ode"):
        duplicate = ode.find("provide_feedback")
        if duplicate is not None:
            ode.remove(duplicate)

    imu = model.find("joint[child='imu_link']")
    imu.set("name", "imu_mount")
    imu.set("type", "fixed")
    imu.remove(imu.find("axis"))

    telemetry = model.find("plugin[@name='gz::sim::systems::JointStatePublisher']")
    telemetry.find("topic").text = "/inspection/joint_states"
    odom = model.find("plugin[@name='gz::sim::systems::OdometryPublisher']")
    ET.SubElement(odom, "odom_topic").text = "/inspection/odom"
    ET.SubElement(odom, "tf_topic").text = "/inspection/tf"

    # ArduPilotPlugin passes these limits directly to its wheel velocity PID
    # as bounding torques (N m). Use symmetric limits for either direction.
    for control in model.findall("plugin[@name='ArduPilotPlugin']/control"):
        control.find("cmd_min").text = "-1.0"
        control.find("cmd_max").text = "1.0"


def urdf_origin(parent, pose):
    xyz_rpy = (pose.text if pose is not None else ZERO_POSE).split()
    angles = xyz_rpy[3:]
    if pose is not None and pose.get("degrees") == "true":
        angles = [str(radians(float(angle))) for angle in angles]
    ET.SubElement(parent, "origin", xyz=" ".join(xyz_rpy[:3]), rpy=" ".join(angles))


def urdf_visual(link, source):
    visual = ET.SubElement(link, "visual", name=source.get("name"))
    urdf_origin(visual, source.find("pose"))
    geometry = ET.SubElement(visual, "geometry")
    shape = next(iter(source.find("geometry")))
    if shape.tag == "mesh":
        uri = shape.findtext("uri").replace(ROVER_URI, PACKAGE_URI + "models/wildthumper/")
        ET.SubElement(geometry, "mesh", filename=uri, scale=shape.findtext("scale", "1 1 1"))
    else:
        ET.SubElement(geometry, shape.tag, **{item.tag: item.text for item in shape})
    rgba = source.findtext("material/diffuse")
    if rgba:
        material = ET.SubElement(visual, "material", name=source.get("name") + "_material")
        ET.SubElement(material, "color", rgba=rgba)


def rviz_description(model):
    robot = ET.Element("robot", name=model.get("name"))
    links = {link.get("name"): link for link in model.findall("link")}
    for name, source in links.items():
        link = ET.SubElement(robot, "link", name=name)
        for visual in source.findall("visual"):
            urdf_visual(link, visual)

    for source in model.findall("joint"):
        parent_name = source.findtext("parent")
        child_name = source.findtext("child")
        pose = source.find("pose")
        link_pose = links[child_name].find("pose")
        # These input models define the child frame at the joint and the joint
        # pose in its parent. Fail loudly if a future model changes convention.
        if pose is not None and pose.get("relative_to") != parent_name:
            raise ValueError(f"{source.get('name')} pose must be expressed in its parent frame")
        if link_pose is not None and (
            link_pose.get("relative_to") != source.get("name")
            or any(float(val) != 0.0 for val in link_pose.text.split())
        ):
            raise ValueError(f"Child frame {child_name} must coincide with its joint")

        joint_type = source.get("type")
        if child_name.endswith("wheel_link"):
            joint_type = "continuous"
        joint = ET.SubElement(robot, "joint", type=joint_type, name=source.get("name"))
        ET.SubElement(joint, "parent", link=parent_name)
        ET.SubElement(joint, "child", link=child_name)
        urdf_origin(joint, pose)
        if joint_type != "fixed":
            ET.SubElement(joint, "axis", xyz=source.findtext("axis/xyz"))
        if joint_type == "revolute":
            limits = source.find("axis/limit")
            ET.SubElement(joint, "limit", **{item.tag: item.text for item in limits})
    return robot


def build_model(package_share):
    """Assemble both descriptions from the installed or source basic_robot share."""
    package_share = Path(package_share).resolve()
    sdf = ET.parse(package_share / "models/wildthumper/model.sdf").getroot()
    model = sdf.find("model")
    model.set("name", "inspection_rover")
    configure_rover(model)
    arm = ET.parse(package_share / "models/inspection_arm.sdf").find("model")
    model.extend(arm)
    add_arm_controllers(model)
    robot = rviz_description(model)
    for uri in model.iter("uri"):
        if uri.text.startswith(PACKAGE_URI):
            uri.text = (package_share / uri.text[len(PACKAGE_URI):]).as_uri()
    ET.indent(sdf)
    ET.indent(robot)
    return ET.tostring(sdf, encoding="unicode"), ET.tostring(robot, encoding="unicode")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--share", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--sdf", type=Path, required=True)
    parser.add_argument("--urdf", type=Path, required=True)
    args = parser.parse_args()
    sdf, urdf = build_model(args.share)
    args.sdf.write_text(sdf, encoding="utf-8")
    args.urdf.write_text(urdf, encoding="utf-8")


if __name__ == "__main__":
    main()
