from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional, Tuple


@dataclass
class TargetDetection:
    """
    一次目标检测结果。

    这里统一抽象成“中心点 + 置信度 + 框”，这样无论后续是颜色跟踪、YOLO，
    还是模板匹配，发布给 ROS2 的信息结构都一致。
    """

    center_x: float
    center_y: float
    confidence: float
    bbox: Tuple[int, int, int, int]
    contour_area: float


class TargetDetector(ABC):
    @abstractmethod
    def detect(self, frame) -> Optional[TargetDetection]:
        """
        输入一帧图像，返回最优目标。

        如果没有检测到有效目标，则返回 None。
        """
        raise NotImplementedError
