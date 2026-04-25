"""
HSV color blob detector.

这个检测器适合以下场景：
- 目标颜色明显；
- 背景相对干净；
- 需要快速验证链路而不想先上深度学习。
"""

import cv2
import numpy as np

from common.base_detector import BaseDetector
from common.types import DetectionResult


class ColorBlobDetector(BaseDetector):
    """
    基于 HSV 阈值的颜色目标检测器。

    核心思路：
    1. 把图像从 BGR 转成 HSV；
    2. 通过阈值筛出目标颜色；
    3. 通过形态学操作清理噪声；
    4. 找最大连通区域并输出包围框。
    """

    display_name = 'traditional/color_blob'

    def __init__(
        self,
        lower_h,
        lower_s,
        lower_v,
        upper_h,
        upper_s,
        upper_v,
        second_range_enabled,
        second_lower_h,
        second_lower_s,
        second_lower_v,
        second_upper_h,
        second_upper_s,
        second_upper_v,
        min_area,
    ) -> None:
        # 主颜色区间。
        self.lower = np.array([lower_h, lower_s, lower_v], dtype=np.uint8)
        self.upper = np.array([upper_h, upper_s, upper_v], dtype=np.uint8)

        # 第二颜色区间主要是为红色准备：
        # 红色在 HSV 色相环里通常会跨越 0 和 179 两端。
        self.second_range_enabled = second_range_enabled
        self.second_lower = np.array(
            [second_lower_h, second_lower_s, second_lower_v],
            dtype=np.uint8,
        )
        self.second_upper = np.array(
            [second_upper_h, second_upper_s, second_upper_v],
            dtype=np.uint8,
        )

        # 小于该面积的色块直接忽略，避免把离散噪点误判成目标。
        self.min_area = float(min_area)

    def detect(self, frame, context):
        """
        在当前帧中寻找符合颜色阈值的最大目标。
        """
        search = frame
        x0, y0 = 0, 0
        if context.roi is not None:
            # 如果用户选择了 ROI，则只在 ROI 内做检测。
            # 这样既能提高速度，也能减少背景误检。
            x0, y0, w0, h0 = context.roi
            search = frame[y0:y0 + h0, x0:x0 + w0]

        # HSV 比 RGB 更适合做颜色阈值分割，因为色相和亮度被更明确地拆开了。
        hsv = cv2.cvtColor(search, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, self.lower, self.upper)
        if self.second_range_enabled:
            # 如果启用了第二段颜色范围，则把两段掩膜合并。
            second_mask = cv2.inRange(hsv, self.second_lower, self.second_upper)
            mask = cv2.bitwise_or(mask, second_mask)

        # 先开运算去掉孤立小噪点，再闭运算填补目标内部小空洞。
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)

        # 在二值图中寻找所有外轮廓。
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            return None

        # 默认使用面积最大的色块作为目标。
        contour = max(contours, key=cv2.contourArea)
        area = float(cv2.contourArea(contour))
        if area < self.min_area:
            return None

        # boundingRect 给出当前色块的外接矩形。
        x, y, w, h = cv2.boundingRect(contour)

        # 如果是在 ROI 中检测出来的坐标，需要映射回整张图坐标系。
        x += x0
        y += y0
        center = (x + w / 2.0, y + h / 2.0)

        # 传统算法的 confidence 并没有统一定义，
        # 这里用目标面积占全图的比例构造一个启发式得分，只用于显示参考。
        confidence = min(area / max(frame.shape[0] * frame.shape[1], 1) * 8.0, 1.0)
        return DetectionResult(
            bbox=(x, y, w, h),
            center=center,
            confidence=confidence,
            label='color_blob',
            method=self.display_name,
            metadata={'area': area},
        )
