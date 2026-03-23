<<<<<<< HEAD
"""
MoveNet 人体姿态估计核心处理器 (TFLite 版本) - 修复版
包含模型加载、预处理、推理、可视化等可复用函数。
主要改进：load_tflite_model 现在返回模型输入尺寸，确保预处理尺寸正确。
"""

import numpy as np
import cv2
import tflite_runtime.interpreter as tflite
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.collections import LineCollection


# 人体关键点定义（17个关键点）
KEYPOINT_NAMES = [
    'nose',           # 0
    'left_eye',       # 1
    'right_eye',      # 2
    'left_ear',       # 3
    'right_ear',      # 4
    'left_shoulder',  # 5
    'right_shoulder', # 6
    'left_elbow',     # 7
    'right_elbow',    # 8
    'left_wrist',     # 9
    'right_wrist',    # 10
    'left_hip',       # 11
    'right_hip',      # 12
    'left_knee',      # 13
    'right_knee',     # 14
    'left_ankle',     # 15
    'right_ankle'     # 16
]

# 骨骼连接定义
BODY_CONNECTIONS = [
    (0, 1), (0, 2), (1, 3), (2, 4),
    (5, 6), (5, 11), (6, 12), (11, 12),
    (5, 7), (7, 9),
    (6, 8), (8, 10),
    (11, 13), (13, 15),
    (12, 14), (14, 16),
]


def load_tflite_model(model_path):
    """
    加载 TFLite 模型并返回解释器、输入输出详情及模型输入尺寸。
    
    参数:
        model_path (str): .tflite 模型文件的路径
        
    返回:
        tuple: (interpreter, input_details, output_details, input_size)
        input_size 是从模型输入形状中提取的（如 192 或 256）
    """
    try:
        interpreter = tflite.Interpreter(model_path=model_path)
        interpreter.allocate_tensors()
        input_details = interpreter.get_input_details()
        output_details = interpreter.get_output_details()
        
        # 从模型输入形状中提取输入尺寸
        # 输入形状通常为 [1, input_size, input_size, 3]
        input_shape = input_details[0]['shape']
        if len(input_shape) == 4:  # NHWC 格式
            input_size = int(input_shape[1])  # 应为 192 或 256
        else:
            # 回退到默认值，但记录警告
            input_size = 256
            print(f"[警告] 无法从模型输入形状 {input_shape} 确定输入尺寸，使用默认值 {input_size}")
        
        return interpreter, input_details, output_details, input_size
    except Exception as e:
        raise RuntimeError(f"模型加载失败: {e}")


def preprocess_frame(frame_bgr, input_size=256, target_dtype=np.uint8):
    """
    将BGR格式的帧图像预处理为MoveNet TFLite模型所需的输入格式。

    参数:
        frame_bgr (np.ndarray): BGR格式的图像，形状为 (H, W, 3)
        input_size (int): 模型期望的输入尺寸
        target_dtype (np.dtype): 模型期望的输入数据类型。应为 np.uint8 或 np.float32。

    返回:
        tuple: (input_tensor, scale, offset)
        input_tensor 的数据类型和范围将根据 target_dtype 确定。
    """
    # 转换BGR为RGB
    frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
    original_height, original_width = frame_rgb.shape[:2]

    # 计算缩放比例，保持长宽比
    scale = min(input_size / original_height, input_size / original_width)
    new_height = int(original_height * scale)
    new_width = int(original_width * scale)

    # 调整图像大小
    resized_image = cv2.resize(frame_rgb, (new_width, new_height))

    # 创建画布并填充
    padded_image = np.zeros((input_size, input_size, 3), dtype=frame_rgb.dtype)
    y_offset = (input_size - new_height) // 2
    x_offset = (input_size - new_width) // 2
    padded_image[y_offset:y_offset+new_height, x_offset:x_offset+new_width] = resized_image

    # 添加批次维度
    input_tensor = np.expand_dims(padded_image, axis=0)

    # 关键修改：根据目标数据类型转换数值范围和类型
    if target_dtype == np.uint8:
        # 用于V4+量化模型（float16/int8）：范围[0, 255], 类型uint8
        input_tensor = np.clip(input_tensor, 0, 255).astype(np.uint8)
    elif target_dtype == np.float32:
        # 用于V3及以前的非量化模型：范围[0, 255], 类型float32
        # 注意：保持数值范围不变，只转换类型
        input_tensor = input_tensor.astype(np.float32)
    else:
        # 对于其他类型（如float16, int8），在run_inference函数中再做转换
        # 这里先统一转为float32作为中间表示
        input_tensor = input_tensor.astype(np.float32)

    return input_tensor, scale, (x_offset, y_offset)

