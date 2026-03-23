<<<<<<< HEAD
"""
MoveNet 单人姿态估计 - 实时摄像头处理脚本 (修复版)
实时调用摄像头，在画面中绘制人体姿态骨架和关键点。
主要改进：自动从模型获取输入尺寸，避免不匹配。

用法: python process_camera.py [选项]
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
    """加载配置文件"""
    default_config = {
        "model_path": DEFAULT_MODEL,
        "input_size": None,  # 不再硬编码，将从模型自动检测
        "min_confidence": 0.3,
        "camera_index": 0,  # 默认摄像头索引
        "resolution": "1280x720",  # 摄像头分辨率
        "mirror_mode": True,  # 镜像模式
        "show_fps": True,  # 显示FPS
        "show_stats": True  # 显示统计信息
    }
    
    config_dir = os.path.dirname(CONFIG_FILE) if os.path.dirname(CONFIG_FILE) else "."
    
    if config_dir and not os.path.exists(config_dir):
        try:
            os.makedirs(config_dir, exist_ok=True)
        except Exception as e:
            print(f"[警告] 无法创建配置目录: {e}")
    
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                user_config = json.load(f)
                for key in user_config:
                    if key in default_config:
                        default_config[key] = user_config[key]
        except Exception as e:
            print(f"[警告] 配置文件加载失败: {e}")
    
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

def validate_camera_index(camera_index):
    """验证摄像头索引是否可用"""
    try:
        cap = cv2.VideoCapture(int(camera_index))
        if not cap.isOpened():
            return False, f"无法打开摄像头索引 {camera_index}"
        cap.release()
        return True, ""
    except Exception as e:
        return False, f"摄像头索引无效: {e}"

def parse_resolution(res_str):
    """解析分辨率字符串"""
    try:
        width, height = map(int, res_str.split('x'))
        return width, height
    except:
        return 1280, 720  # 默认分辨率

def get_user_input(prompt, default=None, validate_func=None):
    """获取用户输入"""
    if default is not None:
        prompt = f"{prompt} [{default}]: "
    else:
        prompt = f"{prompt}: "
    
    while True:
        try:
            user_input = input(prompt).strip()
            if not user_input and default is not None:
                return default
            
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

def process_camera_interactive():
    """交互式摄像头处理模式"""
    config = load_config()
    
    print("=" * 60)
    print("MoveNet 实时摄像头姿态估计 - 交互模式")
    print("=" * 60)
    print("注意: 按 'q' 键退出, 按 's' 键截图, 按 'p' 键暂停/继续")
    print("=" * 60)
    
    # 获取摄像头索引
    camera_index = get_user_input("请输入摄像头索引 (通常0是默认摄像头)", 
                                 str(config.get("camera_index", 0)),
                                 validate_camera_index)
    if camera_index is None:
        return None
    camera_index = int(camera_index)
    
    # 获取分辨率
    resolution = get_user_input("请输入分辨率 (格式: 宽x高, 如1280x720)", 
                               config.get("resolution", "1280x720"))
    if resolution is None:
        return None
    
    width, height = parse_resolution(resolution)
    
    # 获取模型路径
    model_path = get_user_input("请输入模型路径", config.get("model_path", DEFAULT_MODEL))
    if model_path is None:
        return None
    
    # 验证模型文件
    if not os.path.exists(model_path):
        print(f"[警告] 模型文件不存在: {model_path}")
        alt_model = find_alternative_model(model_path)
        if alt_model:
            use_alt = get_user_input(f"是否使用找到的替代模型 '{alt_model}'? (y/n)", "y")
            if use_alt and use_alt.lower() == 'y':
                model_path = alt_model
                print(f"[信息] 使用替代模型: {model_path}")
            else:
                print("[错误] 未找到可用的模型文件")
                return None
        else:
            print("[错误] 未找到可用的模型文件")
            return None
    
    # 注意：我们不再询问输入尺寸，将从模型自动检测
    
    # 获取其他参数
    min_confidence = get_user_input("关键点最小置信度 (0.1-1.0)", str(config.get("min_confidence", 0.3)))
    if min_confidence is None:
        return None
    min_confidence = float(min_confidence)
    
    mirror_mode = get_user_input("启用镜像模式? (y/n)", "y" if config.get("mirror_mode", True) else "n")
    mirror_mode = mirror_mode and mirror_mode.lower() == 'y'
    
    show_fps = get_user_input("显示FPS? (y/n)", "y" if config.get("show_fps", True) else "n")
    show_fps = show_fps and show_fps.lower() == 'y'
    
    show_stats = get_user_input("显示姿态统计信息? (y/n)", "y" if config.get("show_stats", True) else "n")
    show_stats = show_stats and show_stats.lower() == 'y'
    
    # 更新配置
    config.update({
        "model_path": model_path,
        "min_confidence": min_confidence,
        "camera_index": camera_index,
        "resolution": resolution,
        "mirror_mode": mirror_mode,
        "show_fps": show_fps,
        "show_stats": show_stats
    })
    
    save_choice = get_user_input("是否保存当前设置为默认配置? (y/n)", "y")
    if save_choice and save_choice.lower() == 'y':
        save_config(config)
        print("[信息] 配置已保存")
    
    # 执行摄像头处理
    return process_camera_core(
        camera_index=camera_index,
        resolution=(width, height),
        model_path=model_path,
        min_confidence=min_confidence,
        mirror_mode=mirror_mode,
        show_fps=show_fps,
        show_stats=show_stats
    )

def find_alternative_model(model_path):
    """寻找替代的模型文件"""
    possible_paths = [
        model_path,
        os.path.join(".", os.path.basename(model_path)),
        os.path.join("models", os.path.basename(model_path)),
        "./movenet_thunder.tflite",
        "./movenet_lightning.tflite",
        "./model.tflite"
    ]
    
    for path in possible_paths:
        if os.path.exists(path):
            return path
    return None

def draw_stats_on_frame(frame, fps, detections, frame_count, resolution, input_size):
    """在帧上绘制统计信息"""
    height, width = frame.shape[:2]
    
    # 创建半透明背景
    overlay = frame.copy()
    cv2.rectangle(overlay, (10, 10), (350, 170), (0, 0, 0), -1)
    frame = cv2.addWeighted(overlay, 0.5, frame, 0.5, 0)
    
    # 使用英文文本
    texts = [
        f"MoveNet Pose Estimation",
        f"FPS: {fps:.1f}",
        f"Resolution: {width}x{height}",
        f"Model Input: {input_size}x{input_size}",
        f"Frames: {frame_count}",
        f"Keypoints: {detections}/17",
        "Controls: q=quit, s=screenshot, p=pause"
    ]
    
    y_offset = 30
    line_height = 25
    
    for i, text in enumerate(texts):
        y = 30 + i * line_height
        if i == 0:  # 标题
            cv2.putText(frame, text, (20, y), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 200, 255), 2)
        else:
            cv2.putText(frame, text, (20, y), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
    
    return frame

def capture_screenshot(frame, output_dir="./screenshots"):
    """捕获并保存屏幕截图"""
    if not os.path.exists(output_dir):
        os.makedirs(output_dir, exist_ok=True)
    
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    filename = os.path.join(output_dir, f"screenshot_{timestamp}.jpg")
    
    cv2.imwrite(filename, frame)
    print(f"[信息] 截图已保存: {filename}")
    return filename

def process_camera_core(camera_index=0, resolution=(1280, 720), model_path=None, 
                       min_confidence=0.3, mirror_mode=True,
                       show_fps=True, show_stats=True):
    """处理摄像头视频流的核心函数"""
    try:
        # 设置默认模型路径
        if model_path is None:
            model_path = os.environ.get("MOVENET_MODEL", DEFAULT_MODEL)
        
        print("=" * 60)
        print("MoveNet 实时摄像头姿态估计")
        print("=" * 60)
        print(f"摄像头索引: {camera_index}")
        print(f"分辨率: {resolution[0]}x{resolution[1]}")
        print(f"模型文件: {model_path}")
        print("-" * 60)
        print("控制提示:")
        print("  q - 退出程序")
        print("  s - 保存当前帧截图")
        print("  p - 暂停/继续处理")
        print("=" * 60)
        
        # 加载模型
        print("[1/4] 加载TFLite模型...")
        try:
            interpreter, input_details, output_details, input_size = mp.load_tflite_model(model_path)
            print(f"  ✓ 模型加载成功")
            print(f"  ✓ 模型输入尺寸: {input_size}x{input_size}")
        except Exception as e:
            print(f"  ✗ 模型加载失败: {e}")
            return None
        
        # 打开摄像头
        print("[2/4] 打开摄像头...")
        cap = cv2.VideoCapture(camera_index)
        if not cap.isOpened():
            print(f"  ✗ 无法打开摄像头索引 {camera_index}")
            return None
        
        # 设置摄像头分辨率
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, resolution[0])
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, resolution[1])
        
        actual_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        actual_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        print(f"  ✓ 摄像头已打开: {actual_width}x{actual_height}")
        
        # 创建窗口
        window_name = f"MoveNet Pose Estimation ({input_size}x{input_size}) - Press 'q' to quit"
        cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(window_name, actual_width, actual_height)
        
        # 初始化变量
        frame_count = 0
        fps = 0
        last_fps_time = time.time()
        fps_frame_count = 0
        paused = False
        
        print("[3/4] 开始实时处理...")
        print("[4/4] 显示实时画面")
        print("-" * 40)
        
        # 主循环
        while True:
            if not paused:
                # 读取帧
                ret, frame = cap.read()
                if not ret:
                    print("[错误] 无法从摄像头读取帧")
                    break
                
                # 镜像翻转
                if mirror_mode:
                    frame = cv2.flip(frame, 1)
                
                # 运行推理
                try:
                    input_tensor, scale, offset = mp.preprocess_frame(frame, input_size)
                    keypoints_with_scores = mp.run_inference(
                        interpreter, input_details, output_details, input_tensor
                    )
                    
                    # 可视化姿态
                    result_frame = mp.visualize_pose_on_frame(
                        frame, keypoints_with_scores, scale, offset,
                        input_size=input_size, min_confidence=min_confidence,
                        connection_confidence=0.1
                    )
                    
                    # 计算检测到的关键点数量
                    keypoints = keypoints_with_scores[0, 0, :, :]
                    detected_points = np.sum(keypoints[:, 2] > min_confidence)
                    
                except Exception as e:
                    print(f"[警告] 推理失败: {e}")
                    result_frame = frame
                    detected_points = 0
                
                # 绘制统计信息
                if show_stats or show_fps:
                    result_frame = draw_stats_on_frame(
                        result_frame, fps, detected_points, frame_count, resolution, input_size
                    )
                
                frame_count += 1
                fps_frame_count += 1
                
                # 计算FPS
                current_time = time.time()
                if current_time - last_fps_time >= 1.0:  # 每秒更新一次
                    fps = fps_frame_count / (current_time - last_fps_time)
                    fps_frame_count = 0
                    last_fps_time = current_time
            else:
                # 暂停状态，显示静态帧
                if 'result_frame' in locals():
                    paused_frame = result_frame.copy()
                    cv2.putText(paused_frame, "PAUSED (Press 'p' to continue)", 
                               (result_frame.shape[1]//2 - 150, 50),
                               cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
                    cv2.imshow(window_name, paused_frame)
            
            # 显示结果
            if not paused:
                cv2.imshow(window_name, result_frame)
            
            # 键盘控制
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):  # 退出
                print("\n[信息] 用户退出")
                break
            elif key == ord('s'):  # 截图
                if not paused and 'result_frame' in locals():
                    capture_screenshot(result_frame)
                else:
                    print("[警告] 无法截图: 当前已暂停或无可用帧")
            elif key == ord('p'):  # 暂停/继续
                paused = not paused
                if paused:
                    print("[信息] 已暂停 (按p继续)")
                else:
                    print("[信息] 已继续")
            elif key == 27:  # ESC键
                print("\n[信息] 用户退出 (ESC)")
                break
        
        # 清理资源
        cap.release()
        cv2.destroyAllWindows()
        
        print("\n" + "=" * 60)
        print("摄像头处理完成!")
        print(f"总处理帧数: {frame_count}")
        print(f"模型输入尺寸: {input_size}x{input_size}")
        print(f"平均FPS: {fps:.1f}")
        print("=" * 60)
        
        return {
            'success': True,
            'frames_processed': frame_count,
            'avg_fps': fps,
            'input_size': input_size
        }
        
    except KeyboardInterrupt:
        print("\n[信息] 用户中断处理")
        if 'cap' in locals():
            cap.release()
        cv2.destroyAllWindows()
        return {'success': False, 'error': '用户中断'}
    except Exception as e:
        print(f"\n[错误] 处理过程中发生未预期的错误: {e}")
        if 'cap' in locals():
            cap.release()
        cv2.destroyAllWindows()
        return {'success': False, 'error': str(e)}

def main():
    """主函数"""
    config = load_config()
    
    parser = argparse.ArgumentParser(
        description='MoveNet 单人姿态估计 - 实时摄像头处理工具 (修复版)',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  %(prog)s                    # 基本用法，使用默认摄像头
  %(prog)s -c 1              # 使用摄像头索引1
  %(prog)s -r 640x480       # 设置分辨率
  %(prog)s -i               # 进入交互模式
  %(prog)s --config         # 显示当前配置
  
交互模式:
  不带任何参数运行程序将进入交互模式
  或使用 -i/--interactive 参数
        """
    )
    
    # 摄像头参数
    parser.add_argument('-c', '--camera', type=int, 
                       default=config.get('camera_index', 0),
                       help=f'摄像头索引 (默认: {config.get("camera_index", 0)})')
    parser.add_argument('-r', '--resolution', 
                       default=config.get('resolution', '1280x720'),
                       help='摄像头分辨率 (格式: 宽x高, 默认: 1280x720)')
    
    # 模型参数
    parser.add_argument('-m', '--model', 
                       choices=['lightning', 'thunder', 'custom'],
                       default='thunder',
                       help='模型类型: lightning(192x192), thunder(256x256), custom(使用--model-path)')
    parser.add_argument('--model-path', 
                       default=config.get('model_path', DEFAULT_MODEL),
                       help=f'自定义模型文件路径 (默认: {config.get("model_path", DEFAULT_MODEL)})')
    parser.add_argument('--confidence', type=float, 
                       default=config.get('min_confidence', 0.3),
                       help=f'关键点最小置信度 (默认: {config.get("min_confidence", 0.3)})')
    
    # 功能开关
    parser.add_argument('--no-mirror', action='store_true',
                       help='禁用镜像模式')
    parser.add_argument('--no-fps', action='store_true',
                       help='不显示FPS')
    parser.add_argument('--no-stats', action='store_true',
                       help='不显示统计信息')
    parser.add_argument('-i', '--interactive', action='store_true',
                       help='进入交互模式')
    parser.add_argument('--config', action='store_true',
                       help='显示当前配置并退出')
    
    args = parser.parse_args()
    
    # 显示配置
    if args.config:
        print("当前配置:")
        print(json.dumps(config, indent=2, ensure_ascii=False))
        return 0
    
    # 交互模式
    if args.interactive:
        print("[信息] 进入交互模式")
        try:
            result = process_camera_interactive()
            if result is None or not result.get('success', False):
                print("[错误] 摄像头处理失败")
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
        
        # 确定其他参数
        width, height = parse_resolution(args.resolution)
        mirror_mode = not args.no_mirror
        show_fps = not args.no_fps
        show_stats = not args.no_stats
        
        # 运行摄像头处理
        result = process_camera_core(
            camera_index=args.camera,
            resolution=(width, height),
            model_path=model_path,
            min_confidence=args.confidence,
            mirror_mode=mirror_mode,
            show_fps=show_fps,
            show_stats=show_stats
        )
        
        if result is None or not result.get('success', False):
            print("[错误] 摄像头处理失败")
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
MoveNet 单人姿态估计 - 实时摄像头处理脚本 (修复版)
实时调用摄像头，在画面中绘制人体姿态骨架和关键点。
主要改进：自动从模型获取输入尺寸，避免不匹配。

