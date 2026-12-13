"""PNG export for masks and side-by-side change previews (stdlib only)."""
from __future__ import annotations

import struct
import zlib
from pathlib import Path

RGB = tuple[int, int, int]


def _chunk(tag: bytes, payload: bytes) -> bytes:
    return (
        struct.pack(">I", len(payload))
        + tag
        + payload
        + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)
    )


def write_png(path: Path, rows: list[list[RGB]]) -> None:
    height = len(rows)
    width = len(rows[0])
    raw = bytearray()
    for row in rows:
        raw.append(0)  # filter type: none
        for r, g, b in row:
            raw.extend((r & 0xFF, g & 0xFF, b & 0xFF))
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    payload = (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", header)
        + _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + _chunk(b"IEND", b"")
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)


def _gray(value: float) -> RGB:
    level = 0 if value <= 0.0 else 255 if value >= 1.0 else int(round(value * 255.0))
    return (level, level, level)


def _scale(rows: list[list[RGB]], factor: int) -> list[list[RGB]]:
    if factor <= 1:
        return rows
    scaled: list[list[RGB]] = []
    for row in rows:
        wide = [pixel for pixel in row for _ in range(factor)]
        for _ in range(factor):
            scaled.append(list(wide))
    return scaled


def preview_rows(
    pre: list[list[float]],
    post: list[list[float]],
    mask: list[list[int]],
    gutter: int = 2,
    factor: int = 4,
) -> list[list[RGB]]:
    """Build a panel row: pre image, post image, post with predicted changes."""
    height = len(pre)
    width = len(pre[0])
    overlay = [
        [
            (235, 64, 52) if mask[y][x] else _gray(post[y][x])
            for x in range(width)
        ]
        for y in range(height)
    ]
    panels = [
        [[_gray(value) for value in row] for row in pre],
        [[_gray(value) for value in row] for row in post],
        overlay,
    ]
    rows: list[list[RGB]] = []
    for y in range(height):
        row: list[RGB] = []
        for index, panel in enumerate(panels):
            if index:
                row.extend([(255, 255, 255)] * gutter)
            row.extend(panel[y])
        rows.append(row)
    return _scale(rows, factor)


def save_preview(
    path: Path,
    pre: list[list[float]],
    post: list[list[float]],
    mask: list[list[int]],
    factor: int = 4,
) -> None:
    write_png(path, preview_rows(pre, post, mask, factor=factor))
