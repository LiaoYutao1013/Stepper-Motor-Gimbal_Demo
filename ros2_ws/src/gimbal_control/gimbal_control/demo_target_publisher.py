import math

import rclpy
from rclpy.node import Node

from gimbal_interfaces.msg import TargetPixel


class DemoTargetPublisher(Node):
    def __init__(self) -> None:
        super().__init__('demo_target_publisher')

        self.declare_parameter('demo_rate_hz', 20.0)
        self.declare_parameter('image_width', 640)
        self.declare_parameter('image_height', 480)
        self.declare_parameter('demo_amplitude_x_px', 180.0)
        self.declare_parameter('demo_amplitude_y_px', 120.0)
        self.declare_parameter('demo_frequency_hz', 0.15)
        self.declare_parameter('demo_confidence', 0.95)
        self.declare_parameter('frame_id', 'camera')

        self.demo_rate_hz = float(self.get_parameter('demo_rate_hz').value)
        self.image_width = int(self.get_parameter('image_width').value)
        self.image_height = int(self.get_parameter('image_height').value)
        self.amplitude_x = float(self.get_parameter('demo_amplitude_x_px').value)
        self.amplitude_y = float(self.get_parameter('demo_amplitude_y_px').value)
        self.frequency_hz = float(self.get_parameter('demo_frequency_hz').value)
        self.confidence = float(self.get_parameter('demo_confidence').value)
        self.frame_id = str(self.get_parameter('frame_id').value)

        self.publisher = self.create_publisher(TargetPixel, '/tracker/target_pixel', 10)
        self.start_time_ns = self.get_clock().now().nanoseconds
        self.create_timer(1.0 / max(self.demo_rate_hz, 1.0), self.on_timer)

        self.get_logger().info('demo_target_publisher ready')

    def on_timer(self) -> None:
        elapsed_s = (self.get_clock().now().nanoseconds - self.start_time_ns) / 1e9
        phase = 2.0 * math.pi * self.frequency_hz * elapsed_s

        msg = TargetPixel()
        msg.stamp = self.get_clock().now().to_msg()
        msg.x = float(self.image_width * 0.5 + self.amplitude_x * math.sin(phase))
        msg.y = float(self.image_height * 0.5 + self.amplitude_y * math.sin(phase * 0.7 + math.pi / 4.0))
        msg.confidence = self.confidence
        msg.tracking = True
        msg.image_width = self.image_width
        msg.image_height = self.image_height
        msg.frame_id = self.frame_id
        self.publisher.publish(msg)


def main(args=None) -> None:
    rclpy.init(args=args)
    node = DemoTargetPublisher()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
