#!/bin/zsh
source "${0:A:h}/common.zsh"
check_board
board shell 'cd /userdata/A15/examples/lenet && python3 atk_lenet_demo.py'
