from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyBboxPatch
import matplotlib.image as mpimg

root = Path(r"C:\Users\zkovd\Projects\urbanscan-12u")
build = root / "build"

fig = plt.figure(figsize=(16, 10.5), dpi=110)
fig.patch.set_facecolor("white")

# header
fig.patches.append(Rectangle((0, 0.91), 1, 0.09, transform=fig.transFigure,
                             facecolor="#002B8D", edgecolor="none", zorder=0))
fig.text(0.025, 0.955, "УрбанСкан-12U — что умеет проект", fontsize=27, color="white",
         fontweight="bold", va="center")
fig.text(0.025, 0.925, "прошивка • симулятор • наземная станция • расчёты • CAD",
         fontsize=11, color="#D6E6FF", va="center")
fig.text(0.975, 0.955, "end-to-end demo", fontsize=11, color="white", ha="right", va="center",
         bbox=dict(boxstyle="round,pad=0.45", facecolor="#00A79D", edgecolor="none"))

# KPI cards
kpis = [
    ("1329", "кадров в radio.bin", "#0B5FD9"),
    ("1200", "пакетов телеметрии", "#00A79D"),
    ("129", "пакетов изображения", "#F07800"),
    ("3 / MATCH", "снимка 64×64", "#00A65A"),
]
for i, (value, label, color) in enumerate(kpis):
    x = 0.025 + i * 0.242
    fig.patches.append(Rectangle((x, 0.77), 0.225, 0.105, transform=fig.transFigure,
                                 facecolor="white", edgecolor=color, linewidth=1.5, zorder=1))
    fig.patches.append(Rectangle((x, 0.865), 0.225, 0.010, transform=fig.transFigure,
                                 facecolor=color, edgecolor="none", zorder=2))
    fig.text(x + 0.1125, 0.835, value, fontsize=26, color=color, fontweight="bold",
             ha="center", va="center")
    fig.text(x + 0.1125, 0.790, label, fontsize=9, color="#5A6472", ha="center", va="center")

# timeline
ax_t = fig.add_axes([0.025, 0.45, 0.95, 0.28])
ax_t.imshow(mpimg.imread(build / "mode_timeline.png"), aspect="auto")
ax_t.axis("off")
fig.text(0.025, 0.725, "Режимы полёта", fontsize=12, color="#002B8D", fontweight="bold")

# telemetry plot
ax_p = fig.add_axes([0.025, 0.055, 0.56, 0.34])
ax_p.imshow(mpimg.imread(build / "telemetry_plot.png"), aspect="auto")
ax_p.axis("off")
fig.text(0.025, 0.385, "Телеметрия: SOC и температура", fontsize=12, color="#002B8D", fontweight="bold")

# image compare
ax_i = fig.add_axes([0.63, 0.055, 0.35, 0.34])
ax_i.imshow(mpimg.imread(build / "image_compare.png"), aspect="auto")
ax_i.axis("off")
fig.text(0.63, 0.385, "Передача изображения", fontsize=12, color="#002B8D", fontweight="bold")

fig.text(0.025, 0.018, "Запуск: powershell -ExecutionPolicy Bypass -File scripts\\test.ps1  →  all checks passed",
         fontsize=9, color="#5A6472")
fig.savefig(build / "demo_dashboard.png", facecolor=fig.get_facecolor())
print(build / "demo_dashboard.png")