def run_inference(interpreter, input_details, output_details, input_tensor):
    """
    在预处理后的输入张量上运行推理。

    参数:
        interpreter: TFLite 解释器
        input_details: 输入张量信息
        output_details: 输出张量信息
        input_tensor: 预处理后的输入数据（uint8, 0-255）

    返回:
        np.ndarray: 关键点数据，形状为 (1, 1, 17, 3)
    """
    # 获取模型期望的输入数据类型
    input_dtype = input_details[0]['dtype']

    # 根据模型期望的 dtype 对输入数据进行转换
    if input_dtype == np.uint8:
        # 模型期望 uint8 (0-255) - V4+ 量化模型（float16/int8）
        # 输入已经是uint8范围[0,255]，直接使用
        input_tensor = np.clip(input_tensor, 0, 255).astype(np.uint8)
    elif input_dtype == np.float32:
        # 模型期望 float32 (0-255) - V3及以前的非量化模型
        # 转换为float32，但保持[0,255]的数值范围（不要除以255.0）
        input_tensor = input_tensor.astype(np.float32)
    elif input_dtype == np.float16:
        # 模型期望 float16 - 这种情况较少，可能是特殊的float16模型
        # 转换为float16，范围可能为[0.0, 1.0]或[0,255]。根据文档，V4+的输入是uint8，但如果是float16模型，通常期望归一化数据。
        # 根据文档，新版的float16模型输入是uint8，所以此分支可能用不到。
        # 保险起见，如果遇到，提供一种通用处理：归一化到[0,1]再转float16
        # 但更推荐根据模型的实际需求或量化参数来处理。
        quantization = input_details[0].get('quantization', (1.0, 0))
        input_scale = quantization[0]
        input_zero_point = quantization[1]
        if input_scale != 0:
            # 有量化参数，使用量化公式
            input_tensor = (input_tensor / 255.0 / input_scale + input_zero_point).astype(np.float16)
        else:
            # 无量化参数，假设期望归一化到[0,1]
            input_tensor = (input_tensor / 255.0).astype(np.float16)
    elif input_dtype == np.int8:
        # 模型期望 int8 - 通常是量化模型。根据文档V4+，输入是uint8，所以这里需要转换。
        quantization = input_details[0].get('quantization', (1.0, 0))
        input_scale = quantization[0]
        input_zero_point = quantization[1]
        if input_scale != 0:
            # 使用量化参数进行转换
            # 输入是[0,255]的uint8，需要先归一化到[0,1]。
            normalized_input = input_tensor / 255.0
            # 然后根据量化公式转换为int8
            input_tensor = np.clip(np.round(normalized_input / input_scale + input_zero_point), -128, 127).astype(np.int8)
        else:
            # 如果没有量化参数，使用默认映射（这种情况通常不会发生）
            print(f"[警告] int8 模型缺少量化参数，使用默认映射。")
            input_tensor = np.clip(input_tensor - 128, -128, 127).astype(np.int8)
    else:
        # 其他未考虑的类型，发出警告并按默认 float32 处理（非归一化）
        print(f"[WARNING] 不支持的模型输入数据类型: {input_dtype}，将按 float32 (0-255) 处理。")
        input_tensor = input_tensor.astype(np.float32)

    # 设置输入并运行推理
    interpreter.set_tensor(input_details[0]['index'], input_tensor)
    interpreter.invoke()

    # 获取输出
    keypoints_with_scores = interpreter.get_tensor(output_details[0]['index'])

    # 统一输出形状
    if keypoints_with_scores.ndim == 3 and keypoints_with_scores.shape[0] == 1:
        keypoints_with_scores = np.expand_dims(keypoints_with_scores, axis=1)

    return keypoints_with_scores

