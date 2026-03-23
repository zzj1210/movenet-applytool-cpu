<<<<<<< HEAD
"""
MoveNet 单人姿态估计 - 视频处理脚本 (增强命令行版) - 修复版
具备完整的错误处理、配置管理和交互模式
主要改进：自动从模型获取输入尺寸，修复语法错误。

用法: python process_video.py [输入视频] [选项]
"""

import os
import sys
import time
import json
import argparse
import cv2
import numpy as np
import movenet_processor as mp

# 配置文件路径
CONFIG_FILE = "movenet_config.json"
DEFAULT_MODEL = "./model.tflite"

def load_config():
    """加载配置文件，如果不存在则创建默认配置"""
    default_config = {
        "model_path": DEFAULT_MODEL,
        "input_size": None,  # 不再硬编码，将从模型自动检测
        "min_confidence": 0.3,
        "use_smart_crop": True,
        "output_fps": None,
        "preview_enabled": False,
        "last_video_path": "",
        "last_output_dir": "./output_videos"
    }
    
    config_dir = os.path.dirname(CONFIG_FILE) if os.path.dirname(CONFIG_FILE) else "."
    
    # 确保配置目录存在
    if config_dir and not os.path.exists(config_dir):
        try:
            os.makedirs(config_dir, exist_ok=True)
        except Exception as e:
            print(f"[警告] 无法创建配置目录: {e}")
    
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                user_config = json.load(f)
                # 更新默认配置，保留缺失的键
                for key in user_config:
                    if key in default_config:
                        default_config[key] = user_config[key]
                print(f"[信息] 已加载配置文件: {CONFIG_FILE}")
        except Exception as e:
            print(f"[警告] 配置文件加载失败 ({e})，使用默认配置")
    else:
        # 如果配置文件不存在，创建它
        try:
            save_config(default_config)
            print(f"[信息] 创建默认配置文件: {CONFIG_FILE}")
        except Exception as e:
            print(f"[警告] 无法创建配置文件: {e}")
    
    return default_config

def save_config(config):
    """保存配置文件"""
    try:
        with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
        return True
    except Exception as e:
        print(f"[错误] 配置文件保存失败: {e}")
        return False

def validate_file_path(file_path, file_type="文件"):
    """验证文件路径是否存在且有效"""
    if not file_path:
        return False, f"未指定{file_type}路径"
    
    if not os.path.exists(file_path):
        return False, f"{file_type}不存在: {file_path}"
    
    if file_type == "视频":
        video_extensions = ['.mp4', '.avi', '.mov', '.mkv', '.flv', '.wmv', '.webm', '.m4v', '.mpg', '.mpeg']
        file_ext = os.path.splitext(file_path)[1].lower()
        if file_ext not in video_extensions:
            return False, f"不支持的视频格式: {file_ext}，支持的格式: {', '.join(video_extensions)}"
        
        # 尝试打开视频文件验证
        cap = cv2.VideoCapture(file_path)
        if not cap.isOpened():
            return False, f"无法打开视频文件: {file_path}（可能已损坏或不支持）"
        
        frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if frame_count <= 0:
            cap.release()
            return False, "视频文件似乎为空或损坏"
        cap.release()
    
    elif file_type == "模型" and not file_path.lower().endswith('.tflite'):
        return False, f"不支持的模型格式: {file_path}，应为.tflite文件"
    
    return True, ""

def find_alternative_model(model_path):
    """寻找替代的模型文件"""
    possible_paths = [
        model_path,
        os.path.join(".", os.path.basename(model_path)),
        os.path.join("models", os.path.basename(model_path)),
        "./movenet_thunder.tflite",
        "./movenet_lightning.tflite",
        "./model.tflite",
        "../model.tflite",
        "../movenet_thunder.tflite"
    ]
    
    for path in possible_paths:
        if os.path.exists(path):
            return os.path.abspath(path)
    return None

def get_user_input(prompt, default=None, validate_func=None, allow_empty=False):
    """获取用户输入，支持默认值和验证"""
    if default is not None and default != "":
        prompt = f"{prompt} [{default}]: "
    else:
        prompt = f"{prompt}: "
    
    while True:
        try:
            user_input = input(prompt).strip()
            if not user_input:
                if allow_empty and default is None:
                    return ""
                elif default is not None:
                    return default
                else:
                    print("  输入不能为空，请重新输入")
                    continue
            
            if validate_func:
                is_valid, error_msg = validate_func(user_input)
                if is_valid:
                    return user_input
                else:
                    print(f"  {error_msg}，请重新输入")
            else:
                return user_input
        except (KeyboardInterrupt, EOFError):
            print("\n[信息] 用户取消操作")
            return None
        except Exception as e:
            print(f"  输入错误: {e}，请重新输入")

def init_crop_region(image_height, image_width):
    """初始化裁剪区域为整张图片"""
    return {
        'y_min': 0,
        'x_min': 0,
        'y_max': image_height,
        'x_max': image_width,
        'height': image_height,
        'width': image_width
    }

def determine_crop_region(keypoints_with_scores, image_height, image_width, scale=1.5):
    """根据关键点计算下一帧的裁剪区域"""
    keypoints = keypoints_with_scores[0, 0, :, :]
    valid_indices = np.where(keypoints[:, 2] > 0.3)[0]
    
    if len(valid_indices) == 0:
        return init_crop_region(image_height, image_width)
    
    valid_keypoints = keypoints[valid_indices]
    y_coords = valid_keypoints[:, 0] * image_height
    x_coords = valid_keypoints[:, 1] * image_width
    
    y_min, y_max = np.min(y_coords), np.max(y_coords)
    x_min, x_max = np.min(x_coords), np.max(x_coords)
    
    center_y = (y_min + y_max) / 2
    center_x = (x_min + x_max) / 2
    
    height = (y_max - y_min) * scale
    width = (x_max - x_min) * scale
    
    y_min = max(0, int(center_y - height / 2))
    y_max = min(image_height, int(center_y + height / 2))
    x_min = max(0, int(center_x - width / 2))
    x_max = min(image_width, int(center_x + width / 2))
    
    if (y_max - y_min) < 50 or (x_max - x_min) < 50:
        return init_crop_region(image_height, image_width)
    
    return {
        'y_min': y_min,
        'x_min': x_min,
        'y_max': y_max,
        'x_max': x_max,
        'height': y_max - y_min,
        'width': x_max - x_min
    }

def crop_and_resize_frame(frame, crop_region, target_size):
    """裁剪并调整图片尺寸"""
    cropped_frame = frame[crop_region['y_min']:crop_region['y_max'],
                          crop_region['x_min']:crop_region['x_max']]
    
    scale = min(target_size / crop_region['height'], 
                target_size / crop_region['width'])
    
    new_height = int(crop_region['height'] * scale)
    new_width = int(crop_region['width'] * scale)
    resized_frame = cv2.resize(cropped_frame, (new_width, new_height))
    
    padded_frame = np.zeros((target_size, target_size, 3), dtype=np.uint8)
    y_offset = (target_size - new_height) // 2
    x_offset = (target_size - new_width) // 2
    padded_frame[y_offset:y_offset+new_height, x_offset:x_offset+new_width] = resized_frame
    
    return padded_frame, scale, (x_offset, y_offset), crop_region

