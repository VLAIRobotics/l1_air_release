#!/usr/bin/env bash
set -euo pipefail
sdk_root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
python_bin=${PYTHON_BIN:-python3}
# A regular pip install replaces metadata from older editable installations.
"$python_bin" -m pip install --force-reinstall --no-deps "$sdk_root/publish/xarm_can/python"
"$python_bin" -c 'import xarm_can; print("CAN Python SDK:", xarm_can.__file__); assert hasattr(xarm_can, "XArm")'