def visualize_pose_on_frame(frame_bgr, keypoints_with_scores, scale, offset, 
                           input_size=256, min_confidence=0.3, connection_confidence=0.1):
    """
    在帧图像上绘制人体姿态（使用OpenCV，适合视频处理）。
    
    参数:
        frame_bgr: BGR格式的原始帧
        keypoints_with_scores: 关键点数据
        scale: 预处理时的缩放比例
        offset: 预处理时的偏移量
        input_size: 模型输入尺寸
        min_confidence: 关键点最小置信度
        connection_confidence: 骨骼连接最小置信度
        
    返回:
        np.ndarray: 绘制了姿态的BGR图像
    """
    # 转换BGR为RGB用于处理
    frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
    frame_vis = frame_rgb.copy()
    
    keypoints = keypoints_with_scores[0, 0, :, :]
    img_height, img_width, _ = frame_rgb.shape
    
    # 计算关键点在原始图像中的坐标
    pixel_coords = []
    for y_norm, x_norm, conf in keypoints:
        if conf > min_confidence:
            x_pixel = int((x_norm * input_size - offset[0]) / scale)
            y_pixel = int((y_norm * input_size - offset[1]) / scale)
            x_pixel = np.clip(x_pixel, 0, img_width - 1)
            y_pixel = np.clip(y_pixel, 0, img_height - 1)
            pixel_coords.append((x_pixel, y_pixel, conf))
        else:
            pixel_coords.append((None, None, conf))
    
    # 绘制骨骼连接
    for start_idx, end_idx in BODY_CONNECTIONS:
        x1, y1, conf1 = pixel_coords[start_idx]
        x2, y2, conf2 = pixel_coords[end_idx]
        
        if (conf1 > connection_confidence and conf2 > connection_confidence and 
            x1 is not None and y1 is not None and x2 is not None and y2 is not None):
            avg_conf = (conf1 + conf2) / 2
            color = (0, int(200 * min(1.0, avg_conf)), 0)  # 绿色，透明度基于置信度
            thickness = int(3 * min(1.5, avg_conf))
            if thickness < 1:
                thickness = 1
            elif thickness > 10:  # 设置一个合理的最大厚度
                thickness = 10
            cv2.line(frame_vis, (x1, y1), (x2, y2), color, thickness)
    
    # 绘制关键点
    for i, (x, y, conf) in enumerate(pixel_coords):
        if x is not None and y is not None and conf > min_confidence:
            if conf > 0.7:
                color, radius = (255, 0, 0), 6  # 红色
            elif conf > 0.4:
                color, radius = (255, 255, 0), 5  # 黄色
            else:
                color, radius = (0, 0, 255), 4  # 蓝色
            
            cv2.circle(frame_vis, (x, y), radius, color, -1)
            cv2.circle(frame_vis, (x, y), radius, (0, 0, 0), 1)  # 黑色边框
            
            # 添加标签
            label = f"{i}:{KEYPOINT_NAMES[i][:3]}"
            font_scale = 0.4
            thickness = 1
            (text_width, text_height), baseline = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 
                                                                  font_scale, thickness)
            
            # 根据位置调整标签位置
            text_x = x + 8 if i % 2 == 0 else x - text_width - 8
            text_y = y + 8 if i < 8 else y - 8
            
            # 确保文本在图像范围内
            text_x = np.clip(text_x, 0, img_width - text_width)
            text_y = np.clip(text_y, text_height, img_height)
            
            # 绘制文本背景和文字
            cv2.rectangle(frame_vis, 
                         (text_x, text_y - text_height - 2),
                         (text_x + text_width, text_y + 2),
                         (0, 0, 0), -1)
            cv2.putText(frame_vis, label, (text_x, text_y), 
                       cv2.FONT_HERSHEY_SIMPLEX, font_scale, (255, 255, 255), thickness)
    
    # 转换回BGR
    return cv2.cvtColor(frame_vis, cv2.COLOR_RGB2BGR)


def print_keypoint_details(keypoints_with_scores, scale, offset, img_width, img_height, input_size=256):
    """
    打印关键点详细信息。
    
    参数:
        keypoints_with_scores: 关键点数据
        scale: 缩放比例
        offset: 偏移量
        img_width: 图像宽度
        img_height: 图像高度
        input_size: 模型输入尺寸
    """
    keypoints = keypoints_with_scores[0, 0, :, :]
    sorted_indices = np.argsort(-keypoints[:, 2])
    
    print("-" * 60)
    # 修正列标签：注意keypoints内部顺序是[y, x, confidence]
    print(f"{'序号':<4} {'部位名称':<15} {'X像素':<8} {'Y像素':<8} {'置信度':<8}")
    print("-" * 60)
    
    for idx in sorted_indices:
        y_norm, x_norm, conf = keypoints[idx]
        # 注意：x_norm 对应横坐标，y_norm 对应纵坐标
        x_pixel = int((x_norm * input_size - offset[0]) / scale)
        y_pixel = int((y_norm * input_size - offset[1]) / scale)
        x_pixel = np.clip(x_pixel, 0, img_width - 1)
        y_pixel = np.clip(y_pixel, 0, img_height - 1)
        # 修正打印顺序：先X后Y
        print(f"{idx:<4} {KEYPOINT_NAMES[idx]:<15} {x_pixel:<8} {y_pixel:<8} {conf:.4f}")


