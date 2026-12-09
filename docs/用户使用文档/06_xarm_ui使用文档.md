# L1 UI 使用文档

> 版本范围：Air 提供基础 CAN/遥操/监控 UI；多相机管理、相机预览操作和机械臂数据采集仅 Pro/Max。
> 预览重连按钮按实际模块能力显示，Air 不新增相机功能。

## 1. 简介

`xarm_ui` 是基于 Flask + Vue.js 的 XArm 机械臂 Web 控制面板，提供 CAN 接口管理、遥操作控制、相机管理、数据采集等功能，可在浏览器中统一操作和监控机械臂系统。

## 2. 目录约定与文件清单

本说明中的项目路径均相对于 **SDK 根目录**，即包含 `publish/` 和 `docs/` 的目录。
执行标注“从 SDK 根目录执行”的命令前，请在解压后的 SDK 根目录打开终端。

```text
publish/modules/src/xarm_ui/
├── app.py              # Web 后端
├── start_ui.sh         # 启动脚本
├── requirements.txt    # Python 依赖
├── static/             # 静态资源
└── templates/
    └── index-v1.html   # 前端页面
```

## 3. 环境要求

- Python 3.10+
- ROS2 Humble
- `can-utils`（`cansend`、`ip` 命令）
- Intel RealSense SDK（可选，用于相机功能）

## 4. 快速开始

### 4.1 首次编译与加载运行环境

在未加载旧 SDK 安装环境的新终端，从 **SDK 根目录**执行。构建命令使用系统工具，UI 运行时再按后文准备 Python 3.10 环境。

```bash
# 首次部署：安装遥操作预编译库所需的 yaml-cpp 0.8
PATH="/usr/bin:/bin:$PATH" bash ./scripts/install_yaml_cpp_08.sh &&
source /opt/ros/humble/setup.bash &&
cd ./publish/modules &&
export XARM_SDK_ROOT="$(realpath ../xarm_can/package)" &&
rosdep install --from-paths src --ignore-src -r -y --rosdistro humble &&
PATH="/usr/bin:/bin:$PATH" PYTHONNOUSERSITE=1 /usr/bin/colcon build --cmake-clean-cache \
  --cmake-args -DPython3_EXECUTABLE=/usr/bin/python3 \
               -DXARM_SDK_ROOT="$XARM_SDK_ROOT" -DBUILD_TESTING=OFF &&
source ./install/setup.bash &&
cd ../..
```

命令按顺序执行，依赖安装或编译失败时会停在对应步骤。
编译目录必须是 `publish/modules`，构建范围包含其中可发现的全部包，
包括交付版本中存在的 `multi_realsense`。UI 等 Python 脚本无需编译；CAN SDK 使用交付包中的动态库。
编译完成时应无 `Failed` 或 `Aborted` 包；若失败，先解决构建错误，再继续。

`/opt/ros/humble/setup.bash` 是 ROS2 Humble 的标准安装位置；若采用其他安装位置，
请加载对应的环境脚本。不要将其他电脑的 build/install 目录当作已完成当前机器的安装。

遥操作预编译库依赖 `libyaml-cpp.so.0.8`，Ubuntu 22.04 的默认系统包不能代替此版本。
上述安装脚本从官方 0.8.0 固定提交构建共享库，安装到系统标准目录 `/usr/local`，
需要网络、git、cmake、C++ 编译器及安装权限；已安装时跳过。系统 0.7 库可以保留，不能将其软链接伪装成 0.8。

#### 已完成编译：每次新开终端加载环境

无需每次启动 UI 都重新编译。在 **SDK 根目录**执行：

```bash
source /opt/ros/humble/setup.bash
source ./publish/modules/install/setup.bash
```

加载环境、检查依赖和启动 UI 应在同一个终端完成。

#### Pro/Max：使用相机前确认 ROS2 包可用

Air 跳过本项，直接继续安装 UI 依赖。

```bash
ros2 pkg prefix multi_realsense
ros2 run multi_realsense check_cameras.py
```

第一条应输出当前 SDK 中相机包的安装目录，第二条应列出实际连接的设备。
Python 依赖导入成功不代表相机 ROS2 包已安装。
若提示 `Package not found`，请确认整体编译成功且已加载环境。
从 SDK 根目录检查 `./publish/modules/src/multi_realsense/package.xml` 是否存在；
若不存在，当前交付版本不包含该模块，需要使用包含相机管理模块的交付版本。

### 4.2 安装并检查 UI 依赖

UI 可使用系统 Python 或与 ROS2 Humble 兼容的 Conda 环境。先用 `command -v python3` 确认实际解释器，再用同一解释器安装依赖和启动 UI。若录制器通过 `XARM_COLLECTOR_PYTHON` 指定了其他解释器，LeRobot 就装在录制器使用的环境里。

从 **SDK 根目录**执行：

