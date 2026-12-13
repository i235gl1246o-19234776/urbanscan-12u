"""Frame protocol shared by the flight software and the ground station.

Wire format::

    AA 55 | version u8 | type u8 | sequence u16 | timestamp u32 |
    payload_len u16 | payload | crc16 u16

All integers are little-endian.  CRC-16/CCITT-FALSE covers version..payload.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass
from enum import IntEnum
from typing import Iterator


class FrameType(IntEnum):
    TELEMETRY = 1
    IMAGE = 2
    LOG = 3


SYNC = b"\xAA\x55"
HEADER = struct.Struct("<BBHIH")  # version, type, sequence, timestamp, payload_len
CRC = struct.Struct("<H")


def crc16_ccitt(data: bytes, initial: int = 0xFFFF) -> int:
    crc = initial
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc


@dataclass(frozen=True)
class Frame:
    version: int
    type: FrameType
    sequence: int
    timestamp_ms: int
    payload: bytes
    crc_ok: bool = True


def encode_frame(frame: Frame) -> bytes:
    body = HEADER.pack(
        frame.version,
        int(frame.type),
        frame.sequence & 0xFFFF,
        frame.timestamp_ms & 0xFFFFFFFF,
        len(frame.payload),
    ) + frame.payload
    return SYNC + body + CRC.pack(crc16_ccitt(body))


def decode_frames(data: bytes) -> Iterator[Frame]:
    """Yield every valid frame found in *data*.

    Corrupt frames are skipped byte by byte, so a ground station can resynchronise
    after a bit error instead of dropping the rest of the pass.
    """
    offset = 0
    while True:
        start = data.find(SYNC, offset)
        if start < 0 or start + len(SYNC) + HEADER.size + CRC.size > len(data):
            return
        body_start = start + len(SYNC)
        version, type_code, sequence, timestamp_ms, payload_len = HEADER.unpack_from(data, body_start)
        body_end = body_start + HEADER.size + payload_len
        if body_end + CRC.size > len(data):
            offset = start + 1
            continue
        body = data[body_start:body_end]
        (expected,) = CRC.unpack_from(data, body_end)
        actual = crc16_ccitt(body)
        if expected != actual:
            offset = start + 1
            continue
        try:
            frame_type = FrameType(type_code)
        except ValueError:
            offset = body_end + CRC.size
            continue
        yield Frame(
            version=version,
            type=frame_type,
            sequence=sequence,
            timestamp_ms=timestamp_ms,
            payload=data[body_start + HEADER.size:body_end],
            crc_ok=True,
        )
        offset = body_end + CRC.size
