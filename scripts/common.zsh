# 由同目录的 .command 脚本加载。优先使用项目自带的 Google ADB。
set -eu
root="${0:A:h:h:h}"
adb_bin="$root/.tools/adb"
if [[ ! -x "$adb_bin" ]]; then
  adb_bin=$(command -v adb || true)
  for candidate in "$HOME/Library/Android/sdk/platform-tools/adb" /opt/homebrew/bin/adb /usr/local/bin/adb; do
    [[ -n "$adb_bin" ]] && break
    if [[ -x "$candidate" ]]; then adb_bin="$candidate"; fi
  done
fi
if [[ -z "$adb_bin" ]]; then
  echo '找不到 adb，请按 README 的「补装 ADB」操作。' >&2
  exit 1
fi
serial="${RK_SERIAL:-08d0d7182628e629}"
board() { "$adb_bin" -s "$serial" "$@"; }
check_board() {
  local devices state model
  devices=$("$adb_bin" devices -l)
  state=$(printf '%s\n' "$devices" | awk -v s="$serial" '$1==s {print $2}')
  if [[ "$state" != device ]]; then
    printf '%s\n' "$devices" >&2
    echo "目标 $serial 状态：${state:-未发现}。请检查供电、OTG 数据线及 Mac 配件授权，详见 README。" >&2
    exit 1
  fi
  model=$(board shell 'cat /proc/device-tree/model' </dev/null | tr -d '\000\r\n')
  if [[ "$model" != *RK3568* ]]; then
    echo "目标型号不符：$model。已停止。" >&2
    exit 1
  fi
  echo "已连接 $model ($serial)"
}
