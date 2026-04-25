"""
ONNX YOLO detector wrapper.

与 Ultralytics 版本不同，这里把预处理、输出解析、NMS 都写在工程内部，
更适合学习推理流程，也更接近实际部署态。
"""

from pathlib import Path

import cv2
import numpy as np

from common.base_detector import BaseDetector
from common.types import DetectionResult


class OnnxYoloDetector(BaseDetector):
    """
    基于 ONNX Runtime 的 YOLO 检测器。

    典型工作流：
    1. 加载 ONNX 模型；
    2. 预处理图像；
    3. 前向推理；
    4. 解析输出；
    5. 做 NMS；
    6. 返回最佳检测结果。
    """

    display_name = 'deep_learning/onnx_yolo'

    def __init__(
        self,
        model_path: str,
        classes_path: str,
        input_size: int,
        confidence_threshold: float,
        nms_threshold: float,
    ) -> None:
        # 模型文件路径，例如 `yolov8n.onnx`。
        self.model_path = model_path

        # 可选类别名文件路径，一般是一行一个类别名。
        self.classes_path = classes_path

        # 模型输入边长，默认假定模型是方形输入。
        self.input_size = int(input_size)

        # 推理后保留候选框的最低置信度阈值。
        self.confidence_threshold = float(confidence_threshold)

        # NMS 的 IoU 阈值。
        self.nms_threshold = float(nms_threshold)
        self.session = None
        self.input_name = None
        self.class_names = []

    def on_start(self) -> None:
        """
        初始化 ONNX Runtime 会话。
        """
        if not self.model_path:
            raise RuntimeError('ONNX detector requires --onnx-model')

        try:
            import onnxruntime as ort
        except Exception as exc:
            raise RuntimeError(
                'onnxruntime is not available. Install it with: pip install onnxruntime'
            ) from exc

        # 当前默认使用 CPUExecutionProvider，兼容性最好。
        self.session = ort.InferenceSession(self.model_path, providers=['CPUExecutionProvider'])
        self.input_name = self.session.get_inputs()[0].name
        self.class_names = self._load_class_names(self.classes_path)

    def detect(self, frame, context):
        """
        对当前帧做一次 ONNX YOLO 推理。
        """

        # 1. 预处理：缩放、填充、归一化、CHW 排列。
        blob, scale, pad_x, pad_y = self._preprocess(frame)

        # 2. 前向推理。
        outputs = self.session.run(None, {self.input_name: blob})

        # 3. 统一输出形状，兼容常见导出格式。
        predictions = self._normalize_predictions(outputs[0])

        if predictions.ndim != 2:
            return None

        boxes = []
        scores = []
        class_ids = []

        for row in predictions:
            # 一行至少要包含：bbox(4) + score/class 信息。
            if row.shape[0] < 6:
                continue

            # 不同 YOLO 导出格式对 objectness 和 class score 的布局并不完全一致，
            # 因此这里单独做一个拆分函数处理。
            objectness, class_scores = self._split_scores(row)
            if class_scores.size == 0:
                continue

            class_id = int(np.argmax(class_scores))
            confidence = objectness * float(class_scores[class_id])
            if confidence < self.confidence_threshold:
                continue

            # YOLO 原始输出通常是中心点坐标 + 宽高。
            cx, cy, w, h = row[:4]

            # 将 letterbox 之后的坐标映射回原图坐标系。
            x1 = (cx - w / 2.0 - pad_x) / scale
            y1 = (cy - h / 2.0 - pad_y) / scale
            width = w / scale
            height = h / scale

            boxes.append([int(x1), int(y1), int(width), int(height)])
            scores.append(float(confidence))
            class_ids.append(class_id)

        if not boxes:
            return None

        # NMS 用于去掉大量重叠框，只保留更可信的结果。
        indices = cv2.dnn.NMSBoxes(
            boxes,
            scores,
            self.confidence_threshold,
            self.nms_threshold,
        )
        if len(indices) == 0:
            return None

        # 当前工具默认只取 NMS 后的第一个最佳目标，便于和其它单目标方法保持一致。
        best_index = int(indices.flatten()[0])
        x, y, w, h = boxes[best_index]
        score = scores[best_index]
        class_id = class_ids[best_index]
        label = self.class_names[class_id] if 0 <= class_id < len(self.class_names) else str(class_id)
        return DetectionResult(
            bbox=(x, y, w, h),
            center=(x + w / 2.0, y + h / 2.0),
            confidence=score,
            label=label,
            method=self.display_name,
            metadata={'class_id': float(class_id)},
        )

    def _preprocess(self, frame):
        """
        把原始 BGR 图像变成模型输入张量。

        当前预处理过程采用常见的 letterbox 思路：
        - 保持长宽比缩放；
        - 其余部分用常数填充；
        - 再做 RGB、归一化、CHW 排列。
        """
        height, width = frame.shape[:2]
        scale = min(self.input_size / width, self.input_size / height)
        resized_width = int(round(width * scale))
        resized_height = int(round(height * scale))

        resized = cv2.resize(frame, (resized_width, resized_height))
        canvas = np.full((self.input_size, self.input_size, 3), 114, dtype=np.uint8)
        pad_x = (self.input_size - resized_width) // 2
        pad_y = (self.input_size - resized_height) // 2
        canvas[pad_y:pad_y + resized_height, pad_x:pad_x + resized_width] = resized

        rgb = cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB)
        blob = rgb.astype(np.float32) / 255.0
        blob = np.transpose(blob, (2, 0, 1))[None, ...]
        return blob, scale, pad_x, pad_y

    def _normalize_predictions(self, raw_output):
        """
        统一模型输出形状。

        常见 YOLO 导出模型可能输出：
        - `[N, C]`
        - `[1, N, C]`
        - `[1, C, N]`

        这里尽量把它归一化成 `[N, C]`，便于后续逐行解析。
        """
        predictions = np.squeeze(raw_output)
        if predictions.ndim != 2:
            return predictions

        if predictions.shape[0] < predictions.shape[1] and predictions.shape[0] <= 128:
            # 很多模型会把通道维放前面，这里转置回逐框排列。
            predictions = predictions.T

        return predictions

    def _split_scores(self, row):
        """
        从单条预测记录中拆出 objectness 和类别分数。

        不同 YOLO 导出格式存在两种常见情况：
        - `[cx, cy, w, h, class_scores...]`
        - `[cx, cy, w, h, objectness, class_scores...]`

        这里根据类别数和行长度做一个尽量稳妥的启发式兼容。
        """
        if self.class_names:
            if row.shape[0] == 4 + len(self.class_names):
                return 1.0, row[4:]
            if row.shape[0] == 5 + len(self.class_names):
                return float(row[4]), row[5:]

        if row.shape[0] <= 84:
            return 1.0, row[4:]

        return float(row[4]), row[5:]

    def _load_class_names(self, classes_path: str):
        """
        从文本文件加载类别名列表。
        """
        if not classes_path:
            return []
        path = Path(classes_path)
        if not path.exists():
            return []
        return [line.strip() for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]
