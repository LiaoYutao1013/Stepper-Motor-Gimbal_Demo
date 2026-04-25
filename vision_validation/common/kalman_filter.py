"""
Minimal 2D Kalman filter used to smooth detector center points.

这个模块不负责检测目标，只负责对“已经检测到的中心点”做时序估计。
"""

import numpy as np


class Kalman2DTracker:
    """
    一个简单的二维匀速模型卡尔曼滤波器。

    状态向量:
    [x, y, vx, vy]^T

    作用：
    - 平滑检测中心点抖动；
    - 在短时漏检时维持一个合理的预测位置；
    - 帮助观察“原始检测”与“滤波估计”的差异。
    """

    def __init__(
        self,
        dt: float = 1.0 / 30.0,
        process_noise: float = 1e-2,
        measurement_noise: float = 5.0,
    ) -> None:
        # `dt` 表示相邻两次更新之间的时间间隔。
        # 对实时视频来说，通常可以近似看成 `1 / FPS`。
        self.dt = dt

        # 状态转移矩阵 A：
        # 按照二维匀速模型，把 `[x, y, vx, vy]` 从上一时刻推进到下一时刻。
        self.A = np.array(
            [
                [1.0, 0.0, dt, 0.0],
                [0.0, 1.0, 0.0, dt],
                [0.0, 0.0, 1.0, 0.0],
                [0.0, 0.0, 0.0, 1.0],
            ],
            dtype=np.float32,
        )

        # 观测矩阵 H：
        # 检测器只能直接“测到位置”，测不到速度，
        # 所以这里只有 `x, y` 两项被观测。
        self.H = np.array(
            [
                [1.0, 0.0, 0.0, 0.0],
                [0.0, 1.0, 0.0, 0.0],
            ],
            dtype=np.float32,
        )

        # 过程噪声 Q：
        # 描述“运动模型本身的不确定性”。
        self.Q = np.eye(4, dtype=np.float32) * process_noise

        # 测量噪声 R：
        # 描述“检测器测量中心点时的不确定性”。
        self.R = np.eye(2, dtype=np.float32) * measurement_noise

        # 状态协方差矩阵 P：
        # 表示当前对状态估计的不确定程度。
        self.P = np.eye(4, dtype=np.float32) * 10.0

        # 当前状态估计值 x。
        self.x = np.zeros((4, 1), dtype=np.float32)

        # 是否已经拿到过第一帧有效测量。
        # 如果还没有初始化，预测是没有意义的。
        self.initialized = False

    def reset(self) -> None:
        """
        重置滤波器状态。

        典型场景：
        - 用户切换 ROI；
        - 长时间丢目标后想重新开始；
        - 想清空历史轨迹重新观察。
        """
        self.P = np.eye(4, dtype=np.float32) * 10.0
        self.x = np.zeros((4, 1), dtype=np.float32)
        self.initialized = False

    def predict(self):
        """
        只做预测，不做测量更新。

        当某一帧没有检测到目标时，运行器会调用这个方法，让滤波器根据历史速度
        给出一个“合理猜测位置”。
        """
        if not self.initialized:
            return None

        self.x = self.A @ self.x
        self.P = self.A @ self.P @ self.A.T + self.Q
        return float(self.x[0, 0]), float(self.x[1, 0])

    def update(self, measurement):
        """
        用新的观测值更新滤波器。

        `measurement` 是检测器给出的 `(x, y)` 中心点坐标。
        """
        z = np.array([[measurement[0]], [measurement[1]]], dtype=np.float32)

        if not self.initialized:
            # 第一次收到测量时，直接把位置初始化到观测值。
            # 速度先置零，后续让滤波器自己逐步收敛。
            self.x[0, 0] = z[0, 0]
            self.x[1, 0] = z[1, 0]
            self.x[2, 0] = 0.0
            self.x[3, 0] = 0.0
            self.initialized = True
            return measurement

        # 标准卡尔曼滤波两步：
        # 1. 先预测；
        # 2. 再用当前测量修正预测结果。
        self.predict()

        # innovation = 实际测量 - 预测测量
        innovation = z - self.H @ self.x

        # innovation covariance
        s = self.H @ self.P @ self.H.T + self.R

        # Kalman gain
        k = self.P @ self.H.T @ np.linalg.inv(s)

        # 用卡尔曼增益融合预测值和真实测量值。
        self.x = self.x + k @ innovation
        identity = np.eye(4, dtype=np.float32)
        self.P = (identity - k @ self.H) @ self.P
        return float(self.x[0, 0]), float(self.x[1, 0])
