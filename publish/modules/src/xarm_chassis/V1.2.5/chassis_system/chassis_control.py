#!/usr/bin/env python3
"""V1.2.5 legacy-compatible ROS/terminal controller for the differential chassis.

This restores the V1.2.1 ``/chassis/cmd`` String interface and the terminal
menu, while using V1.2.5's can2 mapping and raw-speed ceiling.  ``speed_N``
sets an exact raw speed N in 0..800 rather than selecting a numbered gear. It is
an explicit CAN sender: do not run it with chassis_velocity_command.py,
cansend, another chassis_control.py, or an active /dual_xarm/joystick publisher
that makes chassis_listener.py send 0x050.
"""

from __future__ import annotations

import fcntl
import math
import os
from pathlib import Path
import struct
import sys
import threading
import time
from dataclasses import dataclass
from typing import Callable, Iterable, Sequence


CAN_INTERFACE = "can2"
CAN_ID = 0x050
SEND_RATE_HZ = 30.0
STOP_SEND_SECONDS = 0.5
LOCK_PATH = Path("/tmp/xair-can2-0x050.lock")

# Match the STM32 0x050 receive envelope; raw is not a physical velocity unit.
# Keep 306 raw as the default; its physical speed depends on the flashed mapping.
MAX_RAW_SPEED = 800
DEFAULT_SPEED_RAW = 306

CHASSIS_DIRECTIONS = {
    "stop": (0, 0),
    "forward": (1, 0),
    "backward": (-1, 0),
    "left": (0, -1),
    "right": (0, 1),
}
LIFT_STATES = {"lift_stop": 0, "lift_up": 2, "lift_down": 1}
MENU_COMMANDS = {
    "1": "stop",
    "2": "left",
    "3": "right",
    "4": "forward",
    "5": "backward",
    "6": "lift_up",
    "7": "lift_down",
    "8": "lift_stop",
}


class ControlError(RuntimeError):
    """Raised before a potentially unsafe CAN control session starts."""


def build_payload(vy_raw: int, vw_raw: int, updown: int = 0) -> bytes:
    """Build the fixed little-endian, standard-CAN 0x050 payload.

    The differential firmware ignores vx_raw, so byte 0..1 is deliberately
    zero.  ``vy_raw`` is forward/backward and ``vw_raw`` is yaw command.
    """

    if not isinstance(vy_raw, int) or not isinstance(vw_raw, int):
        raise ControlError("vy_raw and vw_raw must be integers")
    if not (-MAX_RAW_SPEED <= vy_raw <= MAX_RAW_SPEED and -MAX_RAW_SPEED <= vw_raw <= MAX_RAW_SPEED):
        raise ControlError(f"raw speed must be within [-{MAX_RAW_SPEED}, {MAX_RAW_SPEED}]")
    if updown not in LIFT_STATES.values():
        raise ControlError("updown must be one of 0, 1, 2")
    return struct.pack("<hhhBB", 0, vy_raw, vw_raw, 0, updown)


def zero_payload() -> bytes:
    return build_payload(0, 0, 0)