def run_inference_with_crop(interpreter, input_details, output_details, 
                           frame, crop_region, input_size):
    """在指定裁剪区域上运行推理"""
    cropped_frame, scale, offset, crop_info = crop_and_resize_frame(
        frame, crop_region, input_size
    )
    
    # 关键修改：根据模型期望的输入类型，调用统一的预处理逻辑
    input_dtype = input_details[0]['dtype']
    
    # 将裁剪后的BGR帧转换为RGB，并预处理为模型期望的格式
    # 注意：crop_and_resize_frame 返回的是BGR格式的 `cropped_frame`。
    # 我们需要模仿 preprocess_frame 的核心步骤，但不进行长宽比保持的填充，因为裁剪区域已经处理了。
    cropped_frame_rgb = cv2.cvtColor(cropped_frame, cv2.COLOR_BGR2RGB)
    input_tensor = np.expand_dims(cropped_frame_rgb, axis=0)
    
    # 根据模型输入类型处理数值范围和数据类型
    if input_dtype == np.uint8:
        # 模型期望 uint8 (0-255) - V4+ 量化模型
        input_tensor = np.clip(input_tensor, 0, 255).astype(np.uint8)
    elif input_dtype == np.float32:
        # 模型期望 float32 (0-255) - V3及以前的非量化模型
        # ！！！ 关键修复：转换为float32，但不要除以255.0 ！！！
        input_tensor = input_tensor.astype(np.float32)
    else:
        # 对于float16或其他类型，在run_inference中处理。这里先转float32。
        input_tensor = input_tensor.astype(np.float32)
    
    interpreter.set_tensor(input_details[0]['index'], input_tensor)
    interpreter.invoke()
    keypoints_with_scores = interpreter.get_tensor(output_details[0]['index'])
    
    if keypoints_with_scores.ndim == 3 and keypoints_with_scores.shape[0] == 1:
        keypoints_with_scores = np.expand_dims(keypoints_with_scores, axis=1)
    
    return keypoints_with_scores, scale, offset, crop_info

def process_video_interactive():
    """交互式视频处理模式"""
    config = load_config()
    
    print("=" * 60)
    print("MoveNet 视频处理 - 交互模式")
    print("=" * 60)
    
    # 获取输入视频路径
    while True:
        input_path = get_user_input("请输入视频文件路径", config.get("last_video_path", ""))
        if input_path is None:
            return None
        
        is_valid, error_msg = validate_file_path(input_path, "视频")
        if is_valid:
            # 保存最后使用的路径
            config["last_video_path"] = input_path
            save_config(config)
            break
        else:
            print(f"[错误] {error_msg}")
    
    # 获取输出路径
    output_dir = config.get("last_output_dir", "./output_videos")
    if not os.path.exists(output_dir):
        try:
            os.makedirs(output_dir, exist_ok=True)
            print(f"[信息] 创建输出目录: {output_dir}")
        except Exception as e:
            print(f"[警告] 无法创建输出目录: {e}")
            output_dir = "."
    
    base_name = os.path.splitext(os.path.basename(input_path))[0]
    default_output = os.path.join(output_dir, f"{base_name}_pose.mp4")
    
    output_path = get_user_input("请输入输出视频路径", default_output)
    if output_path is None:
        return None
    
    # 获取模型路径
    while True:
        model_path = get_user_input("请输入模型路径", config.get("model_path", DEFAULT_MODEL))
        if model_path is None:
            return None
        
        is_valid, error_msg = validate_file_path(model_path, "模型")
        if is_valid:
            break
        else:
            print(f"[错误] {error_msg}")
            # 尝试寻找替代模型
            alt_model = find_alternative_model(model_path)
            if alt_model and alt_model != model_path:
                use_alt = get_user_input(f"是否使用找到的替代模型 '{alt_model}'? (y/n)", "y")
                if use_alt and use_alt.lower() == 'y':
                    model_path = alt_model
                    print(f"[信息] 使用替代模型: {model_path}")
                    break
            else:
                print("[错误] 未找到可用的模型文件")
                return None
    
    # 获取其他参数
    min_confidence = get_user_input("关键点最小置信度 (0.1-1.0)", str(config.get("min_confidence", 0.3)))
    if min_confidence is None:
        return None
    
    try:
        min_confidence = float(min_confidence)
        if not 0.1 <= min_confidence <= 1.0:
            print("[警告] 置信度必须在0.1到1.0之间，使用默认值0.3")
            min_confidence = 0.3
    except ValueError:
        print("[警告] 无效的置信度，使用默认值0.3")
        min_confidence = 0.3
    
    use_smart_crop = get_user_input("启用智能裁剪优化? (y/n)", "y" if config.get("use_smart_crop", True) else "n")
    use_smart_crop = use_smart_crop and use_smart_crop.lower() == 'y'
    
    fps_input = get_user_input("输出视频帧率 (留空则使用输入视频帧率)", config.get("output_fps", ""), allow_empty=True)
    fps = None
    if fps_input and fps_input.strip():
        try:
            fps = float(fps_input)
            if fps <= 0:
                print("[警告] 帧率必须大于0，将使用输入视频帧率")
                fps = None
        except ValueError:
            print("[警告] 无效的帧率，将使用输入视频帧率")
            fps = None
    
    preview = get_user_input("启用实时预览? (y/n)", "y" if config.get("preview_enabled", False) else "n")
    preview = preview and preview.lower() == 'y'
    
    # 更新配置
    config.update({
        "model_path": model_path,
        "min_confidence": min_confidence,
        "use_smart_crop": use_smart_crop,
        "output_fps": fps_input if fps_input else None,
        "preview_enabled": preview
    })
    
    save_choice = get_user_input("是否保存当前设置为默认配置? (y/n)", "y")
    if save_choice and save_choice.lower() == 'y':
        if save_config(config):
            print("[信息] 配置已保存")
    
    # 执行处理
    return process_video_core(
        input_path=input_path,
        output_path=output_path,
        model_path=model_path,
        use_smart_crop=use_smart_crop,
        min_confidence=min_confidence,
        fps=fps,
        preview=preview
    )

