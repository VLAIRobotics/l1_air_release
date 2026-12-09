# L1 SDK

L1 的 ROS 2 单臂和双臂控制共用一个启动入口。单臂显示所选侧的 XArm V10 手臂和夹爪，双臂显示 L1 整机。底盘、车轮和升降在该控制入口中固定显示。

## 首次安装

先准备 Ubuntu 22.04、ROS 2 Humble，以及系统安装的 colcon、CMake 和 rosdep。若这台电脑尚未初始化 rosdep，先运行 `sudo rosdep init`，再以当前用户运行 `rosdep update`。

从 SDK 根目录在新终端执行：

```bash
PATH="/usr/bin:/bin:$PATH" bash scripts/install_yaml_cpp_08.sh &&
source /opt/ros/humble/setup.bash &&
cd publish/modules &&
rosdep install --from-paths src --ignore-src -r -y --rosdistro humble
```

依赖安装成功后，回到 SDK 根目录，按 [ROS 2 使用说明](docs/用户使用文档/02_xarm_ros2使用文档.md) 中的「首次编译」编译一次。假硬件和真机共用编译产物。启动时用 `hardware:=fake` 进行离线验证，或用 `hardware:=real` 连接真机。真机按实际接线填写 CAN 口。

UI 可使用系统 Python 或与 ROS 2 Humble 兼容的 Python 环境，环境名不作要求。Python 依赖装到实际运行对应程序的解释器里。

同一次运行的启动、控制和检查终端使用同一 ROS 域。未设置 `ROS_DOMAIN_ID` 时使用默认域 0。L1 双臂 J4 的位置范围为 `[-0.13962634, 2.44]` rad，下限为 −8°。

## 使用说明

- [ROS 2 控制与 L1 整机展示](docs/用户使用文档/02_xarm_ros2使用文档.md)
- [CAN SDK 与适配器配置](docs/用户使用文档/01_xarm_can_SDK使用文档.md)
- [Web UI](docs/用户使用文档/06_xarm_ui使用文档.md)
- [客户文档目录](docs/用户使用文档/)
