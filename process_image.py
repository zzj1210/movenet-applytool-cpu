<<<<<<< HEAD
"""
MoveNet 单人姿态估计 - 单张图片处理脚本 (增强版) - 修复版
具备完整的错误处理和配置管理功能
主要改进：自动从模型获取输入尺寸，避免不匹配。

用法: python process_image.py [输入图片] [选项]
"""

import os
import sys
import time
import json
import argparse
import cv2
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
        "use_matplotlib": True,
        "show_plot": True,
        "last_input_path": "",
        "last_output_dir": "./output"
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
    """验证文件路径是否存在"""
    if not file_path:
        return False, f"未指定{file_type}路径"
    
    if not os.path.exists(file_path):
        return False, f"{file_type}不存在: {file_path}"
    
    if file_type == "图片" and not file_path.lower().endswith(('.jpg', '.jpeg', '.png', '.bmp')):
        return False, f"不支持的图片格式: {file_path}"
    
    if file_type == "模型" and not file_path.lower().endswith('.tflite'):
        return False, f"不支持的模型格式: {file_path}"
    
    return True, ""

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

def get_user_input(prompt, default=None, validate_func=None):
    """获取用户输入，支持默认值和验证"""
    if default:
        prompt = f"{prompt} [{default}]: "
    else:
        prompt = f"{prompt}: "
    
    while True:
        try:
            user_input = input(prompt).strip()
            if not user_input and default:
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

def process_image_interactive():
    """交互式图片处理模式"""
    config = load_config()
    
    print("=" * 60)
    print("MoveNet 图片处理 - 交互模式")
    print("=" * 60)
    
    # 获取输入图片路径
    while True:
        input_path = get_user_input("请输入图片路径", config.get("last_input_path", ""))
        if input_path is None:
            return None
        
        is_valid, error_msg = validate_file_path(input_path, "图片")
        if is_valid:
            # 保存最后使用的路径
            config["last_input_path"] = input_path
            save_config(config)
            break
        else:
            print(f"[错误] {error_msg}")
    
    # 获取输出路径
    output_dir = config.get("last_output_dir", "./output")
    if not os.path.exists(output_dir):
        try:
            os.makedirs(output_dir, exist_ok=True)
            print(f"[信息] 创建输出目录: {output_dir}")
        except Exception as e:
            print(f"[警告] 无法创建输出目录: {e}")
            output_dir = "."
    
    base_name = os.path.splitext(os.path.basename(input_path))[0]
    default_output = os.path.join(output_dir, f"{base_name}_pose.jpg")
    
    output_path = get_user_input("请输入输出路径", default_output)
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
    
    use_matplotlib = get_user_input("使用Matplotlib可视化? (y/n)", "y" if config.get("use_matplotlib", True) else "n")
    use_matplotlib = use_matplotlib and use_matplotlib.lower() == 'y'
    
    show_plot = get_user_input("显示结果窗口? (y/n)", "y" if config.get("show_plot", True) else "n")
    show_plot = show_plot and show_plot.lower() == 'y'
    
    # 更新配置
    config.update({
        "model_path": model_path,
        "min_confidence": min_confidence,
        "use_matplotlib": use_matplotlib,
        "show_plot": show_plot
    })
    
    save_choice = get_user_input("是否保存当前设置为默认配置? (y/n)", "y")
    if save_choice and save_choice.lower() == 'y':
        if save_config(config):
            print("[信息] 配置已保存")
    
    # 执行处理
    return process_image_core(
        input_path=input_path,
        output_path=output_path,
        model_path=model_path,
        min_confidence=min_confidence,
        use_matplotlib=use_matplotlib,
        show_plot=show_plot
    )

