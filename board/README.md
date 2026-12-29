# RK3568 采集与部署

## 板端独立应用

[竖屏计算器和数字识别](app/README.md) 位于 `board/app/`。Mac 上在项目根目录双击 [启动](../start.command) 或 [停止](../stop.command)。开发板上的项目路径为 `/userdata/A15/projects/caq/aiwrite`。其中 `app/` 存放计算器，`tools/` 存放采集脚本，`models/v2_accel_rknn/` 存放共享模型及验证工具，`data/` 存放采集数据。下方的采集脚本供 Mac 网页版使用，和独立应用共用传感器，请分开运行。

## 网页版六轴采集

Mac 命令从项目根目录执行。板端使用 Buildroot 自带的 Python 3。已装好采集程序时无需重复上传。以下上传会替换目标目录中的同名脚本。

```sh
./scripts/01-check.command
./.tools/adb shell mkdir -p /userdata/A15/projects/caq/aiwrite/tools
./.tools/adb push board/collect.py /userdata/A15/projects/caq/aiwrite/tools/imu_live.py
```

[collect.py](collect.py) 在板端以 imu_live.py 命名。Mac 服务会自动通过 ADB 启动它的 `--live` 模式。若出现设备找不到，检查板端 `/proc/bus/input/devices` 中的 gsensor 和 gyro。

## 可选的板端独立采集

停止 Mac 实时服务后，通过 [02-shell.command](../scripts/02-shell.command) 进入板端。安装新版脚本后可执行：

```sh
cd /userdata/A15/projects/caq/aiwrite
python3 tools/imu_live.py caq_trial 0 --count 1 --seconds 2.5
exit
```

板端终端模式仅支持数字。示例用独立批次避免混入原训练数据。在 Mac 端用以下命令拉回数据。重复拉取可能覆盖同名 CSV。

```sh
mkdir -p data/real
./.tools/adb pull /userdata/A15/projects/caq/aiwrite/data/real/caq_trial data/real/
```

## 板端复测

2026-12-29 已在 RK3568 上验证 V2 加速度增强模型。使用板端 Python 3.8.6、NumPy 1.18.2、RKNN-Toolkit-Lite2 1.5.0、librknnrt 1.5.0 和内核驱动 0.8.2。无需启动 Docker 或网页即可在板端终端执行以下命令。

```sh
cd /userdata/A15/projects/caq/aiwrite/models/v2_accel_rknn
python3 predict.py three.csv --model airwrite.rknn
python3 verify.py airwrite.rknn samples reference.json
```

第一条推理使用 B 组数字 3 的第一份 CSV，板端得分 62.83%，Mac 为 62.77%。可以把 three.csv 换成其他同格式 CSV。第二条命令逐条加载原始文件，比较板端输出和 Mac 预生成的参考 logits。

| 批次 | 样本 | 首选与 Mac 一致 | RKNN 首选正确 |
|---|---:|---:|---:|
| A 训练集 | 150 | 150 | 150 |
| B 数字 2、3 | 20 | 20 | 20 |

本轮最大绝对 logit 差 0.02871。首次推理 2.46 ms，其余 169 次的中位数 1.48 ms、P95 1.73 ms。计时仅覆盖 RKNNLite.inference 调用，包含 Python 接口开销。数据用于转换一致性验证，不能据此推断新用户准确率。详见 [实测日志](../artifacts/rknn/board-check.log)。

## 模型转换

课程参考《环境配置与AI例程测试》幻灯片 13、15、24，《ATK-DLRK3568_AI例程测试手册》PDF 第 18–20、24–25 页，《模型转换和部署》PDF 第 13–17 页。转换端使用 Linux x86_64 的 Toolkit2，板端使用 aarch64 的 Lite2。

本机已保存转换镜像 `airwrite-rknn:1.5.0`。启动 Docker Desktop 后在项目根目录执行以下命令。每次按当前目录挂载，输出会覆盖 build 中的同名文件，不改变已部署版本。旧容器 `caq-rknn150` 仍绑定迁移前的目录，请勿直接启动。

