# ROS 2 统一启动与可视化控制

L1 基于原 XArm 双臂控制加入 `l1_description` 整机模型，双臂复用原 CAN 驱动和控制方式；底盘、车轮和升降当前仅固定显示，不接运动控制。

以下命令从 SDK 根目录开始。ROS 控制和主从遥操会访问硬件，不要让它们同时控制同一条机械臂。

## 首次编译

先按 [SDK 安装说明](../../README.md) 准备 ROS 2 Humble、rosdep 依赖和 yaml-cpp 0.8。新电脑如果提示 rosdep 尚未初始化，先执行 `sudo rosdep init`，再用当前用户执行 `rosdep update`，然后继续安装依赖。

在 SDK 根目录执行一次编译。以下包同时支持单臂 XArm 模型和双臂 L1 整机模型。假硬件和真机共用编译产物，启动时通过 `hardware` 选择。

```bash
source /opt/ros/humble/setup.bash
cd publish/modules
export XARM_SDK_ROOT="$(realpath ../xarm_can/package)"
PATH="/usr/bin:/bin:$PATH" PYTHONNOUSERSITE=1 /usr/bin/colcon build --cmake-clean-cache --packages-select xarm_hardware xarm_bringup xarm_description l1_description l1_bimanual_moveit_config \
  --cmake-args -DPython3_EXECUTABLE=/usr/bin/python3 \
               -DXARM_SDK_ROOT="$XARM_SDK_ROOT" -DBUILD_TESTING=OFF
```

请在未加载旧 SDK 安装环境的新终端编译。即使已激活 Conda，命令也优先使用系统 CMake 和 Python，并清理之前缓存的解释器路径。若系统 Python 缺少 `catkin_pkg`，用 `sudo apt install python3-catkin-pkg` 安装。

编译成功后执行 `source install/setup.bash`。如需连接真机，按 [CAN SDK 使用说明](01_xarm_can_SDK使用文档.md) 配置适配器。

## 一个启动入口

编译后，从 `publish/modules` 执行：

```bash
bash src/xarm_ros2/start_xarm_ros2.sh --help
```

| 参数 | 可选值与说明 |
|---|---|
| `mode` | `single` 单臂；`bimanual` 双臂，默认 bimanual |
| `model` | 双臂为 `l1` 整机，单臂为 `xarm` 模型，可省略 |
| `scene` | `control` 基础控制；`moveit` 规划与 RViz，默认 control |
| `hardware` | `fake` 假硬件；`real` 真机，**默认 real，操作时请始终显式填写** |
| `controller` | `trajectory` 时间轨迹；`position` 直接位置，默认 trajectory |
| `rviz` | 基础控制是否显示 RViz，默认 false；MoveIt 自动开启 RViz |
| `right_can_interface` / `left_can_interface` | 双臂真机必须显式填写，且不能相同 |
| `--dry-run` | 只打印底层启动命令，不加载 ROS 或连接硬件 |

MoveIt 当前要求 `mode:=bimanual model:=l1 controller:=trajectory`，不能组合 `controller:=position`。单臂基础控制与 X1 使用相同参数，单臂必须填写 `can_interface` 和 `single_side:=left|right`。未知参数直接报错；避免重复指定同一参数。

每次另开启动、命令或检查终端，均从 SDK 根目录执行以下准备，再执行本节后续命令：

```bash
source /opt/ros/humble/setup.bash
cd publish/modules
source install/setup.bash
```

以下示例使用默认 ROS 域。若现场已设置 `ROS_DOMAIN_ID`，启动、控制和检查终端都使用同一值。

### 双臂假硬件＋MoveIt

```bash
bash src/xarm_ros2/start_xarm_ros2.sh \
  mode:=bimanual model:=l1 scene:=moveit hardware:=fake controller:=trajectory
```

RViz 中打开 MotionPlanning，Planning Group 选择 `left_arm` 或 `right_arm`，开始状态选当前状态，拖动末端标记设置目标，先点击 Plan 检查轨迹，再点击 Execute。当前分别定义左右臂规划组，没有双臂联合规划组。假硬件使用 GenericSystem，用于软件接口验证，不是物理动力学仿真，也不代表真机验收。拖动标记只改变目标；Plan 只规划，Execute 才发轨迹执行。执行后应看到当前机器人模型及 `/joint_states` 跟随目标。

### 双臂真机＋MoveIt

先配置好 CAN。以下示例仅适用于右受控臂接 can1、左受控臂接 can0；按实际接线修改。

```bash
bash src/xarm_ros2/start_xarm_ros2.sh \
  mode:=bimanual model:=l1 scene:=moveit hardware:=real controller:=trajectory \
  right_can_interface:=can1 left_can_interface:=can0
```

此入口已启动硬件、控制器、MoveIt 和 RViz，不要再重复启动 bringup。启动会接管硬件，确认工作空间和设备状态后执行。

### 单臂基础控制

RViz 只显示所选侧手臂和夹爪。安装坐标系保留供 TF 和控制使用。

