"""
Base detector abstraction.

这个文件的作用是定义“一个检测器至少应该长什么样”。
只要遵守这里的接口，新的检测方法就能无缝接入统一入口和运行器。
"""

from abc import ABC, abstractmethod
from typing import Optional

from .types import DetectionResult, FrameContext


class BaseDetector(ABC):
    """
    所有检测器的公共基类。

    一个检测器在这套工具里通常会经历以下生命周期：
    1. 被入口脚本创建；
    2. `on_start()` 做资源初始化；
    3. `detect()` 在每一帧上重复调用；
    4. 用户如果框选 ROI，会触发 `on_roi_selected()`；
    5. 退出时调用 `on_stop()` 释放资源。

    这样设计之后：
    - 运行器不用关心具体算法；
    - 每种算法也不需要自己管理主循环。
    """

    # 给统一可视化使用的名称。
    display_name = 'base'

    # 标记该检测器是否天然适合配合 ROI 使用。
    # 当前运行器不会强制检查这个字段，但它有文档和后续扩展价值。
    supports_roi_selection = False

    def on_start(self) -> None:
        """
        检测器启动时调用一次。

        典型用途：
        - 加载模型；
        - 打开文件；
        - 初始化状态；
        - 检查依赖。
        """

    def on_stop(self) -> None:
        """
        检测器退出时调用一次。

        典型用途：
        - 释放模型或句柄；
        - 清理缓存；
        - 输出统计信息。
        """

    def on_roi_selected(self, frame, roi) -> None:
        """
        用户在窗口中框选 ROI 后调用。

        并不是每一种检测器都需要特别处理 ROI：
        - 颜色检测通常只需在 detect() 中缩小搜索范围；
        - 模板匹配则可能直接把 ROI 保存成模板；
        - 运动检测则可能需要重置背景模型。

        因此这里提供一个可选钩子，让有需要的方法覆盖它。
        """

    @abstractmethod
    def detect(self, frame, context: FrameContext) -> Optional[DetectionResult]:
        """
        核心检测接口。

        输入：
        - `frame`：当前视频帧
        - `context`：额外上下文，例如帧号、时间戳、ROI

        输出：
        - `DetectionResult`：如果找到了目标
        - `None`：如果这一帧没有找到可接受目标
        """
        raise NotImplementedError
