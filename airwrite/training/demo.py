"""Generate artificial signals to exercise the pipeline, not real handwriting."""
import csv
from pathlib import Path
import numpy as np
from airwrite.features import HEADER, LABELS


def generate():
    rng = np.random.default_rng(42)
    for session in ("a", "b", "c"):
        for idx, label in enumerate(LABELS):
            folder = Path("data/demo") / session / label
            folder.mkdir(parents=True, exist_ok=True)
            for i in range(10):
                rows = []
                phase = rng.normal(0, .15)
                for sensor, count in (("gyro", 83), ("accel", 101)):
                    for t in np.linspace(0, 2, count):
                        angle = np.pi * t * (idx + 1) + phase
                        xyz = [np.sin(angle), np.cos(angle), np.sin(2 * angle)]
                        rows.append((t, sensor, *(xyz + rng.normal(0, .06, 3))))
                with (folder / f"{i}.csv").open("w", newline="") as f:
                    writer = csv.writer(f)
                    writer.writerow(HEADER)
                    writer.writerows(sorted(rows))


if __name__ == "__main__":
    generate()
