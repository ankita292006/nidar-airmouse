import rclpy
from rclpy.node import Node
from std_msgs.msg import String


class PerceptionNode(Node):

    def __init__(self):
        super().__init__('perception_node')

        self.status_publisher = self.create_publisher(
            String,
            '/airmouse/perception/status',
            10
        )

        self.sensor_subscription = self.create_subscription(
            String,
            '/airmouse/sensors/raw',
            self.process_sensor_data,
            10
        )

        self.sensor_data_received = False
        self.status_timer = self.create_timer(1.0, self.publish_status)

        self.get_logger().info(
            'NIDAR perception node started. Waiting for sensor data.'
        )

    def process_sensor_data(self, msg):
        self.get_logger().info(f'Received sensor data: {msg.data}')
        self.sensor_data_received = True

    def publish_status(self):
        msg = String()
        msg.data = (
            'SENSOR_DATA_RECEIVED'
            if self.sensor_data_received
            else 'NO_SENSOR_DATA'
        )
        self.status_publisher.publish(msg)


def main(args=None):
    rclpy.init(args=args)
    node = PerceptionNode()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