用法: python process_camera.py [选项]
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
    """加载配置文件"""
    default_config = {
        "model_path": DEFAULT_MODEL,
        "input_size": None,  # 不再硬编码，将从模型自动检测
        "min_confidence": 0.3,
        "camera_index": 0,  # 默认摄像头索引
        "resolution": "1280x720",  # 摄像头分辨率
        "mirror_mode": True,  # 镜像模式
        "show_fps": True,  # 显示FPS
        "show_stats": True  # 显示统计信息
    }
    
    config_dir = os.path.dirname(CONFIG_FILE) if os.path.dirname(CONFIG_FILE) else "."
    
    if config_dir and not os.path.exists(config_dir):
        try:
            os.makedirs(config_dir, exist_ok=True)
        except Exception as e:
            print(f"[警告] 无法创建配置目录: {e}")
    
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                user_config = json.load(f)
                for key in user_config:
                    if key in default_config:
                        default_config[key] = user_config[key]
        except Exception as e:
            print(f"[警告] 配置文件加载失败: {e}")
    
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

def validate_camera_index(camera_index):
    """验证摄像头索引是否可用"""
    try:
        cap = cv2.VideoCapture(int(camera_index))
        if not cap.isOpened():
            return False, f"无法打开摄像头索引 {camera_index}"
        cap.release()
        return True, ""
    except Exception as e:
        return False, f"摄像头索引无效: {e}"

