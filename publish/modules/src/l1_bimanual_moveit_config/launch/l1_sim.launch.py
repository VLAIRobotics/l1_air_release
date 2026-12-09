"""Whole L1 model with the original dual-arm control interfaces."""
import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from moveit_configs_utils import MoveItConfigsBuilder


def setup(context):
    scene = LaunchConfiguration('scene').perform(context)
    controller = LaunchConfiguration('controller').perform(context)
    rviz = LaunchConfiguration('rviz').perform(context) == 'true'
    if LaunchConfiguration('hardware').perform(context) == 'real':
        left = LaunchConfiguration('left_can_interface').perform(context)
        right = LaunchConfiguration('right_can_interface').perform(context)
        if not left or not right or left == right:
            raise ValueError('Real dual-arm control requires explicit distinct left/right CAN interfaces')
    share = get_package_share_directory('l1_bimanual_moveit_config')
    description = os.path.join(get_package_share_directory('l1_description'), 'urdf', 'l1.urdf.xacro')
    config = (MoveItConfigsBuilder('l1', package_name='l1_bimanual_moveit_config')
              .robot_description(file_path=description, mappings={'ros2_control': 'true', 'use_fake_hardware': str(LaunchConfiguration('hardware').perform(context) == 'fake').lower(), 'freeze_base': 'true', 'left_can_interface': LaunchConfiguration('left_can_interface').perform(context), 'right_can_interface': LaunchConfiguration('right_can_interface').perform(context)})
              .robot_description_semantic(file_path='config/l1.srdf')
              .robot_description_kinematics(file_path='config/kinematics.yaml')
              .joint_limits(file_path='config/joint_limits.yaml')
              .trajectory_execution(file_path='config/moveit_controllers.yaml')
              .planning_pipelines(pipelines=['ompl'], default_planning_pipeline='ompl')
              .to_moveit_configs())
    params = config.to_dict()
    nodes = [Node(package='robot_state_publisher', executable='robot_state_publisher', name='robot_state_publisher',
                  output='screen', parameters=[config.robot_description]),
             Node(package='controller_manager', executable='ros2_control_node', output='screen',
                  parameters=[config.robot_description, os.path.join(share, 'config', 'ros2_controllers.yaml')])]
    selected = 'joint_trajectory_controller' if controller == 'trajectory' else 'forward_position_controller'
    nodes.append(Node(package='controller_manager', executable='spawner', output='screen',
                      arguments=['joint_state_broadcaster', 'left_' + selected, 'right_' + selected,
                                 'left_gripper_controller', 'right_gripper_controller', '-c', '/controller_manager',
                                 '--controller-manager-timeout', '30']))
    if scene == 'moveit':
        if controller != 'trajectory':
            raise ValueError('L1 MoveIt requires trajectory controller')
        nodes.append(Node(package='moveit_ros_move_group', executable='move_group',
                          output='screen', parameters=[params]))
    if scene == 'moveit' or rviz:
        nodes.append(Node(package='rviz2', executable='rviz2', output='screen',
                          arguments=['-d', os.path.join(share, 'config', 'moveit.rviz')], parameters=[params]))
    return nodes


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('hardware', default_value='fake', choices=['fake', 'real']),
        DeclareLaunchArgument('left_can_interface', default_value=''),
        DeclareLaunchArgument('right_can_interface', default_value=''),
        DeclareLaunchArgument('scene', default_value='moveit', choices=['control', 'moveit']),
        DeclareLaunchArgument('controller', default_value='trajectory', choices=['trajectory', 'position']),
        DeclareLaunchArgument('rviz', default_value='false', choices=['true', 'false']),
        OpaqueFunction(function=setup)])
