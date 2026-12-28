# RK3568 采集与部署

Mac 命令从 `caq/` 执行。板端使用 Buildroot 自带的 Python 3。已装好采集程序时无需重复上传。以下上传会替换目标目录中的同名脚本。

```sh
../scripts/01-check.command
../.tools/adb shell mkdir -p /userdata/A15/projects/caq/airwrite
../.tools/adb push board/collect.py /userdata/A15/projects/caq/airwrite/imu_live.py
```

[collect.py](collect.py) 在板端以 imu_live.py 命名。Mac 服务会自动通过 ADB 启动它的 `--live` 模式。若出现设备找不到，检查板端 `/proc/bus/input/devices` 中的 gsensor 和 gyro。

## 可选的板端独立采集

停止 Mac 实时服务后，通过 [02-shell.command](../../scripts/02-shell.command) 进入板端。安装新版脚本后可执行：

```sh
cd /userdata/A15/projects/caq/airwrite
python3 imu_live.py caq_trial 0 --count 1 --seconds 2.5
exit
```

板端终端模式仅支持数字。示例用独立批次避免混入原训练数据。在 Mac 端用以下命令拉回数据。重复拉取可能覆盖同名 CSV。

```sh
mkdir -p data/real
../.tools/adb pull /userdata/A15/projects/caq/airwrite/data/real/caq_trial data/real/
```

## RKNN 路线（待板端验证）

1. 在课程 Linux RKNN-Toolkit2 环境中将 [convert.py](convert.py) 和目标 airwrite.onnx 放在一起，运行 `python convert.py airwrite.onnx`。
2. 把生成的 airwrite.rknn、对应的 meta.json、[predict.py](../airwrite/predict.py) 和 [features.py](../airwrite/features.py) 放在同一板端目录。板端单条推理需要 NumPy 和 RKNN-Lite2。
3. 执行 `python3 predict.py 样本.csv --model airwrite.rknn`，与 Mac 上相同样本的输出对比。V2 的单样本归一化在模型内，外部仍需匹配 meta.json。当前网页预览仍使用 Mac CPU。
