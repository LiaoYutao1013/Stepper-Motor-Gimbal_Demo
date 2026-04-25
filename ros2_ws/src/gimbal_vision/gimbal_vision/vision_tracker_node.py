from typing import Optional

import rclpy
from rclpy.node import Node

from gimbal_interfaces.msg import TargetPixel

from .color_blob_detector import ColorBlobDetector, ColorBlobDetectorConfig
from .frame_source import CameraFrameSource
from .target_detector import TargetDetection

try:
    import cv2
except ImportError:  # pragma: no cover - depends on runtime environment
    cv2 = None


class VisionTrackerNode(Node):
    """
    视觉跟踪节点。

    当前版本提供一个“颜色目标跟踪”的基线实现，重点是把程序结构搭清楚：
    - CameraFrameSource 负责采图；
    - TargetDetector 负责识别；
    - Node 负责参数管理、ROS2 发布和调试显示。
    """

    def __init__(self) -> None:
        super().__init__('vision_tracker')

        self.declare_parameter('camera_index', 0)
        self.declare_parameter('frame_width', 640)
        self.declare_parameter('frame_height', 480)
        self.declare_parameter('frame_rate_hz', 20.0)
        self.declare_parameter('publish_rate_hz', 20.0)
        self.declare_parameter('preview_enabled', True)
        self.declare_parameter('frame_id', 'camera')

        self.declare_parameter('lower_h', 0)
        self.declare_parameter('lower_s', 100)
        self.declare_parameter('lower_v', 80)
        self.declare_parameter('upper_h', 10)
        self.declare_parameter('upper_s', 255)
        self.declare_parameter('upper_v', 255)
        self.declare_parameter('second_range_enabled', True)
        self.declare_parameter('second_lower_h', 170)
        self.declare_parameter('second_lower_s', 100)
        self.declare_parameter('second_lower_v', 80)
        self.declare_parameter('second_upper_h', 179)
        self.declare_parameter('second_upper_s', 255)
        self.declare_parameter('second_upper_v', 255)
        self.declare_parameter('min_area', 600.0)
        self.declare_parameter('open_kernel_size', 5)
        self.declare_parameter('close_kernel_size', 9)

        self.camera_index = int(self.get_parameter('camera_index').value)
        self.frame_width = int(self.get_parameter('frame_width').value)
        self.frame_height = int(self.get_parameter('frame_height').value)
        self.frame_rate_hz = float(self.get_parameter('frame_rate_hz').value)
        self.publish_rate_hz = float(self.get_parameter('publish_rate_hz').value)
        self.preview_enabled = bool(self.get_parameter('preview_enabled').value)
        self.frame_id = str(self.get_parameter('frame_id').value)

        detector_config = ColorBlobDetectorConfig(
            lower_h=int(self.get_parameter('lower_h').value),
            lower_s=int(self.get_parameter('lower_s').value),
            lower_v=int(self.get_parameter('lower_v').value),
            upper_h=int(self.get_parameter('upper_h').value),
            upper_s=int(self.get_parameter('upper_s').value),
            upper_v=int(self.get_parameter('upper_v').value),
            second_range_enabled=bool(self.get_parameter('second_range_enabled').value),
            second_lower_h=int(self.get_parameter('second_lower_h').value),
            second_lower_s=int(self.get_parameter('second_lower_s').value),
            second_lower_v=int(self.get_parameter('second_lower_v').value),
            second_upper_h=int(self.get_parameter('second_upper_h').value),
            second_upper_s=int(self.get_parameter('second_upper_s').value),
            second_upper_v=int(self.get_parameter('second_upper_v').value),
            min_area=float(self.get_parameter('min_area').value),
            open_kernel_size=int(self.get_parameter('open_kernel_size').value),
            close_kernel_size=int(self.get_parameter('close_kernel_size').value),
        )

        self.frame_source = CameraFrameSource(
            camera_index=self.camera_index,
            width=self.frame_width,
            height=self.frame_height,
            fps=self.frame_rate_hz,
        )
        self.detector = ColorBlobDetector(detector_config)
        self.publisher = self.create_publisher(TargetPixel, '/tracker/target_pixel', 10)

        self.last_warned_camera_failure = False
        self.opencv_missing_reported = False
        self.create_timer(1.0 / max(self.publish_rate_hz, 1.0), self.on_timer)

        self.get_logger().info('vision_tracker ready')

    def on_timer(self) -> None:
        if cv2 is None:
            if not self.opencv_missing_reported:
                self.opencv_missing_reported = True
                self.get_logger().error('opencv-python is not installed; vision_tracker is inactive')
            return

        if not self.ensure_camera_ready():
            self.publish_target(None)
            return

        success, frame = self.frame_source.read()
        if not success or frame is None:
            self.get_logger().warning('camera read failed; attempting reopen')
            self.frame_source.close()
            self.publish_target(None)
            return

        detection = self.detector.detect(frame)
        self.publish_target(detection, image_width=frame.shape[1], image_height=frame.shape[0])

        if self.preview_enabled:
            self.show_preview(frame, detection)

    def ensure_camera_ready(self) -> bool:
        if self.frame_source.is_opened:
            return True

        opened = self.frame_source.open()
        if not opened and not self.last_warned_camera_failure:
            self.last_warned_camera_failure = True
            self.get_logger().warning(f'failed to open camera index {self.camera_index}')
        elif opened:
            self.last_warned_camera_failure = False
            self.get_logger().info(f'camera {self.camera_index} opened')

        return opened

    def publish_target(
        self,
        detection: Optional[TargetDetection],
        image_width: Optional[int] = None,
        image_height: Optional[int] = None,
    ) -> None:
        msg = TargetPixel()
        msg.stamp = self.get_clock().now().to_msg()
        msg.image_width = int(image_width if image_width is not None else self.frame_width)
        msg.image_height = int(image_height if image_height is not None else self.frame_height)
        msg.frame_id = self.frame_id

        if detection is None:
            msg.x = 0.0
            msg.y = 0.0
            msg.confidence = 0.0
            msg.tracking = False
        else:
            msg.x = float(detection.center_x)
            msg.y = float(detection.center_y)
            msg.confidence = float(detection.confidence)
            msg.tracking = True

        self.publisher.publish(msg)

    def show_preview(self, frame, detection: Optional[TargetDetection]) -> None:
        """
        本地调试画面。

        调试阶段应尽量让“看得见”的信息多一些，这样能更快判断：
        - 相机有没有采到图；
        - 目标有没有被正确识别；
        - 视觉中心和控制目标是否一致。
        """
        display = frame.copy()
        center_x = int(display.shape[1] / 2)
        center_y = int(display.shape[0] / 2)

        cv2.drawMarker(
            display,
            (center_x, center_y),
            color=(255, 255, 255),
            markerType=cv2.MARKER_CROSS,
            markerSize=20,
            thickness=1,
        )

        if detection is not None:
            x, y, w, h = detection.bbox
            cv2.rectangle(display, (x, y), (x + w, y + h), (0, 255, 0), 2)
            cv2.circle(
                display,
                (int(detection.center_x), int(detection.center_y)),
                4,
                (0, 0, 255),
                -1,
            )
            label = f"conf={detection.confidence:.2f} area={detection.contour_area:.0f}"
            cv2.putText(
                display,
                label,
                (x, max(20, y - 10)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (0, 255, 0),
                1,
                cv2.LINE_AA,
            )
        else:
            cv2.putText(
                display,
                'target: lost',
                (20, 30),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (0, 0, 255),
                2,
                cv2.LINE_AA,
            )

        cv2.imshow('vision_tracker', display)
        cv2.waitKey(1)

    def destroy_node(self):
        self.frame_source.close()
        if cv2 is not None and self.preview_enabled:
            cv2.destroyAllWindows()
        return super().destroy_node()


def main(args=None) -> None:
    rclpy.init(args=args)
    node = VisionTrackerNode()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
