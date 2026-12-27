import io
import json
import math
import os
import time

import requests
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from nav_msgs.msg import Odometry
from sensor_msgs.msg import Image as RosImage
from std_msgs.msg import Float32, Float32MultiArray, String

try:
    from PIL import Image as PilImage
except ImportError:
    PilImage = None


def _derive_endpoint(url: str, suffix: str) -> str:
    base = url.rstrip('/')
    if base.endswith('/telemetry'):
        base = base[:-len('/telemetry')]
    return f'{base}{suffix}'


class GCSBridge(Node):

    def __init__(self):
        super().__init__('gcs_bridge')

        default_base = os.environ.get('NIDAR_GCS_URL', 'http://127.0.0.1:8000').rstrip('/')
        self.declare_parameter(
            'backend_url',
            f'{default_base}/telemetry'
        )
        self.declare_parameter('camera_url', '')
        self.declare_parameter('publish_interval_sec', 1.0)
        self.declare_parameter('camera_interval_sec', 0.5)
        self.declare_parameter('data_timeout_sec', 3.0)

        self.backend_url = str(self.get_parameter('backend_url').value)
        cam_param = str(self.get_parameter('camera_url').value).strip()
        self.camera_url = cam_param or _derive_endpoint(self.backend_url, '/camera')
        self.interval = float(self.get_parameter('publish_interval_sec').value)
        self.camera_interval = float(self.get_parameter('camera_interval_sec').value)
        self.timeout = float(self.get_parameter('data_timeout_sec').value)

        self.px4_state = None
        self.altitude = None
        self.speed = None
        self.pos_x = 0.0
        self.pos_y = 0.0
        self.yaw = 0.0
        self.front_obs = None
        self.left_obs = None
        self.right_obs = None
        self.avoidance_status = 'CLEAR'
        self.failsafe_status = 'NOMINAL'

        self.px4_time = 0.0
        self.altitude_time = 0.0
        self.odom_time = 0.0
        self.last_camera_upload = 0.0

        self.create_subscription(String, '/airmouse/px4_state', self.px4_callback, 10)
        self.create_subscription(Float32, '/airmouse/altitude_est', self.altitude_callback, 10)
        self.create_subscription(Odometry, '/odom', self.odom_callback, qos_profile_sensor_data)
        self.create_subscription(Float32MultiArray, '/airmouse/obstacle_info', self.obstacle_callback, 10)
        self.create_subscription(String, '/airmouse/avoidance_status', self.avoidance_callback, 10)
        self.create_subscription(String, '/airmouse/failsafe_status', self.failsafe_callback, 10)
        self.create_subscription(
            RosImage, '/airmouse/camera/image', self.camera_callback, qos_profile_sensor_data
        )

        self.timer = self.create_timer(self.interval, self.send_telemetry)
        self.get_logger().info(
            f'GCS telemetry & camera bridge started -> {self.backend_url} (cam: {self.camera_url})'
        )

    def px4_callback(self, msg):
        try:
            self.px4_state = json.loads(msg.data)
            self.px4_time = time.monotonic()
        except json.JSONDecodeError:
            self.get_logger().warning('Invalid PX4 JSON received')

    def altitude_callback(self, msg):
        self.altitude = float(msg.data)
        self.altitude_time = time.monotonic()

    def obstacle_callback(self, msg):
        if len(msg.data) >= 3:
            f, l, r = float(msg.data[0]), float(msg.data[1]), float(msg.data[2])
            self.front_obs = round(f, 2) if math.isfinite(f) else None
            self.left_obs = round(l, 2) if math.isfinite(l) else None
            self.right_obs = round(r, 2) if math.isfinite(r) else None

    def avoidance_callback(self, msg):
        self.avoidance_status = msg.data.strip().upper()

    def failsafe_callback(self, msg):
        self.failsafe_status = msg.data.strip().upper()

    def odom_callback(self, msg):
        pos = msg.pose.pose.position
        q = msg.pose.pose.orientation
        self.pos_x = float(pos.x)
        self.pos_y = float(pos.y)
        self.yaw = math.atan2(
            2.0 * (q.w * q.z + q.x * q.y),
            1.0 - 2.0 * (q.y * q.y + q.z * q.z)
        )
        if self.altitude is None:
            self.altitude = max(0.0, float(pos.z))
            self.altitude_time = time.monotonic()

        velocity = msg.twist.twist.linear
        self.speed = math.sqrt(
            velocity.x ** 2 + velocity.y ** 2 + velocity.z ** 2
        )
        self.odom_time = time.monotonic()

    def camera_callback(self, msg: RosImage):
        if PilImage is None:
            return
        now = time.monotonic()
        if now - self.last_camera_upload < self.camera_interval:
            return
        if msg.width <= 0 or msg.height <= 0 or not msg.data:
            return
        try:
            enc = msg.encoding.lower()
            raw = bytes(msg.data)
            if enc == 'rgb8':
                img = PilImage.frombytes('RGB', (msg.width, msg.height), raw)
            elif enc == 'bgr8':
                img = PilImage.frombytes('RGB', (msg.width, msg.height), raw)
                r, g, b = img.split()
                img = PilImage.merge('RGB', (b, g, r))
            else:
                return
            img = img.resize((480, 360))
            buf = io.BytesIO()
            img.save(buf, format='JPEG', quality=72)
            buf.seek(0)
            self.last_camera_upload = now
            requests.post(
                self.camera_url,
                files={'file': ('frame.jpg', buf, 'image/jpeg')},
                timeout=2.0
            )
        except Exception as error:
            self.get_logger().warning(
                f'Camera frame upload failed: {error}',
                throttle_duration_sec=10.0
            )

    def send_telemetry(self):
        now = time.monotonic()
        if self.px4_state is None or not self.px4_state.get('connected', False):
            return
        if self.px4_state.get('battery_pct', -1) < 0:
            return
        if self.altitude is None or self.speed is None:
            return
        if (
            now - self.px4_time > self.timeout
            or now - self.altitude_time > self.timeout
            or now - self.odom_time > self.timeout
        ):
            return

        payload = {
            'altitude': round(self.altitude, 2),
            'speed': round(self.speed, 2),
            'battery': float(self.px4_state['battery_pct']),
            'x': round(self.pos_x, 2),
            'y': round(self.pos_y, 2),
            'yaw': round(self.yaw, 3),
            'front_obs': self.front_obs,
            'left_obs': self.left_obs,
            'right_obs': self.right_obs,
            'avoidance_status': self.avoidance_status,
            'failsafe_status': self.failsafe_status
        }

        try:
            response = requests.post(self.backend_url, json=payload, timeout=2.0)
            response.raise_for_status()
            self.get_logger().info(
                'Real telemetry sent to GCS backend',
                throttle_duration_sec=5.0
            )
        except requests.RequestException as error:
            self.get_logger().warning(
                f'Backend connection failed: {error}',
                throttle_duration_sec=5.0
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
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
