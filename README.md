<<<<<<< HEAD
我来为您更新 README 文档。基于提供的文档内容，主要更新包括：

1. 版本更新：新增 v1.1 版本说明，重点突出自动检测模型输入尺寸的功能
2. 新增处理模式：添加 process_camera.py 实时摄像头处理
3. 依赖更新：修正 Python 版本说明，明确 TensorFlow Lite Runtime 支持版本
4. 项目结构更新：增加新脚本
5. 使用示例扩充：补充摄像头实时处理示例

MoveNet 单人姿态估计项目

本项目是一个基于 TensorFlow Lite 和 MoveNet 模型实现的人体单人姿态估计工具集。它提供了完整的命令行和交互式界面，可以处理单张图片、视频文件和实时摄像头输入，并输出带有17个关键点标注的可视化结果。

项目特点

• 模型支持：支持 MoveNet Lightning (192x192) 和 Thunder (256x256) 模型

• 多种处理模式：

  • 单张图片处理 (process_image.py)

  • 视频文件处理 (process_video.py)

  • 实时摄像头处理 (process_camera.py)

• 输入尺寸自动检测：v1.1 版本起，自动从模型文件中检测输入尺寸，避免配置错误

• 完整可视化：提供两种可视化方案（OpenCV 和 Matplotlib）

• 智能优化：支持智能裁剪优化，提升视频处理效率

• 配置管理：通过 JSON 配置文件保存用户设置

• 错误处理：完善的错误处理和用户友好的提示信息

系统要求

• Python 3.8+ (提供的TensorFlow Lite Runtime 的 .whl 文件仅支持py3.10，请根据实际安装包选择)

• OpenCV

• TensorFlow Lite Runtime

• NumPy

• Matplotlib (用于高级可视化)

• 支持的模型文件：.tflite 格式

快速开始

1. 安装依赖

# 安装 TensorFlow Lite 运行时
# 注意：提供的 .whl 文件仅支持特定 Python 版本（如 Python 3.10）
pip install tflite_runtime-2.18.0-cp310-cp310-win_amd64.whl

# 安装其他依赖
pip install opencv-python numpy matplotlib


2. 获取模型文件（已经在models中）

从 TensorFlow Hub 下载 MoveNet 模型：
• https://tfhub.dev/google/movenet/singlepose/lightning/4

• https://tfhub.dev/google/movenet/singlepose/thunder/4

将下载的模型文件（.tflite 格式）放置在项目目录下，或通过配置指定路径。

3. 项目结构


├── process_image.py          # 单张图片处理脚本
├── process_video.py          # 视频处理脚本
├── process_camera.py         # 实时摄像头处理脚本
├── movenet_processor.py      # 核心处理器模块（修复版）
├── movenet_config.json       # 配置文件
├── input/                    # 输入文件目录
├── output/                   # 输出文件目录
├── output_videos/            # 视频输出目录
├── screenshots/              # 摄像头截图目录
├── backup/                   # 备份目录
└── .venv/                    # Python 虚拟环境


使用方法

处理单张图片

基本用法：
python process_image.py input.jpg


高级选项：
# 指定输出文件
python process_image.py input.jpg -o output.jpg

# 使用 Lightning 模型
python process_image.py input.jpg -m lightning

# 自定义置信度阈值
python process_image.py input.jpg -c 0.5

# 使用交互模式
python process_image.py -i


完整参数列表：

-i, --interactive    进入交互模式
-o, --output         输出文件路径
-m, --model          模型类型 [lightning, thunder, custom]
--model-path         自定义模型路径
-c, --confidence     最小置信度 (0.1-1.0)
--opencv             使用 OpenCV 可视化
--no-show            不显示图形窗口
--config             显示当前配置
--reset-config       重置为默认配置
--save-config        将当前参数保存为默认配置


处理视频文件

基本用法：
python process_video.py input.mp4


高级选项：
# 指定输出视频
python process_video.py input.mp4 -o output.mp4

# 启用智能裁剪（默认启用）
python process_video.py input.mp4 --no-crop

# 启用实时预览
python process_video.py input.mp4 --preview

# 自定义帧率
python process_video.py input.mp4 -f 30

# 使用交互模式
python process_video.py -i


完整参数列表：