class AdvisoryLock:
    """Non-blocking process lifetime lock shared with the bounded SI CLI."""

    def __init__(self, path: Path = LOCK_PATH):
        self.path = path
        self._file = None

    def acquire(self) -> None:
        self._file = self.path.open("a+", encoding="utf-8")
        try:
            fcntl.flock(self._file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            self._file.close()
            self._file = None
            raise ControlError(f"CAN control lock is already held: {self.path}") from exc
        self._file.seek(0)
        self._file.truncate()
        self._file.write(f"pid={os.getpid()}\n")
        self._file.flush()

    def release(self) -> None:
        if self._file is not None:
            fcntl.flock(self._file.fileno(), fcntl.LOCK_UN)
            self._file.close()
            self._file = None

    def __enter__(self) -> "AdvisoryLock":
        self.acquire()
        return self

    def __exit__(self, *_unused) -> None:
        self.release()


def _is_competing_sender(argv: Sequence[str]) -> bool:
    if not argv:
        return False
    if Path(argv[0]).name == "cansend":
        return True
    names = {
        "chassis_control.py",
        "chassis_velocity_command.py",
        "chassis_omni_velocity_command.py",
    }
    return any(Path(argument).name in names for argument in argv[1:])


def find_competing_sender_processes(proc_root: Path = Path("/proc")) -> list[str]:
    """Find known direct 0x050 senders, excluding this process.

    SocketCAN cannot enumerate every arbitrary sender.  The retained listener
    joystick path is therefore handled separately through ROS graph checks.
    """

    conflicts: list[str] = []
    for entry in proc_root.iterdir():
        if not entry.name.isdigit() or int(entry.name) == os.getpid():
            continue
        try:
            raw = (entry / "cmdline").read_bytes()
        except OSError:
            continue
        argv = [part.decode(errors="replace") for part in raw.split(b"\0") if part]
        if _is_competing_sender(argv):
            conflicts.append(f"pid {entry.name}: {' '.join(argv)}")
    return conflicts


class CANSender:
    """Own the only SocketCAN handle opened by this controller."""

    def __init__(self, can_module, channel: str = CAN_INTERFACE):
        self._can = can_module
        self._bus = can_module.interface.Bus(channel=channel, interface="socketcan")
        self._closed = False

    def send(self, payload: bytes) -> None:
        if self._closed:
            return
        message = self._can.Message(
            arbitration_id=CAN_ID,
            data=payload,
            is_extended_id=False,
            is_fd=False,
        )
        self._bus.send(message)

    def shutdown(self) -> None:
        if not self._closed:
            self._closed = True
            self._bus.shutdown()


def send_zero_sequence(
    sender: CANSender,
    rate_hz: float = SEND_RATE_HZ,
    duration_s: float = STOP_SEND_SECONDS,
    sleep: Callable[[float], None] = time.sleep,
) -> int:
    """Send a bounded zero-speed tail before closing SocketCAN."""

    frame_count = max(1, math.ceil(rate_hz * duration_s) + 1)
    for index in range(frame_count):
        sender.send(zero_payload())
        if index + 1 < frame_count:
            sleep(1.0 / rate_hz)
    return frame_count


@dataclass
class ChassisController:
    sender: CANSender
    speed_raw: int = DEFAULT_SPEED_RAW
    chassis_state: str = "stop"
    lift_state: str = "lift_stop"
    stopped: bool = False

    def set_chassis_state(self, state: str) -> bool:
        if state not in CHASSIS_DIRECTIONS:
            return False
        self.chassis_state = state
        return True

    def set_lift_state(self, state: str) -> bool:
        if state not in LIFT_STATES:
            return False
        self.lift_state = state
        return True

    def set_speed_raw(self, speed: int) -> bool:
        if type(speed) is not int or not 0 <= speed <= MAX_RAW_SPEED:
            return False
        self.speed_raw = speed
        return True

    def apply_legacy_command(self, command: str) -> bool:
        """Apply a direction/lift command or an exact ``speed_N`` raw speed."""

        command = command.strip().lower()
        if command in CHASSIS_DIRECTIONS:
            return self.set_chassis_state(command)
        if command in LIFT_STATES:
            return self.set_lift_state(command)
        if command.startswith("speed_"):
            raw = command.removeprefix("speed_")
            if raw.isascii() and raw.isdecimal():
                return self.set_speed_raw(int(raw))
        return False

    def current_payload(self) -> bytes:
        vy_multiplier, vw_multiplier = CHASSIS_DIRECTIONS[self.chassis_state]
        return build_payload(
            vy_multiplier * self.speed_raw,
            vw_multiplier * self.speed_raw,
            LIFT_STATES[self.lift_state],
        )

    def send_current(self) -> None:
        if not self.stopped:
            self.sender.send(self.current_payload())

    def stop_all(self, *, send_zero: bool = True) -> None:
        if self.stopped:
            return
        self.stopped = True
        try:
            if send_zero:
                send_zero_sequence(self.sender)
        finally:
            self.sender.shutdown()


def terminal_input_loop(controller: ChassisController, exit_event: threading.Event) -> None:
    print("===== V1.2.5 底盘控制 =====")
    print(f"raw 速度范围: 0～{MAX_RAW_SPEED}（默认 {DEFAULT_SPEED_RAW}）")
    print("1=停止  2=左转  3=右转  4=前进  5=后退")
    print("6=立柱上升  7=立柱下降  8=立柱停止  s=输入 raw 速度  q=停止并退出")
    while not exit_event.is_set():
        try:
            command = input(f"请输入命令 [1-8/s/q] (raw速度:{controller.speed_raw}): ").strip()
        except (EOFError, KeyboardInterrupt):
            command = "q"
        if command == "q":
            print("正在发送零速度并退出...")
            controller.stop_all()
            exit_event.set()
            return
        if command == "s":
            raw = input(f"输入 raw 速度 [0-{MAX_RAW_SPEED}]: ").strip()
            if controller.apply_legacy_command(f"speed_{raw}"):
                print(f"raw 速度已设为 {controller.speed_raw}")
            else:
                print(f"无效 raw 速度（须为 0～{MAX_RAW_SPEED} 的整数）")
            continue
        mapped = MENU_COMMANDS.get(command)
        if mapped is None or not controller.apply_legacy_command(mapped):
            print("无效命令")
            continue
        print(
            f"底盘={controller.chassis_state}, raw速度={controller.speed_raw}, "
            f"立柱={controller.lift_state}"
        )


def ros2_main() -> int:
    try:
        import can
        import rclpy
        from rclpy.node import Node
        from std_msgs.msg import String
    except ImportError as exc:
        print(f"error: V1.2.5 chassis_control.py requires rclpy and python-can: {exc}", file=sys.stderr)
        return 2

    class ChassisControlROS2(Node):
        def __init__(self, controller: ChassisController):
            super().__init__("chassis_control_ros2")
            self.controller = controller
            self.exit_event = threading.Event()
            self._conflict_reported = False
            self.sub = self.create_subscription(String, "/chassis/cmd", self.cmd_callback, 10)
            self.timer = self.create_timer(1.0 / SEND_RATE_HZ, self.send_callback)
            self.get_logger().info(
                "V1.2.5 legacy ROS control started: /chassis/cmd at 30 Hz; "
                "do not publish /dual_xarm/joystick concurrently"
            )

        def joystick_publisher_active(self) -> bool:
            return bool(self.get_publishers_info_by_topic("/dual_xarm/joystick"))

        def cmd_callback(self, msg: String) -> None:
            if self.controller.apply_legacy_command(msg.data):
                self.get_logger().info(
                    f"/chassis/cmd={msg.data.strip().lower()}; "
                    f"state={self.controller.chassis_state}, raw={self.controller.speed_raw}"
                )
            else:
                self.get_logger().warn(f"unsupported /chassis/cmd: {msg.data!r}")

        def send_callback(self) -> None:
            if self.joystick_publisher_active():
                if not self._conflict_reported:
                    self._conflict_reported = True
                    self.get_logger().error(
                        "/dual_xarm/joystick has a publisher; refusing concurrent "
                        "direct chassis_control.py output. Stop that publisher before retrying."
                    )
                self.controller.stop_all()
                self.exit_event.set()
                return
            try:
                self.controller.send_current()
            except Exception as exc:
                self.get_logger().error(f"CAN send failed; entering zero-speed shutdown: {exc}")
                self.controller.stop_all()
                self.exit_event.set()

        def destroy_node(self):
            self.controller.stop_all()
            super().destroy_node()

    conflicts = find_competing_sender_processes()
    if conflicts:
        print("error: refusing startup because a direct 0x050 sender is running:\n" + "\n".join(conflicts), file=sys.stderr)
        return 2

    rclpy.init()
    sender = None
    node = None
    try:
        with AdvisoryLock():
            sender = CANSender(can)
            controller = ChassisController(sender)
            node = ChassisControlROS2(controller)
            if node.joystick_publisher_active():
                # No V1.2.5 control frame has been sent by this process yet.
                # Do not inject a zero tail into an already active joystick path.
                controller.stop_all(send_zero=False)
                raise ControlError(
                    "/dual_xarm/joystick already has a publisher; this can make "
                    "chassis_listener.py send competing can2/0x050 frames"
                )
            input_thread = threading.Thread(
                target=terminal_input_loop, args=(controller, node.exit_event), daemon=True
            )
            input_thread.start()
            while rclpy.ok() and not node.exit_event.is_set():
                rclpy.spin_once(node, timeout_sec=0.1)
    except (ControlError, KeyboardInterrupt) as exc:
        if isinstance(exc, ControlError):
            print(f"error: {exc}", file=sys.stderr)
    finally:
        if node is not None:
            node.destroy_node()
        elif sender is not None:
            sender.shutdown()
        if rclpy.ok():
            rclpy.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(ros2_main())
