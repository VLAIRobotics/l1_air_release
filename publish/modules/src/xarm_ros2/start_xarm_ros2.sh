#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)

# Script is expected to run from publish/modules/src/xarm_ros2.
# Kept in src/xarm_ros2 and copied to publish by build script.
PUBLISH_DIR=$(cd "$SCRIPT_DIR/../../.." && pwd)
WS_DIR="$PUBLISH_DIR/modules"
INSTALL_DIR="$WS_DIR/install"
SDK_ROOT="$PUBLISH_DIR/xarm_can/package"
SDK_LIB_DIR="$SDK_ROOT/lib"
ROS_DISTRO_NAME="${ROS_DISTRO:-humble}"
ROS_SETUP="/opt/ros/$ROS_DISTRO_NAME/setup.bash"
MODE="bimanual"
SCENE="control"
MODEL=""
CONTROLLER="joint_trajectory_controller"
RVIZ="false"
DRY_RUN=false
EXTRA=()
usage() {
  cat <<'EOF'
统一入口：bash start_xarm_ros2.sh [参数...]
  mode:=bimanual                 双臂（默认 bimanual）；也支持 mode:=single
  model:=l1|xarm                 双臂使用 l1；单臂使用 xarm，按 mode 自动选择
  scene:=control|moveit          基础控制/MoveIt+RViz（默认 control）
  hardware:=fake|real            假硬件/真机（默认 real）
  controller:=trajectory|position  轨迹/直接位置（默认 trajectory）
  rviz:=true|false               基础控制的显示开关；MoveIt 固定开启
  right_can_interface:=... left_can_interface:=... 双臂真机必填
  can_interface:=... single_side:=left|right 单臂必填
  --dry-run                     只打印启动命令，不连接设备
MoveIt 当前只支持 bimanual + trajectory；左右臂分别规划。
EOF
}
fail() { echo "参数错误：$*" >&2; exit 2; }
for arg in "$@"; do
  case "$arg" in
    -h|--help) usage; exit 0 ;;
    --dry-run) DRY_RUN=true ;;
    mode:=*) MODE="${arg#*:=}" ;;
    scene:=*) SCENE="${arg#*:=}" ;;
    model:=*) MODEL="${arg#*:=}" ;;
    hardware:=fake) EXTRA+=("use_fake_hardware:=true") ;;
    hardware:=real) EXTRA+=("use_fake_hardware:=false") ;;
    hardware:=*) fail "$arg" ;;
    controller:=trajectory) CONTROLLER="joint_trajectory_controller" ;;
    controller:=position) CONTROLLER="forward_position_controller" ;;
    controller:=*) fail "$arg" ;;
    use_fake_hardware:=*|robot_controller:=*|start_rviz:=*) fail "已移除旧参数 $arg；请使用 hardware、controller、rviz" ;;
    rviz:=*) RVIZ="${arg#*:=}" ;;
    right_can_interface:=*|left_can_interface:=*|can_interface:=*|single_side:=*) EXTRA+=("$arg") ;;
    *:=*) fail "未知或不支持的参数 $arg；使用 --help 查看帮助" ;;
    *) fail "未知参数 $arg；使用 --help 查看帮助" ;;
  esac
done
[[ "$MODE" == bimanual || "$MODE" == single ]] || fail "mode=$MODE"
[[ "$SCENE" == control || "$SCENE" == moveit ]] || fail "scene=$SCENE"
[[ "$RVIZ" == true || "$RVIZ" == false ]] || fail "rviz=$RVIZ"
[[ "$CONTROLLER" == joint_trajectory_controller || "$CONTROLLER" == forward_position_controller ]] || fail "controller=$CONTROLLER"
FAKE=false
RIGHT_CAN=""
LEFT_CAN=""
SINGLE_CAN=""
SIDE=""
for arg in "${EXTRA[@]}"; do
  case "$arg" in
    use_fake_hardware:=*) FAKE="${arg#*:=}" ;;
    right_can_interface:=*) RIGHT_CAN="${arg#*:=}" ;;
    left_can_interface:=*) LEFT_CAN="${arg#*:=}" ;;
    can_interface:=*) SINGLE_CAN="${arg#*:=}" ;;
    single_side:=*) SIDE="${arg#*:=}" ;;
  esac
