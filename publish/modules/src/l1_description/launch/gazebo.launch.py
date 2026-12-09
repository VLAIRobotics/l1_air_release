# Copyright 2026.
# SPDX-License-Identifier: BSD-3-Clause

import os

import xacro
from ament_index_python.packages import get_package_share_directory
from launch import LaunchContext, LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, OpaqueFunction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


PACKAGE_NAME = "l1_description"


def _launch_nodes(context: LaunchContext):
    package_share = get_package_share_directory(PACKAGE_NAME)
    xacro_file = os.path.join(package_share, "urdf", "l1.urdf.xacro")
    robot_description = xacro.process_file(
        xacro_file,
        mappings={"ros2_control": "false", "use_fake_hardware": "true"},
    ).toxml()

    gazebo_share = get_package_share_directory("gazebo_ros")
    gazebo = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(gazebo_share, "launch", "gazebo.launch.py")
        ),
        launch_arguments={
            "world": context.perform_substitution(LaunchConfiguration("world")),
        }.items(),
    )

    return [
        gazebo,
        Node(
            package="robot_state_publisher",
            executable="robot_state_publisher",
            name="robot_state_publisher",
            output="screen",
            parameters=[
                {"robot_description": robot_description},
                {"use_sim_time": True},
            ],
        ),
        Node(
            package="gazebo_ros",
            executable="spawn_entity.py",
            name="spawn_l1",
            output="screen",
            arguments=["-topic", "robot_description", "-entity", "L1"],
        ),
    ]


def generate_launch_description():
    default_world = os.path.join(
        get_package_share_directory("gazebo_ros"), "worlds", "empty.world"
    )
    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "world",
                default_value=default_world,
                description="Absolute path to a Gazebo world file.",
            ),
            OpaqueFunction(function=_launch_nodes),
        ]
    )