-i, --interactive    进入交互模式
-o, --output         输出视频路径
-m, --model          模型类型 [lightning, thunder, custom]
--model-path         自定义模型路径
-c, --confidence     最小置信度 (0.1-1.0)
-f, --fps            输出视频帧率
--preview            启用实时预览
--no-crop            禁用智能裁剪
--config             显示当前配置
--reset-config       重置为默认配置
--save-config        将当前参数保存为默认配置


实时摄像头处理

基本用法：
python process_camera.py


高级选项：
# 指定摄像头索引
python process_camera.py -c 1

# 设置分辨率
python process_camera.py -r 640x480

# 指定模型类型
python process_camera.py -m thunder

# 使用交互模式
python process_camera.py -i


完整参数列表：

-c, --camera         摄像头索引（默认：0）
-r, --resolution     摄像头分辨率（格式：宽x高，默认：1280x720）
-m, --model          模型类型 [lightning, thunder, custom]
--model-path         自定义模型文件路径
--confidence         关键点最小置信度（默认：0.3）
--no-mirror          禁用镜像模式
--no-fps             不显示 FPS
--no-stats           不显示统计信息
-i, --interactive    进入交互模式
--config             显示当前配置


配置文件

项目使用 movenet_config.json 文件保存用户配置，包括：

• 模型路径

• 最小置信度阈值

• 最后使用的文件路径

• 输出目录设置

• 摄像头设置（索引、分辨率、镜像模式等）

• 智能裁剪选项（视频处理）

• 预览设置

注意：从 v1.0.1 版本起，input_size 配置项已废弃，系统会自动从模型文件中检测输入尺寸。

功能特性详解

1. 交互模式

• 逐步引导用户完成处理流程

• 自动保存常用路径

• 提供输入验证和错误恢复

• 支持配置保存

2. 智能裁剪优化（视频处理）

• 根据关键点位置动态调整处理区域

• 提升视频处理速度

• 保持高精度识别

• 可配置缩放比例

3. 实时预览

• 视频处理时显示进度

• 支持按键中断

• 显示帧率和进度信息

4. 摄像头控制

• 支持多摄像头选择

• 可调整分辨率

• 实时显示 FPS 和统计信息

• 支持截图保存

• 暂停/继续功能

5. 可视化选项

• OpenCV 模式：快速处理，适合视频和实时应用

• Matplotlib 模式：高质量输出，适合图片

• 可配置关键点颜色和标签

• 支持置信度分层的视觉反馈

API 接口

核心处理函数

# 处理单张图片
from process_image import process_image_core
result = process_image_core(
    input_path="input.jpg",
    output_path="output.jpg",
    model_path="./movenet_thunder.tflite",
    min_confidence=0.3
)

# 处理视频
from process_video import process_video_core
result = process_video_core(
    input_path="input.mp4",
    output_path="output.mp4",
    model_path="./movenet_thunder.tflite",
    use_smart_crop=True
)

# 实时摄像头处理
from process_camera import process_camera_core
result = process_camera_core(
    camera_index=0,
    resolution=(1280, 720),
    model_path="./movenet_thunder.tflite",
    min_confidence=0.3
)


核心处理器函数

import movenet_processor as mp

# 加载模型（自动检测输入尺寸）
interpreter, input_details, output_details, input_size = mp.load_tflite_model("model.tflite")

# 预处理帧
input_tensor, scale, offset = mp.preprocess_frame(frame, input_size=input_size)

# 运行推理
keypoints_with_scores = mp.run_inference(interpreter, input_details, output_details, input_tensor)

# 可视化（OpenCV）
result_image = mp.visualize_pose_on_frame(frame, keypoints_with_scores, scale, offset)

# 可视化（Matplotlib）
fig, ax = mp.visualize_pose_matplotlib(frame, keypoints_with_scores, scale, offset)


人体关键点定义

项目识别 17 个人体关键点：

序号 名称 序号 名称

0 鼻子 9 左手腕

1 左眼 10 右手腕

2 右眼 11 左髋

3 左耳 12 右髋

4 右耳 13 左膝

5 左肩 14 右膝

6 右肩 15 左踝

7 左肘 16 右踝

8 右肘

故障排除

常见问题

1. 模型加载失败
   • 检查模型文件路径

   • 确认 .tflite 文件完整

   • 验证 TensorFlow Lite 运行时版本

2. 视频处理缓慢
   • 启用智能裁剪（默认启用）

   • 降低输出分辨率

   • 使用 Lightning 模型

