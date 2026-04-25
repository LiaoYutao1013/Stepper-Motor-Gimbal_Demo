import time

import cv2

from .camera import UsbCamera
from .kalman_filter import Kalman2DTracker
from .roi_tools import save_roi_patch, select_roi
from .types import FrameContext
from .visualization import TrajectoryBuffer, draw_result


class VisionRunner:
    """
    统一运行器。

    它把所有方法共用的事情收口到一处：
    - 打开摄像头
    - 采图循环
    - 调检测器
    - 叠加卡尔曼滤波
    - 键盘和 ROI 交互
    - 显示结果

    这样每个 detector 都可以只专注于“怎么从一帧图像中找目标”，
    而不用自己处理窗口、键盘和运行循环。
    """

    def __init__(
        self,
        detector,
        camera_index: int,
        width: int,
        height: int,
        fps: float,
        preview_scale: float,
        use_kalman: bool,
        save_template_on_select: str,
    ) -> None:
        # 具体检测器实例，由入口工厂创建。
        self.detector = detector

        # 摄像头封装对象。
        self.camera = UsbCamera(camera_index, width, height, fps)

        # 预览缩放比例，仅影响显示，不影响检测。
        self.preview_scale = preview_scale

        # 是否启用卡尔曼滤波。
        self.use_kalman = use_kalman

        # ROI 保存为模板图时使用的默认输出路径。
        self.save_template_on_select = save_template_on_select

        # 卡尔曼跟踪器用于平滑中心点抖动。
        self.kalman = Kalman2DTracker(dt=1.0 / max(fps, 1.0))

        # 保存历史轨迹，用于在图像上绘制运动路径。
        self.trajectory = TrajectoryBuffer(maxlen=80)

        self.window_name = 'Vision Validation'
        self.frame_index = 0

        # 当前 ROI，None 表示全图搜索。
        self.current_roi = None

        # 缓存最新一帧，供 ROI 选择或模板保存使用。
        self.last_frame = None

    def run(self) -> None:
        """
        进入主循环。

        整个纯视觉工具真正持续运行的核心就在这里。
        """
        self.camera.open()
        self.detector.on_start()
        previous_time = time.time()

        try:
            while True:
                # 1. 从摄像头读取一帧图像。
                frame, timestamp_s = self.camera.read()
                self.last_frame = frame

                # 2. 构造上下文，把帧号、时间戳、ROI 传给 detector。
                context = FrameContext(
                    frame_index=self.frame_index,
                    timestamp_s=timestamp_s,
                    roi=self.current_roi,
                )

                # 3. 调用具体检测器，得到原始检测结果。
                detection = self.detector.detect(frame, context)

                # 4. 用卡尔曼滤波器对中心点做时序平滑。
                filtered_center = self._update_filter(detection)

                # 5. 计算显示用 FPS。
                now = time.time()
                fps_value = 1.0 / max(now - previous_time, 1e-6)
                previous_time = now

                if filtered_center is not None:
                    # 6. 只要有滤波后的中心，就把它加入历史轨迹。
                    self.trajectory.append(filtered_center)

                # 7. 统一绘制检测框、中心点、滤波结果和状态文字。
                display = draw_result(
                    frame=frame,
                    detection=detection,
                    filtered_center=filtered_center,
                    trajectory=self.trajectory,
                    method_name=self.detector.display_name,
                    frame_index=self.frame_index,
                    fps_value=fps_value,
                    roi=self.current_roi,
                )

                if self.preview_scale != 1.0:
                    # 可选的显示缩放，仅改变窗口显示大小，原始检测仍在原图上完成。
                    display = cv2.resize(
                        display,
                        None,
                        fx=self.preview_scale,
                        fy=self.preview_scale,
                        interpolation=cv2.INTER_LINEAR,
                    )

                # 8. 显示窗口并处理键盘输入。
                cv2.imshow(self.window_name, display)
                if self._handle_key(cv2.waitKey(1) & 0xFF):
                    break

                self.frame_index += 1
        finally:
            # 无论循环是正常退出还是异常中断，都要保证资源能被释放。
            self.detector.on_stop()
            self.camera.close()
            cv2.destroyAllWindows()

    def _update_filter(self, detection):
        """
        根据当前检测结果更新滤波器。

        逻辑分三种情况：
        - 没开启卡尔曼：直接返回原始中心点；
        - 开启卡尔曼且本帧没检测到目标：只做预测；
        - 开启卡尔曼且本帧检测到目标：用新测量更新滤波器。
        """
        if not self.use_kalman:
            return detection.center if detection is not None else None

        if detection is None:
            return self.kalman.predict()

        return self.kalman.update(detection.center)

    def _handle_key(self, key_code: int) -> bool:
        """
        处理按键交互。

        返回值：
        - `True`：表示主循环应退出
        - `False`：继续运行
        """
        if key_code == ord('q'):
            # 退出程序。
            return True

        if key_code == ord('r'):
            # 重置滤波器和轨迹，适合重新观察目标运动。
            self.kalman.reset()
            self.trajectory.clear()
            print('[INFO] Kalman filter reset')
            return False

        if key_code == ord('c'):
            # 清除 ROI，恢复到全图搜索。
            self.current_roi = None
            self.trajectory.clear()
            print('[INFO] ROI cleared')
            return False

        if key_code == ord('m'):
            # 用鼠标手动框选一个 ROI。
            if self.last_frame is None:
                return False
            roi = select_roi(self.window_name, self.last_frame)
            if roi is not None:
                self.current_roi = roi

                # 把 ROI 事件通知 detector。
                # 某些方法会据此重置状态或更新模板。
                self.detector.on_roi_selected(self.last_frame, roi)
                self.kalman.reset()
                self.trajectory.clear()
                print(f'[INFO] ROI selected: {roi}')
            return False

        if key_code == ord('s'):
            # 把当前 ROI 保存为模板图像。
            if self.last_frame is None or self.current_roi is None:
                print('[WARN] No ROI available to save as template')
                return False
            output_path = save_roi_patch(
                frame=self.last_frame,
                roi=self.current_roi,
                output_path=self.save_template_on_select,
            )
            print(f'[INFO] ROI template saved to: {output_path}')
            return False

        return False
