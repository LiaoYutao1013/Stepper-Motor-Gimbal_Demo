"""
Motion detector based on a running background model.

适合以下场景：
- 摄像头相对静止；
- 目标和背景之间存在明显相对运动；
- 不关心“目标是什么”，只关心“哪里在动”。
"""

import cv2

from common.base_detector import BaseDetector
from common.types import DetectionResult


class MotionDetector(BaseDetector):
    """
    基于背景建模的运动区域检测器。

    核心思路：
    1. 用过去多帧建立一个平滑背景；
    2. 当前帧与背景做差；
    3. 把明显变化区域当作运动目标；
    4. 取最大运动区域作为输出。
    """

    display_name = 'traditional/motion'

    def __init__(self, threshold_value: int, min_area: float) -> None:
        # 二值化阈值，决定“变化到什么程度才算运动”。
        self.threshold_value = int(threshold_value)

        # 小于该面积的运动区域直接忽略。
        self.min_area = float(min_area)

        # 背景模型，使用浮点图像存储，便于做运行平均。
        self.background_gray = None

    def on_start(self) -> None:
        # 每次启动都从空背景开始，避免继承上次运行的状态。
        self.background_gray = None

    def on_roi_selected(self, frame, roi) -> None:
        # ROI 改变后，原背景模型已不再对应新的搜索区域，因此需要重置。
        self.background_gray = None

    def detect(self, frame, context):
        """
        在当前帧中寻找最大的运动区域。
        """
        search = frame
        x0, y0 = 0, 0
        if context.roi is not None:
            # 如果有 ROI，就只在 ROI 中建立背景和检测运动。
            x0, y0, w0, h0 = context.roi
            search = frame[y0:y0 + h0, x0:x0 + w0]

        # 转灰度并模糊，降低细碎噪声对帧差结果的影响。
        gray = cv2.cvtColor(search, cv2.COLOR_BGR2GRAY)
        gray = cv2.GaussianBlur(gray, (7, 7), 0)

        if self.background_gray is not None and self.background_gray.shape != gray.shape:
            # 如果 ROI 尺寸发生变化，背景模型的尺寸就不匹配了，必须重建。
            self.background_gray = None

        if self.background_gray is None:
            # 第一帧没有办法做前景/背景差分，
            # 先把它当作背景模型初始化。
            self.background_gray = gray.astype('float32')
            return None

        # accumulateWeighted 会把历史背景与当前帧做指数滑动平均，
        # 从而得到一个随时间缓慢更新的“背景估计”。
        cv2.accumulateWeighted(gray, self.background_gray, 0.03)
        background_uint8 = cv2.convertScaleAbs(self.background_gray)

        # 当前帧与背景差值越大，说明该区域越可能发生了运动。
        diff = cv2.absdiff(gray, background_uint8)
        _, binary = cv2.threshold(diff, self.threshold_value, 255, cv2.THRESH_BINARY)

        # 膨胀让前景区域更连贯，减少孔洞和碎片。
        binary = cv2.dilate(binary, None, iterations=2)

        contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            return None

        # 取最大运动区域。
        contour = max(contours, key=cv2.contourArea)
        area = float(cv2.contourArea(contour))
        if area < self.min_area:
            return None

        x, y, w, h = cv2.boundingRect(contour)
        x += x0
        y += y0
        center = (x + w / 2.0, y + h / 2.0)

        # 与颜色检测一样，这里的 confidence 只是一个工程上的参考值。
        confidence = min(area / max(frame.shape[0] * frame.shape[1], 1) * 10.0, 1.0)
        return DetectionResult(
            bbox=(x, y, w, h),
            center=center,
            confidence=confidence,
            label='motion',
            method=self.display_name,
            metadata={'motion_area': area},
        )
