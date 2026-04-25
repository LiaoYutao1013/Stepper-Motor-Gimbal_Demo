"""
Standalone entry point for the pure-vision validation toolkit.

这个文件的职责很单一：
1. 定义命令行参数；
2. 根据参数选择具体检测器；
3. 创建统一运行器并启动实时预览循环。

它不关心任何具体算法实现细节，真正的检测逻辑都在 `methods/` 里。
"""

import argparse
import sys
from pathlib import Path

CURRENT_DIR = Path(__file__).resolve().parent

# 允许直接执行 `python vision_validation/main.py`。
#
# 由于这里是把脚本当作“独立入口”直接运行，而不是以安装后的包形式运行，
# 所以需要把当前目录显式加入 `sys.path`，这样 `common` 和 `methods`
# 目录下的模块才能被正常导入。
if str(CURRENT_DIR) not in sys.path:
    sys.path.insert(0, str(CURRENT_DIR))

from common.runner import VisionRunner
from common.registry import build_detector


def parse_args():
    """
    解析命令行参数。

    设计原则：
    - 所有检测方法都通过同一个入口启动；
    - 每个方法的专属参数也集中放在这里；
    - 即使某次运行不会用到某些参数，也统一保留，避免出现多个入口脚本。
    """
    parser = argparse.ArgumentParser(
        description='Standalone USB camera vision validation toolkit.'
    )

    # ------------------------------
    # Global runtime options
    # ------------------------------
    #
    # 这些参数控制“整个工具”的运行方式，例如选择哪种检测器、摄像头编号、
    # 显示缩放、是否启用卡尔曼滤波等。
    parser.add_argument(
        '--method',
        required=True,
        choices=[
            'color_blob',
            'motion',
            'template_match',
            'haar_face',
            'ultralytics_yolo',
            'onnx_yolo',
        ],
        help='Select which detector to run.',
    )
    parser.add_argument('--camera-index', type=int, default=0, help='USB camera index.')
    parser.add_argument('--width', type=int, default=640, help='Requested frame width.')
    parser.add_argument('--height', type=int, default=480, help='Requested frame height.')
    parser.add_argument('--fps', type=float, default=30.0, help='Requested camera FPS.')
    parser.add_argument(
        '--preview-scale',
        type=float,
        default=1.0,
        help='Scale factor applied to the displayed preview window.',
    )
    parser.add_argument(
        '--disable-kalman',
        action='store_true',
        help='Disable the Kalman filter and draw raw detections only.',
    )
    parser.add_argument(
        '--save-template-on-select',
        type=str,
        default='vision_validation/assets/template_patch.png',
        help='Path used when pressing s after selecting an ROI.',
    )

    # ------------------------------
    # Color blob detector options
    # ------------------------------
    #
    # 这组参数只对 `color_blob` 方法有效。
    # 它们描述 HSV 颜色阈值，用于从图像中筛出指定颜色区域。
    parser.add_argument('--lower-h', type=int, default=0)
    parser.add_argument('--lower-s', type=int, default=100)
    parser.add_argument('--lower-v', type=int, default=80)
    parser.add_argument('--upper-h', type=int, default=10)
    parser.add_argument('--upper-s', type=int, default=255)
    parser.add_argument('--upper-v', type=int, default=255)
    parser.add_argument('--second-range-enabled', action='store_true')
    parser.add_argument('--second-lower-h', type=int, default=170)
    parser.add_argument('--second-lower-s', type=int, default=100)
    parser.add_argument('--second-lower-v', type=int, default=80)
    parser.add_argument('--second-upper-h', type=int, default=179)
    parser.add_argument('--second-upper-s', type=int, default=255)
    parser.add_argument('--second-upper-v', type=int, default=255)
    parser.add_argument('--min-area', type=float, default=600.0)

    # ------------------------------
    # Motion detector options
    # ------------------------------
    #
    # 这组参数只对 `motion` 方法有效。
    # 它们控制前景运动区域与背景之间的差异阈值，以及最小运动面积。
    parser.add_argument(
        '--motion-threshold',
        type=int,
        default=32,
        help='Binary threshold used by frame-difference motion detection.',
    )
    parser.add_argument(
        '--motion-min-area',
        type=float,
        default=900.0,
        help='Minimum moving blob area for motion detection.',
    )

    # ------------------------------
    # Template matching options
    # ------------------------------
    #
    # 模板匹配需要一个模板图像和一个相似度阈值。
    # 模板可以来自已有文件，也可以在运行中按键保存 ROI 后生成。
    parser.add_argument(
        '--template-path',
        type=str,
        default='vision_validation/assets/template_patch.png',
        help='Path to the template image used by template matching.',
    )
    parser.add_argument(
        '--template-threshold',
        type=float,
        default=0.72,
        help='Minimum similarity accepted by template matching.',
    )

    # ------------------------------
    # Haar cascade options
    # ------------------------------
    #
    # Haar 级联是传统目标检测方法之一，这里主要保留常用的缩放因子、
    # 邻域阈值和级联文件路径。
    parser.add_argument(
        '--haar-cascade',
        type=str,
        default='',
        help='Optional explicit cascade XML path. Empty means use OpenCV default face cascade.',
    )
    parser.add_argument(
        '--haar-scale-factor',
        type=float,
        default=1.1,
        help='Scale factor used by Haar cascade detection.',
    )
    parser.add_argument(
        '--haar-min-neighbors',
        type=int,
        default=5,
        help='Neighbor count used by Haar cascade detection.',
    )

    # ------------------------------
    # Ultralytics YOLO options
    # ------------------------------
    #
    # 这组参数用于直接调用 Ultralytics 提供的高层 YOLO 接口。
    # 这种方式开发效率最高，适合快速验证深度学习检测效果。
    parser.add_argument(
        '--ultralytics-model',
        type=str,
        default='yolov8n.pt',
        help='Ultralytics model path or model name.',
    )
    parser.add_argument(
        '--ultralytics-class',
        type=int,
        default=-1,
        help='Only keep this class id. -1 means keep all classes.',
    )
    parser.add_argument(
        '--ultralytics-conf',
        type=float,
        default=0.35,
        help='Confidence threshold for Ultralytics YOLO.',
    )

    # ------------------------------
    # ONNX YOLO options
    # ------------------------------
    #
    # 这组参数用于运行 ONNX 导出的 YOLO 模型。
    # 它比 Ultralytics 版本更接近“部署态”，因为前后处理都在本工程中显式实现。
    parser.add_argument(
        '--onnx-model',
        type=str,
        default='',
        help='Path to ONNX YOLO model.',
    )
    parser.add_argument(
        '--onnx-classes',
        type=str,
        default='',
        help='Optional class names txt file, one class per line.',
    )
    parser.add_argument(
        '--onnx-input-size',
        type=int,
        default=640,
        help='Square input size for ONNX YOLO model.',
    )
    parser.add_argument(
        '--onnx-conf',
        type=float,
        default=0.30,
        help='Confidence threshold for ONNX YOLO.',
    )
    parser.add_argument(
        '--onnx-nms',
        type=float,
        default=0.45,
        help='NMS IoU threshold for ONNX YOLO.',
    )

    return parser.parse_args()


def main():
    """
    程序入口。

    这里做三件事：
    1. 读取命令行参数；
    2. 通过工厂函数创建具体检测器；
    3. 把检测器交给统一运行器，进入实时视觉循环。
    """
    args = parse_args()

    # `build_detector` 是一个工厂函数。
    # 它根据 `--method` 返回一个具体的 detector 实例，
    # 这样入口层不需要知道各个方法的内部实现。
    detector = build_detector(args)

    # `VisionRunner` 负责所有通用工作：
    # - 打开摄像头
    # - 循环采图
    # - 调用 detector.detect()
    # - 调用卡尔曼滤波
    # - 绘制结果
    # - 处理按键和 ROI 交互
    runner = VisionRunner(
        detector=detector,
        camera_index=args.camera_index,
        width=args.width,
        height=args.height,
        fps=args.fps,
        preview_scale=args.preview_scale,
        use_kalman=not args.disable_kalman,
        save_template_on_select=args.save_template_on_select,
    )
    runner.run()


if __name__ == '__main__':
    main()
