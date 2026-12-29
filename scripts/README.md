# RK3568 脚本速查

在 Mac 上双击 `.command` 文件即可运行，首次连接先看[上手指南](../docs/board-setup.md)，再用 01。板端工作区为 `/userdata/A15`，个人文件放在 `projects/lrb`、`projects/caq` 或 `projects/shz`。

| 脚本 | 用途 |
| --- | --- |
| [01-check.command](01-check.command) | 检查 USB 和 ADB 连接，显示板卡型号、系统版本和剩余空间。 |
| [02-shell.command](02-shell.command) | 在 Mac 终端操作开发板，输入 `exit` 退出。 |
| [03-screen-terminal.command](03-screen-terminal.command) | 在开发板屏幕上打开全屏终端，用接在板上的键盘输入命令。 |
| [04-lenet.command](04-lenet.command) | 用 `examples/lenet` 中的 LeNet 识别手写数字样图，在 Mac 终端查看结果。 |
| [05-display.command](05-display.command) | 运行 `apps/screen-demo`，在板端轮播手写数字和航天飞机的识别结果，3 分钟后自动退出。 |
| [06-mac-screen.command](06-mac-screen.command) | 用 Mac 键盘操作板端 Shell，同步到最新的 Weston 终端。自动运行已部署的 AirWrite 数字 3 示例。输入 exit 停止同步。 |
| [common.zsh](common.zsh) | 供其他脚本查找 ADB、核对设备型号，无需单独运行。 |
