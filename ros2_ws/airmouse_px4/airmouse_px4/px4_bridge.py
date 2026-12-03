import rclpy
from rclpy.node import Node
from std_msgs.msg import String


class PX4Bridge(Node):

    def __init__(self):
        super().__init__('px4_bridge')

        self.publisher = self.create_publisher(
            String,
            '/airmouse/px4/connection_status',
            10
        )

        self.timer = self.create_timer(1.0, self.publish_status)

        self.get_logger().info(
            'NIDAR PX4 bridge started. Waiting for PX4 connection.'
        )

    def publish_status(self):
        msg = String()
        msg.data = 'DISCONNECTED'
        self.publisher.publish(msg)


def main(args=None):
    rclpy.init(args=args)

    node = PX4Bridge()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
