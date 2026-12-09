# Copyright 2026.
# SPDX-License-Identifier: BSD-3-Clause

import os

import xacro
from ament_index_python.packages import get_package_share_directory
from launch import LaunchContext, LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


PACKAGE_NAME = "l1_description"


def _launch_nodes(context: LaunchContext):
    package_share = get_package_share_directory(PACKAGE_NAME)
    xacro_file = os.path.join(package_share, "urdf", "l1.urdf.xacro")
    robot_description = xacro.process_file(
        xacro_file,
        mappings={
            "ros2_control": context.perform_substitution(
                LaunchConfiguration("ros2_control")
            ),
            "use_fake_hardware": context.perform_substitution(
                LaunchConfiguration("use_fake_hardware")
            ),
        },
    ).toxml()

    rviz_config = os.path.join(package_share, "rviz", "l1.rviz")

    return [
        Node(
            package="robot_state_publisher",
            executable="robot_state_publisher",
            name="robot_state_publisher",
            output="screen",
            parameters=[{"robot_description": robot_description}],
        ),
        Node(
            package="joint_state_publisher_gui",
            executable="joint_state_publisher_gui",
            name="joint_state_publisher_gui",
            condition=IfCondition(LaunchConfiguration("use_joint_state_publisher_gui")),
        ),
        Node(
            package="rviz2",
            executable="rviz2",
            name="rviz2",
            output="screen",
            arguments=["--display-config", rviz_config],
            condition=IfCondition(LaunchConfiguration("use_rviz")),
        ),
    ]


def generate_launch_description():
    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "ros2_control",
                default_value="false",
                description="Include the optional ros2_control block.",
            ),
            DeclareLaunchArgument(
                "use_fake_hardware",
                default_value="true",
                description="Use the fake ros2_control hardware interface.",
            ),
            DeclareLaunchArgument(
                "use_joint_state_publisher_gui",
                default_value="true",
                description="Start joint_state_publisher_gui.",
            ),
            DeclareLaunchArgument(
                "use_rviz",
                default_value="true",
                description="Start RViz2.",
            ),
            OpaqueFunction(function=_launch_nodes),
        ]
    )