3. 关键点识别不准确
   • 调整置信度阈值（-c 参数）

   • 确保人物在画面中清晰可见

   • 使用 Thunder 模型获取更高精度

4. 摄像头无法打开
   • 检查摄像头索引是否正确

   • 确认摄像头未被其他程序占用

   • 尝试不同的分辨率设置

5. 内存不足
   • 处理高分辨率视频时降低帧率

   • 分批处理长视频

   • 关闭不必要的可视化选项

错误代码

• 退出代码 0：处理成功

• 退出代码 1：处理失败

• 退出代码 2：参数错误

• 用户中断：Ctrl+C

性能优化建议

1. 硬件加速
   • 在有 GPU 的系统上使用 OpenCL 加速

   • 调整 OpenCV 编译选项

2. 处理优化
   • 对于实时应用，使用 Lightning 模型

   • 批量处理图片时使用脚本模式

   • 合理设置置信度阈值平衡速度与精度

3. 存储优化
   • 使用压缩的视频编码

   • 批量处理时重用模型实例

   • 定期清理临时文件

环境变量


MOVENET_MODEL          默认模型文件路径
MOVENET_LIGHTNING_MODEL Lightning 模型路径
MOVENET_THUNDER_MODEL   Thunder 模型路径


更新日志

v1.0.1（修复版）

• 自动输入尺寸检测：从模型文件中自动检测输入尺寸，无需手动配置

• 新增实时摄像头处理：添加 process_camera.py 脚本

• 修复预处理逻辑：改进 run_inference 函数，支持多种输入数据类型

• 增强错误处理：改进文件路径验证和模型加载错误处理

• 优化配置文件：移除硬编码的 input_size 配置项

v1.0.0（初始版本）

• 支持单张图片处理

• 支持视频处理

• 交互式命令行界面

• 配置文件管理

• 完整的错误处理

许可证

本项目代码基于 MIT 许可证开源。使用 MoveNet 模型时请遵守 TensorFlow 的使用条款和相关法律法规。

注意事项

• 本项目仅用于教育和研究目的

• 实时摄像头处理需要摄像头硬件支持

• 处理性能受硬件配置和模型选择影响

• 建议在实际使用前进行充分的测试和验证

=======
我来为您更新 README 文档。基于提供的文档内容，主要更新包括：

1. 版本更新：新增 v1.1 版本说明，重点突出自动检测模型输入尺寸的功能
2. 新增处理模式：添加 process_camera.py 实时摄像头处理
3. 依赖更新：修正 Python 版本说明，明确 TensorFlow Lite Runtime 支持版本
4. 项目结构更新：增加新脚本
5. 使用示例扩充：补充摄像头实时处理示例

MoveNet 单人姿态估计项目

本项目是一个基于 TensorFlow Lite 和 MoveNet 模型实现的人体单人姿态估计工具集。它提供了完整的命令行和交互式界面，可以处理单张图片、视频文件和实时摄像头输入，并输出带有17个关键点标注的可视化结果。

项目特点

• 模型支持：支持 MoveNet Lightning (192x192) 和 Thunder (256x256) 模型

• 多种处理模式：

  • 单张图片处理 (process_image.py)

  • 视频文件处理 (process_video.py)

  • 实时摄像头处理 (process_camera.py)

• 输入尺寸自动检测：v1.1 版本起，自动从模型文件中检测输入尺寸，避免配置错误

• 完整可视化：提供两种可视化方案（OpenCV 和 Matplotlib）

• 智能优化：支持智能裁剪优化，提升视频处理效率

• 配置管理：通过 JSON 配置文件保存用户设置

• 错误处理：完善的错误处理和用户友好的提示信息

系统要求

• Python 3.8+ (提供的TensorFlow Lite Runtime 的 .whl 文件仅支持py3.10，请根据实际安装包选择)

• OpenCV

• TensorFlow Lite Runtime

• NumPy

• Matplotlib (用于高级可视化)

• 支持的模型文件：.tflite 格式

快速开始

1. 安装依赖

# 安装 TensorFlow Lite 运行时
# 注意：提供的 .whl 文件仅支持特定 Python 版本（如 Python 3.10）
pip install tflite_runtime-2.18.0-cp310-cp310-win_amd64.whl

# 安装其他依赖
pip install opencv-python numpy matplotlib


2. 获取模型文件（已经在models中）

从 TensorFlow Hub 下载 MoveNet 模型：
• https://tfhub.dev/google/movenet/singlepose/lightning/4

