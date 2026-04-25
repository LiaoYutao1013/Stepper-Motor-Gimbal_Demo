from typing import Optional

import rclpy
from rclpy.node import Node

from gimbal_interfaces.msg import GimbalCommand, GimbalState

from .conversion import AxisConversion, angle_deg_to_steps, speed_deg_to_steps_per_second, steps_to_angle_deg
from .protocol import format_enable, format_move, format_ping, format_status_request, format_stop, parse_state_frame

try:
    import serial
    from serial import SerialException
except ImportError:  # pragma: no cover - depends on runtime environment
    serial = None
    SerialException = Exception


class SerialBridgeNode(Node):
    def __init__(self) -> None:
        super().__init__('serial_bridge')

        self.declare_parameter('port', 'COM5')
        self.declare_parameter('baudrate', 115200)
        self.declare_parameter('timeout_s', 0.02)
        self.declare_parameter('status_poll_hz', 5.0)
        self.declare_parameter('serial_verbose', False)
        self.declare_parameter('steps_per_revolution', 200)
        self.declare_parameter('microsteps', 16)
        self.declare_parameter('yaw_gear_ratio', 1.0)
        self.declare_parameter('pitch_gear_ratio', 1.0)
        self.declare_parameter('yaw_home_deg', 0.0)
        self.declare_parameter('pitch_home_deg', 0.0)
        self.declare_parameter('yaw_direction_sign', 1.0)
        self.declare_parameter('pitch_direction_sign', 1.0)

        self.port = str(self.get_parameter('port').value)
        self.baudrate = int(self.get_parameter('baudrate').value)
        self.timeout_s = float(self.get_parameter('timeout_s').value)
        self.status_poll_hz = float(self.get_parameter('status_poll_hz').value)
        self.serial_verbose = bool(self.get_parameter('serial_verbose').value)
        self.steps_per_revolution = int(self.get_parameter('steps_per_revolution').value)
        self.microsteps = int(self.get_parameter('microsteps').value)

        self.yaw_axis = AxisConversion(
            steps_per_revolution=self.steps_per_revolution,
            microsteps=self.microsteps,
            gear_ratio=float(self.get_parameter('yaw_gear_ratio').value),
            home_angle_deg=float(self.get_parameter('yaw_home_deg').value),
            direction_sign=float(self.get_parameter('yaw_direction_sign').value),
        )
        self.pitch_axis = AxisConversion(
            steps_per_revolution=self.steps_per_revolution,
            microsteps=self.microsteps,
            gear_ratio=float(self.get_parameter('pitch_gear_ratio').value),
            home_angle_deg=float(self.get_parameter('pitch_home_deg').value),
            direction_sign=float(self.get_parameter('pitch_direction_sign').value),
        )

        self.serial_port: Optional['serial.Serial'] = None
        self.last_enable_state: Optional[bool] = None
        self.state_publisher = self.create_publisher(GimbalState, '/gimbal/mcu_state', 10)
        self.create_subscription(GimbalCommand, '/gimbal/command', self.on_command, 10)
        self.create_timer(1.0, self.ensure_connection)
        self.create_timer(1.0 / max(self.status_poll_hz, 1.0), self.poll_status)
        self.create_timer(0.02, self.read_serial)

        self.get_logger().info('serial_bridge ready')

    def ensure_connection(self) -> None:
        if self.serial_port is not None:
            return

        if serial is None:
            self.get_logger().error('pyserial is not installed; serial_bridge is inactive')
            return

        try:
            self.serial_port = serial.Serial(self.port, self.baudrate, timeout=self.timeout_s)
            self.get_logger().info(f'opened serial port {self.port} @ {self.baudrate}')
            self.write_line(format_ping())
        except SerialException as exc:
            self.serial_port = None
            self.get_logger().warning(f'failed to open serial port {self.port}: {exc}')

    def on_command(self, msg: GimbalCommand) -> None:
        if self.serial_port is None:
            return

        if self.last_enable_state != msg.enable_motors:
            if not msg.enable_motors:
                self.write_line(format_stop())
            self.write_line(format_enable(msg.enable_motors))
            self.last_enable_state = msg.enable_motors

        if not msg.enable_motors:
            return

        yaw_steps = angle_deg_to_steps(msg.yaw_deg, self.yaw_axis)
        pitch_steps = angle_deg_to_steps(msg.pitch_deg, self.pitch_axis)
        yaw_rate = max(speed_deg_to_steps_per_second(msg.yaw_speed_dps, self.yaw_axis), 1)
        pitch_rate = max(speed_deg_to_steps_per_second(msg.pitch_speed_dps, self.pitch_axis), 1)

        self.write_line(format_move(yaw_steps, pitch_steps, yaw_rate, pitch_rate))

    def poll_status(self) -> None:
        if self.serial_port is None:
            return
        self.write_line(format_status_request())

    def read_serial(self) -> None:
        if self.serial_port is None:
            return

        try:
            while self.serial_port.in_waiting > 0:
                raw_line = self.serial_port.readline()
                if not raw_line:
                    break
                line = raw_line.decode('utf-8', errors='replace').strip()
                if not line:
                    continue
                self.handle_serial_line(line)
        except (SerialException, OSError) as exc:
            self.get_logger().warning(f'serial read failed, closing port: {exc}')
            self.close_serial()

    def handle_serial_line(self, line: str) -> None:
        if self.serial_verbose:
            self.get_logger().info(f'[serial] {line}')

        state = parse_state_frame(line)
        if state is None:
            return

        msg = GimbalState()
        msg.stamp = self.get_clock().now().to_msg()
        msg.yaw_deg = float(steps_to_angle_deg(state.yaw_steps, self.yaw_axis))
        msg.pitch_deg = float(steps_to_angle_deg(state.pitch_steps, self.pitch_axis))
        msg.yaw_target_deg = msg.yaw_deg
        msg.pitch_target_deg = msg.pitch_deg
        msg.tracking = bool(state.yaw_busy or state.pitch_busy)
        msg.mode = 'MCU_ENABLED' if state.enabled else 'MCU_DISABLED'
        self.state_publisher.publish(msg)

    def write_line(self, line: str) -> None:
        if self.serial_port is None:
            return

        try:
            self.serial_port.write(line.encode('utf-8'))
        except (SerialException, OSError) as exc:
            self.get_logger().warning(f'serial write failed, closing port: {exc}')
            self.close_serial()

    def close_serial(self) -> None:
        if self.serial_port is None:
            return
        try:
            self.serial_port.close()
        except (SerialException, OSError):
            pass
        self.serial_port = None
        self.last_enable_state = None


def main(args=None) -> None:
    rclpy.init(args=args)
    node = SerialBridgeNode()
    try:
        rclpy.spin(node)
    finally:
        node.close_serial()
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