def process_image_core(input_path, output_path=None, model_path=None, 
                      min_confidence=0.3, use_matplotlib=True, show_plot=True):
    """处理单张图片的核心函数"""
    try:
        # 设置默认输出路径
        if output_path is None:
            base_name = os.path.splitext(input_path)[0]
            output_dir = os.path.dirname(input_path) or "."
            output_path = os.path.join(output_dir, f"{base_name}_pose.jpg")
        
        # 设置默认模型路径
        if model_path is None:
            model_path = os.environ.get("MOVENET_MODEL", DEFAULT_MODEL)
        
        # 验证输入文件
        is_valid, error_msg = validate_file_path(input_path, "图片")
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
        print("MoveNet 单人姿态估计 - 单图片处理")
        print("=" * 60)
        print(f"输入图片: {input_path}")
        print(f"模型文件: {model_path}")
        print(f"输出图片: {output_path}")
        print("-" * 60)
        
        # 加载模型
        print("[1/5] 加载TFLite模型...")
        start_time = time.time()
        try:
            interpreter, input_details, output_details, input_size = mp.load_tflite_model(model_path)
            model_load_time = (time.time() - start_time) * 1000
            print(f"  ✓ 模型加载成功 ({model_load_time:.1f} ms)")
            print(f"  ✓ 模型输入尺寸: {input_size}x{input_size}")
        except Exception as e:
            print(f"  ✗ 模型加载失败: {e}")
            return None
        
        # 加载并预处理图片
        print("[2/5] 加载并预处理图片...")
        try:
            original_image = cv2.imread(input_path)
            if original_image is None:
                print(f"  ✗ 无法读取图片: {input_path}")
                return None
            
            img_height, img_width = original_image.shape[:2]
            print(f"  ✓ 图片加载成功: {img_width}x{img_height}")
            
            input_tensor, scale, offset = mp.preprocess_frame(original_image, input_size)
            print(f"  ✓ 预处理完成 (目标尺寸: {input_size}x{input_size})")
            
        except Exception as e:
            print(f"  ✗ 图片处理失败: {e}")
            return None
        
        # 运行推理
        print("[3/5] 运行模型推理...")
        try:
            keypoints_with_scores = mp.run_inference(
                interpreter, input_details, output_details, input_tensor
            )
            print(f"  ✓ 推理完成")
            
        except Exception as e:
            print(f"  ✗ 推理失败: {e}")
            return None
        
        # 打印关键点信息
        print("[4/5] 关键点详细信息:")
        mp.print_keypoint_details(
            keypoints_with_scores, scale, offset, 
            img_width, img_height, input_size
        )
        
        # 可视化结果
        print(f"[5/5] 生成可视化结果...")
        try:
            if use_matplotlib:
                fig, ax = mp.visualize_pose_matplotlib(
                    original_image, keypoints_with_scores, scale, offset,
                    input_size=input_size, min_confidence=min_confidence,
                    connection_confidence=0.1, output_path=output_path,
                    show_plot=show_plot
                )
                print(f"  ✓ 使用matplotlib生成可视化结果")
            else:
                result_image = mp.visualize_pose_on_frame(
                    original_image, keypoints_with_scores, scale, offset,
                    input_size=input_size, min_confidence=min_confidence,
                    connection_confidence=0.1
                )
                cv2.imwrite(output_path, result_image)
                print(f"  ✓ 使用OpenCV生成可视化结果")
                
            print(f"  ✓ 结果已保存至: {os.path.abspath(output_path)}")
            
        except Exception as e:
            print(f"  ✗ 可视化失败: {e}")
            return None
        
        print("\n" + "=" * 60)
        print("处理完成!")
        print(f"模型输入尺寸: {input_size}x{input_size}")
        print("=" * 60)
        
        return {
            'success': True,
            'input_path': input_path,
            'output_path': output_path,
            'input_size': input_size
        }
        
    except Exception as e:
        print(f"\n[错误] 处理过程中发生未预期的错误: {e}")
        return {'success': False, 'error': str(e)}