def visualize_pose_matplotlib(frame_bgr, keypoints_with_scores, scale, offset,
                             input_size=256, min_confidence=0.3, connection_confidence=0.1,
                             output_path=None, show_plot=True):
    """
    使用matplotlib可视化姿态（适合高质量图片输出）。
    
    参数:
        frame_bgr: BGR格式图像
        keypoints_with_scores: 关键点数据
        scale, offset: 预处理参数
        input_size: 模型输入尺寸
        min_confidence: 关键点最小置信度
        connection_confidence: 骨骼连接最小置信度
        output_path: 输出文件路径
        show_plot: 是否显示图形
        
    返回:
        tuple: (fig, ax) matplotlib图形和坐标轴对象
    """
    # 转换BGR为RGB
    frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
    img_height, img_width, _ = frame_rgb.shape
    
    fig, ax = plt.subplots(figsize=(img_width/100, img_height/100))
    ax.imshow(frame_rgb)
    ax.set_title('MoveNet Pose Estimation', fontsize=16, fontweight='bold')
    
    keypoints = keypoints_with_scores[0, 0, :, :]
    
    # 绘制骨骼连接
    connections_to_draw = []
    colors_for_connections = []
    
    for start_idx, end_idx in BODY_CONNECTIONS:
        y1, x1, conf1 = keypoints[start_idx]
        y2, x2, conf2 = keypoints[end_idx]
        
        if conf1 > connection_confidence and conf2 > connection_confidence:
            x1_pixel = int((x1 * input_size - offset[0]) / scale)
            y1_pixel = int((y1 * input_size - offset[1]) / scale)
            x2_pixel = int((x2 * input_size - offset[0]) / scale)
            y2_pixel = int((y2 * input_size - offset[1]) / scale)
            
            x1_pixel = np.clip(x1_pixel, 0, img_width - 1)
            y1_pixel = np.clip(y1_pixel, 0, img_height - 1)
            x2_pixel = np.clip(x2_pixel, 0, img_width - 1)
            y2_pixel = np.clip(y2_pixel, 0, img_height - 1)
            
            connections_to_draw.append([(x1_pixel, y1_pixel), (x2_pixel, y2_pixel)])
            avg_conf = (conf1 + conf2) / 2
            colors_for_connections.append((0, 0.8, 0.2, min(0.9, avg_conf)))
    
    if connections_to_draw:
        lc = LineCollection(connections_to_draw, colors=colors_for_connections,
                           linewidths=3, alpha=0.7, linestyle='-')
        ax.add_collection(lc)
    
    # 绘制关键点
    for i, (y, x, conf) in enumerate(keypoints):
        if conf > min_confidence:
            x_pixel = int((x * input_size - offset[0]) / scale)
            y_pixel = int((y * input_size - offset[1]) / scale)
            x_pixel = np.clip(x_pixel, 0, img_width - 1)
            y_pixel = np.clip(y_pixel, 0, img_height - 1)
            
            if conf > 0.7:
                color, size = 'red', 120
            elif conf > 0.4:
                color, size = 'yellow', 100
            else:
                color, size = 'blue', 80
            
            ax.scatter(x_pixel, y_pixel, s=size, c=color, marker='o',
                      edgecolors='black', linewidth=2, zorder=5)
            
            label = f"{i}:{KEYPOINT_NAMES[i]}"
            offset_x = 15 if i % 2 == 0 else -15
            offset_y = 15 if i < 8 else -15
            
            ax.text(x_pixel + offset_x, y_pixel + offset_y, label, fontsize=9,
                   fontweight='bold', color='white', backgroundcolor='black',
                   bbox=dict(boxstyle="round,pad=0.3", facecolor='black', alpha=0.7))
    
    # 添加统计信息
    high_conf = np.sum(keypoints[:, 2] > 0.7)
    med_conf = np.sum((keypoints[:, 2] > 0.4) & (keypoints[:, 2] <= 0.7))
    low_conf = np.sum((keypoints[:, 2] > min_confidence) & (keypoints[:, 2] <= 0.4))
    
    info_text = f"Keypoint Confidence Statistics:\nHigh(>0.7): {high_conf}/17\nMedium(0.4-0.7): {med_conf}/17\nLow(>0.3): {low_conf}/17"
    ax.text(0.02, 0.98, info_text, transform=ax.transAxes, fontsize=10,
           verticalalignment='top', bbox=dict(boxstyle="round,pad=0.5", facecolor='white', alpha=0.8))
    
    ax.axis('off')
    plt.tight_layout()
    
    if output_path:
        plt.savefig(output_path, dpi=150, bbox_inches='tight')
        print(f"[INFO] 结果已保存至: {output_path}")
    
    if show_plot:
        plt.show()
    else:
        plt.close(fig)
    
