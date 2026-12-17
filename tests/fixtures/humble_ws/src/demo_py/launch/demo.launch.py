from launch import LaunchDescription
from launch.actions import SetEnvironmentVariable
from launch_ros.actions import Node, PushRosNamespace


def generate_launch_description():
    return LaunchDescription([
        SetEnvironmentVariable('ROS_LOCALHOST_ONLY', '1'),
        PushRosNamespace('robot1'),
        Node(package='gazebo_ros', executable='spawn_entity.py', arguments=['-entity', 'bot']),
    ])
