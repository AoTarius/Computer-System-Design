# RK3568 课设上手指南

用 Mac 通过 USB 控制正点原子 ATK-DLRK3568。日常传文件、进终端、跑已有模型都可以直接在 Mac 上做，无需启动 UTM。

[返回项目首页](../README.md) · [板端计算器](../board/app/README.md)

## 第一次连接

1. 给板子独立供电，接好显示屏，等手机样式的 Qt 桌面出现。这个桌面和命令行共用同一套 Buildroot Linux。
2. 按板上丝印找 **OTG**。把 HDMI 放在上方、黄色按键放在右下方时，左边两个 Type-C 接口中，下面靠近 USB 3.0 的是 OTG，上面的是 UART。用支持传数据的线把 OTG 接到 Mac。若 macOS 询问是否允许连接配件，选择允许。
3. 在 Finder 中打开 [scripts](../scripts/)，双击 **01-check.command**。看到板卡型号和「通信正常」就可以继续。也可以在 VS Code 中打开本项目文件夹，选择「终端 → 新建终端」，运行下面两行。

```zsh
./scripts/01-check.command
./scripts/02-shell.command
```

进入后会看到类似 `root@ATK-DLRK3568:/#` 的提示符。输入下面的命令，观察每次切换目录后提示符的变化。

```sh
pwd
cd /userdata/A15
ls -lh
cd examples/lenet
ls
python3 atk_lenet_demo.py
exit
```

打印 `[5]: 1.0` 表示本次对样例图 5.png 的识别结果是数字 5。输入 `exit` 后，控制权回到 Mac，双击启动的独立窗口可能会结束会话。

## 六个脚本怎么选

所有脚本都从 **Mac** 启动，可双击，也可在项目根目录执行 `./scripts/脚本文件名`。

| 脚本 | 用途 | 在哪里看结果 |
| --- | --- | --- |
| [01-check.command](../scripts/01-check.command) | 查 USB、ADB、板卡型号、系统、Python、存储空间和实验目录 | Mac 终端 |
| [02-shell.command](../scripts/02-shell.command) | 从 Mac 键盘输入板端 Linux 命令，如 cd、ls、python3 | Mac 终端 |
| [03-screen-terminal.command](../scripts/03-screen-terminal.command) | 启动全屏 Weston 终端，字号 22，起始目录 /userdata/A15 | 开发板屏幕。把 USB 键盘插在板上，输入 exit 关闭 |
| [04-lenet.command](../scripts/04-lenet.command) | 用板端 NPU 识别已有的手写数字图 | Mac 终端，显示器不变 |
| [05-display.command](../scripts/05-display.command) | 运行 LeNet 和 ResNet18，再轮播原图、分类和耗时 | 开发板屏幕。每 6 秒切换，右上角退出或等 3 分钟 |
| [06-mac-screen.command](../scripts/06-mac-screen.command) | 无需外接键盘。自动运行已部署的 AirWrite 数字 3 示例，然后接受 Mac 键盘输入 | 同步显示在 Mac 和开发板屏幕，输入 exit 结束同步 |

03 每运行一次都会新开一个终端。05 在启动时推理两次，后面轮播已有结果。两个应用都不修改开机启动项。脚本只调用板上已有的程序，新刷的板子需要先部署依赖和例程。

## 在板上找文件

以下目录位于开发板上。04 和 05 直接运行板上的程序，Mac 端无需保存对应副本。

Linux 从 `/` 开始组织文件。可以把 `/userdata` 当作项目工作目录。这块板上它和系统共用根文件系统，使用 `df -h /userdata` 查看剩余空间。