=======
"""
MoveNet 人体姿态估计核心处理器 (TFLite 版本) - 修复版
包含模型加载、预处理、推理、可视化等可复用函数。
主要改进：load_tflite_model 现在返回模型输入尺寸，确保预处理尺寸正确。
"""

import numpy as np
import cv2
import tflite_runtime.interpreter as tflite
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.collections import LineCollection


# 人体关键点定义（17个关键点）
KEYPOINT_NAMES = [
    'nose',           # 0
    'left_eye',       # 1
    'right_eye',      # 2
    'left_ear',       # 3
    'right_ear',      # 4
    'left_shoulder',  # 5
    'right_shoulder', # 6
    'left_elbow',     # 7
    'right_elbow',    # 8
    'left_wrist',     # 9
    'right_wrist',    # 10
    'left_hip',       # 11
    'right_hip',      # 12
    'left_knee',      # 13
    'right_knee',     # 14
    'left_ankle',     # 15
    'right_ankle'     # 16
]

# 骨骼连接定义
BODY_CONNECTIONS = [
    (0, 1), (0, 2), (1, 3), (2, 4),
    (5, 6), (5, 11), (6, 12), (11, 12),
    (5, 7), (7, 9),
    (6, 8), (8, 10),
    (11, 13), (13, 15),
    (12, 14), (14, 16),
]


def load_tflite_model(model_path):
    """
    加载 TFLite 模型并返回解释器、输入输出详情及模型输入尺寸。
    
    参数:
        model_path (str): .tflite 模型文件的路径
        
    返回:
        tuple: (interpreter, input_details, output_details, input_size)
        input_size 是从模型输入形状中提取的（如 192 或 256）
    """
    try:
        interpreter = tflite.Interpreter(model_path=model_path)
        interpreter.allocate_tensors()
        input_details = interpreter.get_input_details()
        output_details = interpreter.get_output_details()
        
        # 从模型输入形状中提取输入尺寸
        # 输入形状通常为 [1, input_size, input_size, 3]
        input_shape = input_details[0]['shape']
        if len(input_shape) == 4:  # NHWC 格式
            input_size = int(input_shape[1])  # 应为 192 或 256
        else:
            # 回退到默认值，但记录警告
            input_size = 256
            print(f"[警告] 无法从模型输入形状 {input_shape} 确定输入尺寸，使用默认值 {input_size}")
        
        return interpreter, input_details, output_details, input_size
    except Exception as e:
        raise RuntimeError(f"模型加载失败: {e}")


def preprocess_frame(frame_bgr, input_size=256, target_dtype=np.uint8):
    """
    将BGR格式的帧图像预处理为MoveNet TFLite模型所需的输入格式。

    参数:
        frame_bgr (np.ndarray): BGR格式的图像，形状为 (H, W, 3)
        input_size (int): 模型期望的输入尺寸
        target_dtype (np.dtype): 模型期望的输入数据类型。应为 np.uint8 或 np.float32。

    返回:
        tuple: (input_tensor, scale, offset)
        input_tensor 的数据类型和范围将根据 target_dtype 确定。
    """
    # 转换BGR为RGB
    frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
    original_height, original_width = frame_rgb.shape[:2]

    # 计算缩放比例，保持长宽比
    scale = min(input_size / original_height, input_size / original_width)
    new_height = int(original_height * scale)
    new_width = int(original_width * scale)

    # 调整图像大小
    resized_image = cv2.resize(frame_rgb, (new_width, new_height))

    # 创建画布并填充
    padded_image = np.zeros((input_size, input_size, 3), dtype=frame_rgb.dtype)
    y_offset = (input_size - new_height) // 2
    x_offset = (input_size - new_width) // 2
    padded_image[y_offset:y_offset+new_height, x_offset:x_offset+new_width] = resized_image

    # 添加批次维度
    input_tensor = np.expand_dims(padded_image, axis=0)

    # 关键修改：根据目标数据类型转换数值范围和类型
    if target_dtype == np.uint8:
        # 用于V4+量化模型（float16/int8）：范围[0, 255], 类型uint8
        input_tensor = np.clip(input_tensor, 0, 255).astype(np.uint8)
    elif target_dtype == np.float32:
        # 用于V3及以前的非量化模型：范围[0, 255], 类型float32
        # 注意：保持数值范围不变，只转换类型
        input_tensor = input_tensor.astype(np.float32)
    else:
        # 对于其他类型（如float16, int8），在run_inference函数中再做转换
        # 这里先统一转为float32作为中间表示
        input_tensor = input_tensor.astype(np.float32)

    return input_tensor, scale, (x_offset, y_offset)

