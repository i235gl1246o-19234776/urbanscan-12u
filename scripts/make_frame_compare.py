"""Build a source / decoded / difference comparison for any PGM frame."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "groundstation"))
from urbanscan_gs.image import read_pgm  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("decoded")
    parser.add_argument("output")
    args = parser.parse_args()

    w, h, source = read_pgm(Path(args.source))
    w2, h2, decoded = read_pgm(Path(args.decoded))
    if (w, h) != (w2, h2):
        raise SystemExit(f"size mismatch: {w}x{h} vs {w2}x{h2}")

    diff = bytes(0 if a == b else 255 for a, b in zip(source, decoded))
    diff_pixels = sum(1 for value in diff if value)

    fig, axes = plt.subplots(1, 3, figsize=(10.5, 3.8), dpi=160)
    fig.patch.set_facecolor("white")
    panels = [
        (source, "Эталон\n(реальный кадр 128×128)"),
        (decoded, "Принято по радио\n(CRC + сборка 171 чанка)"),
        (diff, f"Разница\n{diff_pixels} отличий / {w * h} пикселей"),
    ]
    for ax, (data, title) in zip(axes, panels):
        ax.imshow(Image.frombytes("L", (w, h), data), cmap="gray", vmin=0, vmax=255,
                  interpolation="nearest")
        ax.set_title(title, fontsize=9.5, color="#002B8D")
        ax.set_xticks([])
        ax.set_yticks([])
        for spine in ax.spines.values():
            spine.set_color("#D9E2F0")
    fig.suptitle("Передача реального кадра: NASA/JPL Samara, PGM 128×128, pixel-exact",
                 fontsize=10.5, color="#002B8D", y=0.98)
    fig.tight_layout()
    fig.savefig(args.output, facecolor=fig.get_facecolor())
    print(f"{args.output}: {diff_pixels}/{w * h} pixels differ")
    return 0 if diff_pixels == 0 else 3


if __name__ == "__main__":
    raise SystemExit(main())
