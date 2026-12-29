#!/bin/sh
set -eu
cd "$(dirname "$0")"
running() {
    [ -s run.pid ] || return 1
    pid=$(cat run.pid)
    [ "$(readlink "/proc/$pid/cwd" || true)" = "$PWD" ] && grep -aq 'main.py' "/proc/$pid/cmdline"
}
case "${1:-start}" in
  stop)
    if running; then
      kill -TERM "$pid"
      for i in 1 2 3 4 5; do sleep 1; running || exit 0; done
      echo "AirWrite busy"; exit 1
    fi ;;
  start)
    if running; then echo "AirWrite already running"; exit 0; fi
    if ps -ef | grep -q '[i]mu_live.py --live'; then echo '请先在 Mac 网页服务终端按 Ctrl+C，释放传感器。'; exit 1; fi
    nohup python3 -Bu main.py </dev/null >run.log 2>&1 &
    echo $! >run.pid
    sleep 3
    tail -10 run.log
    running && grep -q 'Frame' run.log && grep -q 'Connected' run.log && grep -q '^live ' run.log && echo AIWRITE_READY ;;
  *) exit 2 ;;
esac
