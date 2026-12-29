#!/bin/zsh
source "${0:A:h}/common.zsh"
check_board
board shell '
cd /userdata/A15/apps/screen-demo || exit 1
sh launch.sh || exit 1
sleep 4
if [ -s ../../logs/demo.pid ] && kill -0 "$(cat ../../logs/demo.pid)" 2>/dev/null; then
  echo "演示进程正在运行，请查看板端屏幕。"
  head -1 ../../logs/demo.log
else
  tail -15 ../../logs/demo.log
  exit 1
fi'
