from typing import Optional, Tuple

try:
    import cv2
except ImportError:  # pragma: no cover - depends on runtime environment
    cv2 = None


class CameraFrameSource:
    """
    负责相机打开、读帧、释放。

    把视频采集单独做成一个类有两个好处：
    1. 视觉节点不需要直接关心 OpenCV 的 VideoCapture 细节。
    2. 后续如果要改成 RTSP、USB 相机 SDK 或工业相机 SDK，只需要替换这个类。
    """

    def __init__(self, camera_index: int, width: int, height: int, fps: float) -> None:
        self.camera_index = camera_index
        self.width = width
        self.height = height
        self.fps = fps
        self._capture: Optional['cv2.VideoCapture'] = None

    @property
    def is_opened(self) -> bool:
        return self._capture is not None and self._capture.isOpened()

    def open(self) -> bool:
        if cv2 is None:
            return False

        if self.is_opened:
            return True

        capture = cv2.VideoCapture(self.camera_index)
        if not capture.isOpened():
            capture.release()
            return False

        capture.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
        capture.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
        capture.set(cv2.CAP_PROP_FPS, self.fps)
        self._capture = capture
        return True

    def read(self):
        if not self.is_opened:
            return False, None

        return self._capture.read()

    def close(self) -> None:
        if self._capture is not None:
            self._capture.release()
            self._capture = None