done
[[ "$FAKE" == true || "$FAKE" == false ]] || fail "use_fake_hardware=$FAKE"
BUILD_PACKAGES="xarm_hardware l1_description l1_bimanual_moveit_config"
if [[ "$MODE" == single ]]; then
  [[ -z "$MODEL" || "$MODEL" == xarm ]] || fail "单臂请使用 model:=xarm"
  [[ "$SCENE" == control ]] || fail "单臂仅支持 scene:=control"
  [[ -n "$SINGLE_CAN" && ( "$SIDE" == left || "$SIDE" == right ) ]] || fail "单臂请显式指定 can_interface 和 single_side:=left|right"
  [[ -z "$LEFT_CAN" && -z "$RIGHT_CAN" ]] || fail "单臂请使用 can_interface"
  CMD=(ros2 launch xarm_bringup xarm.launch.py "start_rviz:=$RVIZ" "arm_type:=v10" "robot_controller:=$CONTROLLER"
       "use_fake_hardware:=$FAKE" "can_interface:=$SINGLE_CAN" "single_side:=$SIDE")
  BUILD_PACKAGES="xarm_hardware xarm_bringup xarm_description"
else
  [[ -z "$MODEL" || "$MODEL" == l1 ]] || fail "双臂请使用 model:=l1"
  [[ -z "$SINGLE_CAN" && -z "$SIDE" ]] || fail "双臂请使用左右 CAN 参数"
  if [[ "$MODE" == bimanual && "$FAKE" == false ]]; then
    [[ -n "$RIGHT_CAN" && -n "$LEFT_CAN" ]] || fail "双臂真机请显式指定 right_can_interface 和 left_can_interface"
    [[ "$RIGHT_CAN" != "$LEFT_CAN" ]] || fail "左右臂不能使用同一个 CAN 接口"
  fi
  if [[ "$SCENE" == moveit ]]; then
    [[ "$CONTROLLER" == joint_trajectory_controller ]] || fail "MoveIt 需要 controller:=trajectory"
  fi
  CONTROL_KIND=trajectory
  [[ "$CONTROLLER" == forward_position_controller ]] && CONTROL_KIND=position
  HARDWARE_KIND=real
  [[ "$FAKE" == true ]] && HARDWARE_KIND=fake
  [[ "$SCENE" == moveit ]] && RVIZ=true
  CMD=(ros2 launch l1_bimanual_moveit_config l1_sim.launch.py "scene:=$SCENE" "controller:=$CONTROL_KIND" "rviz:=$RVIZ" "hardware:=$HARDWARE_KIND")
  [[ -n "$LEFT_CAN" ]] && CMD+=("left_can_interface:=$LEFT_CAN")
  [[ -n "$RIGHT_CAN" ]] && CMD+=("right_can_interface:=$RIGHT_CAN")
fi
if "$DRY_RUN"; then
  printf '%q ' "${CMD[@]}"
  printf '\n'
  exit 0
fi

if [[ ! -f "$ROS_SETUP" ]]; then
  echo "ROS setup not found: $ROS_SETUP"
  exit 1
fi

if [[ ! -f "$INSTALL_DIR/setup.bash" ]]; then
  echo "publish install not found: $INSTALL_DIR/setup.bash"
  echo "Please build in publish/modules first:"
  echo "  cd $WS_DIR"
  echo "  source /opt/ros/$ROS_DISTRO_NAME/setup.bash"
  echo "  export XARM_SDK_ROOT=$PUBLISH_DIR/xarm_can/package"
  echo "  colcon build --packages-select $BUILD_PACKAGES --cmake-args -DXARM_SDK_ROOT=$SDK_ROOT -DBUILD_TESTING=OFF"
  exit 1
fi

if [[ "$FAKE" == false ]]; then
ARCH=$(uname -m)
if [[ -f "$SDK_LIB_DIR/$ARCH/libxarm_can_sdk.so" ]]; then
  SDK_LIB_DIR="$SDK_LIB_DIR/$ARCH"
fi
if [[ ! -f "$SDK_LIB_DIR/libxarm_can_sdk.so" ]]; then
  echo "SDK so not found: $SDK_LIB_DIR/libxarm_can_sdk.so"
  exit 1
fi
export LD_LIBRARY_PATH="$SDK_LIB_DIR:${LD_LIBRARY_PATH:-}"
fi

set +u
source "$ROS_SETUP"
source "$INSTALL_DIR/setup.bash"
set -u

exec "${CMD[@]}"
