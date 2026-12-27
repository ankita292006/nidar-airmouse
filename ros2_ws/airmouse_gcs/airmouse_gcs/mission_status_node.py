import json
import os
import time

import requests
import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool, Int32, String


BASE_PROGRESS = {
    'INIT': 0.0,
    'READY': 0.0,
    'TAKEOFF': 12.0,
    'EXPLORE': 25.0,
    'RETURN_EXIT': 88.0,
    'LAND': 95.0,
    'DONE': 100.0
}


def _derive_command_url(mission_url: str) -> str:
    base = mission_url.rstrip('/')
    if base.endswith('/mission'):
        base = base[:-len('/mission')]
    return f'{base}/command'


class MissionStatusNode(Node):

    def __init__(self):
        super().__init__('mission_status_node')

        default_base = os.environ.get('NIDAR_GCS_URL', 'http://127.0.0.1:8000').rstrip('/')
        self.declare_parameter(
            'backend_url',
            f'{default_base}/mission'
        )
        self.declare_parameter('command_url', '')

        self.backend_url = str(self.get_parameter('backend_url').value)
        cmd_param = str(self.get_parameter('command_url').value).strip()
        self.command_url = cmd_param or _derive_command_url(self.backend_url)

        self.state = None
        self.failsafe_status = 'NOMINAL'
        self.survivors = 0
        self.survivor_list = []
        self.last_state_time = 0.0
        self.mission_start_mono = None
        self.last_elapsed_sec = 0
        self.last_command_id = 0
        self._cmd_initialized = False

        self.start_pub = self.create_publisher(Bool, '/airmouse/start', 10)
        self.abort_pub = self.create_publisher(Bool, '/airmouse/abort', 10)
        self.recall_pub = self.create_publisher(Bool, '/airmouse/recall', 10)
        self.link_ok_pub = self.create_publisher(Bool, '/airmouse/gcs_link_ok', 10)

        self.create_subscription(String, '/airmouse/mission_state', self.state_callback, 10)
        self.create_subscription(String, '/airmouse/failsafe_status', self.failsafe_callback, 10)
        self.create_subscription(Int32, '/airmouse/survivor_count', self.survivor_callback, 10)
        self.create_subscription(String, '/airmouse/survivors', self.survivor_list_callback, 10)

        self.create_timer(2.0, self.send_status)
        self.create_timer(1.0, self.poll_command)

        self.get_logger().info(
            f'Mission & command bridge started -> {self.backend_url} (cmd: {self.command_url})'
        )

    def state_callback(self, msg):
        new_state = msg.data.strip().upper()
        now = time.monotonic()
        if new_state == 'INIT':
            self.mission_start_mono = None
            self.last_elapsed_sec = 0
        elif new_state in ('TAKEOFF', 'EXPLORE', 'RETURN_EXIT', 'LAND'):
            if self.mission_start_mono is None:
                self.mission_start_mono = now
            self.last_elapsed_sec = int(max(0.0, now - self.mission_start_mono))
        elif new_state == 'DONE' and self.mission_start_mono is not None:
            self.last_elapsed_sec = int(max(0.0, now - self.mission_start_mono))

        self.state = new_state
        self.last_state_time = now

    def failsafe_callback(self, msg):
        self.failsafe_status = msg.data.strip().upper()

    def survivor_callback(self, msg):
        self.survivors = max(0, int(msg.data))

    def survivor_list_callback(self, msg):
        try:
            parsed = json.loads(msg.data)
            if isinstance(parsed, list):
                self.survivor_list = parsed
        except (ValueError, TypeError):
            pass

    def _compute_progress(self) -> float:
        if self.state == 'EXPLORE':
            return min(85.0, 25.0 + min(self.survivors, 6) * 10.0)
        return BASE_PROGRESS.get(self.state, 0.0)

    def send_status(self):
        if self.state is None:
            return
        if time.monotonic() - self.last_state_time > 5.0:
            return

        if self.mission_start_mono is not None and self.state in (
            'TAKEOFF', 'EXPLORE', 'RETURN_EXIT', 'LAND'
        ):
            self.last_elapsed_sec = int(max(0.0, time.monotonic() - self.mission_start_mono))

        payload = {
            'status': self.state,
            'progress': self._compute_progress(),
            'survivors': self.survivors,
            'elapsed_sec': self.last_elapsed_sec,
            'survivor_list': self.survivor_list,
            'failsafe_status': self.failsafe_status
        }

        try:
            response = requests.post(self.backend_url, json=payload, timeout=2.0)
            response.raise_for_status()
            self.link_ok_pub.publish(Bool(data=True))
            self.get_logger().info(
                f'Mission status sent: {self.state} ({self.survivors}/6 survivors)',
                throttle_duration_sec=5.0
            )
        except requests.RequestException as error:
            self.link_ok_pub.publish(Bool(data=False))
            self.get_logger().warning(
                f'Mission backend connection failed: {error}',
                throttle_duration_sec=5.0
            )

    def poll_command(self):
        try:
            response = requests.get(self.command_url, timeout=2.0)
            if response.status_code != 200:
                self.link_ok_pub.publish(Bool(data=False))
                return
            self.link_ok_pub.publish(Bool(data=True))
            data = response.json()
            cmd_id = int(data.get('id', 0))
            action = str(data.get('action', 'NONE')).strip().upper()
            if not self._cmd_initialized:
                self.last_command_id = cmd_id
                self._cmd_initialized = True
                return
            if cmd_id <= self.last_command_id:
                return
            self.last_command_id = cmd_id

            if action == 'START':
                self.get_logger().info('GCS START command received -> publishing /airmouse/start')
                self.start_pub.publish(Bool(data=True))
            elif action == 'RECALL':
                self.get_logger().warn('GCS RECALL command received -> publishing /airmouse/recall (RTH)')
                self.recall_pub.publish(Bool(data=True))
            elif action in ('ABORT', 'STOP'):
                self.get_logger().warn(f'GCS {action} command received -> publishing /airmouse/abort')
                self.abort_pub.publish(Bool(data=True))
        except (requests.RequestException, ValueError, TypeError):
            self.link_ok_pub.publish(Bool(data=False))


def main(args=None):
    rclpy.init(args=args)
    node = MissionStatusNode()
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
