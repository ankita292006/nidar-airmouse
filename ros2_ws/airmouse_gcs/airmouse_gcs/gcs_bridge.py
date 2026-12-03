import json

import rclpy
from rclpy.node import Node
import requests
from std_msgs.msg import String


BACKEND_URL = 'https://nidar-airmouse.onrender.com/telemetry'


class GCSBridge(Node):

    def __init__(self):
        super().__init__('gcs_bridge')

        self.telemetry_publisher = self.create_publisher(
            String,
            '/airmouse/gcs/telemetry',
            10
        )

        self.status_publisher = self.create_publisher(
            String,
            '/airmouse/gcs/backend_status',
            10
        )

        self.timer = self.create_timer(2.0, self.fetch_telemetry)

        self.get_logger().info(
            'NIDAR GCS bridge started. Connecting to FastAPI backend.'
        )

    def fetch_telemetry(self):
        try:
            response = requests.get(BACKEND_URL, timeout=5)
            response.raise_for_status()

            telemetry = response.json()

            if not isinstance(telemetry, dict):
                raise ValueError('Unexpected telemetry response format')

            telemetry_msg = String()
            telemetry_msg.data = json.dumps(telemetry)
            self.telemetry_publisher.publish(telemetry_msg)

            status_msg = String()
            status_msg.data = 'BACKEND_CONNECTED'
            self.status_publisher.publish(status_msg)

        except (requests.RequestException, ValueError) as error:
            status_msg = String()
            status_msg.data = 'BACKEND_DISCONNECTED'
            self.status_publisher.publish(status_msg)

            self.get_logger().warning(
                f'Backend request failed: {error}'
            )


def main(args=None):
    rclpy.init(args=args)
    node = GCSBridge()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
