# 开发与复现实验

以下命令均从项目根目录执行。Python 脚本已按包组织，请使用 `python -m`。例如原来的 `python train.py --demo` 现在是 `python -m airwrite.training.train --demo`。

## 环境和测试

本机已有 caq 环境。新环境先运行 `conda create -n caq python=3.11 pip -y`，再激活并安装 [Mac 依赖](../requirements.txt)。本机的双击脚本使用 `$HOME/miniconda3/envs/caq/bin/python`。其他安装位置可直接运行 `python -m airwrite.live`。网页接口测试使用 Node.js 18 或更新版本。

```sh
conda activate caq
python -m pip install -r requirements.txt
python -m unittest -v
python -m unittest discover -s board/app
node tests/test_motion.js
node tests/test_calculator.js
python -m tests.test_calc_replay
python -m tests.test_calc_replay artifacts/cnn_v2/weightedaug/full
```

服务默认使用 127.0.0.1:8765。启动参数 `--symbols` 打开符号采集，`--no-open` 不打开新页面。停止访问约两分钟后服务自动退出。板卡序列号可通过环境变量 RK_SERIAL 指定。

## 数据与推理

CSV 表头是 `time_s,sensor,x,y,z`，两路驱动原始读数分别标记为 accel 和 gyro。预处理取两路时间交集，插值到 100 点，按 Ax、Ay、Az、Gx、Gy、Gz 排列。确认手势是波浪号，目录名为 confirm。加减乘除目录依次为 plus、minus、multiply、divide。

```sh
python -m airwrite.predict "$(find data/real/caq_b/2 -name '*.csv' | head -1)" --model artifacts/cnn_v2/accelaug/full/airwrite.onnx
```

## 重现实验

以下命令会更新对应输出目录，保留旧结果时先备份。模拟实验只验证流程。真实数据的通用训练入口 `python -m airwrite.training.train --val 批次名` 要求验证批次和其余训练数据各自包含全部目标类别，加入 `--symbols` 为十五类。当前 caq_b 仅含数字 2 和 3，应使用下列交叉验证与单类诊断流程。

```sh
python -m airwrite.training.train --demo
python -m airwrite.predict data/demo/c/7/0.csv --model artifacts/demo/airwrite.onnx

python -m airwrite.analysis.analyze --symbols
python -m airwrite.training.cross_validate --symbols
python -m airwrite.analysis.cv_report --symbols
python -m airwrite.analysis.diagnose_two
```

波形、交叉验证和交叉验证报告命令省略 `--symbols` 时只使用数字类。交叉验证使用 caq_a，每类须恰好 10 条。重新训练后需重启服务才能重新加载模型。

```sh
for variant in amp time combined norm; do
  python -m airwrite.training.evaluate_v2 "$variant" 1
done
python -m airwrite.training.evaluate_v2 accelaug
python -m airwrite.training.evaluate_v2 weightedaug
python -m airwrite.analysis.compare_v2
```

V2 默认比较五组随机种子的分层五折结果，前四项对照实验仅跑一组。训练使用 A 组。B 组仅供回放和模型选择。输出见 [V2 目录](../artifacts/cnn_v2/)。

## 两端同步与复测

Mac 的 `airwrite/shared.py` 将网页请求交给 `board/app/motion.py` 和 `board/app/calculator.py`。实验台可临时预览不同参数，点保存后原子替换 `board/app/settings.json`。重新开启网页自动输入会读取该文件。板端使用 Mac 启动脚本部署时的快照，单独在板端重启不会拉取 Mac 文件。

模型清单 `board/app/model.sha256` 固定默认 V2 ONNX、对应 RKNN 和两份元数据。Mac 网页服务启动时核对四个文件，板端部署前检查模型，部署后逐个比对板端应用、参数和模型。仅有板端文件的机器也能部署。换模型时，先用同一份 ONNX 转换，按[板端验证流程](../board/README.md)复测并更新板端模型和元数据。确认一致后再从仓库根目录更新清单。

```sh
cmp artifacts/cnn_v2/accelaug/full/meta.json board/app/meta.json
cmp artifacts/cnn_v2/accelaug/full/airwrite.onnx artifacts/rknn/build/airwrite.onnx
cmp board/app/airwrite.rknn artifacts/rknn/build/airwrite.rknn
shasum -a 256 artifacts/cnn_v2/accelaug/full/{airwrite.onnx,meta.json} board/app/{airwrite.rknn,meta.json} > board/app/model.sha256
```

复测连续输入时，用实验台的 V2 加速度增强模型重跑一份录制并导出 JSON。停止网页服务，部署并停止板端应用后，将同一份 JSON 上传至板端临时目录，按[板端回放说明](../board/app/README.md)运行。比较每个 window 的起点和时长、首选类别与最终算式。RKNN 和 ONNX 的浮点得分可能略有差异。
