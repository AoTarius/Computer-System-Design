"""RK3568 Linux aarch64 only. Uses the course accel_test / gyro_test ioctls."""
from contextlib import ExitStack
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