• https://tfhub.dev/google/movenet/singlepose/thunder/4

将下载的模型文件（.tflite 格式）放置在项目目录下，或通过配置指定路径。

3. 项目结构


├── process_image.py          # 单张图片处理脚本
├── process_video.py          # 视频处理脚本
├── process_camera.py         # 实时摄像头处理脚本
├── movenet_processor.py      # 核心处理器模块（修复版）
├── movenet_config.json       # 配置文件
├── input/                    # 输入文件目录
├── output/                   # 输出文件目录
├── output_videos/            # 视频输出目录
├── screenshots/              # 摄像头截图目录
├── backup/                   # 备份目录
└── .venv/                    # Python 虚拟环境


使用方法

处理单张图片

基本用法：
python process_image.py input.jpg


高级选项：
# 指定输出文件
python process_image.py input.jpg -o output.jpg

# 使用 Lightning 模型
python process_image.py input.jpg -m lightning

# 自定义置信度阈值
python process_image.py input.jpg -c 0.5

# 使用交互模式
python process_image.py -i


完整参数列表：

-i, --interactive    进入交互模式
-o, --output         输出文件路径
-m, --model          模型类型 [lightning, thunder, custom]
--model-path         自定义模型路径
-c, --confidence     最小置信度 (0.1-1.0)
--opencv             使用 OpenCV 可视化
--no-show            不显示图形窗口
--config             显示当前配置
--reset-config       重置为默认配置
--save-config        将当前参数保存为默认配置


处理视频文件

基本用法：
python process_video.py input.mp4


高级选项：
# 指定输出视频
python process_video.py input.mp4 -o output.mp4

# 启用智能裁剪（默认启用）
python process_video.py input.mp4 --no-crop

# 启用实时预览
python process_video.py input.mp4 --preview

# 自定义帧率
python process_video.py input.mp4 -f 30

# 使用交互模式
python process_video.py -i


完整参数列表：

-i, --interactive    进入交互模式
-o, --output         输出视频路径
-m, --model          模型类型 [lightning, thunder, custom]
--model-path         自定义模型路径
-c, --confidence     最小置信度 (0.1-1.0)
-f, --fps            输出视频帧率
--preview            启用实时预览
--no-crop            禁用智能裁剪
--config             显示当前配置
--reset-config       重置为默认配置
--save-config        将当前参数保存为默认配置


实时摄像头处理

基本用法：
python process_camera.py


高级选项：
# 指定摄像头索引
python process_camera.py -c 1

# 设置分辨率
python process_camera.py -r 640x480

# 指定模型类型
python process_camera.py -m thunder

# 使用交互模式
python process_camera.py -i


完整参数列表：

-c, --camera         摄像头索引（默认：0）
-r, --resolution     摄像头分辨率（格式：宽x高，默认：1280x720）
-m, --model          模型类型 [lightning, thunder, custom]
--model-path         自定义模型文件路径
--confidence         关键点最小置信度（默认：0.3）
--no-mirror          禁用镜像模式
--no-fps             不显示 FPS
--no-stats           不显示统计信息
-i, --interactive    进入交互模式
--config             显示当前配置


配置文件

项目使用 movenet_config.json 文件保存用户配置，包括：

• 模型路径

• 最小置信度阈值

• 最后使用的文件路径

• 输出目录设置

• 摄像头设置（索引、分辨率、镜像模式等）

• 智能裁剪选项（视频处理）

• 预览设置

注意：从 v1.0.1 版本起，input_size 配置项已废弃，系统会自动从模型文件中检测输入尺寸。

功能特性详解

1. 交互模式

• 逐步引导用户完成处理流程

• 自动保存常用路径

• 提供输入验证和错误恢复

• 支持配置保存

2. 智能裁剪优化（视频处理）

• 根据关键点位置动态调整处理区域

• 提升视频处理速度

• 保持高精度识别

• 可配置缩放比例

3. 实时预览

• 视频处理时显示进度

• 支持按键中断

• 显示帧率和进度信息

4. 摄像头控制

• 支持多摄像头选择

• 可调整分辨率

• 实时显示 FPS 和统计信息

• 支持截图保存

• 暂停/继续功能

5. 可视化选项

• OpenCV 模式：快速处理，适合视频和实时应用

• Matplotlib 模式：高质量输出，适合图片

• 可配置关键点颜色和标签