def run_inference(interpreter, input_details, output_details, input_tensor):
    """
    在预处理后的输入张量上运行推理。

    参数:
        interpreter: TFLite 解释器
        input_details: 输入张量信息
        output_details: 输出张量信息
        input_tensor: 预处理后的输入数据（uint8, 0-255）

    返回:
        np.ndarray: 关键点数据，形状为 (1, 1, 17, 3)
    """
    # 获取模型期望的输入数据类型
    input_dtype = input_details[0]['dtype']

    # 根据模型期望的 dtype 对输入数据进行转换
    if input_dtype == np.uint8:
        # 模型期望 uint8 (0-255) - V4+ 量化模型（float16/int8）
        # 输入已经是uint8范围[0,255]，直接使用
        input_tensor = np.clip(input_tensor, 0, 255).astype(np.uint8)
    elif input_dtype == np.float32:
        # 模型期望 float32 (0-255) - V3及以前的非量化模型
        # 转换为float32，但保持[0,255]的数值范围（不要除以255.0）
        input_tensor = input_tensor.astype(np.float32)
    elif input_dtype == np.float16:
        # 模型期望 float16 - 这种情况较少，可能是特殊的float16模型
        # 转换为float16，范围可能为[0.0, 1.0]或[0,255]。根据文档，V4+的输入是uint8，但如果是float16模型，通常期望归一化数据。
        # 根据文档，新版的float16模型输入是uint8，所以此分支可能用不到。
        # 保险起见，如果遇到，提供一种通用处理：归一化到[0,1]再转float16
        # 但更推荐根据模型的实际需求或量化参数来处理。
        quantization = input_details[0].get('quantization', (1.0, 0))
        input_scale = quantization[0]
        input_zero_point = quantization[1]
        if input_scale != 0:
            # 有量化参数，使用量化公式
            input_tensor = (input_tensor / 255.0 / input_scale + input_zero_point).astype(np.float16)
        else:
            # 无量化参数，假设期望归一化到[0,1]
            input_tensor = (input_tensor / 255.0).astype(np.float16)
    elif input_dtype == np.int8:
        # 模型期望 int8 - 通常是量化模型。根据文档V4+，输入是uint8，所以这里需要转换。
        quantization = input_details[0].get('quantization', (1.0, 0))
        input_scale = quantization[0]
        input_zero_point = quantization[1]
        if input_scale != 0:
            # 使用量化参数进行转换
            # 输入是[0,255]的uint8，需要先归一化到[0,1]。
            normalized_input = input_tensor / 255.0
            # 然后根据量化公式转换为int8
            input_tensor = np.clip(np.round(normalized_input / input_scale + input_zero_point), -128, 127).astype(np.int8)
        else:
            # 如果没有量化参数，使用默认映射（这种情况通常不会发生）
            print(f"[警告] int8 模型缺少量化参数，使用默认映射。")
            input_tensor = np.clip(input_tensor - 128, -128, 127).astype(np.int8)
    else:
        # 其他未考虑的类型，发出警告并按默认 float32 处理（非归一化）
        print(f"[WARNING] 不支持的模型输入数据类型: {input_dtype}，将按 float32 (0-255) 处理。")
        input_tensor = input_tensor.astype(np.float32)

    # 设置输入并运行推理
    interpreter.set_tensor(input_details[0]['index'], input_tensor)
    interpreter.invoke()

    # 获取输出
    keypoints_with_scores = interpreter.get_tensor(output_details[0]['index'])

    # 统一输出形状
    if keypoints_with_scores.ndim == 3 and keypoints_with_scores.shape[0] == 1:
        keypoints_with_scores = np.expand_dims(keypoints_with_scores, axis=1)

    return keypoints_with_scores