```sh
mkdir -p artifacts/rknn/build
cp board/convert.py artifacts/cnn_v2/accelaug/full/airwrite.onnx artifacts/cnn_v2/accelaug/full/meta.json artifacts/rknn/build/
docker run --rm --platform linux/amd64 --network none -v "$PWD/artifacts/rknn/build:/work" -w /work -e OMP_NUM_THREADS=2 airwrite-rknn:1.5.0 python convert.py airwrite.onnx
```

若要重建转换环境，先在项目根目录运行以下命令。此方案用 Debian x86_64 容器替代课程 Ubuntu 虚拟机，仅安装 ONNX 路径所需依赖，使用无窗口 OpenCV，省略 TensorFlow 和 PyTorch。转换工具来自课程原始压缩包，保留其版本。其他模型框架需另装对应依赖。

```sh
mkdir -p artifacts/rknn/build
course="$HOME/AoTarius/Works/计算机系统课设/01、AI例程/03、软件及驱动"
unzip -j "$course/rknn-toolkit2-1.5.0.zip" '*/packages/rknn_toolkit2*cp38*whl' '*/doc/requirements_cp38*' -d artifacts/rknn/build
docker run -d --platform linux/amd64 --name airwrite-builder -v "$PWD/artifacts/rknn/build:/work" -w /work python:3.8-slim-bookworm sleep infinity
docker exec airwrite-builder sh -ec '
sed -i "s|http://deb.debian.org|https://deb.debian.org|g" /etc/apt/sources.list.d/debian.sources
apt-get update -qq
apt-get install -y --no-install-recommends libgomp1
grep -vE "^(torch|tensorflow)" requirements_cp38-1.5.0.txt | sed s/opencv-python/opencv-python-headless/ >/tmp/deps
pip install --only-binary=:all: -r /tmp/deps
pip install --no-deps *.whl'
docker stop airwrite-builder
docker commit airwrite-builder airwrite-rknn:1.5.0
```

输入 ONNX 为 opset 12、NCHW [1,6,1,100]。按 meta.json 对六轴缩放后，模型内部取前三轴并执行单样本归一化。板端按 NHWC [1,1,100,6] 传入 float32，模型转换未启用 INT8 量化。此次 RKNN 的 SHA-256 为 `3571f60df397f76bbf737a7fda9b7f3987c6002ee05df362cee5a9c16acee485`。

## 重新打包与部署

以下命令使用 caq Python 环境。从项目根目录执行，板端按时间新建目录。模型、样本、参考输出与日志在 Git 忽略目录，备份时需包含 data 和 artifacts。只需单笔推理时可仅复制 airwrite.rknn、meta.json、features.py 和 predict.py，再提供一份 CSV。

```sh
set -e
out=artifacts/rknn/check
mkdir -p "$out"
cp artifacts/rknn/build/airwrite.rknn artifacts/rknn/build/meta.json airwrite/predict.py airwrite/features.py board/verify.py "$out/"
python -m board.verify artifacts/rknn/build/airwrite.onnx data/real "$out/reference.json"
COPYFILE_DISABLE=1 tar -czf "$out/samples.tgz" -C data/real caq_a caq_b
cp "$(find data/real/caq_b/3 -name '*.csv' | sort | head -1)" "$out/three.csv"
./scripts/01-check.command
serial="${RK_SERIAL:-08d0d7182628e629}"
dest=/userdata/A15/projects/caq/aiwrite/models/v2_accel_$(date +%Y%m%d_%H%M%S)
./.tools/adb -s "$serial" shell "mkdir $dest"
./.tools/adb -s "$serial" push "$out/." "$dest/"
./.tools/adb -s "$serial" shell "cd $dest && mkdir samples && python3 -m tarfile -e samples.tgz samples && python3 verify.py airwrite.rknn samples reference.json"
```
