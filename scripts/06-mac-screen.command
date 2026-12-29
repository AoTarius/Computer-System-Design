#!/bin/zsh
source "${0:A:h}/common.zsh"
check_board
echo 'Mac 键盘控制板端 Shell，命令和输出会同步到外接屏。请勿输入隐私信息。输入 exit 结束。'
mirror_code=$(cat "${0:A:h}/mirror.py")
saved_tty=$(stty -g)
trap 'stty "$saved_tty"' EXIT
stty raw -echo
"$adb_bin" -s "$serial" shell -tt "python3 -c ${(qq)mirror_code}"