def process_video_core(input_path, output_path=None, model_path=None, 
                      use_smart_crop=True, min_confidence=0.3, fps=None, preview=False):
    """处理视频文件的核心函数"""
    try:
        # 设置默认输出路径
        if output_path is None:
            base_name = os.path.splitext(input_path)[0]
            output_dir = os.path.dirname(input_path) or "."
            output_path = os.path.join(output_dir, f"{base_name}_pose.mp4")
        
        # 设置默认模型路径
        if model_path is None:
            model_path = os.environ.get("MOVENET_MODEL", DEFAULT_MODEL)
        
        # 验证输入文件
        is_valid, error_msg = validate_file_path(input_path, "视频")
        if not is_valid:
            print(f"[错误] {error_msg}")
            return None
        
        is_valid, error_msg = validate_file_path(model_path, "模型")
        if not is_valid:
            print(f"[错误] {error_msg}")
            # 尝试寻找替代模型
            alt_model = find_alternative_model(model_path)
            if alt_model:
                print(f"[信息] 使用替代模型: {alt_model}")
                model_path = alt_model
            else:
                print("[错误] 未找到可用的模型文件")
                return None
        
        print("=" * 60)
        print("MoveNet 单人姿态估计 - 视频处理")
        print("=" * 60)
        print(f"输入视频: {input_path}")
        print(f"模型文件: {model_path}")
        print(f"输出视频: {output_path}")
        print(f"智能裁剪: {'启用' if use_smart_crop else '禁用'}")
        print(f"实时预览: {'启用' if preview else '禁用'}")
        print("-" * 60)
        
        # 加载模型
        print("[1/6] 加载TFLite模型...")
        start_time = time.time()
        try:
            interpreter, input_details, output_details, input_size = mp.load_tflite_model(model_path)
            model_load_time = (time.time() - start_time) * 1000
            print(f"  ✓ 模型加载成功 ({model_load_time:.1f} ms)")
            print(f"  ✓ 模型输入尺寸: {input_size}x{input_size}")
        except Exception as e:
            print(f"  ✗ 模型加载失败: {e}")
            return None
        
        # 打开输入视频
        print("[2/6] 打开输入视频...")
        cap = cv2.VideoCapture(input_path)
        if not cap.isOpened():
            print(f"  ✗ 无法打开视频文件: {input_path}")
            return None
        
        # 获取视频信息
        frame_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        frame_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        input_fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        
        if fps is None:
            fps = input_fps
        
        # 修复语法错误：使用英文引号
        print(f"  ✓ 视频信息:")
        print(f"     尺寸: {frame_width}x{frame_height}")
        print(f"     原始帧率: {input_fps:.2f} FPS")
        print(f"     输出帧率: {fps:.2f} FPS")
        print(f"     总帧数: {total_frames}")
        
        # 创建视频写入器
        print("[3/6] 创建输出视频写入器...")
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        out = cv2.VideoWriter(output_path, fourcc, fps, (frame_width, frame_height))
        if not out.isOpened():
            print(f"  ✗ 无法创建输出视频: {output_path}")
            cap.release()
            return None
        print(f"  ✓ 输出编码器: MP4V")
        
        # 初始化裁剪区域
        if use_smart_crop:
            crop_region = init_crop_region(frame_height, frame_width)
        else:
            crop_region = None
        
        # 处理统计
        stats = {
            'total_frames': total_frames,
            'processed_frames': 0,
            'total_inference_time': 0,
            'total_render_time': 0
        }
        
        print("[4/6] 开始处理视频帧...")
        print("-" * 40)
        
        frame_count = 0
        pbar_interval = max(1, total_frames // 20)
        
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            
            frame_count += 1
            
            # 显示进度
            if frame_count % pbar_interval == 0 or frame_count == total_frames:
                progress = frame_count / total_frames * 100
                print(f"  进度: {frame_count}/{total_frames} ({progress:.1f}%)")
            
            # 运行推理
            inference_start = time.time()
            
            if use_smart_crop and crop_region:
                keypoints_with_scores, scale, offset, crop_info = run_inference_with_crop(
                    interpreter, input_details, output_details, 
                    frame, crop_region, input_size
                )
                # 更新裁剪区域
                crop_region = determine_crop_region(
                    keypoints_with_scores, frame_height, frame_width
                )
            else:
                input_tensor, scale, offset = mp.preprocess_frame(frame, input_size)
                keypoints_with_scores = mp.run_inference(
                    interpreter, input_details, output_details, input_tensor
                )
                crop_info = None
            
            stats['total_inference_time'] += (time.time() - inference_start) * 1000
            
            # 渲染结果
            render_start = time.time()
            
            if use_smart_crop and crop_info:
                result_frame = frame.copy()
                keypoints = keypoints_with_scores[0, 0, :, :]
                
                for start_idx, end_idx in mp.BODY_CONNECTIONS:
                    y1_norm, x1_norm, conf1 = keypoints[start_idx]
                    y2_norm, x2_norm, conf2 = keypoints[end_idx]
                    
                    if conf1 > 0.1 and conf2 > 0.1:
                        x1 = int((x1_norm * input_size - offset[0]) / scale + crop_info['x_min'])
                        y1 = int((y1_norm * input_size - offset[1]) / scale + crop_info['y_min'])
                        x2 = int((x2_norm * input_size - offset[0]) / scale + crop_info['x_min'])
                        y2 = int((y2_norm * input_size - offset[1]) / scale + crop_info['y_min'])
                        
                        x1 = np.clip(x1, 0, frame_width - 1)
                        y1 = np.clip(y1, 0, frame_height - 1)
                        x2 = np.clip(x2, 0, frame_width - 1)
                        y2 = np.clip(y2, 0, frame_height - 1)
                        
                        avg_conf = (conf1 + conf2) / 2
                        color = (0, int(200 * min(1.0, avg_conf)), 0)
                        thickness = int(3 * min(1.5, avg_conf))
                        # 确保厚度至少为1
                        if thickness < 1:
                            thickness = 1
                        
                        cv2.line(result_frame, (x1, y1), (x2, y2), color, thickness)
                
                for i, (y_norm, x_norm, conf) in enumerate(keypoints):
                    if conf > min_confidence:
                        x = int((x_norm * input_size - offset[0]) / scale + crop_info['x_min'])
                        y = int((y_norm * input_size - offset[1]) / scale + crop_info['y_min'])
                        
                        x = np.clip(x, 0, frame_width - 1)
                        y = np.clip(y, 0, frame_height - 1)
                        
                        if conf > 0.7:
                            color, radius = (255, 0, 0), 6
                        elif conf > 0.4:
                            color, radius = (255, 255, 0), 5
                        else:
                            color, radius = (0, 0, 255), 4
                        
                        cv2.circle(result_frame, (x, y), radius, color, -1)
                        cv2.circle(result_frame, (x, y), radius, (0, 0, 0), 1)
            else:
                result_frame = mp.visualize_pose_on_frame(
                    frame, keypoints_with_scores, scale, offset,
                    input_size=input_size, min_confidence=min_confidence,
                    connection_confidence=0.1
                )
            
            stats['total_render_time'] += (time.time() - render_start) * 1000
            
            # 写入输出视频
            out.write(result_frame)
            stats['processed_frames'] += 1
            
            # 实时预览
            if preview and frame_count % 5 == 0:
                preview_frame = cv2.resize(result_frame, (frame_width // 2, frame_height // 2))
                cv2.imshow('MoveNet Pose Estimation - Press Q to quit', preview_frame)
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    print("  [信息] 用户中断处理")
                    break
        
        # 清理资源
        print("[5/6] 清理资源...")
        cap.release()
        out.release()
        if preview:
            cv2.destroyAllWindows()
        
        # 计算统计信息
        print("[6/6] 计算统计信息...")
        if stats['processed_frames'] > 0:
            total_time = (stats['total_inference_time'] + stats['total_render_time']) / 1000
            avg_frame_time = (stats['total_inference_time'] + stats['total_render_time']) / stats['processed_frames']
            avg_fps = 1000 / avg_frame_time if avg_frame_time > 0 else 0
            
            print("\n" + "=" * 60)
            print("视频处理完成!")
            print("-" * 60)
            print(f"处理帧数: {stats['processed_frames']}/{stats['total_frames']}")
            print(f"总处理时间: {total_time:.2f} 秒")
            print(f"平均每帧时间: {avg_frame_time:.1f} ms")
            print(f"处理速度: {avg_fps:.1f} FPS")
            print(f"模型输入尺寸: {input_size}x{input_size}")
            print(f"输出文件: {os.path.abspath(output_path)}")
            print("=" * 60)
            
            return {
                'success': True,
                'processed_frames': stats['processed_frames'],
                'total_frames': stats['total_frames'],
                'total_time': total_time,
                'avg_fps': avg_fps,
                'input_size': input_size,
                'output_path': output_path
            }
        else:
            print("  ✗ 未处理任何帧")
            return {'success': False, 'error': '未处理任何帧'}
        
    except KeyboardInterrupt:
        print("\n[信息] 用户中断处理")
        if 'cap' in locals():
            cap.release()
        if 'out' in locals():
            out.release()
        if preview:
            cv2.destroyAllWindows()
        return {'success': False, 'error': '用户中断'}
    except Exception as e:
        print(f"\n[错误] 处理过程中发生未预期的错误: {e}")
        if 'cap' in locals():
            cap.release()
        if 'out' in locals():
            out.release()
        if preview and 'cv2' in locals():
            cv2.destroyAllWindows()
        return {'success': False, 'error': str(e)}

def main():
    """主函数，处理命令行参数并运行视频处理"""
    # 加载默认配置
    config = load_config()
    
    parser = argparse.ArgumentParser(
        description='MoveNet 单人姿态估计 - 增强版视频处理工具 (修复版)',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  %(prog)s input.mp4                    # 基本用法
  %(prog)s input.mp4 -o output.mp4      # 指定输出文件名
  %(prog)s -i                          # 进入交互模式
  %(prog)s --config                    # 显示当前配置
  %(prog)s --reset-config              # 重置为默认配置
  
交互模式:
  不带任何参数运行程序将进入交互模式
  或使用 -i/--interactive 参数
  
环境变量:
  MOVENET_MODEL: 默认模型文件路径
  MOVENET_LIGHTNING_MODEL: Lightning模型路径
  MOVENET_THUNDER_MODEL: Thunder模型路径
        """
    )
    
    # 主要参数
    parser.add_argument('input', nargs='?', help='输入视频文件路径')
    
    # 可选参数
    parser.add_argument('-o', '--output', help='输出视频文件路径')
    parser.add_argument('-m', '--model', 
                       choices=['lightning', 'thunder', 'custom'],
                       default='thunder',
                       help='模型类型: lightning(192x192), thunder(256x256), custom(使用--model-path)')
    parser.add_argument('--model-path', help='自定义模型文件路径')
    parser.add_argument('-c', '--confidence', type=float, 
                       default=config.get('min_confidence', 0.3),
                       help=f'关键点最小置信度 (默认: {config.get("min_confidence", 0.3)})')
    parser.add_argument('-f', '--fps', type=float, 
                       default=config.get('output_fps'),
                       help='输出视频帧率 (默认: 与输入相同)')
    
    # 功能开关
    parser.add_argument('--no-crop', action='store_true',
                       help='禁用智能裁剪优化')
    parser.add_argument('--preview', action='store_true',
                       help='启用实时预览窗口')
    parser.add_argument('-i', '--interactive', action='store_true',
                       help='进入交互模式')
    parser.add_argument('--config', action='store_true',
                       help='显示当前配置并退出')
    parser.add_argument('--reset-config', action='store_true',
                       help='重置为默认配置')
    parser.add_argument('--save-config', action='store_true',
                       help='将当前参数保存为默认配置')
    
    args = parser.parse_args()
    
    # 显示配置
    if args.config:
        print("当前配置:")
        print(json.dumps(config, indent=2, ensure_ascii=False))
        return 0
    
    # 重置配置
    if args.reset_config:
        default_config = {
            "model_path": DEFAULT_MODEL,
            "input_size": None,
            "min_confidence": 0.3,
            "use_smart_crop": True,
            "output_fps": None,
            "preview_enabled": False,
            "last_video_path": "",
            "last_output_dir": "./output_videos"
        }
        if save_config(default_config):
            print("[信息] 配置已重置为默认值")
        return 0
    
    # 交互模式
    if args.interactive or not args.input:
        print("[信息] 进入交互模式 (使用 Ctrl+C 退出)")
        try:
            result = process_video_interactive()
            if result is None or not result.get('success', False):
                print("[错误] 视频处理失败或被取消")
                return 1
            return 0
        except KeyboardInterrupt:
            print("\n[信息] 用户中断操作")
            return 0
    
    # 命令行模式
    try:
        # 确定模型路径
        if args.model_path:
            model_path = args.model_path
        elif args.model == 'lightning':
            model_path = os.environ.get("MOVENET_LIGHTNING_MODEL", "./movenet_lightning.tflite")
        elif args.model == 'thunder':
            model_path = os.environ.get("MOVENET_THUNDER_MODEL", "./movenet_thunder.tflite")
        else:  # custom
            model_path = config.get('model_path', DEFAULT_MODEL)
        
        # 验证输入文件
        is_valid, error_msg = validate_file_path(args.input, "视频")
        if not is_valid:
            print(f"[错误] {error_msg}")
            print("[提示] 使用 -i 参数进入交互模式")
            return 1
        
        # 验证模型文件
        is_valid, error_msg = validate_file_path(model_path, "模型")
        if not is_valid:
            print(f"[错误] {error_msg}")
            # 尝试寻找替代模型
            alt_model = find_alternative_model(model_path)
            if alt_model:
                print(f"[信息] 使用替代模型: {alt_model}")
                model_path = alt_model
            else:
                print("[错误] 未找到可用的模型文件")
                print("[提示] 1. 使用 --model-path 参数指定模型路径")
                print("      2. 设置 MOVENET_MODEL 环境变量")
                print("      3. 将模型文件放在当前目录下")
                return 1
        
        # 确定其他参数
        use_smart_crop = not args.no_crop
        preview = args.preview
        
        # 保存配置
        if args.save_config:
            new_config = config.copy()
            new_config.update({
                "model_path": model_path,
                "min_confidence": args.confidence,
                "use_smart_crop": use_smart_crop,
                "output_fps": args.fps,
                "preview_enabled": preview
            })
            if save_config(new_config):
                print("[信息] 配置已保存")
        
        # 运行视频处理
        result = process_video_core(
            input_path=args.input,
            output_path=args.output,
            model_path=model_path,
            use_smart_crop=use_smart_crop,
            min_confidence=args.confidence,
            fps=args.fps,
            preview=preview
        )
        
        if result is None or not result.get('success', False):
            print("[错误] 视频处理失败")
            if 'error' in result:
                print(f"  错误信息: {result['error']}")
            return 1
        
        return 0
        
    except SystemExit:
        raise
    except KeyboardInterrupt:
        print("\n[信息] 用户中断操作")
        return 0
    except Exception as e:
        print(f"\n[错误] 发生未预期的错误: {e}")
        print("[提示] 使用 -i 参数进入交互模式获取逐步指导")
        return 1

if __name__ == "__main__":
=======
"""
MoveNet 单人姿态估计 - 视频处理脚本 (增强命令行版) - 修复版
具备完整的错误处理、配置管理和交互模式
主要改进：自动从模型获取输入尺寸，修复语法错误。

用法: python process_video.py [输入视频] [选项]
"""

import os
import sys
import time
import json
import argparse
import cv2
import numpy as np
import movenet_processor as mp

# 配置文件路径
CONFIG_FILE = "movenet_config.json"
DEFAULT_MODEL = "./model.tflite"

def load_config():
    """加载配置文件，如果不存在则创建默认配置"""
    default_config = {
        "model_path": DEFAULT_MODEL,
        "input_size": None,  # 不再硬编码，将从模型自动检测
        "min_confidence": 0.3,
        "use_smart_crop": True,
        "output_fps": None,
        "preview_enabled": False,
        "last_video_path": "",
        "last_output_dir": "./output_videos"
    }
    
    config_dir = os.path.dirname(CONFIG_FILE) if os.path.dirname(CONFIG_FILE) else "."
    
    # 确保配置目录存在
    if config_dir and not os.path.exists(config_dir):
        try:
            os.makedirs(config_dir, exist_ok=True)
        except Exception as e:
            print(f"[警告] 无法创建配置目录: {e}")
    
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                user_config = json.load(f)
                # 更新默认配置，保留缺失的键
                for key in user_config:
                    if key in default_config:
                        default_config[key] = user_config[key]
                print(f"[信息] 已加载配置文件: {CONFIG_FILE}")
        except Exception as e:
            print(f"[警告] 配置文件加载失败 ({e})，使用默认配置")
    else:
        # 如果配置文件不存在，创建它
        try:
            save_config(default_config)
            print(f"[信息] 创建默认配置文件: {CONFIG_FILE}")
        except Exception as e:
            print(f"[警告] 无法创建配置文件: {e}")
    
    return default_config

def save_config(config):
    """保存配置文件"""
    try:
        with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
        return True
    except Exception as e:
        print(f"[错误] 配置文件保存失败: {e}")
        return False

def validate_file_path(file_path, file_type="文件"):
    """验证文件路径是否存在且有效"""
    if not file_path:
        return False, f"未指定{file_type}路径"
    
    if not os.path.exists(file_path):
        return False, f"{file_type}不存在: {file_path}"
    
    if file_type == "视频":
        video_extensions = ['.mp4', '.avi', '.mov', '.mkv', '.flv', '.wmv', '.webm', '.m4v', '.mpg', '.mpeg']
        file_ext = os.path.splitext(file_path)[1].lower()
        if file_ext not in video_extensions:
            return False, f"不支持的视频格式: {file_ext}，支持的格式: {', '.join(video_extensions)}"
        
        # 尝试打开视频文件验证
        cap = cv2.VideoCapture(file_path)
        if not cap.isOpened():
            return False, f"无法打开视频文件: {file_path}（可能已损坏或不支持）"
        
        frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if frame_count <= 0:
            cap.release()
            return False, "视频文件似乎为空或损坏"
        cap.release()
    
    elif file_type == "模型" and not file_path.lower().endswith('.tflite'):
        return False, f"不支持的模型格式: {file_path}，应为.tflite文件"
    
    return True, ""

def find_alternative_model(model_path):
    """寻找替代的模型文件"""
    possible_paths = [
        model_path,
        os.path.join(".", os.path.basename(model_path)),
        os.path.join("models", os.path.basename(model_path)),
        "./movenet_thunder.tflite",
        "./movenet_lightning.tflite",
        "./model.tflite",
        "../model.tflite",
        "../movenet_thunder.tflite"
    ]
    
    for path in possible_paths:
        if os.path.exists(path):
            return os.path.abspath(path)
    return None

def get_user_input(prompt, default=None, validate_func=None, allow_empty=False):
    """获取用户输入，支持默认值和验证"""
    if default is not None and default != "":
        prompt = f"{prompt} [{default}]: "
    else:
        prompt = f"{prompt}: "
    
    while True:
        try:
            user_input = input(prompt).strip()
            if not user_input:
                if allow_empty and default is None:
                    return ""
                elif default is not None:
                    return default
                else:
                    print("  输入不能为空，请重新输入")
                    continue
            
            if validate_func:
                is_valid, error_msg = validate_func(user_input)
                if is_valid:
                    return user_input
                else:
                    print(f"  {error_msg}，请重新输入")
            else:
                return user_input
        except (KeyboardInterrupt, EOFError):
            print("\n[信息] 用户取消操作")
            return None
        except Exception as e:
            print(f"  输入错误: {e}，请重新输入")

def init_crop_region(image_height, image_width):
    """初始化裁剪区域为整张图片"""
    return {
        'y_min': 0,
        'x_min': 0,
        'y_max': image_height,
        'x_max': image_width,
        'height': image_height,
        'width': image_width
    }

def determine_crop_region(keypoints_with_scores, image_height, image_width, scale=1.5):
    """根据关键点计算下一帧的裁剪区域"""
    keypoints = keypoints_with_scores[0, 0, :, :]
    valid_indices = np.where(keypoints[:, 2] > 0.3)[0]
    
    if len(valid_indices) == 0:
        return init_crop_region(image_height, image_width)
    
    valid_keypoints = keypoints[valid_indices]
    y_coords = valid_keypoints[:, 0] * image_height
    x_coords = valid_keypoints[:, 1] * image_width
    
    y_min, y_max = np.min(y_coords), np.max(y_coords)
    x_min, x_max = np.min(x_coords), np.max(x_coords)
    
    center_y = (y_min + y_max) / 2
    center_x = (x_min + x_max) / 2
    
    height = (y_max - y_min) * scale
    width = (x_max - x_min) * scale
    
    y_min = max(0, int(center_y - height / 2))
    y_max = min(image_height, int(center_y + height / 2))
    x_min = max(0, int(center_x - width / 2))
    x_max = min(image_width, int(center_x + width / 2))
    
    if (y_max - y_min) < 50 or (x_max - x_min) < 50:
        return init_crop_region(image_height, image_width)
    
    return {
        'y_min': y_min,
        'x_min': x_min,
        'y_max': y_max,
        'x_max': x_max,
        'height': y_max - y_min,
        'width': x_max - x_min
    }

def crop_and_resize_frame(frame, crop_region, target_size):
    """裁剪并调整图片尺寸"""
    cropped_frame = frame[crop_region['y_min']:crop_region['y_max'],
                          crop_region['x_min']:crop_region['x_max']]
    
    scale = min(target_size / crop_region['height'], 
                target_size / crop_region['width'])
    
    new_height = int(crop_region['height'] * scale)
    new_width = int(crop_region['width'] * scale)
    resized_frame = cv2.resize(cropped_frame, (new_width, new_height))
    
    padded_frame = np.zeros((target_size, target_size, 3), dtype=np.uint8)
    y_offset = (target_size - new_height) // 2
    x_offset = (target_size - new_width) // 2
    padded_frame[y_offset:y_offset+new_height, x_offset:x_offset+new_width] = resized_frame
    
    return padded_frame, scale, (x_offset, y_offset), crop_region

def run_inference_with_crop(interpreter, input_details, output_details, 
                           frame, crop_region, input_size):
    """在指定裁剪区域上运行推理"""
    cropped_frame, scale, offset, crop_info = crop_and_resize_frame(
        frame, crop_region, input_size
    )
    
    # 关键修改：根据模型期望的输入类型，调用统一的预处理逻辑
    input_dtype = input_details[0]['dtype']
    
    # 将裁剪后的BGR帧转换为RGB，并预处理为模型期望的格式
    # 注意：crop_and_resize_frame 返回的是BGR格式的 `cropped_frame`。
    # 我们需要模仿 preprocess_frame 的核心步骤，但不进行长宽比保持的填充，因为裁剪区域已经处理了。
    cropped_frame_rgb = cv2.cvtColor(cropped_frame, cv2.COLOR_BGR2RGB)
    input_tensor = np.expand_dims(cropped_frame_rgb, axis=0)
    
    # 根据模型输入类型处理数值范围和数据类型
    if input_dtype == np.uint8:
        # 模型期望 uint8 (0-255) - V4+ 量化模型
        input_tensor = np.clip(input_tensor, 0, 255).astype(np.uint8)
    elif input_dtype == np.float32:
        # 模型期望 float32 (0-255) - V3及以前的非量化模型
        # ！！！ 关键修复：转换为float32，但不要除以255.0 ！！！
        input_tensor = input_tensor.astype(np.float32)
    else:
        # 对于float16或其他类型，在run_inference中处理。这里先转float32。
        input_tensor = input_tensor.astype(np.float32)
    
    interpreter.set_tensor(input_details[0]['index'], input_tensor)
    interpreter.invoke()
    keypoints_with_scores = interpreter.get_tensor(output_details[0]['index'])
    
    if keypoints_with_scores.ndim == 3 and keypoints_with_scores.shape[0] == 1:
        keypoints_with_scores = np.expand_dims(keypoints_with_scores, axis=1)
    
    return keypoints_with_scores, scale, offset, crop_info

def process_video_interactive():
    """交互式视频处理模式"""
    config = load_config()
    
    print("=" * 60)
    print("MoveNet 视频处理 - 交互模式")
    print("=" * 60)
    
    # 获取输入视频路径
    while True:
        input_path = get_user_input("请输入视频文件路径", config.get("last_video_path", ""))
        if input_path is None:
            return None
        
        is_valid, error_msg = validate_file_path(input_path, "视频")
        if is_valid:
            # 保存最后使用的路径
            config["last_video_path"] = input_path
            save_config(config)
            break
        else:
            print(f"[错误] {error_msg}")
    
    # 获取输出路径
    output_dir = config.get("last_output_dir", "./output_videos")
    if not os.path.exists(output_dir):
        try:
            os.makedirs(output_dir, exist_ok=True)
            print(f"[信息] 创建输出目录: {output_dir}")
        except Exception as e:
            print(f"[警告] 无法创建输出目录: {e}")
            output_dir = "."
    
    base_name = os.path.splitext(os.path.basename(input_path))[0]
    default_output = os.path.join(output_dir, f"{base_name}_pose.mp4")
    
    output_path = get_user_input("请输入输出视频路径", default_output)
    if output_path is None:
        return None
    
    # 获取模型路径
    while True:
        model_path = get_user_input("请输入模型路径", config.get("model_path", DEFAULT_MODEL))
        if model_path is None:
            return None
        
        is_valid, error_msg = validate_file_path(model_path, "模型")
        if is_valid:
            break
        else:
            print(f"[错误] {error_msg}")
            # 尝试寻找替代模型
            alt_model = find_alternative_model(model_path)
            if alt_model and alt_model != model_path:
                use_alt = get_user_input(f"是否使用找到的替代模型 '{alt_model}'? (y/n)", "y")
                if use_alt and use_alt.lower() == 'y':
                    model_path = alt_model
                    print(f"[信息] 使用替代模型: {model_path}")
                    break
            else:
                print("[错误] 未找到可用的模型文件")
                return None
    
    # 获取其他参数
    min_confidence = get_user_input("关键点最小置信度 (0.1-1.0)", str(config.get("min_confidence", 0.3)))
    if min_confidence is None:
        return None
    
    try:
        min_confidence = float(min_confidence)
        if not 0.1 <= min_confidence <= 1.0:
            print("[警告] 置信度必须在0.1到1.0之间，使用默认值0.3")
            min_confidence = 0.3
    except ValueError:
        print("[警告] 无效的置信度，使用默认值0.3")
        min_confidence = 0.3
    
    use_smart_crop = get_user_input("启用智能裁剪优化? (y/n)", "y" if config.get("use_smart_crop", True) else "n")
    use_smart_crop = use_smart_crop and use_smart_crop.lower() == 'y'
    
    fps_input = get_user_input("输出视频帧率 (留空则使用输入视频帧率)", config.get("output_fps", ""), allow_empty=True)
    fps = None
    if fps_input and fps_input.strip():
        try:
            fps = float(fps_input)
            if fps <= 0:
                print("[警告] 帧率必须大于0，将使用输入视频帧率")
                fps = None
        except ValueError:
            print("[警告] 无效的帧率，将使用输入视频帧率")
            fps = None
    
    preview = get_user_input("启用实时预览? (y/n)", "y" if config.get("preview_enabled", False) else "n")
    preview = preview and preview.lower() == 'y'
    
    # 更新配置
    config.update({
        "model_path": model_path,
        "min_confidence": min_confidence,
        "use_smart_crop": use_smart_crop,
        "output_fps": fps_input if fps_input else None,
        "preview_enabled": preview
    })
    
    save_choice = get_user_input("是否保存当前设置为默认配置? (y/n)", "y")
    if save_choice and save_choice.lower() == 'y':
        if save_config(config):
            print("[信息] 配置已保存")
    
    # 执行处理
    return process_video_core(
        input_path=input_path,
        output_path=output_path,
        model_path=model_path,
        use_smart_crop=use_smart_crop,
        min_confidence=min_confidence,
        fps=fps,
        preview=preview
    )

def process_video_core(input_path, output_path=None, model_path=None, 
                      use_smart_crop=True, min_confidence=0.3, fps=None, preview=False):
    """处理视频文件的核心函数"""
    try:
        # 设置默认输出路径
        if output_path is None:
            base_name = os.path.splitext(input_path)[0]
            output_dir = os.path.dirname(input_path) or "."
            output_path = os.path.join(output_dir, f"{base_name}_pose.mp4")
        
        # 设置默认模型路径
        if model_path is None:
            model_path = os.environ.get("MOVENET_MODEL", DEFAULT_MODEL)
        
        # 验证输入文件
        is_valid, error_msg = validate_file_path(input_path, "视频")
        if not is_valid:
            print(f"[错误] {error_msg}")
            return None
        
        is_valid, error_msg = validate_file_path(model_path, "模型")
        if not is_valid:
            print(f"[错误] {error_msg}")
            # 尝试寻找替代模型
            alt_model = find_alternative_model(model_path)
            if alt_model:
                print(f"[信息] 使用替代模型: {alt_model}")
                model_path = alt_model
            else:
                print("[错误] 未找到可用的模型文件")
                return None
        
        print("=" * 60)
        print("MoveNet 单人姿态估计 - 视频处理")
        print("=" * 60)
        print(f"输入视频: {input_path}")
        print(f"模型文件: {model_path}")
        print(f"输出视频: {output_path}")
        print(f"智能裁剪: {'启用' if use_smart_crop else '禁用'}")
        print(f"实时预览: {'启用' if preview else '禁用'}")
        print("-" * 60)
        
        # 加载模型
        print("[1/6] 加载TFLite模型...")
        start_time = time.time()
        try:
            interpreter, input_details, output_details, input_size = mp.load_tflite_model(model_path)
            model_load_time = (time.time() - start_time) * 1000
            print(f"  ✓ 模型加载成功 ({model_load_time:.1f} ms)")
            print(f"  ✓ 模型输入尺寸: {input_size}x{input_size}")
        except Exception as e:
            print(f"  ✗ 模型加载失败: {e}")
            return None
        
        # 打开输入视频
        print("[2/6] 打开输入视频...")
        cap = cv2.VideoCapture(input_path)
        if not cap.isOpened():
            print(f"  ✗ 无法打开视频文件: {input_path}")
            return None
        
        # 获取视频信息
        frame_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        frame_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        input_fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        
        if fps is None:
            fps = input_fps
        
        # 修复语法错误：使用英文引号
        print(f"  ✓ 视频信息:")
        print(f"     尺寸: {frame_width}x{frame_height}")
        print(f"     原始帧率: {input_fps:.2f} FPS")
        print(f"     输出帧率: {fps:.2f} FPS")
        print(f"     总帧数: {total_frames}")
        
        # 创建视频写入器
        print("[3/6] 创建输出视频写入器...")
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        out = cv2.VideoWriter(output_path, fourcc, fps, (frame_width, frame_height))
        if not out.isOpened():
            print(f"  ✗ 无法创建输出视频: {output_path}")
            cap.release()
            return None
        print(f"  ✓ 输出编码器: MP4V")
        
        # 初始化裁剪区域
        if use_smart_crop:
            crop_region = init_crop_region(frame_height, frame_width)
        else:
            crop_region = None
        
        # 处理统计
        stats = {
            'total_frames': total_frames,
            'processed_frames': 0,
            'total_inference_time': 0,
            'total_render_time': 0
        }
        
        print("[4/6] 开始处理视频帧...")
        print("-" * 40)
        
        frame_count = 0
        pbar_interval = max(1, total_frames // 20)
        
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            
            frame_count += 1
            
            # 显示进度
            if frame_count % pbar_interval == 0 or frame_count == total_frames:
                progress = frame_count / total_frames * 100
                print(f"  进度: {frame_count}/{total_frames} ({progress:.1f}%)")
            
            # 运行推理
            inference_start = time.time()
            
            if use_smart_crop and crop_region:
                keypoints_with_scores, scale, offset, crop_info = run_inference_with_crop(
                    interpreter, input_details, output_details, 
                    frame, crop_region, input_size
                )
                # 更新裁剪区域
                crop_region = determine_crop_region(
                    keypoints_with_scores, frame_height, frame_width
                )
            else:
                input_tensor, scale, offset = mp.preprocess_frame(frame, input_size)
                keypoints_with_scores = mp.run_inference(
                    interpreter, input_details, output_details, input_tensor
                )
                crop_info = None
            
            stats['total_inference_time'] += (time.time() - inference_start) * 1000
            
            # 渲染结果
            render_start = time.time()
            
            if use_smart_crop and crop_info:
                result_frame = frame.copy()
                keypoints = keypoints_with_scores[0, 0, :, :]
                
                for start_idx, end_idx in mp.BODY_CONNECTIONS:
                    y1_norm, x1_norm, conf1 = keypoints[start_idx]
                    y2_norm, x2_norm, conf2 = keypoints[end_idx]
                    
                    if conf1 > 0.1 and conf2 > 0.1:
                        x1 = int((x1_norm * input_size - offset[0]) / scale + crop_info['x_min'])
                        y1 = int((y1_norm * input_size - offset[1]) / scale + crop_info['y_min'])
                        x2 = int((x2_norm * input_size - offset[0]) / scale + crop_info['x_min'])
                        y2 = int((y2_norm * input_size - offset[1]) / scale + crop_info['y_min'])
                        
                        x1 = np.clip(x1, 0, frame_width - 1)
                        y1 = np.clip(y1, 0, frame_height - 1)
                        x2 = np.clip(x2, 0, frame_width - 1)
                        y2 = np.clip(y2, 0, frame_height - 1)
                        
                        avg_conf = (conf1 + conf2) / 2
                        color = (0, int(200 * min(1.0, avg_conf)), 0)
                        thickness = int(3 * min(1.5, avg_conf))
                        # 确保厚度至少为1
                        if thickness < 1:
                            thickness = 1
                        
                        cv2.line(result_frame, (x1, y1), (x2, y2), color, thickness)
                
                for i, (y_norm, x_norm, conf) in enumerate(keypoints):
                    if conf > min_confidence:
                        x = int((x_norm * input_size - offset[0]) / scale + crop_info['x_min'])
                        y = int((y_norm * input_size - offset[1]) / scale + crop_info['y_min'])
                        
                        x = np.clip(x, 0, frame_width - 1)
                        y = np.clip(y, 0, frame_height - 1)
                        
                        if conf > 0.7:
                            color, radius = (255, 0, 0), 6
                        elif conf > 0.4:
                            color, radius = (255, 255, 0), 5
                        else:
                            color, radius = (0, 0, 255), 4
                        
                        cv2.circle(result_frame, (x, y), radius, color, -1)
                        cv2.circle(result_frame, (x, y), radius, (0, 0, 0), 1)
            else:
                result_frame = mp.visualize_pose_on_frame(
                    frame, keypoints_with_scores, scale, offset,
                    input_size=input_size, min_confidence=min_confidence,
                    connection_confidence=0.1
                )
            
            stats['total_render_time'] += (time.time() - render_start) * 1000
            
            # 写入输出视频
            out.write(result_frame)
            stats['processed_frames'] += 1
            
            # 实时预览
            if preview and frame_count % 5 == 0:
                preview_frame = cv2.resize(result_frame, (frame_width // 2, frame_height // 2))
                cv2.imshow('MoveNet Pose Estimation - Press Q to quit', preview_frame)
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    print("  [信息] 用户中断处理")
                    break
        
        # 清理资源
        print("[5/6] 清理资源...")
        cap.release()
        out.release()
        if preview:
            cv2.destroyAllWindows()
        
        # 计算统计信息
        print("[6/6] 计算统计信息...")
        if stats['processed_frames'] > 0:
            total_time = (stats['total_inference_time'] + stats['total_render_time']) / 1000
            avg_frame_time = (stats['total_inference_time'] + stats['total_render_time']) / stats['processed_frames']
            avg_fps = 1000 / avg_frame_time if avg_frame_time > 0 else 0
            
            print("\n" + "=" * 60)
            print("视频处理完成!")
            print("-" * 60)
            print(f"处理帧数: {stats['processed_frames']}/{stats['total_frames']}")
            print(f"总处理时间: {total_time:.2f} 秒")
            print(f"平均每帧时间: {avg_frame_time:.1f} ms")
            print(f"处理速度: {avg_fps:.1f} FPS")
            print(f"模型输入尺寸: {input_size}x{input_size}")
            print(f"输出文件: {os.path.abspath(output_path)}")
            print("=" * 60)
            
            return {
                'success': True,
                'processed_frames': stats['processed_frames'],
                'total_frames': stats['total_frames'],
                'total_time': total_time,
                'avg_fps': avg_fps,
                'input_size': input_size,
                'output_path': output_path
            }
        else:
            print("  ✗ 未处理任何帧")
            return {'success': False, 'error': '未处理任何帧'}
        
    except KeyboardInterrupt:
        print("\n[信息] 用户中断处理")
        if 'cap' in locals():
            cap.release()
        if 'out' in locals():
            out.release()
        if preview:
            cv2.destroyAllWindows()
        return {'success': False, 'error': '用户中断'}
    except Exception as e:
        print(f"\n[错误] 处理过程中发生未预期的错误: {e}")
        if 'cap' in locals():
            cap.release()
        if 'out' in locals():
            out.release()
        if preview and 'cv2' in locals():
            cv2.destroyAllWindows()
        return {'success': False, 'error': str(e)}

def main():
    """主函数，处理命令行参数并运行视频处理"""
    # 加载默认配置
    config = load_config()
    
    parser = argparse.ArgumentParser(
        description='MoveNet 单人姿态估计 - 增强版视频处理工具 (修复版)',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  %(prog)s input.mp4                    # 基本用法
  %(prog)s input.mp4 -o output.mp4      # 指定输出文件名
  %(prog)s -i                          # 进入交互模式
  %(prog)s --config                    # 显示当前配置
  %(prog)s --reset-config              # 重置为默认配置
  
交互模式:
  不带任何参数运行程序将进入交互模式
  或使用 -i/--interactive 参数
  
环境变量:
  MOVENET_MODEL: 默认模型文件路径
  MOVENET_LIGHTNING_MODEL: Lightning模型路径
  MOVENET_THUNDER_MODEL: Thunder模型路径
        """
    )
    
    # 主要参数
    parser.add_argument('input', nargs='?', help='输入视频文件路径')
    
    # 可选参数
    parser.add_argument('-o', '--output', help='输出视频文件路径')
    parser.add_argument('-m', '--model', 
                       choices=['lightning', 'thunder', 'custom'],
                       default='thunder',
                       help='模型类型: lightning(192x192), thunder(256x256), custom(使用--model-path)')
    parser.add_argument('--model-path', help='自定义模型文件路径')
    parser.add_argument('-c', '--confidence', type=float, 
                       default=config.get('min_confidence', 0.3),
                       help=f'关键点最小置信度 (默认: {config.get("min_confidence", 0.3)})')
    parser.add_argument('-f', '--fps', type=float, 
                       default=config.get('output_fps'),
                       help='输出视频帧率 (默认: 与输入相同)')
    
    # 功能开关
    parser.add_argument('--no-crop', action='store_true',
                       help='禁用智能裁剪优化')
    parser.add_argument('--preview', action='store_true',
                       help='启用实时预览窗口')
    parser.add_argument('-i', '--interactive', action='store_true',
                       help='进入交互模式')
    parser.add_argument('--config', action='store_true',
                       help='显示当前配置并退出')
    parser.add_argument('--reset-config', action='store_true',
                       help='重置为默认配置')
    parser.add_argument('--save-config', action='store_true',
                       help='将当前参数保存为默认配置')
    
    args = parser.parse_args()
    
    # 显示配置
    if args.config:
        print("当前配置:")
        print(json.dumps(config, indent=2, ensure_ascii=False))
        return 0
    
    # 重置配置
    if args.reset_config:
        default_config = {
            "model_path": DEFAULT_MODEL,
            "input_size": None,
            "min_confidence": 0.3,
            "use_smart_crop": True,
            "output_fps": None,
            "preview_enabled": False,
            "last_video_path": "",
            "last_output_dir": "./output_videos"
        }
        if save_config(default_config):
            print("[信息] 配置已重置为默认值")
        return 0
    
    # 交互模式
    if args.interactive or not args.input:
        print("[信息] 进入交互模式 (使用 Ctrl+C 退出)")
        try:
            result = process_video_interactive()
            if result is None or not result.get('success', False):
                print("[错误] 视频处理失败或被取消")
                return 1
            return 0
        except KeyboardInterrupt:
            print("\n[信息] 用户中断操作")
            return 0
    
    # 命令行模式
    try:
        # 确定模型路径
        if args.model_path:
            model_path = args.model_path
        elif args.model == 'lightning':
            model_path = os.environ.get("MOVENET_LIGHTNING_MODEL", "./movenet_lightning.tflite")
        elif args.model == 'thunder':
            model_path = os.environ.get("MOVENET_THUNDER_MODEL", "./movenet_thunder.tflite")
        else:  # custom
            model_path = config.get('model_path', DEFAULT_MODEL)
        
        # 验证输入文件
        is_valid, error_msg = validate_file_path(args.input, "视频")
        if not is_valid:
            print(f"[错误] {error_msg}")
            print("[提示] 使用 -i 参数进入交互模式")
            return 1
        
        # 验证模型文件
        is_valid, error_msg = validate_file_path(model_path, "模型")
        if not is_valid:
            print(f"[错误] {error_msg}")
            # 尝试寻找替代模型
            alt_model = find_alternative_model(model_path)
            if alt_model:
                print(f"[信息] 使用替代模型: {alt_model}")
                model_path = alt_model
            else:
                print("[错误] 未找到可用的模型文件")
                print("[提示] 1. 使用 --model-path 参数指定模型路径")
                print("      2. 设置 MOVENET_MODEL 环境变量")
                print("      3. 将模型文件放在当前目录下")
                return 1
        
        # 确定其他参数
        use_smart_crop = not args.no_crop
        preview = args.preview
        
        # 保存配置
        if args.save_config:
            new_config = config.copy()
            new_config.update({
                "model_path": model_path,
                "min_confidence": args.confidence,
                "use_smart_crop": use_smart_crop,
                "output_fps": args.fps,
                "preview_enabled": preview
            })
            if save_config(new_config):
                print("[信息] 配置已保存")
        
        # 运行视频处理
        result = process_video_core(
            input_path=args.input,
            output_path=args.output,
            model_path=model_path,
            use_smart_crop=use_smart_crop,
            min_confidence=args.confidence,
            fps=args.fps,
            preview=preview
        )
        
        if result is None or not result.get('success', False):
            print("[错误] 视频处理失败")
            if 'error' in result:
                print(f"  错误信息: {result['error']}")
            return 1
        
        return 0
        
    except SystemExit:
        raise
    except KeyboardInterrupt:
        print("\n[信息] 用户中断操作")
        return 0
    except Exception as e:
        print(f"\n[错误] 发生未预期的错误: {e}")
        print("[提示] 使用 -i 参数进入交互模式获取逐步指导")
        return 1

if __name__ == "__main__":
>>>>>>> c437111 (上传)
    sys.exit(main())