"""Writes the spinning globe to frames/frame_0001.txt, frame_0002.txt, ..."""
import math
from pathlib import Path

COLS, ROWS, COUNT = 46, 23, 24
STEP = math.radians(30)  # one gap between meridians, so the loop is seamless
TILT = math.radians(20)

out = Path("frames")
out.mkdir(exist_ok=True)
for n in range(COUNT):
    lines = []
    for r in range(ROWS):
        line = ""
        for c in range(COLS):
            x, y = (c + 0.5) / COLS * 2 - 1, 1 - (r + 0.5) / ROWS * 2
            if x * x + y * y > 1:
                line += " "
                continue
            z = math.sqrt(1 - x * x - y * y)
            u, v = x * math.cos(TILT) + y * math.sin(TILT), y * math.cos(TILT) - x * math.sin(TILT)
            lat, lon = math.asin(v), math.atan2(u, z) - STEP * n / COUNT
            off_lon = abs((lon + STEP / 2) % STEP - STEP / 2) * math.cos(lat)
            off_lat = abs((lat + STEP / 2) % STEP - STEP / 2)
            near = min(off_lon, off_lat) * max(z, 0.5)
            line += "#" if near < 0.014 or z < 0.2 else ":" if near < 0.03 else " "
        lines.append(line.rstrip())
    (out / f"frame_{n + 1:04}.txt").write_text("\n".join(lines) + "\n")
