"""Run on RK3568 via adb. Mirror a new interactive shell to a Weston terminal."""
import fcntl
import os
from pathlib import Path
import pty
import subprocess
import termios
import time
import tty

model = Path("/userdata/A15/projects/caq/aiwrite/models/v2_accel_rknn")
os.chdir(model if model.is_dir() else "/userdata/A15")


def displays():
    for proc in Path("/proc").glob("[0-9]*"):
        try:
            parent = (proc / "stat").read_text().split()[3]
            if Path("/proc", parent, "comm").read_text().strip() != "weston-terminal":
                continue
            device = os.readlink(proc / "fd/0")
            if device.startswith("/dev/pts/"):
                yield int(parent), device
        except (OSError, IndexError):
            continue


targets = list(displays())
if not targets:
    os.environ["XDG_RUNTIME_DIR"] = "/var/run"
    subprocess.Popen(["weston-terminal", "--fullscreen", "--font-size=22"],
                     start_new_session=True, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(40):
        time.sleep(.1)
        targets = list(displays())
        if targets:
            break
if not targets:
    raise SystemExit("Weston terminal unavailable. Check the board display.")
_, device = max(targets)
screen = os.open(device, os.O_WRONLY | os.O_NOCTTY)
fcntl.flock(screen, fcntl.LOCK_EX | fcntl.LOCK_NB)
size = fcntl.ioctl(screen, termios.TIOCGWINSZ, bytes(8))
os.write(screen, b"\033[2J\033[H")
old = termios.tcgetattr(0)
try:
    tty.setraw(0)
    pid, master = pty.fork()
    if pid == 0:
        fcntl.ioctl(0, termios.TIOCSWINSZ, size)
        os.environ.update(PS1="RK3568 $ ", TERM="xterm", HISTFILE="/dev/null")
        cmd = "echo AirWrite/RK3568; pwd; "
        if Path("three.csv").exists() and Path("airwrite.rknn").exists():
            cmd += "echo python3 predict.py three.csv --model airwrite.rknn; python3 predict.py three.csv --model airwrite.rknn; "
        os.execl("/bin/bash", "bash", "-c", cmd + "exec /bin/bash --noprofile --norc -i")

    import select
    while True:
        ready, _, _ = select.select([0, master], [], [])
        if master in ready:
            try:
                chunk = os.read(master, 4096)
            except OSError:
                break
            if not chunk:
                break
            os.write(1, chunk)
            os.write(screen, chunk)
        if 0 in ready:
            data = os.read(0, 1024)
            if not data:
                break
            os.write(master, data)
finally:
    termios.tcsetattr(0, termios.TCSANOW, old)
    os.close(screen)
    if "master" in globals():
        os.close(master)
