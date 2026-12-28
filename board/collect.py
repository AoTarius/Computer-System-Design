"""RK3568 Linux aarch64 only. Uses the course accel_test / gyro_test ioctls."""
import argparse
from contextlib import ExitStack
import csv
from datetime import datetime
import fcntl
import os
from pathlib import Path
import select
import struct
import time

EVENT = struct.Struct("@llHHi")


def find_event(name):
    for path in Path("/sys/class/input").glob("event*/device/name"):
        if path.read_text().strip() == name:
            return Path("/dev/input") / path.parents[1].name
    raise RuntimeError(f"找不到 {name}，请检查 /proc/bus/input/devices")


def frames(seconds=None):
    with ExitStack() as stack:
        def device(path, mode):
            return stack.enter_context(open(path, mode, buffering=0)).fileno()

        acc = device("/dev/mma8452_daemon", "r+b")
        gyro = device("/dev/gyrosensor", "r+b")
        fcntl.ioctl(acc, 0x6103)
        stack.callback(fcntl.ioctl, acc, 0x6102)
        fcntl.ioctl(gyro, 0x40044D02, struct.pack("i", 1))
        stack.callback(fcntl.ioctl, gyro, 0x40044D02, struct.pack("i", 0))
        time.sleep(.25)
        streams = {}
        for name, sensor, base in (("gsensor", "accel", 0), ("gyro", "gyro", 3)):
            fd = device(find_event(name), "rb")
            # Linux may suppress ABS events when an axis value is unchanged.
            xyz = [struct.unpack_from("i", fcntl.ioctl(fd, 0x80184540 + base + i,
                                                       bytes(24)))[0] for i in range(3)]
            streams[fd] = (sensor, base, xyz)
        if seconds is not None:
            print("开始书写", flush=True)
        end = time.monotonic() + seconds if seconds is not None else float("inf")
        while time.monotonic() < end:
            ready, _, _ = select.select(list(streams), [], [], min(2, max(0, end - time.monotonic())))
            if not ready and seconds is None:
                raise RuntimeError("传感器超时")
            for fd in ready:
                sensor, base, xyz = streams[fd]
                batch = os.read(fd, EVENT.size * 64)
                if not batch:
                    raise RuntimeError("传感器已断开")
                for sec, us, kind, code, value in EVENT.iter_unpack(batch):
                    if kind == 3 and base <= code < base + 3:
                        xyz[code - base] = value
                    elif kind == 0 and code == 3:
                        raise RuntimeError("输入事件丢失，请重新采集")
                    elif kind == 0 and code == 0:
                        yield (sec * 1000000 + us, sensor, *xyz)


def capture(seconds):
    rows = list(frames(seconds))
    rows.sort()
    for name in ("accel", "gyro"):
        ts = [r[0] for r in rows if r[1] == name]
        if len(ts) < 2 or any(b <= a for a, b in zip(ts, ts[1:])):
            raise RuntimeError(f"{name} 数据不足或时间戳异常，请检查驱动并重试")
        print(f"{name}: {len(ts)} frames, {(len(ts)-1)*1e6/(ts[-1]-ts[0]):.1f} Hz")
    return [((t - rows[0][0]) / 1e6, *values) for t, *values in rows]


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["--live"]:
        from contextlib import closing
        with closing(frames()) as stream:
            for row in stream:
                print(*row, sep=",", flush=True)
        sys.exit()
    parser = argparse.ArgumentParser()
    parser.add_argument("session")
    parser.add_argument("label", choices=tuple("0123456789"))
    parser.add_argument("--count", type=int, default=1)
    parser.add_argument("--seconds", type=float, default=2)
    args = parser.parse_args()
    if not args.session.isidentifier() or args.count < 1 or not 0 < args.seconds <= 60:
        parser.error("请用字母开头的批次名，正整数次数和 0～60 秒的时长")
    folder = Path("data/real") / args.session / args.label
    folder.mkdir(parents=True, exist_ok=True)
    for i in range(args.count):
        input(f"{i+1}/{args.count} 写 {args.label}，回车后准备 1 秒，看到提示开始")
        time.sleep(1)
        samples = capture(args.seconds)
        path = folder / datetime.now().strftime("%Y%m%d_%H%M%S_%f.csv")
        with path.open("x", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["time_s", "sensor", "x", "y", "z"])
            writer.writerows(samples)
        print(path)
