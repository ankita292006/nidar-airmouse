import io
import math
import os
from pathlib import Path

import requests
import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, DurabilityPolicy, ReliabilityPolicy
from nav_msgs.msg import OccupancyGrid
from PIL import Image


class MapExporter(Node):

    def __init__(self):
        super().__init__('map_exporter')

        default_base = os.environ.get('NIDAR_GCS_URL', 'http://127.0.0.1:8000').rstrip('/')
        self.declare_parameter('map_topic', '/map')
        self.declare_parameter('output_dir', str(Path.home() / 'nidar_maps'))
        self.declare_parameter(
            'backend_url',
            f'{default_base}/map'
        )
        self.declare_parameter('save_interval_sec', 5.0)
        self.declare_parameter('arena_origin_x', -0.5)
        self.declare_parameter('arena_origin_y', 0.6)
        self.declare_parameter('arena_grid_size', 15)
        self.declare_parameter('grid_cell_size', 1.0)

        self.map_topic = self.get_parameter('map_topic').value
        self.output_dir = Path(self.get_parameter('output_dir').value).expanduser()
        self.backend_url = self.get_parameter('backend_url').value
        self.arena_origin_x = float(self.get_parameter('arena_origin_x').value)
        self.arena_origin_y = float(self.get_parameter('arena_origin_y').value)
        self.arena_grid_size = int(self.get_parameter('arena_grid_size').value)
        self.grid_cell_size = float(self.get_parameter('grid_cell_size').value)

        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.latest_map = None

        map_qos = QoSProfile(
            depth=1,
            durability=DurabilityPolicy.TRANSIENT_LOCAL,
            reliability=ReliabilityPolicy.RELIABLE
        )

        self.create_subscription(OccupancyGrid, self.map_topic, self.map_callback, map_qos)
        self.create_timer(float(self.get_parameter('save_interval_sec').value), self.save_map)
        self.get_logger().info(f'Map exporter listening on {self.map_topic} -> {self.backend_url}')

    def map_callback(self, msg):
        self.latest_map = msg

    def save_map(self):
        if self.latest_map is None:
            return

        msg = self.latest_map
        width = msg.info.width
        height = msg.info.height
        if width == 0 or height == 0 or len(msg.data) != width * height:
            return

        pixels = bytearray()
        for y in range(height - 1, -1, -1):
            for x in range(width):
                value = msg.data[y * width + x]
                if value < 0:
                    pixels.append(205)
                elif value >= 65:
                    pixels.append(0)
                else:
                    pixels.append(254)

        pgm_path = self.output_dir / 'map.pgm'
        yaml_path = self.output_dir / 'map.yaml'
        with pgm_path.open('wb') as file:
            file.write(f'P5\n{width} {height}\n255\n'.encode('ascii'))
            file.write(pixels)

        origin = msg.info.origin
        q = origin.orientation
        yaw = math.atan2(
            2.0 * (q.w * q.z + q.x * q.y),
            1.0 - 2.0 * (q.y * q.y + q.z * q.z)
        )

        yaml_text = (
            'image: map.pgm\n'
            'mode: trinary\n'
            f'resolution: {msg.info.resolution}\n'
            f'origin: [{origin.position.x}, {origin.position.y}, {yaw}]\n'
            'negate: 0\n'
            'occupied_thresh: 0.65\n'
            'free_thresh: 0.196\n'
        )
        yaml_path.write_text(yaml_text, encoding='utf-8')

        image = Image.frombytes('L', (width, height), bytes(pixels))
        image_buffer = io.BytesIO()
        image.save(image_buffer, format='PNG')
        image_buffer.seek(0)

        try:
            response = requests.post(
                self.backend_url,
                files={'file': ('map.png', image_buffer, 'image/png')},
                data={
                    'width': width,
                    'height': height,
                    'resolution': msg.info.resolution,
                    'origin_x': origin.position.x,
                    'origin_y': origin.position.y,
                    'origin_yaw': yaw,
                    'arena_origin_x': self.arena_origin_x,
                    'arena_origin_y': self.arena_origin_y,
                    'arena_grid_size': self.arena_grid_size,
                    'grid_cell_size': self.grid_cell_size
                },
                timeout=5.0
            )
            response.raise_for_status()
            self.get_logger().info('SLAM map uploaded successfully', throttle_duration_sec=10.0)
        except requests.RequestException as error:
            self.get_logger().warning(f'Map upload failed: {error}', throttle_duration_sec=10.0)


def main(args=None):
    rclpy.init(args=args)
    node = MapExporter()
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
