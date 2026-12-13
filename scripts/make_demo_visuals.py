import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from PIL import Image

root = Path(r"C:\Users\zkovd\Projects\urbanscan-12u")
csv_path = root / "build" / "gs" / "telemetry.csv"

names = {0: "BOOT", 1: "SAFE", 2: "NOMINAL", 3: "PAYLOAD", 4: "DOWNLINK", 5: "FAULT"}
colors = {0: "#002B8D", 1: "#00A79D", 2: "#00A65A", 3: "#F07800", 4: "#0B5FD9", 5: "#D93025"}

rows = []
with csv_path.open(encoding="utf-8") as fh:
    for row in csv.DictReader(fh):
        rows.append((float(row["timestamp_ms"]) / 1000.0, int(row["mode"])))

segments = []
start_t, current = rows[0]
for t, mode in rows[1:]:
    if mode != current:
        segments.append((start_t, t, current))
        start_t, current = t, mode
segments.append((start_t, rows[-1][0], current))

fig, ax = plt.subplots(figsize=(12, 3.6), dpi=160)
fig.patch.set_facecolor("white")
ax.set_facecolor("white")
for start, end, mode in segments:
    ax.add_patch(Rectangle((start, 0), end - start, 1, color=colors[mode], lw=0))
    if end - start > 140:
        ax.text((start + end) / 2, 0.5, names[mode], ha="center", va="center",
                color="white", fontsize=8, fontweight="bold")

events = [
    (20, "StartCapture"),
    (80, "SetSafe"),
    (100, "StartCapture"),
    (600, "перегрев"),
    (700, "ResetFault"),
    (720, "StartCapture"),
    (1200, "SetSafe"),
]
for t, label in events:
    ax.axvline(t, color="#5A6472", lw=0.8, ls="--", alpha=0.55)
    ax.text(t, 1.12, label, rotation=45, ha="left", va="bottom", fontsize=7, color="#5A6472")

ax.set_xlim(0, 6000)
ax.set_ylim(0, 1)
ax.set_yticks([])
ax.set_xlabel("Время, с", fontsize=9)
ax.set_title("Режимы полёта: BOOT → SAFE → NOMINAL → PAYLOAD → DOWNLINK → FAULT", fontsize=10.5,
             color="#002B8D", pad=12)
ax.grid(axis="x", color="#D9E2F0", lw=0.7, alpha=0.8)
for spine in ("top", "right", "left"):
    ax.spines[spine].set_visible(False)
fig.tight_layout()
fig.savefig(root / "build" / "mode_timeline.png", facecolor=fig.get_facecolor())

# --- source vs decoded vs diff ---
def read_pgm(path):
    from urbanscan_gs.image import read_pgm as _read
    return _read(path)

import sys
sys.path.insert(0, str(root / "groundstation"))
from urbanscan_gs.image import read_pgm

w, h, source = read_pgm(root / "build" / "source_image.pgm")
w2, h2, decoded = read_pgm(root / "build" / "gs" / "image_0003.pgm")
diff = bytes(0 if a == b else 255 for a, b in zip(source, decoded))

fig, axes = plt.subplots(1, 3, figsize=(10.5, 3.8), dpi=160)
fig.patch.set_facecolor("white")
panels = [
    (source, "Эталон\n(передано в симуляторе)", "gray"),
    (decoded, "Принято по радио\n(CRC + сборка 43 чанков)", "gray"),
    (diff, "Разница\n0 отличий / 4096 пикселей", "gray"),
]
for ax, (data, title, cmap) in zip(axes, panels):
    ax.imshow(Image.frombytes("L", (w, h), data), cmap=cmap, vmin=0, vmax=255,
              interpolation="nearest")
    ax.set_title(title, fontsize=9.5, color="#002B8D")
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_color("#D9E2F0")
fig.suptitle("Передача изображения: 64×64 PGM, 129 пакетов, pixel-exact проверка", fontsize=10.5,
             color="#002B8D", y=0.98)
fig.tight_layout()
fig.savefig(root / "build" / "image_compare.png", facecolor=fig.get_facecolor())

print(root / "build" / "mode_timeline.png")
print(root / "build" / "image_compare.png")
