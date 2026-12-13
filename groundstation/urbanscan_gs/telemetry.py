"""Telemetry decoding for the 108-byte Urbanscan-12U packet."""
from __future__ import annotations

import csv
import struct
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable


TELEMETRY = struct.Struct("<IIBddddd3d3dBIIH")

MODE_NAMES = {
    0: "BOOT",
    1: "SAFE",
    2: "NOMINAL",
    3: "PAYLOAD",
    4: "DOWNLINK",
    5: "FAULT",
}

ERROR_BITS = {
    1 << 0: "LOW_BATTERY",
    1 << 1: "OVERTEMP",
    1 << 2: "PAYLOAD",
    1 << 3: "RADIO",
    1 << 4: "ADCS",
    1 << 5: "WATCHDOG",
}


@dataclass(frozen=True)
class Telemetry:
    sequence: int
    timestamp_ms: int
    mode: int
    battery_v: float
    soc_pct: float
    solar_w: float
    load_w: float
    temperature_c: float
    att_x: float
    att_y: float
    att_z: float
    rate_x: float
    rate_y: float
    rate_z: float
    payload_on: int
    payload_frames: int
    downlink_packets: int
    error_flags: int

    @property
    def mode_name(self) -> str:
        return MODE_NAMES.get(self.mode, f"UNKNOWN({self.mode})")

    @property
    def errors(self) -> list[str]:
        return [name for bit, name in ERROR_BITS.items() if self.error_flags & bit]


def decode_telemetry(payload: bytes) -> Telemetry:
    if len(payload) != TELEMETRY.size:
        raise ValueError(f"telemetry payload must be {TELEMETRY.size} bytes, got {len(payload)}")
    return Telemetry(*TELEMETRY.unpack(payload))


def write_csv(records: Iterable[Telemetry], path: Path) -> None:
    rows = list(records)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(asdict(rows[0]).keys()) if rows else [])
        if rows:
            writer.writeheader()
            for row in rows:
                writer.writerow(asdict(row))
