"""
Detector factory registry.

这个文件把命令行里的 `--method` 文本映射成真正的 detector 实例。
入口脚本只需要调用 `build_detector(args)`，不必知道具体类名。
"""

from methods.deep_learning.onnx_yolo.detector import OnnxYoloDetector
from methods.deep_learning.yolo_ultralytics.detector import UltralyticsYoloDetector
from methods.traditional.color_blob.detector import ColorBlobDetector
from methods.traditional.haar_face.detector import HaarFaceDetector
from methods.traditional.motion.detector import MotionDetector
from methods.traditional.template_match.detector import TemplateMatchDetector


def build_detector(args):
    """
    根据命令行参数构建具体检测器。

    这里的角色类似“简单工厂”：
    - 统一处理不同检测器的构造参数；
    - 把入口层和具体实现层分离。
    """
    if args.method == 'color_blob':
        # 颜色阈值法。
        return ColorBlobDetector(
            lower_h=args.lower_h,
            lower_s=args.lower_s,
            lower_v=args.lower_v,
            upper_h=args.upper_h,
            upper_s=args.upper_s,
            upper_v=args.upper_v,
            second_range_enabled=args.second_range_enabled,
            second_lower_h=args.second_lower_h,
            second_lower_s=args.second_lower_s,
            second_lower_v=args.second_lower_v,
            second_upper_h=args.second_upper_h,
            second_upper_s=args.second_upper_s,
            second_upper_v=args.second_upper_v,
            min_area=args.min_area,
        )

    if args.method == 'motion':
        # 帧间差分 / 背景建模法。
        return MotionDetector(
            threshold_value=args.motion_threshold,
            min_area=args.motion_min_area,
        )

    if args.method == 'template_match':
        # 经典模板匹配法。
        return TemplateMatchDetector(
            template_path=args.template_path,
            threshold=args.template_threshold,
        )

    if args.method == 'haar_face':
        # OpenCV Haar cascade 人脸检测。
        return HaarFaceDetector(
            cascade_path=args.haar_cascade,
            scale_factor=args.haar_scale_factor,
            min_neighbors=args.haar_min_neighbors,
        )

    if args.method == 'ultralytics_yolo':
        # 高层封装的 YOLO，适合快速验证深度学习检测效果。
        return UltralyticsYoloDetector(
            model_name_or_path=args.ultralytics_model,
            class_id=args.ultralytics_class,
            confidence_threshold=args.ultralytics_conf,
        )

    if args.method == 'onnx_yolo':
        # ONNX 版本 YOLO，更接近部署态。
        return OnnxYoloDetector(
            model_path=args.onnx_model,
            classes_path=args.onnx_classes,
            input_size=args.onnx_input_size,
            confidence_threshold=args.onnx_conf,
            nms_threshold=args.onnx_nms,
        )

    raise ValueError(f'Unsupported method: {args.method}')
