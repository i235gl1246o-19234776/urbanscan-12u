"""Command-line ground station for the Urbanscan-12U simulator."""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

from .image import ImageAssembler, compare_pgm, decode_image_packet, save_pgm
from .protocol import FrameType, decode_frames
from .telemetry import decode_telemetry, write_csv


def _decode(args: argparse.Namespace) -> int:
    raw = Path(args.input).read_bytes()
    frames = list(decode_frames(raw))
    if not frames:
        print(f"no valid frames in {args.input}", file=sys.stderr)
        return 2

    telemetry = []
    assembler = ImageAssembler()
    images = []
    for frame in frames:
        if frame.type is FrameType.TELEMETRY:
            telemetry.append(decode_telemetry(frame.payload))
        elif frame.type is FrameType.IMAGE:
            assembled = assembler.add(decode_image_packet(frame.payload))
            if assembled is not None:
                images.append(assembled)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    write_csv(telemetry, out_dir / "telemetry.csv")
    for image in images:
        save_pgm(out_dir / f"image_{image.frame_id:04d}.pgm", image)

    counts = Counter(frame.type.name for frame in frames)
    print(f"frames: {len(frames)}  {dict(counts)}")
    if telemetry:
        first, last = telemetry[0], telemetry[-1]
        print(
            f"telemetry: {len(telemetry)} packets, "
            f"{first.timestamp_ms / 1000:.0f}..{last.timestamp_ms / 1000:.0f} s, "
            f"modes {sorted({t.mode_name for t in telemetry})}"
        )
        print(
            f"power: SOC {min(t.soc_pct for t in telemetry):.1f}.."
            f"{max(t.soc_pct for t in telemetry):.1f} %, "
            f"T {min(t.temperature_c for t in telemetry):.1f}.."
            f"{max(t.temperature_c for t in telemetry):.1f} C"
        )
        errors = sorted({name for t in telemetry for name in t.errors})
        print(f"error flags seen: {errors or 'none'}")
    print(f"images: {len(images)} -> {out_dir}")

    if args.compare and images:
        same, diff, total = compare_pgm(Path(args.compare), out_dir / f"image_{images[-1].frame_id:04d}.pgm")
        print(f"image check: {'MATCH' if same else 'MISMATCH'} ({diff}/{total} pixels differ)")
        return 0 if same else 3
    return 0


def _summary(args: argparse.Namespace) -> int:
    raw = Path(args.input).read_bytes()
    frames = list(decode_frames(raw))
    counts = Counter(frame.type.name for frame in frames)
    print(f"valid frames: {len(frames)}")
    for name, count in sorted(counts.items()):
        print(f"  {name:9s} {count}")
    if frames:
        print(f"time span: {frames[0].timestamp_ms / 1000:.0f}..{frames[-1].timestamp_ms / 1000:.0f} s")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="urbanscan-gs", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    decode = sub.add_parser("decode", help="decode radio.bin into telemetry CSV and PGM images")
    decode.add_argument("--input", default="build/radio.bin")
    decode.add_argument("--out-dir", default="build/gs")
    decode.add_argument("--compare", default=None, help="reference PGM for pixel-exact comparison")
    decode.set_defaults(func=_decode)

    summary = sub.add_parser("summary", help="print frame counts")
    summary.add_argument("--input", default="build/radio.bin")
    summary.set_defaults(func=_summary)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
