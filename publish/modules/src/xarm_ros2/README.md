# L1 ROS 2 双臂控制

从 SDK 根目录执行，先按 [客户使用说明](../../../../docs/用户使用文档/02_xarm_ros2使用文档.md) 编译：

```bash
source /opt/ros/humble/setup.bash
cd publish/modules
source install/setup.bash
export ROS_DOMAIN_ID=185
bash src/xarm_ros2/start_xarm_ros2.sh scene:=moveit hardware:=fake controller:=trajectory
```

L1 整机使用 l1_description；fake 为 GenericSystem，real 复用原 XArm 双臂 CAN 插件。real 必须重新编译 xarm_hardware 并准备匹配的 SDK，显式填写不同左右 CAN。入口固定 L1 双臂。底盘、轮和升降固定显示，不接本入口运动控制。

基础直接位置模式改 scene:=control controller:=position。检查终端须加载相同 overlay 和 ROS_DOMAIN_ID。完整真机编译与操作步骤见客户说明；真实硬件方向、标定及重力效果尚未验收。

`xarm_hardware` 和 CAN SDK 保留为内部双臂驱动；旧 xarm 元包、bringup 和 MoveIt 模型配置已移除。`xarm_description` 仍供独立主从遥操生成模型使用。L1 整机配置在 l1_bimanual_moveit_config。