```bash
bash src/xarm_ros2/start_xarm_ros2.sh \
  mode:=single scene:=control hardware:=fake controller:=trajectory \
  can_interface:=can0 single_side:=left rviz:=true
```

连接真机时改为 `hardware:=real`，并核对实际 CAN 和安装侧。

### 双臂直接位置控制

#### 假硬件验证

```bash
bash src/xarm_ros2/start_xarm_ros2.sh \
  mode:=bimanual model:=l1 scene:=control hardware:=fake controller:=position
```

直接位置控制接收左右控制器各自 `commands` 话题上的 Float64MultiArray，每臂按 joint1～joint7 顺序提供 7 个弧度值。它不做 MoveIt 路径规划，不要直接跳变到未经核对的目标。

以下命令演示使用全新启动、尚未发送其他目标的 fake 会话，初始7轴均为0；不要将这组绝对目标套用到已有运动场景或真机。

上述启动后，假硬件预期左右 `forward_position_controller`、左右夹爪控制器和状态广播器 active。另开已按前文准备好的终端，仅向 **fake 会话**发送以下左臂示例：

```bash
ros2 topic pub --once /left_forward_position_controller/commands std_msgs/msg/Float64MultiArray \
  "{data: [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.05]}"
ros2 topic echo /joint_states --once
```

预期 `l1_left_joint7` 反馈变为约0.05 rad，其余左臂关节维持0；数组按 `l1_left_joint1`～`l1_left_joint7` 排列。右臂对应话题为 `/right_forward_position_controller/commands`。`JointState` 名称顺序不固定，应按 name 对照 position。示例不得直接用于真机；真机目标需由实际当前位姿和工作空间确定。

左右臂位置接口对应如下；消息均为 `std_msgs/msg/Float64MultiArray`，每次发送完整7轴绝对位置，单位 rad，不包含夹爪。1°约为0.0174533 rad。

| 受控臂 | 位置目标话题 | 数组顺序 |
|---|---|---|
| 左臂 | `/left_forward_position_controller/commands` | `l1_left_joint1`～`l1_left_joint7` |
| 右臂 | `/right_forward_position_controller/commands` | `l1_right_joint1`～`l1_right_joint7` |

在上述全新 fake 会话中，右臂对应的发送示例为：

```bash
ros2 topic pub --once /right_forward_position_controller/commands std_msgs/msg/Float64MultiArray \
  "{data: [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.05]}"
ros2 topic echo /joint_states --once
```

预期 `l1_right_joint7` 接近0.05 rad，其余右臂关节维持0，左臂保留此前目标。不要把该绝对目标直接套用到真机。左右目标话题独立，连续发布不是严格同步的双臂轨迹；`--once` 仅表示发布一次，控制器仍使用收到的目标，停止发布工具不会撤销目标。

直接位置模式收到目标后在后续控制周期转发，不会自动生成按秒计时的插值或避障路径，也不能保证机械臂瞬间到达。较大目标跳变可能导致快速运动；需要指定到达时间时，使用下文 `FollowJointTrajectory` 示例，并先退出位置场景后启动 trajectory 场景。

#### 真机启动

从 SDK 根目录开始，完成真机编译后：

```bash
source /opt/ros/humble/setup.bash
cd publish/modules
source install/setup.bash
bash src/xarm_ros2/start_xarm_ros2.sh \
  mode:=bimanual model:=l1 scene:=control hardware:=real controller:=position \
  right_can_interface:=can1 left_can_interface:=can0
```

CAN 名称仅为接线示例，须按实际设备填写。启动会接管双臂；本节不提供任意真机姿态命令。直接位置接口不自动生成平滑轨迹，需要时间插值时使用 trajectory 模式。

### 假硬件时间轨迹命令

先退出前一个 fake 场景，再在已准备的终端启动基础轨迹模式：

```bash
bash src/xarm_ros2/start_xarm_ros2.sh \
  mode:=bimanual model:=l1 scene:=control hardware:=fake controller:=trajectory
```

另开已准备的终端，仅向该 **fake 会话**发送全部7轴、2秒完成的左臂目标：

```bash
ros2 action send_goal /left_joint_trajectory_controller/follow_joint_trajectory \
  control_msgs/action/FollowJointTrajectory \
  "{trajectory: {joint_names: [l1_left_joint1, l1_left_joint2, l1_left_joint3, l1_left_joint4, l1_left_joint5, l1_left_joint6, l1_left_joint7], points: [{positions: [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.05], time_from_start: {sec: 2, nanosec: 0}}]}}" --feedback
```

预期 goal 被接受、反馈随时间变化，约2秒后返回成功（error_code 为0），`l1_left_joint7` 接近0.05 rad。右臂使用 `/right_joint_trajectory_controller/follow_joint_trajectory`，关节名同时改为 `l1_right_joint1`～7。配置不接受缺少关节的部分目标，必须提供对应全部7轴。`time_from_start` 定义到达时间，不能用直接位置数组代替时间轨迹。

### 夹爪接口

任一上述 fake 场景都会启动左右夹爪控制器。仅在 **fake 会话**执行：

