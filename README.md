# AirWrite · 六轴手写与空中计算器

RK3568 上的 SH3001 采集六轴信号，Mac 通过 USB 读取数据并用 ONNX Runtime 推理。网页支持数字识别、数据采集、空中计算器和 720 × 1280 竖屏预览。独立板端计算器与 NPU 推理仍待部署验证。

## 日常使用

1. 给开发板供电，接好 OTG 数据线。可运行 [01-check.command](../scripts/01-check.command) 检查连接。
2. 双击 [live.command](live.command)。服务已运行时直接打开[空中计算器](http://127.0.0.1:8765/#calculator)或[竖屏预览](http://127.0.0.1:8765/#portrait)。
3. 按空格开始，准备 2 秒后书写 2.5 秒。点「连续输入」可以逐笔输入，画 `~` 计算并停止。按空格或 Esc 可中止。点候选可以纠错，退格可返回原算式。
4. 在「数据采集」里选人员、批次、类别和时长。撤销会将上一条样本移到 `data/undone/`。识别和计算不保存训练样本。

本机使用 Conda 环境 `caq`。换 Mac 时请先看[运行与开发说明](docs/development.md)。板端脚本缺失时参见[开发板说明](board/README.md)。

## 自动输入

在空中计算器点击「自动输入」，自然握持开发板，看到「等待书写」后开始。每个数字或运算符写完稍停约半秒。绿色表示书写，橙色表示复位。趁橙色亮起时移到下一笔起点，看到「等待书写」再写。画 `~` 计算并停止。按 Esc、空格或停止按钮可退出，点候选可暂停并纠错。桌面端曲线显示最近 5 秒的运动强度和记录区间。竖屏预览使用相同的停顿检测。

识别分段完成后，系统至少保护 200 ms。若 700 ms 内检测到复位移动，保护持续到移动结束并停顿 180 ms，下一笔回看数据最早从这段停顿开始。若 700 ms 内没有检测到移动，自动回到等待书写。此时再移动会按新的一笔处理。桌面运动强度图和竖屏两路波形均标出书写、复位区间。

网页按板端时间戳计算 150 ms 内每轴标准差，按加速度 250、角速度 25 的原始读数归一化后取最大值。起笔阈值为 2.8，持续活动 90 ms 后确认。收笔阈值按本笔运动强度的第 80 百分位乘 0.29，限制在 1.65 至 2.65 之间。停顿 320 ms 后提交，允许中间出现短暂轻抖。保留起笔前 350 ms 和收笔后 200 ms，过滤不足 300 ms 或持续运动超过 6 秒的动作。首选得分低于 40% 时暂停等待选择。以上阈值为初始值，复位或握持变化也可能被识别成动作。

可用 `node tests/test_motion.js` 测试状态机，使用 `python -m tests.replay_motion` 对本地 A、B 样本补静止段后回放。回放无法替代真实连续书写测试。

## 目录导航

| 路径 | 内容 |
|---|---|
| [live.command](live.command) | Mac 双击启动入口 |
| [airwrite/](airwrite/) | 本地服务、数据读写、六轴预处理、模型推理 |
| [airwrite/training/](airwrite/training/) | CNN、模拟数据、训练、交叉验证与 V2 增强 |
| [airwrite/analysis/](airwrite/analysis/) | 波形、混淆矩阵、模型对比和数字 2 诊断 |
| [web/](web/) | 实时页面、竖屏预览与计算器运算逻辑 |
| [board/](board/) | 板端采集代码、Linux RKNN 转换脚本 |
| [tests/](tests/) | Python 单元测试、JavaScript 计算和手势回放 |
| [data/](data/) | real 真实样本、demo 模拟数据、imu-check.csv 传感器试采 |
| [artifacts/](artifacts/) | 模型与配套配置、训练日志、预测明细和报告 |
| [docs/](docs/) | 复现实验、测试与依赖说明 |

## 模型与数据

| 页面选项 | 模型目录 | 分类输入 |
|---|---|---|
| 空中计算器 · V2 加速度增强（默认） | [accelaug/full](artifacts/cnn_v2/accelaug/full/) | 三轴加速度，六轴检测静止 |
| 空中计算器 · V2 六轴增强 | [weightedaug/full](artifacts/cnn_v2/weightedaug/full/) | 六轴，降低陀螺仪权重 |
| 空中计算器 · V1 原版六轴 | [cnn_cv15/full](artifacts/cnn_cv15/full/) | 六轴，十五类 |
| 实时识别 · V2 加速度增强 | [accelaug/full](artifacts/cnn_v2/accelaug/full/) | 与计算器默认模型共享权重，仅在数字 0–9 间计算得分 |

[训练批次 A](data/real/caq_a/) 有 15 类各 10 条。[验证批次 B](data/real/caq_b/) 包含数字 2 和 3 各 10 条，其中数字 2 已用于选型，不能代表全部类别的独立测试结果。

**本地备份时请包含 data 和 artifacts。** 这两个目录被 Git 忽略。运行时每个模型需要同目录的 `airwrite.onnx` 和 `meta.json`。

## 实验报告

- [V2 对比](artifacts/cnn_v2/report.md) · [B 组逐条预测](artifacts/cnn_v2/replay.csv) · [数字 2 跨批次诊断](artifacts/digit2_check/index.html)
- [十五类波形](artifacts/analysis15/index.html) · [十五分类交叉验证](artifacts/cnn_cv15/index.html)
- [十类波形](artifacts/analysis/index.html) · [十分类交叉验证](artifacts/cnn_cv/index.html)
