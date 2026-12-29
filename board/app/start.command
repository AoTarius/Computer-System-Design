#!/bin/zsh
set -eu
cd "${0:A:h}"
adb_bin="$PWD/../../.tools/adb"
if [[ ! -x "$adb_bin" ]]; then adb_bin=$(command -v adb); fi
serial="${RK_SERIAL:-08d0d7182628e629}"
root=/userdata/A15/projects/caq/aiwrite
target=$root/app
model=$root/models/v2_accel_rknn
board() { "$adb_bin" -s "$serial" "$@"; }
[[ "$(board shell 'cat /proc/device-tree/model' | tr -d '\000\r')" == *RK3568* ]] || { echo '请检查开发板和 USB。'; exit 1; }
if [[ "${1:-}" == --stop ]]; then
  board shell "cd $target && sh control.sh stop"
  exit
fi
board shell "mkdir -p $target $model && cd $target && if test -f control.sh; then sh control.sh stop; fi"
board push airwrite.rknn meta.json "$model/"
board push main.py keys.py session.py calculator.py features.py imu.py motion.py settings.json Main.qml CalcPanel.qml FocusRing.qml control.sh "$target/"
result=$(board shell "cd $target && sh control.sh start" | tr -d '\r')
echo "$result"
[[ "$result" == *AIWRITE_READY* ]] || { echo '启动未确认，请检查上面的日志。'; exit 1; }
echo '竖屏计算器已启动。V− 选择下一个按钮，V+ 确认。'
