"""Orbit-average power and battery depth-of-discharge."""
from __future__ import annotations

from dataclasses import asdict, dataclass

from . import constants as c


@dataclass(frozen=True)
class PowerReport:
    orbit_min: float
    eclipse_min: float
    solar_array_w: float
    average_load_w: float
    solar_energy_wh: float
    load_energy_wh: float
    net_energy_wh: float
    eclipse_energy_wh: float
    depth_of_discharge_pct: float
    battery_wh: float
    ok: bool


def power_report() -> PowerReport:
    sunlight_min = c.ORBIT_MIN - c.ECLIPSE_MIN
    solar_energy = c.SOLAR_ARRAY_W * sunlight_min / 60.0
    load_energy = c.AVERAGE_LOAD_W * c.ORBIT_MIN / 60.0
    net = solar_energy - load_energy
    eclipse_energy = c.AVERAGE_LOAD_W * c.ECLIPSE_MIN / 60.0
    dod = 100.0 * eclipse_energy / c.BATTERY_WH
    return PowerReport(
        orbit_min=c.ORBIT_MIN,
        eclipse_min=c.ECLIPSE_MIN,
        solar_array_w=c.SOLAR_ARRAY_W,
        average_load_w=c.AVERAGE_LOAD_W,
        solar_energy_wh=solar_energy,
        load_energy_wh=load_energy,
        net_energy_wh=net,
        eclipse_energy_wh=eclipse_energy,
        depth_of_discharge_pct=dod,
        battery_wh=c.BATTERY_WH,
        ok=net > 0.0 and dod < 40.0,
    )


def as_dict(report: PowerReport) -> dict:
    return asdict(report)