def parse_resolution(res_str):
    """解析分辨率字符串"""
    try:
        width, height = map(int, res_str.split('x'))
        return width, height
    except:
        return 1280, 720  # 默认分辨率

def get_user_input(prompt, default=None, validate_func=None):
    """获取用户输入"""
    if default is not None:
        prompt = f"{prompt} [{default}]: "
    else:
        prompt = f"{prompt}: "
    
    while True:
        try:
            user_input = input(prompt).strip()
            if not user_input and default is not None:
                return default
            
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

def process_camera_interactive():
    """交互式摄像头处理模式"""
    config = load_config()
    
    print("=" * 60)
    print("MoveNet 实时摄像头姿态估计 - 交互模式")
    print("=" * 60)
    print("注意: 按 'q' 键退出, 按 's' 键截图, 按 'p' 键暂停/继续")
    print("=" * 60)
    
    # 获取摄像头索引
    camera_index = get_user_input("请输入摄像头索引 (通常0是默认摄像头)", 
                                 str(config.get("camera_index", 0)),
                                 validate_camera_index)
    if camera_index is None:
        return None
    camera_index = int(camera_index)
    
    # 获取分辨率
    resolution = get_user_input("请输入分辨率 (格式: 宽x高, 如1280x720)", 
                               config.get("resolution", "1280x720"))
    if resolution is None:
        return None
    
    width, height = parse_resolution(resolution)
    
    # 获取模型路径
    model_path = get_user_input("请输入模型路径", config.get("model_path", DEFAULT_MODEL))
    if model_path is None:
        return None
    
    # 验证模型文件
    if not os.path.exists(model_path):
        print(f"[警告] 模型文件不存在: {model_path}")
        alt_model = find_alternative_model(model_path)
        if alt_model:
            use_alt = get_user_input(f"是否使用找到的替代模型 '{alt_model}'? (y/n)", "y")
            if use_alt and use_alt.lower() == 'y':
                model_path = alt_model
                print(f"[信息] 使用替代模型: {model_path}")
            else:
                print("[错误] 未找到可用的模型文件")
                return None
        else:
            print("[错误] 未找到可用的模型文件")
            return None
    
    # 注意：我们不再询问输入尺寸，将从模型自动检测
    
    # 获取其他参数
    min_confidence = get_user_input("关键点最小置信度 (0.1-1.0)", str(config.get("min_confidence", 0.3)))
    if min_confidence is None:
        return None
    min_confidence = float(min_confidence)
    
    mirror_mode = get_user_input("启用镜像模式? (y/n)", "y" if config.get("mirror_mode", True) else "n")
    mirror_mode = mirror_mode and mirror_mode.lower() == 'y'
    
    show_fps = get_user_input("显示FPS? (y/n)", "y" if config.get("show_fps", True) else "n")
    show_fps = show_fps and show_fps.lower() == 'y'
    
    show_stats = get_user_input("显示姿态统计信息? (y/n)", "y" if config.get("show_stats", True) else "n")
    show_stats = show_stats and show_stats.lower() == 'y'
    
    # 更新配置
    config.update({
        "model_path": model_path,
        "min_confidence": min_confidence,
        "camera_index": camera_index,
        "resolution": resolution,
        "mirror_mode": mirror_mode,
        "show_fps": show_fps,
        "show_stats": show_stats
    })
    
    save_choice = get_user_input("是否保存当前设置为默认配置? (y/n)", "y")
    if save_choice and save_choice.lower() == 'y':
        save_config(config)
        print("[信息] 配置已保存")
    
    # 执行摄像头处理
    return process_camera_core(
        camera_index=camera_index,
        resolution=(width, height),
        model_path=model_path,
        min_confidence=min_confidence,
        mirror_mode=mirror_mode,
        show_fps=show_fps,
        show_stats=show_stats
    )

