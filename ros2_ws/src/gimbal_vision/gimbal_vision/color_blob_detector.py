from dataclasses import dataclass
from typing import Optional

from .target_detector import TargetDetection, TargetDetector

try:
    import cv2
    import numpy as np
except ImportError:  # pragma: no cover - depends on runtime environment
    cv2 = None
    np = None


@dataclass(frozen=True)
class ColorBlobDetectorConfig:
    lower_h: int
    lower_s: int
    lower_v: int
    upper_h: int
    upper_s: int
    upper_v: int
    second_range_enabled: bool
    second_lower_h: int
    second_lower_s: int
    second_lower_v: int
    second_upper_h: int
    second_upper_s: int
    second_upper_v: int
    min_area: float
    open_kernel_size: int
    close_kernel_size: int


class ColorBlobDetector(TargetDetector):
    """
    基于 HSV 阈值的颜色目标检测器。

    这个实现适合做系统联调：
    - 算法简单，行为可预测；
    - 便于验证“相机 -> 视觉节点 -> 控制器 -> 电机”的整链路；
    - 后续替换成深度学习模型时，只需要保留相同的 detect() 接口。
    """

    def __init__(self, config: ColorBlobDetectorConfig) -> None:
        self.config = config

    def detect(self, frame) -> Optional[TargetDetection]:
        if cv2 is None or np is None:
            return None

        hsv_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        lower = np.array(
            [self.config.lower_h, self.config.lower_s, self.config.lower_v],
            dtype=np.uint8,
        )
        upper = np.array(
            [self.config.upper_h, self.config.upper_s, self.config.upper_v],
            dtype=np.uint8,
        )

        mask = cv2.inRange(hsv_frame, lower, upper)
        if self.config.second_range_enabled:
            second_lower = np.array(
                [
                    self.config.second_lower_h,
                    self.config.second_lower_s,
                    self.config.second_lower_v,
                ],
                dtype=np.uint8,
            )
            second_upper = np.array(
                [
                    self.config.second_upper_h,
                    self.config.second_upper_s,
                    self.config.second_upper_v,
                ],
                dtype=np.uint8,
            )
            mask = cv2.bitwise_or(mask, cv2.inRange(hsv_frame, second_lower, second_upper))
        mask = self._apply_morphology(mask)
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        if not contours:
            return None

        largest_contour = max(contours, key=cv2.contourArea)
        contour_area = float(cv2.contourArea(largest_contour))
        if contour_area < self.config.min_area:
            return None

        x, y, w, h = cv2.boundingRect(largest_contour)
        center_x = x + w / 2.0
        center_y = y + h / 2.0

        frame_area = max(frame.shape[0] * frame.shape[1], 1)
        confidence = min(contour_area / float(frame_area) * 8.0, 1.0)

        return TargetDetection(
            center_x=center_x,
            center_y=center_y,
            confidence=confidence,
            bbox=(x, y, w, h),
            contour_area=contour_area,
        )

    def _apply_morphology(self, mask):
        """
        先开运算去掉离散噪点，再闭运算填补目标内部空洞。
        """
        if self.config.open_kernel_size > 1:
            open_kernel = cv2.getStructuringElement(
                cv2.MORPH_ELLIPSE,
                (self.config.open_kernel_size, self.config.open_kernel_size),
            )
            mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, open_kernel)

        if self.config.close_kernel_size > 1:
            close_kernel = cv2.getStructuringElement(
                cv2.MORPH_ELLIPSE,
                (self.config.close_kernel_size, self.config.close_kernel_size),
            )
            mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, close_kernel)

        return mask