```bash
ros2 action send_goal /left_gripper_controller/gripper_cmd control_msgs/action/GripperCommand \
  "{command: {position: 0.01, max_effort: 1.0}}" --feedback
```

预期动作成功，`l1_left_finger_joint1` 位置约0.01 m；另一指由 mimic 关系跟随。右侧接口为 `/right_gripper_controller/gripper_cmd`。夹爪 position 为米，与机械臂7轴的弧度单位不同。

## 控制器关系

| 控制器 | 用途 |
|---|---|
| `joint_state_broadcaster` | 将硬件反馈发布为 `/joint_states` |
| `left/right_joint_trajectory_controller` | 接收 FollowJointTrajectory，按时间插值输出位置目标，供 MoveIt 使用 |
| `left/right_forward_position_controller` | 直接转发每臂 7 维位置数组 |
| `left/right_gripper_controller` | 接收夹爪动作目标 |

位置目标经 xarm_hardware 转换为 CAN SDK 的 MIT 命令，使用配置的 Kp/Kd 和重力补偿。轨迹控制与直接位置控制占用相同位置接口，不能同时激活。现有速度 YAML 和硬件力矩路径不等于完整可用的速度/力矩启动方案，统一入口只提供已配置的位置和轨迹模式。

## 多套环境隔离

同一 ROS 域不要重复启动同名控制系统。并行运行多套系统时，为每套系统选择独立 ROS 域，并在该套系统的所有终端使用同一值。域隔离不隔离 CAN；必须先停止访问相同电机的其他控制程序。MoveIt、TF 和控制节点使用同一份渲染后的双臂模型。

## 状态检查与故障定位

另开终端，从 SDK 根目录加载环境并使用相同域：

```bash
source /opt/ros/humble/setup.bash
cd publish/modules
source install/setup.bash
ros2 control list_controllers
ros2 control list_hardware_interfaces
ros2 topic echo /joint_states --once
```

双臂 trajectory 模式预期以下5个控制器 active：`joint_state_broadcaster`、`left_joint_trajectory_controller`、`right_joint_trajectory_controller`、`left_gripper_controller`、`right_gripper_controller`。position 模式将其中两个轨迹控制器换成 `left_forward_position_controller`、`right_forward_position_controller`；另一种机械臂控制器未加载或 inactive 均可，不能同时 active。

出现重复节点、旧状态或“控制器有时active、有时inactive”时，先只读排查：

```bash
ros2 node list
ros2 topic info -v /joint_states
pgrep -af 'ros2_control_node|move_group|trajectory_router|xarm_teleop'
```

同一控制会话应只有一个 `/controller_manager` 和一个 `/joint_states` 状态广播发布端。重复名称可能来自其他电脑或残留终端，应在其原启动终端退出。切换域后如CLI仍显示旧图，可在同域检查终端运行 `ros2 daemon stop`、`ros2 daemon start` 后重查；该操作不停止机器人节点，也不解除CAN占用。

真机无反馈时核对实际左右接口及链路统计，不要只看接口是否UP：

```bash
ip -details -statistics link show can0
ip -details -statistics link show can1
```

应核对配置的仲裁/数据速率、CAN-FD模式、RX增量、错误计数和总线状态；持续无RX或出现ERROR-PASSIVE/BUS-OFF时先排查供电、接线、终端电阻和参数。不要把SDK缓存的全0或有限数字当成当前有效反馈。

- `install/setup.bash` 不存在：先在本机完成编译。
- 硬件激活提示反馈无效或超限：核对反馈值、零点、限位、实际 CAN；不要通过放宽限位绕过检查。日志 joint 编号从 0 开始。
- 控制器已加载或存在重复 controller_manager：检查本机残留进程与 ROS 域内其他节点，避免重复启动。
- RViz 能看到模型不代表硬件激活或轨迹执行成功，应同时检查控制器状态。

## 与 UI 遥操数采的区别

UI 主从遥操使用 xarm_teleop 的 ROS2 入口，并发布 leader/follower 的关节及夹爪话题。这里的 bringup `/joint_states` 不能直接替代采集器 teleop 数据源。使用主从遥操采集时，在 UI 勾选启用 ROS2 节点，不要同时启动本入口占用相同设备。

## 只查看 L1 整机模型

独立展示只启动模型与关节滑条，不接管硬件、不加载 MoveIt 或真实控制器。不要与控制入口在同一 ROS 域同时运行。从 SDK 根目录执行：

```bash
source /opt/ros/humble/setup.bash
cd publish/modules
colcon build --packages-select l1_description --cmake-args -DBUILD_TESTING=OFF
source install/setup.bash
ros2 launch l1_description display.launch.py
```

独立展示保留 CAD 中的活动车轮与升降；控制入口将其固定显示。仅发布模型、不打开窗口时，追加 `use_rviz:=false use_joint_state_publisher_gui:=false`。整机根坐标系为 `l1_base_link`，左右臂使用 `l1_left_*`、`l1_right_*` 关节名。此功能不代表底盘或升降已接入控制。
