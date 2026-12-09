# L1 整机显示与双臂控制

使用 l1_description 整机模型，底盘/升降固定显示，左右各7关节及夹爪控制。fake 使用两个 GenericSystem；real 复用两个 xarm_hardware/XArm_v10HW，保留原电机映射和保护。

从 SDK 根目录执行（先按客户说明编译）：

```bash
source /opt/ros/humble/setup.bash
cd publish/modules
source install/setup.bash
export ROS_DOMAIN_ID=185
bash src/xarm_ros2/start_xarm_ros2.sh mode:=bimanual model:=l1 scene:=moveit hardware:=fake controller:=trajectory
```

fake 先构建 l1_description 与 l1_bimanual_moveit_config；real 还需构建 xarm_hardware 并安装匹配 SDK。完整编译、接线参数和位置控制见 [客户使用说明](../../../../docs/用户使用文档/02_xarm_ros2使用文档.md)。real 已做离线/替身检查，尚未进行实体接管与运动验收。

L1 双臂速度/加速度规划参数沿用原 XArm 配置，关节名对应映射为 `l1_*`：J1/J2 为16.754666、J3/J4 为5.445426、J5/J6/J7 为20.943946 rad/s，夹爪为10；默认速度/加速度倍率均0.1，原 `has_acceleration_limits=false` 语义保留。当前 MoveIt TOTG 会使用其1 rad/s²后备值，该后备值不按加速度倍率缩放；false 不表示无限加速度。位置保护已统一使用当前 URDF；L1 J4 范围 `[0, 2.44]` 弧度，下限仍0，负角度仍拒绝。此配置恢复未进行实体运动验收。
