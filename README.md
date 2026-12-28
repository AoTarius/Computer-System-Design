# AirWrite · 六轴手写与空中计算器

RK3568 上的 SH3001 采集六轴信号，Mac 通过 USB 读取数据并用 ONNX Runtime 推理。网页支持数字识别、数据采集、空中计算器和 720 × 1280 竖屏预览。独立板端计算器与 NPU 推理仍待部署验证。

## 日常使用

1. 给开发板供电，接好 OTG 数据线。可运行 [01-check.command](../scripts/01-check.command) 检查连接。
2. 双击 [live.command](live.command)。服务已运行时直接打开[空中计算器](http://127.0.0.1:8765/#calculator)或[竖屏预览](http://127.0.0.1:8765/#portrait)。
3. 按空格开始，准备 2 秒后书写 2.5 秒。点「连续输入」可以逐笔输入，画 `~` 计算并停止。按空格或 Esc 可中止。点候选可以纠错，退格可返回原算式。
4. 在「数据采集」里选人员、批次、类别和时长。撤销会将上一条样本移到 `data/undone/`。识别和计算不保存训练样本。

本机使用 Conda 环境 `caq`。换 Mac 时请先看[运行与开发说明](docs/development.md)。板端脚本缺失时参见[开发板说明](board/README.md)。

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
| 实时识别 | [cnn_cv/full](artifacts/cnn_cv/full/) | 六轴，数字 0–9 |

[训练批次 A](data/real/caq_a/) 有 15 类各 10 条。[验证批次 B](data/real/caq_b/) 目前只有 10 条数字 2，已用于选型，不能代表全部类别的独立测试结果。

**本地备份时请包含 data 和 artifacts。** 这两个目录被 Git 忽略。运行时每个模型需要同目录的 `airwrite.onnx` 和 `meta.json`。

## 实验报告

- [V2 对比](artifacts/cnn_v2/report.md) · [B 组逐条预测](artifacts/cnn_v2/replay.csv) · [数字 2 跨批次诊断](artifacts/digit2_check/index.html)
- [十五类波形](artifacts/analysis15/index.html) · [十五分类交叉验证](artifacts/cnn_cv15/index.html)
- [十类波形](artifacts/analysis/index.html) · [十分类交叉验证](artifacts/cnn_cv/index.html)
