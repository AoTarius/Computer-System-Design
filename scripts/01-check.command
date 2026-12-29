#!/bin/zsh
source "${0:A:h}/common.zsh"
echo '1. Mac USB 检查'
if ! /usr/sbin/ioreg -p IOUSB -w0 | grep -iE 'rk3xxx|rockchip|rk3568'; then
  echo '未找到常见 Rockchip USB 名称，继续检查 ADB。'
fi
echo '2. ADB 与板卡型号'
check_board
echo '3. 板端系统与可用空间'
board shell 'uname -smr; head -1 /etc/os-release; python3 --version; df -h /userdata; echo "实验目录"; ls /userdata/A15 && ls /userdata/A15/projects'
echo '通信正常。运行 02 可在 Mac 上操作开发板，运行 03 可在板端显示终端。'
