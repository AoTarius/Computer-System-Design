#!/bin/zsh
source "${0:A:h}/common.zsh"
check_board
echo '以下命令将在板端运行。试试 cd /userdata/A15 和 ls，输入 exit 退出。'
exec "$adb_bin" -s "$serial" shell
