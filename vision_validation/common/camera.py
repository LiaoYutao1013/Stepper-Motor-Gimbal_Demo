"""
USB camera wrapper used by the standalone vision tool.

把摄像头读帧逻辑单独封装有两个好处：
1. `VisionRunner` 不必直接处理 OpenCV 的 `VideoCapture` 细节；
2. 如果以后要改成工业相机 SDK 或 RTSP 流，只要替换这里的实现。
"""

import time

import cv2


class UsbCamera:
    """
    USB 摄像头封装类。

    这个类只负责三件事：
    - 打开摄像头；
    - 读取帧；
    - 关闭摄像头。
    """

    def __init__(self, camera_index: int, width: int, height: int, fps: float) -> None:
        # `camera_index` 对应系统中的摄像头编号，通常 0 是默认 USB 摄像头。
        self.camera_index = camera_index

        # 宽高和帧率是“请求值”而不是绝对保证值。
        # 实际生效结果还取决于摄像头硬件和驱动是否支持。
        self.width = width
        self.height = height
        self.fps = fps

        # OpenCV 的摄像头对象句柄。
        self.capture = None

    def open(self) -> None:
        """
        打开摄像头并尝试设置分辨率与帧率。
        """
        capture = cv2.VideoCapture(self.camera_index)
        if not capture.isOpened():
            capture.release()
            raise RuntimeError(f'Failed to open camera index {self.camera_index}')

        # 尽量请求指定采集参数。
        # 这一步不保证设备一定照做，但对多数 USB 摄像头是有帮助的。
        capture.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
        capture.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
        capture.set(cv2.CAP_PROP_FPS, self.fps)
        self.capture = capture

    def read(self):
        """
        读取一帧图像，并返回一个与之对应的时间戳。

        返回值：
        - `frame`：当前 BGR 图像
        - `timestamp_s`：当前时间，供上下文和调试使用
        """
        if self.capture is None:
            raise RuntimeError('Camera is not opened')
        success, frame = self.capture.read()
        if not success or frame is None:
            raise RuntimeError('Failed to read frame from USB camera')
        return frame, time.time()

    def close(self) -> None:
        """
        关闭摄像头句柄。
        """
        if self.capture is not None:
            self.capture.release()
            self.capture = None