| 板端路径 | 内容 |
| --- | --- |
| `/userdata/A15/examples/lenet` | 手写数字图片、模型和 atk_lenet_demo.py |
| `/userdata/A15/examples/resnet` | 航天飞机图片、ResNet18 模型和 test.py |
| `/userdata/A15/apps/screen-demo` | run.py 推理、Main.qml 界面、Results.js 结果 |
| `/userdata/A15/projects/{lrb,caq,shz}` | 三位成员各自的工作目录 |
| `/userdata/A15/packages` | 安装包、服务和运行库副本 |
| `/userdata/A15/logs` | demo.log 和 demo.pid，迁移前的记录在 previous/ |
| `/userdata/backup-rknn-130/original.tar` | 更新前的 1.3.0 运行库、服务和启动脚本备份，不是整盘镜像 |
| `/opt/ui` | 出厂桌面程序 |

在 **02 或 03 打开的板端终端** 中练习。当前账户是 root，建议把自己的文件放在 /userdata 下，避免覆盖系统文件。

```sh
cd /userdata/A15/apps/screen-demo
cat Results.js
tail -20 ../../logs/demo.log
cd ..
ls -la
df -h
free -h
```

## 在 Mac 和开发板之间传文件

在 Mac 上按自己的习惯组织代码，需要测试时再手动上传。以下命令在本项目根目录的 **Mac 终端** 运行，假设只连接了一台板子。请将 `member` 换成自己的目录名，将 `src` 换成要上传的文件或项目文件夹路径。

```zsh
./.tools/adb devices -l
member=lrb
src="$HOME/Code/my-demo"
./.tools/adb push "$src" /userdata/A15/projects/$member/
./.tools/adb shell "ls -lh /userdata/A15/projects/$member"
./.tools/adb pull /userdata/A15/apps/screen-demo/Results.js ./board-results.js
```

`push` 从 Mac 发到板子，`pull` 从板子取回 Mac。目标同名文件可能被覆盖。要直接在板上浏览目录，运行 `./scripts/02-shell.command`。

## 连接和显示排查

- **连不上** — 先跑 01。只有 USB Hub、没有 rk3xxx 时，检查 OTG 口、换数据线或绕开扩展坞。若 UTM 接管 USB，先将设备交还 Mac。保存板端工作后可尝试正常重启开发板，等桌面出现再跑 01。
- **USB 有设备但 ADB 列表为空或 offline** — 确认板子已启动完成，重新连接 OTG。仍然无效时可在 Mac 项目根目录执行 `./.tools/adb kill-server` 后重跑 01。这会断开 Mac 上其他 ADB 会话。
- **看到 Nexus_4 或 mako** — 这块板的 ADB 信息确实如此。脚本还读取设备树确认 RK3568 型号。
- **换另一块板** — 默认绑定本次实测的序列号，避免误操作其他设备。先用 `./.tools/adb devices -l` 查看新序列号，在同一个 Mac 终端运行 `export RK_SERIAL='替换为新序列号'`，再从该终端执行 01 和其他脚本。用 `unset RK_SERIAL` 恢复默认。
- **板上没看到窗口** — 等桌面加载后再运行 03。普通终端可能被遮住，03 使用全屏模式。若仍未显示，可通过 02 查看 `cat /tmp/atk-terminal.log`。05 的日志在 `/userdata/A15/logs/demo.log`。
- **脚本无法执行** — 在项目根目录运行 `chmod +x scripts/*.command`，然后重试。请保留 scripts/common.zsh，它负责定位 ADB 和核验板卡。

### 补装 ADB

本机项目的隐藏目录 `.tools/` 已放入 macOS 版 ADB，Finder 按 Command + Shift + 句号可查看。该目录由 Git 忽略。从 Git 重新获取项目时，可下载 [Google 官方 Mac Platform-Tools](https://developer.android.com/tools/releases/platform-tools)，解压后将 adb 放到 `.tools/adb`。脚本也会寻找 PATH、Android SDK 和 Homebrew 中的 adb。若只使用系统安装的版本，把上面手动命令中的 `./.tools/adb` 换成 `adb`。

当前板端实测环境为 Buildroot Linux 4.19.232 aarch64、Python 3.8.6、RKNN-Lite2 与运行库 1.5.0、NPU 内核驱动 0.8.2。模型转换和 C++ 交叉编译另用课程工具链。
