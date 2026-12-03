import rclpy
from rclpy.node import Node
from std_msgs.msg import String


class NavigationNode(Node):

    def __init__(self):
        super().__init__('navigation_node')

        self.status_publisher = self.create_publisher(
            String,
            '/airmouse/navigation/status',
            10
        )

        self.status_timer = self.create_timer(
            1.0,
            self.publish_status
        )

        self.get_logger().info(
            'NIDAR navigation node started. Navigation status: IDLE.'
        )

    def publish_status(self):
        msg = String()
        msg.data = 'IDLE'
        self.status_publisher.publish(msg)


def main(args=None):
    rclpy.init(args=args)
    node = NavigationNode()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
