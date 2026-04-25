from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    default_config = PathJoinSubstitution(
        [FindPackageShare('gimbal_control'), 'config', 'gimbal_params.yaml']
    )

    config_file = LaunchConfiguration('config_file')
    use_demo = LaunchConfiguration('use_demo')
    use_vision = LaunchConfiguration('use_vision')

    return LaunchDescription(
        [
            DeclareLaunchArgument('config_file', default_value=default_config),
            DeclareLaunchArgument('use_demo', default_value='false'),
            DeclareLaunchArgument('use_vision', default_value='false'),
            Node(
                package='gimbal_control',
                executable='tracking_controller',
                name='tracking_controller',
                output='screen',
                parameters=[config_file],
            ),
            Node(
                package='gimbal_control',
                executable='serial_bridge',
                name='serial_bridge',
                output='screen',
                parameters=[config_file],
            ),
            Node(
                package='gimbal_control',
                executable='demo_target_publisher',
                name='demo_target_publisher',
                output='screen',
                parameters=[config_file],
                condition=IfCondition(use_demo),
            ),
            Node(
                package='gimbal_vision',
                executable='vision_tracker',
                name='vision_tracker',
                output='screen',
                parameters=[config_file],
                condition=IfCondition(use_vision),
            ),
        ]
    )