def find_alternative_model(model_path):
    """寻找替代的模型文件"""
    possible_paths = [
        model_path,
        os.path.join(".", os.path.basename(model_path)),
        os.path.join("models", os.path.basename(model_path)),
        "./movenet_thunder.tflite",
        "./movenet_lightning.tflite",
        "./model.tflite"
    ]
    
    for path in possible_paths:
        if os.path.exists(path):
            return path
    return None

def draw_stats_on_frame(frame, fps, detections, frame_count, resolution, input_size):
    """在帧上绘制统计信息"""
    height, width = frame.shape[:2]
    
    # 创建半透明背景
    overlay = frame.copy()
    cv2.rectangle(overlay, (10, 10), (350, 170), (0, 0, 0), -1)
    frame = cv2.addWeighted(overlay, 0.5, frame, 0.5, 0)
    
    # 使用英文文本
    texts = [
        f"MoveNet Pose Estimation",
        f"FPS: {fps:.1f}",
        f"Resolution: {width}x{height}",
        f"Model Input: {input_size}x{input_size}",
        f"Frames: {frame_count}",
        f"Keypoints: {detections}/17",
        "Controls: q=quit, s=screenshot, p=pause"
    ]
    
    y_offset = 30
    line_height = 25
    
    for i, text in enumerate(texts):
        y = 30 + i * line_height
        if i == 0:  # 标题
            cv2.putText(frame, text, (20, y), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 200, 255), 2)
        else:
            cv2.putText(frame, text, (20, y), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
    
    return frame

def capture_screenshot(frame, output_dir="./screenshots"):
    """捕获并保存屏幕截图"""
    if not os.path.exists(output_dir):
        os.makedirs(output_dir, exist_ok=True)
    
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    filename = os.path.join(output_dir, f"screenshot_{timestamp}.jpg")
    
    cv2.imwrite(filename, frame)
    print(f"[信息] 截图已保存: {filename}")
    return filename

def process_camera_core(camera_index=0, resolution=(1280, 720), model_path=None, 
                       min_confidence=0.3, mirror_mode=True,
                       show_fps=True, show_stats=True):
    """处理摄像头视频流的核心函数"""
    try:
        # 设置默认模型路径
        if model_path is None:
            model_path = os.environ.get("MOVENET_MODEL", DEFAULT_MODEL)
        
        print("=" * 60)
        print("MoveNet 实时摄像头姿态估计")
        print("=" * 60)
        print(f"摄像头索引: {camera_index}")
        print(f"分辨率: {resolution[0]}x{resolution[1]}")
        print(f"模型文件: {model_path}")
        print("-" * 60)
        print("控制提示:")
        print("  q - 退出程序")
        print("  s - 保存当前帧截图")
        print("  p - 暂停/继续处理")
        print("=" * 60)
        
        # 加载模型
        print("[1/4] 加载TFLite模型...")
        try:
            interpreter, input_details, output_details, input_size = mp.load_tflite_model(model_path)
            print(f"  ✓ 模型加载成功")
            print(f"  ✓ 模型输入尺寸: {input_size}x{input_size}")
        except Exception as e:
            print(f"  ✗ 模型加载失败: {e}")
            return None
        
        # 打开摄像头
        print("[2/4] 打开摄像头...")
        cap = cv2.VideoCapture(camera_index)
        if not cap.isOpened():
            print(f"  ✗ 无法打开摄像头索引 {camera_index}")
            return None
        
        # 设置摄像头分辨率
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, resolution[0])
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, resolution[1])
        
        actual_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        actual_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        print(f"  ✓ 摄像头已打开: {actual_width}x{actual_height}")
        
        # 创建窗口
        window_name = f"MoveNet Pose Estimation ({input_size}x{input_size}) - Press 'q' to quit"
        cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(window_name, actual_width, actual_height)
        
        # 初始化变量
        frame_count = 0
        fps = 0
        last_fps_time = time.time()
        fps_frame_count = 0
        paused = False
        
        print("[3/4] 开始实时处理...")
        print("[4/4] 显示实时画面")
        print("-" * 40)
        
        # 主循环
        while True:
            if not paused:
                # 读取帧
                ret, frame = cap.read()
                if not ret:
                    print("[错误] 无法从摄像头读取帧")
                    break
                
                # 镜像翻转
                if mirror_mode:
                    frame = cv2.flip(frame, 1)
                
                # 运行推理
                try:
                    input_tensor, scale, offset = mp.preprocess_frame(frame, input_size)
                    keypoints_with_scores = mp.run_inference(
                        interpreter, input_details, output_details, input_tensor
                    )
                    
                    # 可视化姿态
                    result_frame = mp.visualize_pose_on_frame(
                        frame, keypoints_with_scores, scale, offset,
                        input_size=input_size, min_confidence=min_confidence,
                        connection_confidence=0.1
                    )
                    
                    # 计算检测到的关键点数量
                    keypoints = keypoints_with_scores[0, 0, :, :]
                    detected_points = np.sum(keypoints[:, 2] > min_confidence)
                    
                except Exception as e:
                    print(f"[警告] 推理失败: {e}")
                    result_frame = frame
                    detected_points = 0
                
                # 绘制统计信息
                if show_stats or show_fps:
                    result_frame = draw_stats_on_frame(
                        result_frame, fps, detected_points, frame_count, resolution, input_size
                    )
                
                frame_count += 1
                fps_frame_count += 1
                
                # 计算FPS
                current_time = time.time()
                if current_time - last_fps_time >= 1.0:  # 每秒更新一次
                    fps = fps_frame_count / (current_time - last_fps_time)
                    fps_frame_count = 0
                    last_fps_time = current_time
            else:
                # 暂停状态，显示静态帧
                if 'result_frame' in locals():
                    paused_frame = result_frame.copy()
                    cv2.putText(paused_frame, "PAUSED (Press 'p' to continue)", 
                               (result_frame.shape[1]//2 - 150, 50),
                               cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
                    cv2.imshow(window_name, paused_frame)
            
            # 显示结果
            if not paused:
                cv2.imshow(window_name, result_frame)
            
            # 键盘控制
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):  # 退出
                print("\n[信息] 用户退出")
                break
            elif key == ord('s'):  # 截图
                if not paused and 'result_frame' in locals():
                    capture_screenshot(result_frame)
                else:
                    print("[警告] 无法截图: 当前已暂停或无可用帧")
            elif key == ord('p'):  # 暂停/继续
                paused = not paused
                if paused:
                    print("[信息] 已暂停 (按p继续)")
                else:
                    print("[信息] 已继续")
            elif key == 27:  # ESC键
                print("\n[信息] 用户退出 (ESC)")
                break
        
        # 清理资源
        cap.release()
        cv2.destroyAllWindows()
        
        print("\n" + "=" * 60)
        print("摄像头处理完成!")
        print(f"总处理帧数: {frame_count}")
        print(f"模型输入尺寸: {input_size}x{input_size}")
        print(f"平均FPS: {fps:.1f}")
        print("=" * 60)
        
        return {
            'success': True,
            'frames_processed': frame_count,
            'avg_fps': fps,
            'input_size': input_size
        }
        
    except KeyboardInterrupt:
        print("\n[信息] 用户中断处理")
        if 'cap' in locals():
            cap.release()
        cv2.destroyAllWindows()
        return {'success': False, 'error': '用户中断'}
    except Exception as e:
        print(f"\n[错误] 处理过程中发生未预期的错误: {e}")
        if 'cap' in locals():
            cap.release()
        cv2.destroyAllWindows()
        return {'success': False, 'error': str(e)}

def main():
    """主函数"""
    config = load_config()
    
    parser = argparse.ArgumentParser(
        description='MoveNet 单人姿态估计 - 实时摄像头处理工具 (修复版)',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  %(prog)s                    # 基本用法，使用默认摄像头
  %(prog)s -c 1              # 使用摄像头索引1
  %(prog)s -r 640x480       # 设置分辨率
  %(prog)s -i               # 进入交互模式
  %(prog)s --config         # 显示当前配置
  
交互模式:
  不带任何参数运行程序将进入交互模式
  或使用 -i/--interactive 参数
        """
    )
    
    # 摄像头参数
    parser.add_argument('-c', '--camera', type=int, 
                       default=config.get('camera_index', 0),
                       help=f'摄像头索引 (默认: {config.get("camera_index", 0)})')
    parser.add_argument('-r', '--resolution', 
                       default=config.get('resolution', '1280x720'),
                       help='摄像头分辨率 (格式: 宽x高, 默认: 1280x720)')
    
    # 模型参数
    parser.add_argument('-m', '--model', 
                       choices=['lightning', 'thunder', 'custom'],
                       default='thunder',
                       help='模型类型: lightning(192x192), thunder(256x256), custom(使用--model-path)')
    parser.add_argument('--model-path', 
                       default=config.get('model_path', DEFAULT_MODEL),
                       help=f'自定义模型文件路径 (默认: {config.get("model_path", DEFAULT_MODEL)})')
    parser.add_argument('--confidence', type=float, 
                       default=config.get('min_confidence', 0.3),
                       help=f'关键点最小置信度 (默认: {config.get("min_confidence", 0.3)})')
    
    # 功能开关
    parser.add_argument('--no-mirror', action='store_true',
                       help='禁用镜像模式')
    parser.add_argument('--no-fps', action='store_true',
                       help='不显示FPS')
    parser.add_argument('--no-stats', action='store_true',
                       help='不显示统计信息')
    parser.add_argument('-i', '--interactive', action='store_true',
                       help='进入交互模式')
    parser.add_argument('--config', action='store_true',
                       help='显示当前配置并退出')
    
    args = parser.parse_args()
    
    # 显示配置
    if args.config:
        print("当前配置:")
        print(json.dumps(config, indent=2, ensure_ascii=False))
        return 0
    
    # 交互模式
    if args.interactive:
        print("[信息] 进入交互模式")
        try:
            result = process_camera_interactive()
            if result is None or not result.get('success', False):
                print("[错误] 摄像头处理失败")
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
        
        # 确定其他参数
        width, height = parse_resolution(args.resolution)
        mirror_mode = not args.no_mirror
        show_fps = not args.no_fps
        show_stats = not args.no_stats
        
        # 运行摄像头处理
        result = process_camera_core(
            camera_index=args.camera,
            resolution=(width, height),
            model_path=model_path,
            min_confidence=args.confidence,
            mirror_mode=mirror_mode,
            show_fps=show_fps,
            show_stats=show_stats
        )
        
        if result is None or not result.get('success', False):
            print("[错误] 摄像头处理失败")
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