"""Convert the simulator's PGM images to PNG for viewing.

Example:
    py -3.14 scripts\\pgm_to_png.py build\\gs
    py -3.14 scripts\\pgm_to_png.py build\\gs\\image_0003.pgm --scale 8
"""
from __future__ import annotations

import argparse
from pathlib import Path

try:
    from PIL import Image
except ImportError as exc:  # pragma: no cover - guidance for the user
    raise SystemExit(
        "Pillow is required: py -3.14 -m pip install pillow"
    ) from exc


def convert(path: Path, out_dir: Path, scale: int) -> Path:
    image = Image.open(path)
    if scale > 1:
        image = image.resize(
            (image.width * scale, image.height * scale),
            Image.Resampling.NEAREST,
        )
    out_dir.mkdir(parents=True, exist_ok=True)
    output = out_dir / f"{path.stem}.png"
    image.save(output)
    return output


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", help="PGM file or directory with *.pgm")
    parser.add_argument("--out-dir", default=None, help="output directory (default: same)")
    parser.add_argument("--scale", type=int, default=8, help="nearest-neighbour upscale, default 8")
    args = parser.parse_args()

    source = Path(args.source)
    files = sorted(source.glob("*.pgm")) if source.is_dir() else [source]
    if not files:
        print(f"no PGM files in {source}")
        return 1

    out_dir = Path(args.out_dir) if args.out_dir else (source if source.is_dir() else source.parent)
    for path in files:
        print(convert(path, out_dir, args.scale))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
