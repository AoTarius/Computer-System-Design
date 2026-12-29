#!/bin/zsh
source "${0:A:h}/common.zsh"
check_board
board shell '
export XDG_RUNTIME_DIR=/var/run
cd /userdata/A15 || exit 1
if ! pidof weston >/dev/null; then echo "Weston 未启动，请等桌面出现后重试"; exit 1; fi
nohup /usr/bin/weston-terminal --fullscreen --font-size=22 </dev/null >/tmp/atk-terminal.log 2>&1 &
pid=$!
sleep 2
if kill -0 "$pid" 2>/dev/null; then
  echo "全屏终端进程已启动，请看开发板屏幕。接板端 USB 键盘输入 exit 可退出。"
else
  cat /tmp/atk-terminal.log; exit 1
fi'
