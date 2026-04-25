from typing import Optional, Tuple

import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data

from gimbal_interfaces.msg import GimbalCommand, GimbalState, TargetPixel


def clamp(value: float, minimum: float, maximum: float) -> float:
    return max(minimum, min(value, maximum))


class TrackingControllerNode(Node):
    def __init__(self) -> None:
        super().__init__('tracking_controller')

        self.declare_parameter('control_rate_hz', 30.0)
        self.declare_parameter('image_width', 640)
        self.declare_parameter('image_height', 480)
        self.declare_parameter('camera_hfov_deg', 62.0)
        self.declare_parameter('camera_vfov_deg', 48.0)
        self.declare_parameter('center_bias_x_px', 0.0)
        self.declare_parameter('center_bias_y_px', 0.0)
        self.declare_parameter('yaw_gain', 1.0)
        self.declare_parameter('pitch_gain', 1.0)
        self.declare_parameter('yaw_deadband_px', 8.0)
        self.declare_parameter('pitch_deadband_px', 8.0)
        self.declare_parameter('yaw_min_deg', -160.0)
        self.declare_parameter('yaw_max_deg', 160.0)
        self.declare_parameter('pitch_min_deg', -30.0)
        self.declare_parameter('pitch_max_deg', 60.0)
        self.declare_parameter('yaw_max_speed_deg_s', 90.0)
        self.declare_parameter('pitch_max_speed_deg_s', 90.0)
        self.declare_parameter('lost_target_timeout_s', 0.5)
        self.declare_parameter('axis_sign_yaw', 1.0)
        self.declare_parameter('axis_sign_pitch', -1.0)
        self.declare_parameter('startup_yaw_deg', 0.0)
        self.declare_parameter('startup_pitch_deg', 0.0)
        self.declare_parameter('enable_motors_on_start', True)
        self.declare_parameter('disable_motors_on_target_loss', False)
        self.declare_parameter('return_to_home_on_target_loss', False)

        self.control_rate_hz = float(self.get_parameter('control_rate_hz').value)
        self.image_width = int(self.get_parameter('image_width').value)
        self.image_height = int(self.get_parameter('image_height').value)
        self.camera_hfov_deg = float(self.get_parameter('camera_hfov_deg').value)
        self.camera_vfov_deg = float(self.get_parameter('camera_vfov_deg').value)
        self.center_bias_x_px = float(self.get_parameter('center_bias_x_px').value)
        self.center_bias_y_px = float(self.get_parameter('center_bias_y_px').value)
        self.yaw_gain = float(self.get_parameter('yaw_gain').value)
        self.pitch_gain = float(self.get_parameter('pitch_gain').value)
        self.yaw_deadband_px = float(self.get_parameter('yaw_deadband_px').value)
        self.pitch_deadband_px = float(self.get_parameter('pitch_deadband_px').value)
        self.yaw_min_deg = float(self.get_parameter('yaw_min_deg').value)
        self.yaw_max_deg = float(self.get_parameter('yaw_max_deg').value)
        self.pitch_min_deg = float(self.get_parameter('pitch_min_deg').value)
        self.pitch_max_deg = float(self.get_parameter('pitch_max_deg').value)
        self.yaw_max_speed_deg_s = float(self.get_parameter('yaw_max_speed_deg_s').value)
        self.pitch_max_speed_deg_s = float(self.get_parameter('pitch_max_speed_deg_s').value)
        self.lost_target_timeout_s = float(self.get_parameter('lost_target_timeout_s').value)
        self.axis_sign_yaw = float(self.get_parameter('axis_sign_yaw').value)
        self.axis_sign_pitch = float(self.get_parameter('axis_sign_pitch').value)
        self.startup_yaw_deg = float(self.get_parameter('startup_yaw_deg').value)
        self.startup_pitch_deg = float(self.get_parameter('startup_pitch_deg').value)
        self.enable_motors_on_start = bool(self.get_parameter('enable_motors_on_start').value)
        self.disable_motors_on_target_loss = bool(self.get_parameter('disable_motors_on_target_loss').value)
        self.return_to_home_on_target_loss = bool(self.get_parameter('return_to_home_on_target_loss').value)

        self.command_yaw_deg = self.startup_yaw_deg
        self.command_pitch_deg = self.startup_pitch_deg
        self.latest_target: Optional[TargetPixel] = None
        self.latest_target_time = self.get_clock().now()
        self.last_mode = 'IDLE'

        self.command_publisher = self.create_publisher(GimbalCommand, '/gimbal/command', 10)
        self.state_publisher = self.create_publisher(GimbalState, '/gimbal/state', 10)
        self.create_subscription(TargetPixel, '/tracker/target_pixel', self.on_target, qos_profile_sensor_data)
        self.create_timer(1.0 / max(self.control_rate_hz, 1.0), self.on_timer)

        self.get_logger().info('tracking_controller ready')

    def on_target(self, msg: TargetPixel) -> None:
        self.latest_target = msg
        self.latest_target_time = self.get_clock().now()

    def on_timer(self) -> None:
        mode = 'IDLE'
        tracking = False
        enable_motors = self.enable_motors_on_start
        yaw_speed = 0.0
        pitch_speed = 0.0

        if self.target_is_fresh():
            tracking = True
            mode = 'TRACKING'
            yaw_delta, pitch_delta = self.compute_tracking_step(self.latest_target)
            self.command_yaw_deg, self.command_pitch_deg = self.apply_delta(yaw_delta, pitch_delta)
            yaw_speed = abs(yaw_delta) * self.control_rate_hz
            pitch_speed = abs(pitch_delta) * self.control_rate_hz
        elif self.return_to_home_on_target_loss:
            mode = 'RETURN_HOME'
            yaw_delta, pitch_delta = self.compute_return_home_step()
            self.command_yaw_deg, self.command_pitch_deg = self.apply_delta(yaw_delta, pitch_delta)
            yaw_speed = abs(yaw_delta) * self.control_rate_hz
            pitch_speed = abs(pitch_delta) * self.control_rate_hz
            enable_motors = True
        elif self.disable_motors_on_target_loss:
            enable_motors = False

        self.publish_command(enable_motors, yaw_speed, pitch_speed, mode)
        self.publish_state(tracking, mode)
        self.report_mode_change(mode)

    def target_is_fresh(self) -> bool:
        if self.latest_target is None or not self.latest_target.tracking:
            return False
        age = (self.get_clock().now() - self.latest_target_time).nanoseconds / 1e9
        return age <= self.lost_target_timeout_s

    def compute_tracking_step(self, target: Optional[TargetPixel]) -> Tuple[float, float]:
        if target is None:
            return 0.0, 0.0

        image_width = float(target.image_width if target.image_width > 0 else self.image_width)
        image_height = float(target.image_height if target.image_height > 0 else self.image_height)
        center_x = image_width * 0.5 + self.center_bias_x_px
        center_y = image_height * 0.5 + self.center_bias_y_px

        error_x = target.x - center_x
        error_y = target.y - center_y

        if abs(error_x) < self.yaw_deadband_px:
            error_x = 0.0
        if abs(error_y) < self.pitch_deadband_px:
            error_y = 0.0

        yaw_error_deg = self.axis_sign_yaw * (error_x / max(image_width, 1.0)) * self.camera_hfov_deg * self.yaw_gain
        pitch_error_deg = self.axis_sign_pitch * (error_y / max(image_height, 1.0)) * self.camera_vfov_deg * self.pitch_gain

        max_yaw_step = self.yaw_max_speed_deg_s / max(self.control_rate_hz, 1.0)
        max_pitch_step = self.pitch_max_speed_deg_s / max(self.control_rate_hz, 1.0)

        yaw_delta = clamp(yaw_error_deg, -max_yaw_step, max_yaw_step)
        pitch_delta = clamp(pitch_error_deg, -max_pitch_step, max_pitch_step)
        return yaw_delta, pitch_delta

    def compute_return_home_step(self) -> Tuple[float, float]:
        yaw_error = self.startup_yaw_deg - self.command_yaw_deg
        pitch_error = self.startup_pitch_deg - self.command_pitch_deg

        max_yaw_step = self.yaw_max_speed_deg_s / max(self.control_rate_hz, 1.0)
        max_pitch_step = self.pitch_max_speed_deg_s / max(self.control_rate_hz, 1.0)
        return (
            clamp(yaw_error, -max_yaw_step, max_yaw_step),
            clamp(pitch_error, -max_pitch_step, max_pitch_step),
        )

    def apply_delta(self, yaw_delta: float, pitch_delta: float) -> Tuple[float, float]:
        next_yaw = clamp(self.command_yaw_deg + yaw_delta, self.yaw_min_deg, self.yaw_max_deg)
        next_pitch = clamp(self.command_pitch_deg + pitch_delta, self.pitch_min_deg, self.pitch_max_deg)
        return next_yaw, next_pitch

    def publish_command(self, enable_motors: bool, yaw_speed: float, pitch_speed: float, mode: str) -> None:
        msg = GimbalCommand()
        msg.stamp = self.get_clock().now().to_msg()
        msg.yaw_deg = float(self.command_yaw_deg)
        msg.pitch_deg = float(self.command_pitch_deg)
        msg.yaw_speed_dps = float(min(max(yaw_speed, 0.0), self.yaw_max_speed_deg_s))
        msg.pitch_speed_dps = float(min(max(pitch_speed, 0.0), self.pitch_max_speed_deg_s))
        msg.enable_motors = enable_motors
        msg.source = mode
        self.command_publisher.publish(msg)

    def publish_state(self, tracking: bool, mode: str) -> None:
        msg = GimbalState()
        msg.stamp = self.get_clock().now().to_msg()
        msg.yaw_deg = float(self.command_yaw_deg)
        msg.pitch_deg = float(self.command_pitch_deg)
        msg.yaw_target_deg = float(self.command_yaw_deg)
        msg.pitch_target_deg = float(self.command_pitch_deg)
        msg.tracking = tracking
        msg.mode = mode
        self.state_publisher.publish(msg)

    def report_mode_change(self, mode: str) -> None:
        if mode != self.last_mode:
            self.last_mode = mode
            self.get_logger().info(f'controller mode -> {mode}')


def main(args=None) -> None:
    rclpy.init(args=args)
    node = TrackingControllerNode()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
