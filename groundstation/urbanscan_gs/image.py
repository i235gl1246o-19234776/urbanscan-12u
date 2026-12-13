"""Image packet reassembly and PGM helpers."""
from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path


IMAGE_HEADER = struct.Struct("<HHHHHBH")  # frame_id, chunk, count, width, height, format, data_len
FORMAT_PGM = 0


@dataclass(frozen=True)
class ImagePacket:
    frame_id: int
    chunk_index: int
    chunk_count: int
    width: int
    height: int
    format: int
    data: bytes


@dataclass(frozen=True)
class AssembledImage:
    frame_id: int
    width: int
    height: int
    format: int
    data: bytes


def decode_image_packet(payload: bytes) -> ImagePacket:
    if len(payload) < IMAGE_HEADER.size:
        raise ValueError("image packet is shorter than its header")
    frame_id, index, count, width, height, fmt, data_len = IMAGE_HEADER.unpack_from(payload)
    data = payload[IMAGE_HEADER.size:]
    if len(data) != data_len:
        raise ValueError(f"image packet declares {data_len} bytes, got {len(data)}")
    return ImagePacket(frame_id, index, count, width, height, fmt, data)


class ImageAssembler:
    def __init__(self) -> None:
        self._chunks: dict[int, dict[int, bytes]] = {}
        self._meta: dict[int, tuple[int, int, int, int]] = {}

    def add(self, packet: ImagePacket) -> AssembledImage | None:
        if packet.format != FORMAT_PGM:
            raise ValueError(f"unsupported image format {packet.format}")
        self._chunks.setdefault(packet.frame_id, {})[packet.chunk_index] = packet.data
        self._meta[packet.frame_id] = (
            packet.chunk_count,
            packet.width,
            packet.height,
            packet.format,
        )
        count, width, height, fmt = self._meta[packet.frame_id]
        chunks = self._chunks[packet.frame_id]
        if len(chunks) != count:
            return None
        data = b"".join(chunks[index] for index in range(count))
        if len(data) != width * height:
            raise ValueError(
                f"frame {packet.frame_id}: expected {width * height} pixels, assembled {len(data)}"
            )
        return AssembledImage(packet.frame_id, width, height, fmt, data)


def save_pgm(path: Path, image: AssembledImage) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as handle:
        handle.write(f"P5\n{image.width} {image.height}\n255\n".encode("ascii"))
        handle.write(image.data)


def read_pgm(path: Path) -> tuple[int, int, bytes]:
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
    return width, height, pixels


def compare_pgm(left: Path, right: Path) -> tuple[bool, int, int]:
    lw, lh, lp = read_pgm(left)
    rw, rh, rp = read_pgm(right)
    if (lw, lh) != (rw, rh):
        return False, lw * lh, lw * lh
    diff = sum(1 for a, b in zip(lp, rp) if a != b)
    return diff == 0, diff, lw * lh
