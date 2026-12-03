from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():

    return LaunchDescription([

        Node(
            package='airmouse_px4',
            executable='px4_bridge',
            name='px4_bridge',
            output='screen'
        ),

        Node(
            package='airmouse_gcs',
            executable='gcs_bridge',
            name='gcs_bridge',
            output='screen'
        ),

        Node(
            package='airmouse_perception',
            executable='perception_node',
            name='perception_node',
            output='screen'
        ),

        Node(
            package='airmouse_navigation',
            executable='navigation_node',
            name='navigation_node',
            output='screen'
        ),

    ])
