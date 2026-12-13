import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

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

events = [
    (20, "StartCapture"),
    (80, "SetSafe"),
    (100, "StartCapture"),
    (600, "перегрев"),
    (700, "ResetFault"),
    (720, "StartCapture"),
    (1200, "SetSafe"),
]


def draw(ax, xlim, labels):
    for start, end, mode in segments:
        s, e = max(start, xlim[0]), min(end, xlim[1])
        if e <= s:
            continue
        ax.add_patch(Rectangle((s, 0), e - s, 1, color=colors[mode], lw=0))
        if labels and e - s > 55:
            ax.text((s + e) / 2, 0.5, names[mode], ha="center", va="center",
                    color="white", fontsize=7.5, fontweight="bold")
    if labels:
        for number, (t, label) in enumerate(events, 1):
            if xlim[0] <= t <= xlim[1]:
                ax.axvline(t, color="#374151", lw=0.8, ls="--", alpha=0.6)
                ax.scatter([t], [1.18], s=90, color="#374151", zorder=5)
                ax.text(t, 1.18, str(number), ha="center", va="center",
                        color="white", fontsize=7, fontweight="bold", zorder=6)
    ax.set_xlim(*xlim)
    ax.set_ylim(0, 1.35)
    ax.set_yticks([])
    ax.grid(axis="x", color="#D9E2F0", lw=0.7, alpha=0.8)
    for spine in ("top", "right", "left"):
        ax.spines[spine].set_visible(False)


fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 4.2), dpi=160,
                               gridspec_kw={"width_ratios": [1.15, 1.85]})
fig.patch.set_facecolor("white")
draw(ax1, (0, 1300), True)
draw(ax2, (1300, 6000), False)
ax1.set_title("0–1300 с: команды и отказы", fontsize=9.5, color="#002B8D")
ax2.set_title("1300–6000 с: штатный полёт", fontsize=9.5, color="#002B8D")
ax1.set_xlabel("Время, с", fontsize=8.5)
ax2.set_xlabel("Время, с", fontsize=8.5)
ax2.text(3650, 0.58, "NOMINAL", ha="center", va="center", color="white",
         fontsize=11, fontweight="bold")
ax2.text(3650, 0.30, "SOC 100 → 83% • T 15…25 °C", ha="center", va="center",
         color="white", fontsize=8.5)

legend = " • ".join(f"{i} — {t} с {label}" for i, (t, label) in enumerate(events, 1))
fig.text(0.015, 0.035, legend, fontsize=6.8, color="#5A6472")
fig.suptitle("Режимы полёта: BOOT → SAFE → NOMINAL → PAYLOAD → DOWNLINK → FAULT",
             fontsize=10.5, color="#002B8D", y=0.98)
fig.tight_layout(rect=(0, 0.06, 1, 0.95))
fig.savefig(root / "build" / "mode_timeline.png", facecolor=fig.get_facecolor())
print(root / "build" / "mode_timeline.png")
