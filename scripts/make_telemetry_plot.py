import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator

root = Path(__file__).resolve().parents[1]
csv_path = root / "build" / "gs" / "telemetry.csv"
if not csv_path.exists():
    csv_path = root / "build" / "telemetry.csv"

times, soc, temp, modes = [], [], [], []
with csv_path.open(encoding="utf-8") as fh:
    for row in csv.DictReader(fh):
        times.append(float(row["timestamp_ms"]) / 1000.0)
        soc.append(float(row["soc_pct"]))
        temp.append(float(row["temperature_c"]))
        modes.append(int(row["mode"]))

fig, ax1 = plt.subplots(figsize=(10.5, 4.2), dpi=160)
fig.patch.set_facecolor("white")
ax1.set_facecolor("#F7FAFF")

ax1.axvspan(600, 700, color="#F4B6B6", alpha=0.55, lw=0, label="перегрев / FAULT")
ax1.plot(times, soc, color="#0B5FD9", lw=2.2, label="SOC, %")
ax1.set_xlabel("Время, с", fontsize=9)
ax1.set_ylabel("SOC, %", color="#0B5FD9", fontsize=9)
ax1.tick_params(axis="both", labelsize=8)
ax1.set_ylim(75, 101)
ax1.grid(True, color="#D9E2F0", lw=0.7)

ax2 = ax1.twinx()
ax2.plot(times, temp, color="#F07800", lw=1.8, label="Температура, °C")
ax2.set_ylabel("Температура, °C", color="#F07800", fontsize=9)
ax2.tick_params(axis="y", labelsize=8)
ax2.set_ylim(10, 90)

lines1, labels1 = ax1.get_legend_handles_labels()
lines2, labels2 = ax2.get_legend_handles_labels()
ax1.legend(lines1 + lines2, labels1 + labels2, loc="lower left", fontsize=8, frameon=False)

ax1.set_title("Телеметрия симулятора: заряд АКБ и температура", fontsize=11, color="#002B8D", pad=8)
ax1.xaxis.set_major_locator(MaxNLocator(8))
fig.tight_layout()
out = root / "build" / "telemetry_plot.png"
fig.savefig(out, facecolor=fig.get_facecolor())
print(out)