def visualize_pose_on_frame(frame_bgr, keypoints_with_scores, scale, offset, 
                           input_size=256, min_confidence=0.3, connection_confidence=0.1):
    """
    在帧图像上绘制人体姿态（使用OpenCV，适合视频处理）。
    
    参数:
        frame_bgr: BGR格式的原始帧
        keypoints_with_scores: 关键点数据
        scale: 预处理时的缩放比例
        offset: 预处理时的偏移量
        input_size: 模型输入尺寸
        min_confidence: 关键点最小置信度
        connection_confidence: 骨骼连接最小置信度
        
    返回:
        np.ndarray: 绘制了姿态的BGR图像
    """
    # 转换BGR为RGB用于处理
    frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
    frame_vis = frame_rgb.copy()
    
    keypoints = keypoints_with_scores[0, 0, :, :]
    img_height, img_width, _ = frame_rgb.shape
    
    # 计算关键点在原始图像中的坐标
    pixel_coords = []
    for y_norm, x_norm, conf in keypoints:
        if conf > min_confidence:
            x_pixel = int((x_norm * input_size - offset[0]) / scale)
            y_pixel = int((y_norm * input_size - offset[1]) / scale)
            x_pixel = np.clip(x_pixel, 0, img_width - 1)
            y_pixel = np.clip(y_pixel, 0, img_height - 1)
            pixel_coords.append((x_pixel, y_pixel, conf))
        else:
            pixel_coords.append((None, None, conf))
    
    # 绘制骨骼连接
    for start_idx, end_idx in BODY_CONNECTIONS:
        x1, y1, conf1 = pixel_coords[start_idx]
        x2, y2, conf2 = pixel_coords[end_idx]
        
        if (conf1 > connection_confidence and conf2 > connection_confidence and 
            x1 is not None and y1 is not None and x2 is not None and y2 is not None):
            avg_conf = (conf1 + conf2) / 2
            color = (0, int(200 * min(1.0, avg_conf)), 0)  # 绿色，透明度基于置信度
            thickness = int(3 * min(1.5, avg_conf))
            if thickness < 1:
                thickness = 1
            elif thickness > 10:  # 设置一个合理的最大厚度
                thickness = 10
            cv2.line(frame_vis, (x1, y1), (x2, y2), color, thickness)
    
    # 绘制关键点
    for i, (x, y, conf) in enumerate(pixel_coords):
        if x is not None and y is not None and conf > min_confidence:
            if conf > 0.7:
                color, radius = (255, 0, 0), 6  # 红色
            elif conf > 0.4:
                color, radius = (255, 255, 0), 5  # 黄色
            else:
                color, radius = (0, 0, 255), 4  # 蓝色
            
            cv2.circle(frame_vis, (x, y), radius, color, -1)
            cv2.circle(frame_vis, (x, y), radius, (0, 0, 0), 1)  # 黑色边框
            
            # 添加标签
            label = f"{i}:{KEYPOINT_NAMES[i][:3]}"
            font_scale = 0.4
            thickness = 1
            (text_width, text_height), baseline = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 
                                                                  font_scale, thickness)
            
            # 根据位置调整标签位置
            text_x = x + 8 if i % 2 == 0 else x - text_width - 8
            text_y = y + 8 if i < 8 else y - 8
            
            # 确保文本在图像范围内
            text_x = np.clip(text_x, 0, img_width - text_width)
            text_y = np.clip(text_y, text_height, img_height)
            
            # 绘制文本背景和文字
            cv2.rectangle(frame_vis, 
                         (text_x, text_y - text_height - 2),
                         (text_x + text_width, text_y + 2),
                         (0, 0, 0), -1)
            cv2.putText(frame_vis, label, (text_x, text_y), 
                       cv2.FONT_HERSHEY_SIMPLEX, font_scale, (255, 255, 255), thickness)
    
    # 转换回BGR
    return cv2.cvtColor(frame_vis, cv2.COLOR_RGB2BGR)


def print_keypoint_details(keypoints_with_scores, scale, offset, img_width, img_height, input_size=256):
    """
    打印关键点详细信息。
    
    参数:
        keypoints_with_scores: 关键点数据
        scale: 缩放比例
        offset: 偏移量
        img_width: 图像宽度
        img_height: 图像高度
        input_size: 模型输入尺寸
    """
    keypoints = keypoints_with_scores[0, 0, :, :]
    sorted_indices = np.argsort(-keypoints[:, 2])
    
    print("-" * 60)
    # 修正列标签：注意keypoints内部顺序是[y, x, confidence]
    print(f"{'序号':<4} {'部位名称':<15} {'X像素':<8} {'Y像素':<8} {'置信度':<8}")
    print("-" * 60)
    
    for idx in sorted_indices:
        y_norm, x_norm, conf = keypoints[idx]
        # 注意：x_norm 对应横坐标，y_norm 对应纵坐标
        x_pixel = int((x_norm * input_size - offset[0]) / scale)
        y_pixel = int((y_norm * input_size - offset[1]) / scale)
        x_pixel = np.clip(x_pixel, 0, img_width - 1)
        y_pixel = np.clip(y_pixel, 0, img_height - 1)
        # 修正打印顺序：先X后Y
        print(f"{idx:<4} {KEYPOINT_NAMES[idx]:<15} {x_pixel:<8} {y_pixel:<8} {conf:.4f}")


