import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    config = os.path.join(get_package_share_directory('telemetry_sim'), 'config', 'telemetry.yaml')
    params = LaunchConfiguration('params')
    record = LaunchConfiguration('record')

    return LaunchDescription([
        DeclareLaunchArgument('params', default_value=config, description='Parameter YAML'),
        DeclareLaunchArgument('record', default_value='false', description='Record an MCAP bag'),
        Node(package='telemetry_sim', executable='fake_robot', parameters=[params], output='screen'),
        Node(package='telemetry_sim', executable='health_monitor', parameters=[params], output='screen'),
        ExecuteProcess(
            condition=IfCondition(record),
            cmd=['ros2', 'bag', 'record', '-s', 'mcap', '-o', '/ws/bags/telemetry',
                 '/odom', '/battery', '/diagnostics', '/telemetry/health'],
            output='screen'),
    ])