```bash
python3 -m pip install -r ./publish/modules/src/xarm_ui/requirements.txt
python3 -c 'import flask, flask_socketio; print("UI 依赖正常")'
```

需要相机预览时，再检查图像处理依赖：

```bash
python3 -c 'import rclpy, sensor_msgs, numpy, cv2; print("相机预览依赖正常")'
```

ROS 图像依赖不包含在 UI 的 requirements.txt 中。若导入失败，请确认已安装相应
ROS2 图像组件、OpenCV，并使用与 ROS2 Humble 兼容的 Python 环境。

### 4.3 启动 UI

从 **SDK 根目录**执行：

```bash
cd ./publish/modules/src/xarm_ui
bash start_ui.sh
```

在运行 UI 的电脑浏览器打开 [http://localhost:5000](http://localhost:5000)。
从其他电脑访问时，使用 `http://运行UI的电脑IP:5000`。
保持启动终端运行，按 `Ctrl+C` 关闭 UI。

脚本会依次检查 Python、安装 Web 依赖、检查 ROS2 环境和监听端口。
出现“端口已占用”时，不要重复启动或直接杀进程。先查看：

```bash
ss -ltnp 'sport = :5000'
```

若是已启动的 UI，可以直接访问；也可以使用其他空闲端口：

```bash
XARM_UI_PORT=5001 bash start_ui.sh
```

此时打开 [http://localhost:5001](http://localhost:5001)。脚本检测与后端监听使用同一端口。

访问 UI 时请保留地址中的 `http://`。若浏览器自动升级为 HTTPS，请允许该地址使用 HTTP 后重试。

### 4.4 按需配置 CAN

仅查看相机画面时，可直接进入第 5.3 节，无需配置 CAN 或启动遥操作。
使用机械臂前，在 UI 点击“配置 CAN 接口”；也可从 **SDK 根目录**执行：

```bash
sudo bash ./publish/xarm_can/package/libexec/setup_can_interfaces.sh
```

该操作需要访问 CAN 硬件及相应权限。

## 5. 功能说明

### 5.1 CAN 接口管理

- **配置 CAN 接口**：以 CAN-FD 模式初始化 can0–can3（bitrate 1 Mbps，dbitrate 5 Mbps）
- **检查接口状态**：查看各接口 UP/DOWN 状态

### 5.2 遥操作控制

- 选择右臂、左臂或双臂。双臂模式分别填写左右主臂、从臂 CAN，共4个不同接口；单臂模式填写该侧主从两个不同接口。
- 按实际接线选择 CAN，不同运行臂不能共用接口。默认右侧为主 can0 / 从 can1，左侧为主 can2 / 从 can3，仅作为填写示例。
- 勾选“启用 ROS2 节点”可发布主从关节话题，供 ROS 监控与数据采集使用。
- 右上角模型显示收到的 ROS 关节反馈，可旋转和缩放查看。使用主从遥操时勾选“启用 ROS2 节点”；左右臂分别显示反馈状态。没有反馈时不代表设备当前姿态，模型面板仅用于显示，不发送控制指令。
- 点击启动后，分别查看左右运行状态及日志。双臂模式下已有一侧按相同配置运行时，仅启动另一侧；修改已运行侧的配置前须先停止该侧。
- 选择左臂或右臂后点击停止，只停止所选侧；选择双臂则停止两侧。此 UI 不接管其他终端或其他服务启动的遥操作进程。
- **零点设置**：对指定 CAN 接口上的电机（ID 001–008）发送零点校准指令，按设备校准流程操作。

### 5.3 相机配置与实时预览

#### 5.3.1 连接相机并检查环境

将 Intel RealSense 相机接到运行 UI 的电脑。
在已按第 4.1 节加载环境的终端执行：

```bash
ros2 pkg prefix multi_realsense
ls /dev/video*
```

第一条应返回相机模块安装路径。第二条用于初步检查视频设备是否可见；
若没有设备，先检查 USB 接线、设备权限和相机驱动，再使用页面的“检查相机”确认识别结果。
相机管理模块属于 Pro / Max 功能；未包含模块的版本无法通过 UI 启动相机。

若命令行能识别设备，但网页检查失败，请在**启动 UI 的同一个终端**中依次运行：

```bash
command -v rs-enumerate-devices
rs-enumerate-devices
ros2 run multi_realsense check_cameras.py
```

网页检查调用的是 `ros2 run multi_realsense check_cameras.py`，该脚本通过
`rs-enumerate-devices` 枚举设备。Python 依赖导入成功并不代表枚举工具、ROS 包和设备权限正常。
若其他终端可以检测，请对比两个终端加载的 Python、ROS2 和工作区环境。
相机话题仅有订阅者、`Publisher count: 0` 时，说明仍无相机发布图像，不能视为检测成功。

#### 5.3.2 在页面启动相机

1. 打开 UI，进入“数据采集”页面，找到“相机配置”。
2. 点击“检查相机”，等待日志显示检测到的型号和序列号。
3. 按实际安装位置选择序列号：胸部相机选择 D435，左手腕、右手腕选择 D405。
   只有一个腕部相机时，只选择对应一侧，其他位置留空或选“不使用”；同一台相机不要重复分配。
4. 点击“启动相机”，等待驱动初始化，查看系统日志中是否出现设备或启动错误。
5. 查看同一页面的“相机预览”区域。相机启动后会自动连接对应画面。

**仅预览不需要点击开始录制，也不需要启动遥操作。** 当前预览显示 RGB 彩色图像，不显示深度图。

序列号可填写数字，或带一个前导 `_`；程序会统一处理。若日志显示
`device name containing d435 is NOT found`，还需确认该序列号确实属于 D435：
D405 应放在腕部位置，不能仅通过添加下划线解决型号不匹配。
单相机测试默认不限型号，可用 `single_camera.launch.py` 单独验证设备。
修改相机启动源码后，从 SDK 根目录重新构建相机包并重启 UI：

```bash
cd ./publish/modules
colcon build --packages-select multi_realsense --cmake-args -DBUILD_TESTING=OFF
source ./install/setup.bash
cd ../..
```

#### 5.3.3 重新连接和关闭画面

- 刷新网页、关闭画面后，点击“开始 / 重连预览”重新连接。
- 若相机已由其他终端启动，无需重复启动驱动，直接点击“开始 / 重连预览”。
  页面已选择序列号时仅连接所选位置；未选择时尝试连接三个默认位置。
- 点击“关闭画面”只关闭当前浏览器的显示，不停止相机驱动或服务器订阅。
- 需要停止相机时，点击“停止相机”。退出 UI 前，先停止录制（如果已开始），再停止相机，最后在启动终端按 `Ctrl+C`。

预览使用以下默认图像话题。由其他终端启动的相机，也需要匹配这些名称：

| 预览位置 | ROS2 彩色图像话题 |
|---|---|
| 胸部 | `/cam_chest/cam_chest/color/image_raw` |
| 左腕 | `/cam_wrist_left/cam_wrist_left/color/image_raw` |
| 右腕 | `/cam_wrist_right/cam_wrist_right/color/image_raw` |

自定义节点名或话题时，应将 `app.py` 中的 `CAMERA_PREVIEW_TOPICS` 改成实际话题，再重启 UI。

#### 5.3.4 没有画面时依次检查

1. **依赖是否可用**：在启动 UI 的同一个终端重新执行第 4.2 节的 Python 导入检查。
   若提示缺少 `rclpy`、`numpy` 或 `cv2`，确认已加载 ROS2、工作区和 UI Python 环境。
2. **相机是否被识别**：点击“检查相机”，确认实际相机序列号存在，且已分配到正确位置。
3. **图像是否持续发布**：在另一个已加载 ROS2 和工作区环境的终端执行，以下以左腕为例：

   ```bash
   ros2 topic list -t
   ros2 topic info -v /cam_wrist_left/cam_wrist_left/color/image_raw
   ros2 topic hz /cam_wrist_left/cam_wrist_left/color/image_raw
   ```

   `Publisher count: 0` 表示当前没有图像发布者；即使相机进程仍在，也应检查驱动日志、USB 连接和相机启动结果。
   `hz` 应持续输出帧率，检查完按 `Ctrl+C`。胸部、右腕请换成上表中的对应话题。
4. **网页是否订阅并收到图像**：先点击“开始 / 重连预览”，再执行：

   ```bash
   curl 'http://localhost:5000/api/camera/preview/status?camera_name=cam_wrist_left'
   ```

   若 UI 使用 5001，请相应修改命令端口。
   `subscribed=true` 只表示已建立订阅；`available=true` 表示曾收到且成功编码过图像，不能单独证明当前仍在更新。
   页面“预览中”也不能代替实时帧率检查。画面停住时，应结合 `ros2 topic hz` 和日志判断。

### 5.4 数据采集

- 配置数据集名称、任务描述、采集帧率等参数
- 机械臂可选择左臂、右臂或双臂；双臂将左右臂状态和动作记录到同一数据集，各为16维（左8维、右8维）。使用 ROS2 主从遥操采集双臂时，需同时开启左右两路 ROS2 话题发布。
- 启动 / 停止录制
- 支持 episode 控制（保存 / 重录）
- 使用对应产品采集模块要求的 LeRobot 版本；以该模块依赖与已验证环境为准

> 注意：数据采集功能依赖 `publish/lerobot_collector` 模块，该模块属于 pro/max 产品层级功能，air 基础版若未包含该模块，对应入口在 Web UI 中将不可用。

### 5.5 ROS 系统监控

- 刷新查看当前活跃的 ROS2 话题和节点

### 5.6 系统日志

实时显示各模块日志，颜色区分：
- 蓝色：标准输出
- 黄色：警告
- 红色：错误
- 紫色：状态信息

## 6. API 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/system/info` | 系统信息 |
| GET | `/api/process/status` | 运行中的进程列表 |
| POST | `/api/teleop/start` | 启动遥操作 |
| POST | `/api/teleop/stop` | 停止遥操作 |
| GET | `/api/can/status` | CAN 接口状态 |
| POST | `/api/can/setup` | 配置 CAN 接口 |
| POST | `/api/can/setzero` | 设置电机零点 |
| GET | `/api/camera/check` | 检测相机 |
| POST | `/api/camera/launch` | 启动相机节点 |
| POST | `/api/camera/stop` | 停止相机节点 |
| POST | `/api/camera/preview/start` | 建立预览订阅 |
| GET | `/api/camera/preview/status` | 查询预览订阅与收帧状态 |
| GET | `/api/camera/preview/stream` | 获取 MJPEG 彩色预览流 |
| POST | `/api/record/start` | 开始录制 |
| POST | `/api/record/stop` | 停止录制 |
| POST | `/api/record/control` | 控制 episode |
| GET | `/api/ros/topics` | ROS2 话题列表 |
| GET | `/api/ros/nodes` | ROS2 节点列表 |

## 7. 注意事项

### 7.1 端口占用

默认监听端口为 5000。使用 `XARM_UI_PORT=5001 bash start_ui.sh` 更换端口；不会自动终止已有进程。

### 7.2 路径解析

`app.py` 中的工作空间路径（`PROJECT_ROOT`）按 `src/xarm_ui` 相对当前文件的上两级目录自动推导，对应 `publish/modules/`，无需手动修改。


### 7.3 执行命令时的当前目录

第 4.1、4.2 节及 CAN 配置命令从 SDK 根目录执行。
第 4.3 节执行 `cd ./publish/modules/src/xarm_ui` 后，当前目录变为 UI 目录；
此后可直接执行 `bash start_ui.sh` 或 `XARM_UI_PORT=5001 bash start_ui.sh`。
需再次执行 SDK 根目录命令时，请在 SDK 根目录另开终端，避免在 UI 目录重复拼接路径。

### 7.4 在 NVIDIA Jetson Orin 上使用 GPU 渲染

如果机器人模型拖动卡顿，或打开 UI 后 Firefox 的菜单和窗口也变慢，先在浏览器地址栏打开 `about:support`，查看 **Graphics（图形）**。如果 **Compositing** 显示 `WebRender (Software)`，且 **WebGL 2 Driver Renderer** 显示 `llvmpipe`，说明界面合成和 3D 模型都在使用 CPU 软件渲染。

在 Orin 的图形桌面打开终端，执行 `glxinfo -B`（缺少该命令时可用 `sudo apt install mesa-utils` 安装）。如果 **OpenGL renderer string** 显示 `NVIDIA Tegra Orin`，说明系统 OpenGL 能使用 GPU，可以安装 [Mozilla 官方 Linux ARM64 独立版](https://support.mozilla.org/en-US/kb/install-firefox-linux)，用它打开机器人 UI。请在用户可写目录下的桌面终端执行以下首次安装命令。独立版会使用单独的浏览器配置。

```bash
(
  set -e
  browser_dir=./firefox-orin
  mkdir "$browser_dir"
  curl -fL --retry 3 \
    'https://download.mozilla.org/?product=firefox-latest-ssl&os=linux64-aarch64&lang=en-US' \
    -o "$browser_dir/firefox.tar.xz"
  tar -xJf "$browser_dir/firefox.tar.xz" -C "$browser_dir"
  mkdir "$browser_dir/profile"
  env -u LD_LIBRARY_PATH -u LD_PRELOAD "$browser_dir/firefox/firefox" \
    --no-remote --new-instance --profile "$browser_dir/profile" about:support
)
```

在新窗口确认 **Application Binary** 路径包含 `firefox-orin`，再查看图形信息。**Compositing** 显示 `WebRender`（无 `Software`），且 **WebGL 2 Driver Renderer** 显示 NVIDIA 时，说明浏览器已使用硬件合成和 NVIDIA 的 WebGL 渲染。确认后在同一窗口打开机器人 UI。若仍显示 `llvmpipe`，说明 WebGL 仍在使用软件渲染，应继续检查浏览器与 Jetson 图形驱动的接入。

以后从同一目录启动已安装的浏览器，无需重新下载。将示例地址替换成实际的 UI 地址。

```bash
env -u LD_LIBRARY_PATH -u LD_PRELOAD ./firefox-orin/firefox/firefox \
  --no-remote --new-instance --profile ./firefox-orin/profile http://localhost:5000
```