def visualize_pose_matplotlib(frame_bgr, keypoints_with_scores, scale, offset,
                             input_size=256, min_confidence=0.3, connection_confidence=0.1,
                             output_path=None, show_plot=True):
    """
    使用matplotlib可视化姿态（适合高质量图片输出）。
    
    参数:
        frame_bgr: BGR格式图像
        keypoints_with_scores: 关键点数据
        scale, offset: 预处理参数
        input_size: 模型输入尺寸
        min_confidence: 关键点最小置信度
        connection_confidence: 骨骼连接最小置信度
        output_path: 输出文件路径
        show_plot: 是否显示图形
        
    返回:
        tuple: (fig, ax) matplotlib图形和坐标轴对象
    """
    # 转换BGR为RGB
    frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
    img_height, img_width, _ = frame_rgb.shape
    
    fig, ax = plt.subplots(figsize=(img_width/100, img_height/100))
    ax.imshow(frame_rgb)
    ax.set_title('MoveNet Pose Estimation', fontsize=16, fontweight='bold')
    
    keypoints = keypoints_with_scores[0, 0, :, :]
    
    # 绘制骨骼连接
    connections_to_draw = []
    colors_for_connections = []
    
    for start_idx, end_idx in BODY_CONNECTIONS:
        y1, x1, conf1 = keypoints[start_idx]
        y2, x2, conf2 = keypoints[end_idx]
        
        if conf1 > connection_confidence and conf2 > connection_confidence:
            x1_pixel = int((x1 * input_size - offset[0]) / scale)
            y1_pixel = int((y1 * input_size - offset[1]) / scale)
            x2_pixel = int((x2 * input_size - offset[0]) / scale)
            y2_pixel = int((y2 * input_size - offset[1]) / scale)
            
            x1_pixel = np.clip(x1_pixel, 0, img_width - 1)
            y1_pixel = np.clip(y1_pixel, 0, img_height - 1)
            x2_pixel = np.clip(x2_pixel, 0, img_width - 1)
            y2_pixel = np.clip(y2_pixel, 0, img_height - 1)
            
            connections_to_draw.append([(x1_pixel, y1_pixel), (x2_pixel, y2_pixel)])
            avg_conf = (conf1 + conf2) / 2
            colors_for_connections.append((0, 0.8, 0.2, min(0.9, avg_conf)))
    
    if connections_to_draw:
        lc = LineCollection(connections_to_draw, colors=colors_for_connections,
                           linewidths=3, alpha=0.7, linestyle='-')
        ax.add_collection(lc)
    
    # 绘制关键点
    for i, (y, x, conf) in enumerate(keypoints):
        if conf > min_confidence:
            x_pixel = int((x * input_size - offset[0]) / scale)
            y_pixel = int((y * input_size - offset[1]) / scale)
            x_pixel = np.clip(x_pixel, 0, img_width - 1)
            y_pixel = np.clip(y_pixel, 0, img_height - 1)
            
            if conf > 0.7:
                color, size = 'red', 120
            elif conf > 0.4:
                color, size = 'yellow', 100
            else:
                color, size = 'blue', 80
            
            ax.scatter(x_pixel, y_pixel, s=size, c=color, marker='o',
                      edgecolors='black', linewidth=2, zorder=5)
            
            label = f"{i}:{KEYPOINT_NAMES[i]}"
            offset_x = 15 if i % 2 == 0 else -15
            offset_y = 15 if i < 8 else -15
            
            ax.text(x_pixel + offset_x, y_pixel + offset_y, label, fontsize=9,
                   fontweight='bold', color='white', backgroundcolor='black',
                   bbox=dict(boxstyle="round,pad=0.3", facecolor='black', alpha=0.7))
    
    # 添加统计信息
    high_conf = np.sum(keypoints[:, 2] > 0.7)
    med_conf = np.sum((keypoints[:, 2] > 0.4) & (keypoints[:, 2] <= 0.7))
    low_conf = np.sum((keypoints[:, 2] > min_confidence) & (keypoints[:, 2] <= 0.4))
    
    info_text = f"Keypoint Confidence Statistics:\nHigh(>0.7): {high_conf}/17\nMedium(0.4-0.7): {med_conf}/17\nLow(>0.3): {low_conf}/17"
    ax.text(0.02, 0.98, info_text, transform=ax.transAxes, fontsize=10,
           verticalalignment='top', bbox=dict(boxstyle="round,pad=0.5", facecolor='white', alpha=0.8))
    
    ax.axis('off')
    plt.tight_layout()
    
    if output_path:
        plt.savefig(output_path, dpi=150, bbox_inches='tight')
        print(f"[INFO] 结果已保存至: {output_path}")
    
    if show_plot:
        plt.show()
    else:
        plt.close(fig)
    
>>>>>>> c437111 (上传)
    return fig, ax