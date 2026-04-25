"""
Haar cascade face detector.

这是一个经典传统目标检测方法的示例实现。
它不追求最强效果，但很适合作为“无深度学习依赖”的检测基线。
"""

import cv2

from common.base_detector import BaseDetector
from common.types import DetectionResult


class HaarFaceDetector(BaseDetector):
    """
    基于 Haar 级联的人脸检测器。
    """

    display_name = 'traditional/haar_face'

    def __init__(self, cascade_path: str, scale_factor: float, min_neighbors: int) -> None:
        # 级联分类器文件路径。
        # 为空时默认使用 OpenCV 自带的人脸分类器。
        self.cascade_path = cascade_path.strip()
        self.scale_factor = float(scale_factor)
        self.min_neighbors = int(min_neighbors)
        self.cascade = None

    def on_start(self) -> None:
        # 启动时加载 cascade 模型文件。
        if self.cascade_path:
            path = self.cascade_path
        else:
            path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'

        self.cascade = cv2.CascadeClassifier(path)
        if self.cascade.empty():
            raise RuntimeError(f'Failed to load Haar cascade from: {path}')

    def detect(self, frame, context):
        """
        在整张图中检测人脸。

        Haar cascade 对姿态、遮挡和光照变化都比较敏感，
        但实现简单、依赖轻，非常适合做传统算法示例。
        """
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        detections = self.cascade.detectMultiScale(
            gray,
            scaleFactor=self.scale_factor,
            minNeighbors=self.min_neighbors,
            minSize=(30, 30),
        )
        if len(detections) == 0:
            return None

        # 如果有多张脸，这里默认取面积最大的一张。
        x, y, w, h = max(detections, key=lambda rect: rect[2] * rect[3])
        confidence = min((w * h) / max(frame.shape[0] * frame.shape[1], 1) * 6.0, 1.0)
        return DetectionResult(
            bbox=(int(x), int(y), int(w), int(h)),
            center=(x + w / 2.0, y + h / 2.0),
            confidence=float(confidence),
            label='face',
            method=self.display_name,
            metadata={'width': float(w), 'height': float(h)},
        )
