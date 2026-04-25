"""
Utilities for interactive ROI selection and template saving.

ROI 是纯视觉调试里非常重要的辅助能力：
- 它能缩小搜索区域；
- 能降低误检；
- 还能直接生成模板匹配需要的模板图。
"""

from pathlib import Path

import cv2


def select_roi(window_name, frame):
    """
    打开 OpenCV 原生框选窗口，让用户手工选择 ROI。

    返回：
    - `(x, y, w, h)`：选择成功
    - `None`：用户取消或选择了非法区域
    """
    roi = cv2.selectROI(window_name, frame, showCrosshair=True, fromCenter=False)
    if roi is None:
        return None
    x, y, w, h = roi
    if w <= 0 or h <= 0:
        return None
    return int(x), int(y), int(w), int(h)


def save_roi_patch(frame, roi, output_path: str) -> str:
    """
    把当前 ROI 对应的图像块保存到磁盘。

    这个函数主要用于模板匹配：
    用户在视频窗口中手工框出目标后，按 `s` 就能把该区域保存为模板图像。
    """
    x, y, w, h = roi
    patch = frame[y:y + h, x:x + w].copy()
    if patch.size == 0:
        raise ValueError('Selected ROI patch is empty')

    # 自动创建输出目录，避免用户因为目录不存在而保存失败。
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(output), patch)
    return str(output)
