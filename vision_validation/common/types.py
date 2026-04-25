"""
Common data types shared by all pure-vision modules.

这类文件通常不包含算法本身，而是定义“大家都要遵守的数据格式”。
统一数据结构之后，检测器、滤波器、绘图器、日志模块之间才能解耦。
"""

from dataclasses import dataclass, field
from typing import Dict, Optional, Tuple


@dataclass
class DetectionResult:
    """
    统一检测结果结构。

    无论底层算法是颜色阈值、模板匹配，还是 YOLO，
    最终都尽量输出成同样的数据格式。

    这样做的价值是：
    - 统一绘图逻辑；
    - 统一滤波逻辑；
    - 统一后续接入控制系统时的接口。
    """

    # 边界框，格式固定为 `(x, y, w, h)`：
    # - `x, y` 是左上角坐标
    # - `w, h` 是宽高
    bbox: Tuple[int, int, int, int]

    # 检测框中心点。
    # 云台控制后续最关心的通常就是这个量，因为控制目标本质上是“让中心回到画面中心”。
    center: Tuple[float, float]

    # 置信度。
    # 对深度学习方法通常是真实模型输出；
    # 对传统方法则往往是一个启发式估计值。
    confidence: float

    # 目标标签，例如 `face`、`person`、`color_blob`。
    label: str

    # 方法名，用来在统一可视化界面中区分结果来源。
    method: str

    # 扩展字段。
    # 当某些检测器还想多返回一些调试量（例如 contour area、class id、matching score）
    # 时，不必修改公共结构，直接放到 metadata 中即可。
    metadata: Dict[str, float] = field(default_factory=dict)


@dataclass
class FrameContext:
    """
    传递给检测器的运行上下文。

    `frame` 只是原始图像本身，但很多检测器还需要额外信息，例如：
    - 当前是第几帧；
    - 当前帧的时间戳；
    - 用户是否选择了 ROI；
    - 后续是否要做时间相关分析。

    把这些内容封装成 `FrameContext`，比在每个函数参数里零散传递更清晰。
    """

    # 当前帧编号，便于调试或做阶段性逻辑。
    frame_index: int

    # 当前帧对应的时间戳，单位秒。
    timestamp_s: float

    # 用户当前选择的 ROI。
    # 为 `None` 代表“不限制搜索区域”，检测器应该在全图搜索。
    roi: Optional[Tuple[int, int, int, int]] = None
