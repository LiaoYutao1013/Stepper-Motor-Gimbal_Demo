"""
Ultralytics YOLO detector wrapper.

这个检测器的重点不是自己实现 YOLO，而是把 Ultralytics 的高层接口
接入本工程统一的 detector 协议中。
"""

from common.base_detector import BaseDetector
from common.types import DetectionResult


class UltralyticsYoloDetector(BaseDetector):
    """
    基于 Ultralytics 库的 YOLO 检测器。

    优点：
    - 上手快；
    - 代码简洁；
    - 适合快速验证模型效果。
    """

    display_name = 'deep_learning/ultralytics_yolo'

    def __init__(self, model_name_or_path: str, class_id: int, confidence_threshold: float) -> None:
        # 模型名或权重路径，例如 `yolov8n.pt`。
        self.model_name_or_path = model_name_or_path

        # 类别筛选，-1 代表不限制类别。
        self.class_id = int(class_id)

        # 最低置信度阈值。
        self.confidence_threshold = float(confidence_threshold)
        self.model = None

    def on_start(self) -> None:
        """
        延迟导入并加载模型。

        之所以不在模块导入时直接加载，是为了避免：
        - 用户根本不跑这个方法时也强依赖 ultralytics；
        - 启动速度被不必要拉慢。
        """
        try:
            from ultralytics import YOLO
        except Exception as exc:
            raise RuntimeError(
                'Ultralytics is not available. Install it with: pip install ultralytics'
            ) from exc

        self.model = YOLO(self.model_name_or_path)

    def detect(self, frame, context):
        """
        对当前帧做一次 YOLO 推理，并返回置信度最高的一个目标。
        """
        results = self.model.predict(
            source=frame,
            verbose=False,
            conf=self.confidence_threshold,
        )
        if not results:
            return None

        result = results[0]
        boxes = result.boxes
        if boxes is None or len(boxes) == 0:
            return None

        best = None
        best_score = -1.0
        names = result.names if hasattr(result, 'names') else {}

        for box in boxes:
            # Ultralytics 的 box 对象中已经包含类别、置信度和 xyxy 坐标。
            cls_id = int(box.cls[0].item())
            conf = float(box.conf[0].item())
            if self.class_id >= 0 and cls_id != self.class_id:
                continue
            if conf > best_score:
                xyxy = box.xyxy[0].tolist()
                best = (xyxy, cls_id, conf)
                best_score = conf

        if best is None:
            return None

        xyxy, cls_id, conf = best

        # Ultralytics 使用 `(x1, y1, x2, y2)`，
        # 这里统一转成工具内部使用的 `(x, y, w, h)`。
        x1, y1, x2, y2 = [int(v) for v in xyxy]
        w = max(x2 - x1, 1)
        h = max(y2 - y1, 1)
        label = names.get(cls_id, str(cls_id))
        return DetectionResult(
            bbox=(x1, y1, w, h),
            center=(x1 + w / 2.0, y1 + h / 2.0),
            confidence=conf,
            label=label,
            method=self.display_name,
            metadata={'class_id': float(cls_id)},
        )