def main():
    """主函数，处理命令行参数并运行图片处理"""
    config = load_config()
    
    parser = argparse.ArgumentParser(
        description='MoveNet 单人姿态估计 - 增强版图片处理工具 (修复版)',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  %(prog)s input.jpg                    # 基本用法
  %(prog)s input.jpg -o output.jpg      # 指定输出文件名
  %(prog)s -i                          # 进入交互模式
  %(prog)s --config                    # 显示当前配置
  %(prog)s --reset-config              # 重置为默认配置
  
交互模式:
  不带任何参数运行程序将进入交互模式
  或使用 -i/--interactive 参数
  
环境变量:
  MOVENET_MODEL: 默认模型文件路径
        """
    )
    
    # 主要参数
    parser.add_argument('input', nargs='?', help='输入图片文件路径')
    
    # 可选参数
    parser.add_argument('-o', '--output', help='输出图片文件路径')
    parser.add_argument('-m', '--model', 
                       choices=['lightning', 'thunder', 'custom'],
                       default='thunder',
                       help='模型类型: lightning(192x192), thunder(256x256), custom(使用--model-path)')
    parser.add_argument('--model-path', help='自定义模型文件路径')
    parser.add_argument('-c', '--confidence', type=float, 
                       default=config.get('min_confidence', 0.3),
                       help=f'关键点最小置信度 (默认: {config.get("min_confidence", 0.3)})')
    
    # 功能开关
    parser.add_argument('--opencv', action='store_true',
                       help='使用OpenCV代替Matplotlib进行可视化')
    parser.add_argument('--no-show', action='store_true',
                       help='不显示图形窗口（仅保存文件）')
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
            "use_matplotlib": True,
            "show_plot": True,
            "last_input_path": "",
            "last_output_dir": "./output"
        }
        if save_config(default_config):
            print("[信息] 配置已重置为默认值")
        return 0
    
    # 交互模式
    if args.interactive or not args.input:
        print("[信息] 进入交互模式 (使用 Ctrl+C 退出)")
        try:
            result = process_image_interactive()
            if result is None:
                print("[信息] 处理被取消或失败")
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
        use_matplotlib = not args.opencv
        show_plot = not args.no_show
        
        # 验证输入文件
        is_valid, error_msg = validate_file_path(args.input, "图片")
        if not is_valid:
            print(f"[错误] {error_msg}")
            print("[提示] 使用 -i 参数进入交互模式")
            return 1
        
        # 保存配置
        if args.save_config:
            new_config = config.copy()
            new_config.update({
                "model_path": model_path,
                "min_confidence": args.confidence,
                "use_matplotlib": use_matplotlib,
                "show_plot": show_plot
            })
            if save_config(new_config):
                print("[信息] 配置已保存")
        
        # 运行图片处理
        result = process_image_core(
            input_path=args.input,
            output_path=args.output,
            model_path=model_path,
            min_confidence=args.confidence,
            use_matplotlib=use_matplotlib,
            show_plot=show_plot
        )
        
        if result is None or not result.get('success', False):
            print("[错误] 图片处理失败")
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
MoveNet 单人姿态估计 - 单张图片处理脚本 (增强版) - 修复版
具备完整的错误处理和配置管理功能
主要改进：自动从模型获取输入尺寸，避免不匹配。

用法: python process_image.py [输入图片] [选项]
"""

import os
import sys
import time
import json
import argparse
import cv2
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
        "use_matplotlib": True,
        "show_plot": True,
        "last_input_path": "",
        "last_output_dir": "./output"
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
    """验证文件路径是否存在"""
    if not file_path:
        return False, f"未指定{file_type}路径"
    
    if not os.path.exists(file_path):
        return False, f"{file_type}不存在: {file_path}"
    
    if file_type == "图片" and not file_path.lower().endswith(('.jpg', '.jpeg', '.png', '.bmp')):
        return False, f"不支持的图片格式: {file_path}"
    
    if file_type == "模型" and not file_path.lower().endswith('.tflite'):
        return False, f"不支持的模型格式: {file_path}"
    
    return True, ""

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

def get_user_input(prompt, default=None, validate_func=None):
    """获取用户输入，支持默认值和验证"""
    if default:
        prompt = f"{prompt} [{default}]: "
    else:
        prompt = f"{prompt}: "
    
    while True:
        try:
            user_input = input(prompt).strip()
            if not user_input and default:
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

def process_image_interactive():
    """交互式图片处理模式"""
    config = load_config()
    
    print("=" * 60)
    print("MoveNet 图片处理 - 交互模式")
    print("=" * 60)
    
    # 获取输入图片路径
    while True:
        input_path = get_user_input("请输入图片路径", config.get("last_input_path", ""))
        if input_path is None:
            return None
        
        is_valid, error_msg = validate_file_path(input_path, "图片")
        if is_valid:
            # 保存最后使用的路径
            config["last_input_path"] = input_path
            save_config(config)
            break
        else:
            print(f"[错误] {error_msg}")
    
    # 获取输出路径
    output_dir = config.get("last_output_dir", "./output")
    if not os.path.exists(output_dir):
        try:
            os.makedirs(output_dir, exist_ok=True)
            print(f"[信息] 创建输出目录: {output_dir}")
        except Exception as e:
            print(f"[警告] 无法创建输出目录: {e}")
            output_dir = "."
    
    base_name = os.path.splitext(os.path.basename(input_path))[0]
    default_output = os.path.join(output_dir, f"{base_name}_pose.jpg")
    
    output_path = get_user_input("请输入输出路径", default_output)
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
    
    use_matplotlib = get_user_input("使用Matplotlib可视化? (y/n)", "y" if config.get("use_matplotlib", True) else "n")
    use_matplotlib = use_matplotlib and use_matplotlib.lower() == 'y'
    
    show_plot = get_user_input("显示结果窗口? (y/n)", "y" if config.get("show_plot", True) else "n")
    show_plot = show_plot and show_plot.lower() == 'y'
    
    # 更新配置
    config.update({
        "model_path": model_path,
        "min_confidence": min_confidence,
        "use_matplotlib": use_matplotlib,
        "show_plot": show_plot
    })
    
    save_choice = get_user_input("是否保存当前设置为默认配置? (y/n)", "y")
    if save_choice and save_choice.lower() == 'y':
        if save_config(config):
            print("[信息] 配置已保存")
    
    # 执行处理
    return process_image_core(
        input_path=input_path,
        output_path=output_path,
        model_path=model_path,
        min_confidence=min_confidence,
        use_matplotlib=use_matplotlib,
        show_plot=show_plot
    )

def process_image_core(input_path, output_path=None, model_path=None, 
                      min_confidence=0.3, use_matplotlib=True, show_plot=True):
    """处理单张图片的核心函数"""
    try:
        # 设置默认输出路径
        if output_path is None:
            base_name = os.path.splitext(input_path)[0]
            output_dir = os.path.dirname(input_path) or "."
            output_path = os.path.join(output_dir, f"{base_name}_pose.jpg")
        
        # 设置默认模型路径
        if model_path is None:
            model_path = os.environ.get("MOVENET_MODEL", DEFAULT_MODEL)
        
        # 验证输入文件
        is_valid, error_msg = validate_file_path(input_path, "图片")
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
        print("MoveNet 单人姿态估计 - 单图片处理")
        print("=" * 60)
        print(f"输入图片: {input_path}")
        print(f"模型文件: {model_path}")
        print(f"输出图片: {output_path}")
        print("-" * 60)
        
        # 加载模型
        print("[1/5] 加载TFLite模型...")
        start_time = time.time()
        try:
            interpreter, input_details, output_details, input_size = mp.load_tflite_model(model_path)
            model_load_time = (time.time() - start_time) * 1000
            print(f"  ✓ 模型加载成功 ({model_load_time:.1f} ms)")
            print(f"  ✓ 模型输入尺寸: {input_size}x{input_size}")
        except Exception as e:
            print(f"  ✗ 模型加载失败: {e}")
            return None
        
        # 加载并预处理图片
        print("[2/5] 加载并预处理图片...")
        try:
            original_image = cv2.imread(input_path)
            if original_image is None:
                print(f"  ✗ 无法读取图片: {input_path}")
                return None
            
            img_height, img_width = original_image.shape[:2]
            print(f"  ✓ 图片加载成功: {img_width}x{img_height}")
            
            input_tensor, scale, offset = mp.preprocess_frame(original_image, input_size)
            print(f"  ✓ 预处理完成 (目标尺寸: {input_size}x{input_size})")
            
        except Exception as e:
            print(f"  ✗ 图片处理失败: {e}")
            return None
        
        # 运行推理
        print("[3/5] 运行模型推理...")
        try:
            keypoints_with_scores = mp.run_inference(
                interpreter, input_details, output_details, input_tensor
            )
            print(f"  ✓ 推理完成")
            
        except Exception as e:
            print(f"  ✗ 推理失败: {e}")
            return None
        
        # 打印关键点信息
        print("[4/5] 关键点详细信息:")
        mp.print_keypoint_details(
            keypoints_with_scores, scale, offset, 
            img_width, img_height, input_size
        )
        
        # 可视化结果
        print(f"[5/5] 生成可视化结果...")
        try:
            if use_matplotlib:
                fig, ax = mp.visualize_pose_matplotlib(
                    original_image, keypoints_with_scores, scale, offset,
                    input_size=input_size, min_confidence=min_confidence,
                    connection_confidence=0.1, output_path=output_path,
                    show_plot=show_plot
                )
                print(f"  ✓ 使用matplotlib生成可视化结果")
            else:
                result_image = mp.visualize_pose_on_frame(
                    original_image, keypoints_with_scores, scale, offset,
                    input_size=input_size, min_confidence=min_confidence,
                    connection_confidence=0.1
                )
                cv2.imwrite(output_path, result_image)
                print(f"  ✓ 使用OpenCV生成可视化结果")
                
            print(f"  ✓ 结果已保存至: {os.path.abspath(output_path)}")
            
        except Exception as e:
            print(f"  ✗ 可视化失败: {e}")
            return None
        
        print("\n" + "=" * 60)
        print("处理完成!")
        print(f"模型输入尺寸: {input_size}x{input_size}")
        print("=" * 60)
        
        return {
            'success': True,
            'input_path': input_path,
            'output_path': output_path,
            'input_size': input_size
        }
        
    except Exception as e:
        print(f"\n[错误] 处理过程中发生未预期的错误: {e}")
        return {'success': False, 'error': str(e)}

def main():
    """主函数，处理命令行参数并运行图片处理"""
    config = load_config()
    
    parser = argparse.ArgumentParser(
        description='MoveNet 单人姿态估计 - 增强版图片处理工具 (修复版)',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  %(prog)s input.jpg                    # 基本用法
  %(prog)s input.jpg -o output.jpg      # 指定输出文件名
  %(prog)s -i                          # 进入交互模式
  %(prog)s --config                    # 显示当前配置
  %(prog)s --reset-config              # 重置为默认配置
  
交互模式:
  不带任何参数运行程序将进入交互模式
  或使用 -i/--interactive 参数
  
环境变量:
  MOVENET_MODEL: 默认模型文件路径
        """
    )
    
    # 主要参数
    parser.add_argument('input', nargs='?', help='输入图片文件路径')
    
    # 可选参数
    parser.add_argument('-o', '--output', help='输出图片文件路径')
    parser.add_argument('-m', '--model', 
                       choices=['lightning', 'thunder', 'custom'],
                       default='thunder',
                       help='模型类型: lightning(192x192), thunder(256x256), custom(使用--model-path)')
    parser.add_argument('--model-path', help='自定义模型文件路径')
    parser.add_argument('-c', '--confidence', type=float, 
                       default=config.get('min_confidence', 0.3),
                       help=f'关键点最小置信度 (默认: {config.get("min_confidence", 0.3)})')
    
    # 功能开关
    parser.add_argument('--opencv', action='store_true',
                       help='使用OpenCV代替Matplotlib进行可视化')
    parser.add_argument('--no-show', action='store_true',
                       help='不显示图形窗口（仅保存文件）')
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
            "use_matplotlib": True,
            "show_plot": True,
            "last_input_path": "",
            "last_output_dir": "./output"
        }
        if save_config(default_config):
            print("[信息] 配置已重置为默认值")
        return 0
    
    # 交互模式
    if args.interactive or not args.input:
        print("[信息] 进入交互模式 (使用 Ctrl+C 退出)")
        try:
            result = process_image_interactive()
            if result is None:
                print("[信息] 处理被取消或失败")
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
        use_matplotlib = not args.opencv
        show_plot = not args.no_show
        
        # 验证输入文件
        is_valid, error_msg = validate_file_path(args.input, "图片")
        if not is_valid:
            print(f"[错误] {error_msg}")
            print("[提示] 使用 -i 参数进入交互模式")
            return 1
        
        # 保存配置
        if args.save_config:
            new_config = config.copy()
            new_config.update({
                "model_path": model_path,
                "min_confidence": args.confidence,
                "use_matplotlib": use_matplotlib,
                "show_plot": show_plot
            })
            if save_config(new_config):
                print("[信息] 配置已保存")
        
        # 运行图片处理
        result = process_image_core(
            input_path=args.input,
            output_path=args.output,
            model_path=model_path,
            min_confidence=args.confidence,
            use_matplotlib=use_matplotlib,
            show_plot=show_plot
        )
        
        if result is None or not result.get('success', False):
            print("[错误] 图片处理失败")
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