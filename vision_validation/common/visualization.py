"""
Visualization helpers for overlay drawing.

统一可视化层的意义在于：
- 不同检测器共享同一套绘图风格；
- 卡尔曼滤波和轨迹显示不用重复实现；
- 观察多个方法时，视觉反馈更一致。
"""

from collections import deque

import cv2


class TrajectoryBuffer:
    """
    保存一段历史中心点轨迹。

    用 deque 的原因是：
    - 自动限制最大长度；
    - 追加和丢弃旧点都很方便。
    """

    def __init__(self, maxlen: int = 64) -> None:
        self.points = deque(maxlen=maxlen)

    def append(self, point):
        """追加一个新的轨迹点。"""
        self.points.append(point)

    def clear(self):
        """清空轨迹。"""
        self.points.clear()


def draw_result(frame, detection, filtered_center, trajectory, method_name, frame_index, fps_value, roi):
    """
    把检测结果、滤波结果和状态信息绘制到图像上。

    这是一层纯显示逻辑，不做任何检测或控制。
    输入是什么，就老老实实画出来，便于调试时“看清系统到底认为发生了什么”。
    """

    # 复制一份原图，避免把绘制痕迹写回原始帧。
    display = frame.copy()
    height, width = display.shape[:2]

    # 在图像中心画十字，便于直观看出目标偏离了画面中心多少。
    cv2.drawMarker(
        display,
        (width // 2, height // 2),
        (255, 255, 255),
        cv2.MARKER_CROSS,
        22,
        1,
    )

    if roi is not None:
        # ROI 只表示“当前搜索范围”，并不等同于检测框，所以用不同颜色单独绘制。
        x, y, w, h = roi
        cv2.rectangle(display, (x, y), (x + w, y + h), (255, 180, 0), 1)
        cv2.putText(
            display,
            'ROI',
            (x, max(18, y - 6)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (255, 180, 0),
            2,
            cv2.LINE_AA,
        )

    if detection is not None:
        # 原始检测结果：
        # - 绿色框：检测框
        # - 红点：原始检测中心
        x, y, w, h = detection.bbox
        cv2.rectangle(display, (x, y), (x + w, y + h), (0, 255, 0), 2)
        cv2.circle(
            display,
            (int(detection.center[0]), int(detection.center[1])),
            4,
            (0, 0, 255),
            -1,
        )
        summary = f'{detection.label} conf={detection.confidence:.2f}'
        cv2.putText(
            display,
            summary,
            (x, max(20, y - 10)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (0, 255, 0),
            2,
            cv2.LINE_AA,
        )

    if filtered_center is not None:
        # 卡尔曼滤波结果单独用不同颜色显示，便于和原始检测中心作对比。
        cv2.circle(
            display,
            (int(filtered_center[0]), int(filtered_center[1])),
            6,
            (255, 255, 0),
            2,
        )
        cv2.putText(
            display,
            'kalman',
            (int(filtered_center[0]) + 8, int(filtered_center[1]) - 8),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.45,
            (255, 255, 0),
            1,
            cv2.LINE_AA,
        )

    if trajectory is not None:
        # 绘制滤波后中心点的历史轨迹。
        # 这样一眼就能看出目标运动路径是否平滑、是否有明显跳变。
        points = list(trajectory.points)
        for index in range(1, len(points)):
            cv2.line(
                display,
                (int(points[index - 1][0]), int(points[index - 1][1])),
                (int(points[index][0]), int(points[index][1])),
                (255, 200, 0),
                2,
            )

    # 左上角状态区：
    # - 当前方法
    # - 帧号
    # - 实时 FPS
    # - 快捷键提示
    overlay_lines = [
        f'method: {method_name}',
        f'frame: {frame_index}',
        f'fps: {fps_value:.1f}',
        'keys: q quit | r reset filter | c clear roi | m select roi | s save roi template',
    ]
    for idx, text in enumerate(overlay_lines):
        cv2.putText(
            display,
            text,
            (10, 24 + idx * 22),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.58,
            (0, 255, 255),
            2,
            cv2.LINE_AA,
        )

    return display
