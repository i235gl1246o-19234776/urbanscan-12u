"""Synthetic bitemporal scenes for building change detection.

The real payload of the satellite is not available during development, so the
module ships a reproducible generator: a grid of city blocks with buildings,
where the "post" image has one newly built or one demolished structure. The
label marks the footprint of the changed building.

The generator is intentionally simple and deterministic: it produces enough
structure (street grid, roof texture, radiometric noise) to train and validate
the Siamese U-Net, and the same call always yields the same pair.
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from pathlib import Path

Rect = tuple[int, int, int, int]  # x0, y0, x1, y1 (exclusive)


@dataclass(frozen=True)
class ChangePair:
    pre: list[list[float]]
    post: list[list[float]]
    label: list[list[int]]
    changed: Rect | None
    kind: str  # "new", "demolished" or "none"


def _blank(size: int) -> list[list[float]]:
    return [[0.0] * size for _ in range(size)]


def _draw_rect(image: list[list[float]], rect: Rect, value: float) -> None:
    x0, y0, x1, y1 = rect
    height = len(image)
    width = len(image[0])
    for y in range(max(0, y0), min(height, y1)):
        row = image[y]
        for x in range(max(0, x0), min(width, x1)):
            row[x] = value


def _draw_building(image: list[list[float]], rect: Rect, base: float) -> None:
    x0, y0, x1, y1 = rect
    _draw_rect(image, rect, base)
    # Bright roof panel inside the footprint gives the network an edge and a
    # texture cue, otherwise a building is just a flat bright rectangle.
    if x1 - x0 > 4 and y1 - y0 > 4:
        _draw_rect(image, (x0 + 2, y0 + 2, x1 - 2, y1 - 2), min(1.0, base + 0.12))


def _background(size: int, block: int) -> list[list[float]]:
    image = _blank(size)
    for y in range(size):
        row = image[y]
        for x in range(size):
            # Asphalt streets between blocks, textured ground inside blocks.
            if x % block == 0 or y % block == 0:
                row[x] = 0.18
            else:
                row[x] = 0.30 + 0.02 * ((x // 2 + y // 2) % 2)
    return image


def _add_noise(image: list[list[float]], rng: random.Random, sigma: float) -> None:
    for y, row in enumerate(image):
        for x in range(len(row)):
            value = row[x] + rng.uniform(-sigma, sigma)
            row[x] = min(1.0, max(0.0, value))


def make_pair(
    seed: int = 0,
    size: int = 64,
    block: int = 8,
    building_probability: float = 0.55,
    change_probability: float = 0.8,
    noise: float = 0.01,
) -> ChangePair:
    if size % block != 0:
        raise ValueError("size must be a multiple of block")
    rng = random.Random(seed)
    image = _background(size, block)
    buildings: list[Rect] = []
    free: list[Rect] = []

    for by in range(size // block):
        for bx in range(size // block):
            x0 = bx * block + 1
            y0 = by * block + 1
            x1 = bx * block + block - 1
            y1 = by * block + block - 1
            slot = (x0, y0, x1, y1)
            if rng.random() < building_probability and (x1 - x0) >= 4 and (y1 - y0) >= 4:
                rect = (x0, y0, x1, y1)
                _draw_building(image, rect, 0.68 + rng.uniform(0.0, 0.12))
                buildings.append(rect)
            else:
                free.append(slot)

    label = [[0] * size for _ in range(size)]
    changed: Rect | None = None
    kind = "none"
    pre_image = [row[:] for row in image]

    if rng.random() < change_probability:
        if buildings and rng.random() < 0.4:
            # Demolition: the structure disappears, the block becomes ground.
            changed = rng.choice(buildings)
            _draw_rect(image, changed, 0.28)
            kind = "demolished"
        elif free:
            # New construction on an empty block.
            changed = rng.choice(free)
            _draw_building(image, changed, 0.74 + rng.uniform(0.0, 0.1))
            kind = "new"
        if changed is not None:
            x0, y0, x1, y1 = changed
            for y in range(y0, y1):
                for x in range(x0, x1):
                    label[y][x] = 1

    pre = pre_image
    post = [row[:] for row in image]
    # Independent sensor noise: unchanged pixels are similar but not identical.
    _add_noise(pre, rng, noise)
    _add_noise(post, rng, noise)
    return ChangePair(pre, post, label, changed, kind)


def make_dataset(
    count: int,
    size: int = 64,
    seed: int = 0,
    block: int = 8,
    change_probability: float = 0.8,
) -> list[ChangePair]:
    return [
        make_pair(seed + index, size=size, block=block,
                  change_probability=change_probability)
        for index in range(count)
    ]


def split_dataset(
    pairs: list[ChangePair], validation_fraction: float = 0.25
) -> tuple[list[ChangePair], list[ChangePair]]:
    if len(pairs) < 2:
        return pairs, pairs
    cut = max(1, int(round(len(pairs) * (1.0 - validation_fraction))))
    return pairs[:cut], pairs[cut:]


# -- PGM helpers -------------------------------------------------------
def write_pgm(path: Path, image: list[list[float]]) -> None:
    height = len(image)
    width = len(image[0])
    data = bytes(
        255 if value >= 1.0 else 0 if value <= 0.0 else int(round(value * 255.0))
        for row in image
        for value in row
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as handle:
        handle.write(f"P5\n{width} {height}\n255\n".encode("ascii"))
        handle.write(data)


def write_mask_pgm(path: Path, mask: list[list[int]]) -> None:
    write_pgm(path, [[float(value) for value in row] for row in mask])


def read_pgm(path: Path) -> list[list[float]]:
    data = path.read_bytes()
    if not data.startswith(b"P5"):
        raise ValueError("only binary P5 PGM is supported")
    tokens: list[bytes] = []
    index = 2
    while len(tokens) < 3:
        while index < len(data) and data[index] in b" \t\r\n":
            index += 1
        if index < len(data) and data[index:index + 1] == b"#":
            while index < len(data) and data[index] not in b"\r\n":
                index += 1
            continue
        start = index
        while index < len(data) and data[index] not in b" \t\r\n":
            index += 1
        if start == index:
            raise ValueError("truncated PGM header")
        tokens.append(data[start:index])
    index += 1
    if data[index - 1:index] == b"\r" and data[index:index + 1] == b"\n":
        index += 1
    width, height, maxval = (int(token) for token in tokens)
    if maxval != 255:
        raise ValueError("only 8-bit PGM is supported")
    pixels = data[index:index + width * height]
    if len(pixels) != width * height:
        raise ValueError("truncated PGM")
    return [
        [pixels[y * width + x] / 255.0 for x in range(width)]
        for y in range(height)
    ]