• 支持置信度分层的视觉反馈

API 接口

核心处理函数

# 处理单张图片
from process_image import process_image_core
result = process_image_core(
    input_path="input.jpg",
    output_path="output.jpg",
    model_path="./movenet_thunder.tflite",
    min_confidence=0.3
)

# 处理视频
from process_video import process_video_core
result = process_video_core(
    input_path="input.mp4",
    output_path="output.mp4",
    model_path="./movenet_thunder.tflite",
    use_smart_crop=True
)

# 实时摄像头处理
from process_camera import process_camera_core
result = process_camera_core(
    camera_index=0,
    resolution=(1280, 720),
    model_path="./movenet_thunder.tflite",
    min_confidence=0.3
)


核心处理器函数

import movenet_processor as mp

# 加载模型（自动检测输入尺寸）
interpreter, input_details, output_details, input_size = mp.load_tflite_model("model.tflite")

# 预处理帧
input_tensor, scale, offset = mp.preprocess_frame(frame, input_size=input_size)

# 运行推理
keypoints_with_scores = mp.run_inference(interpreter, input_details, output_details, input_tensor)

# 可视化（OpenCV）
result_image = mp.visualize_pose_on_frame(frame, keypoints_with_scores, scale, offset)

# 可视化（Matplotlib）
fig, ax = mp.visualize_pose_matplotlib(frame, keypoints_with_scores, scale, offset)


人体关键点定义

项目识别 17 个人体关键点：

序号 名称 序号 名称

0 鼻子 9 左手腕

1 左眼 10 右手腕

2 右眼 11 左髋

3 左耳 12 右髋

4 右耳 13 左膝

5 左肩 14 右膝

6 右肩 15 左踝

7 左肘 16 右踝

8 右肘

故障排除

常见问题

1. 模型加载失败
   • 检查模型文件路径

   • 确认 .tflite 文件完整

   • 验证 TensorFlow Lite 运行时版本

2. 视频处理缓慢
   • 启用智能裁剪（默认启用）

   • 降低输出分辨率

   • 使用 Lightning 模型

3. 关键点识别不准确
   • 调整置信度阈值（-c 参数）

   • 确保人物在画面中清晰可见

   • 使用 Thunder 模型获取更高精度

4. 摄像头无法打开
   • 检查摄像头索引是否正确

   • 确认摄像头未被其他程序占用

   • 尝试不同的分辨率设置

5. 内存不足
   • 处理高分辨率视频时降低帧率

   • 分批处理长视频

   • 关闭不必要的可视化选项

错误代码

• 退出代码 0：处理成功

• 退出代码 1：处理失败

• 退出代码 2：参数错误

• 用户中断：Ctrl+C

性能优化建议

1. 硬件加速
   • 在有 GPU 的系统上使用 OpenCL 加速

   • 调整 OpenCV 编译选项

2. 处理优化
   • 对于实时应用，使用 Lightning 模型

   • 批量处理图片时使用脚本模式

   • 合理设置置信度阈值平衡速度与精度

3. 存储优化
   • 使用压缩的视频编码

   • 批量处理时重用模型实例

   • 定期清理临时文件

环境变量


MOVENET_MODEL          默认模型文件路径
MOVENET_LIGHTNING_MODEL Lightning 模型路径
MOVENET_THUNDER_MODEL   Thunder 模型路径


更新日志

v1.0.1（修复版）

• 自动输入尺寸检测：从模型文件中自动检测输入尺寸，无需手动配置

• 新增实时摄像头处理：添加 process_camera.py 脚本

• 修复预处理逻辑：改进 run_inference 函数，支持多种输入数据类型

• 增强错误处理：改进文件路径验证和模型加载错误处理

• 优化配置文件：移除硬编码的 input_size 配置项

v1.0.0（初始版本）

• 支持单张图片处理

• 支持视频处理

• 交互式命令行界面

• 配置文件管理

• 完整的错误处理

许可证

本项目代码基于 MIT 许可证开源。使用 MoveNet 模型时请遵守 TensorFlow 的使用条款和相关法律法规。

注意事项

• 本项目仅用于教育和研究目的

• 实时摄像头处理需要摄像头硬件支持

• 处理性能受硬件配置和模型选择影响

• 建议在实际使用前进行充分的测试和验证

>>>>>>> c437111 (上传)
如有问题或建议，请查阅代码注释或提交 Issue。