"""
Template matching detector.

适合以下场景：
- 目标外观相对固定；
- 旋转和尺度变化不大；
- 可以提前获得一个足够清晰的模板图。
"""

from pathlib import Path

import cv2

from common.base_detector import BaseDetector
from common.types import DetectionResult


class TemplateMatchDetector(BaseDetector):
    """
    基于 OpenCV 模板匹配的检测器。

    核心思路：
    1. 准备一个模板图；
    2. 在当前帧中滑窗搜索该模板；
    3. 找到相似度最高的位置；
    4. 当最高相似度超过阈值时，输出对应检测框。
    """

    display_name = 'traditional/template_match'
    supports_roi_selection = True

    def __init__(self, template_path: str, threshold: float) -> None:
        # 模板文件路径。
        self.template_path = template_path

        # 最低匹配阈值。
        self.threshold = float(threshold)

        # 原始模板图和彩色转灰度后的模板。
        self.template = None
        self.template_gray = None

    def on_start(self) -> None:
        # 启动时尝试从磁盘加载模板。
        self._try_load_template()

    def on_roi_selected(self, frame, roi) -> None:
        """
        用户框选 ROI 后，直接把这块区域当作新的模板。
        """
        x, y, w, h = roi
        patch = frame[y:y + h, x:x + w].copy()
        if patch.size == 0:
            return

        # 模板匹配通常在灰度图上就足够，因此同时缓存灰度模板。
        self.template = patch
        self.template_gray = cv2.cvtColor(patch, cv2.COLOR_BGR2GRAY)
        print('[INFO] Template updated from selected ROI')

    def detect(self, frame, context):
        """
        在当前帧中搜索模板最可能出现的位置。
        """
        if self.template_gray is None:
            self._try_load_template()
        if self.template_gray is None:
            # 没有模板就无法运行模板匹配。
            return None

        search = frame
        x0, y0 = 0, 0
        if context.roi is not None:
            # 如果指定了 ROI，就在 ROI 内搜索模板。
            x0, y0, w0, h0 = context.roi
            search = frame[y0:y0 + h0, x0:x0 + w0]

        gray = cv2.cvtColor(search, cv2.COLOR_BGR2GRAY)
        if gray.shape[0] < self.template_gray.shape[0] or gray.shape[1] < self.template_gray.shape[1]:
            # 搜索区比模板还小，不可能匹配成功。
            return None

        # `TM_CCOEFF_NORMED` 会输出一个相似度热力图，值越大表示越相似。
        score_map = cv2.matchTemplate(gray, self.template_gray, cv2.TM_CCOEFF_NORMED)
        _, max_score, _, max_loc = cv2.minMaxLoc(score_map)
        if max_score < self.threshold:
            return None

        # 模板左上角位置就是最佳匹配点。
        x, y = max_loc
        h, w = self.template_gray.shape[:2]
        x += x0
        y += y0
        return DetectionResult(
            bbox=(x, y, w, h),
            center=(x + w / 2.0, y + h / 2.0),
            confidence=float(max_score),
            label='template',
            method=self.display_name,
            metadata={'score': float(max_score)},
        )

    def _try_load_template(self):
        """
        尝试从模板文件路径加载模板图。
        """
        template_path = Path(self.template_path)
        if not template_path.exists():
            return
        template = cv2.imread(str(template_path))
        if template is None:
            return
        self.template = template
        self.template_gray = cv2.cvtColor(template, cv2.COLOR_BGR2GRAY)
