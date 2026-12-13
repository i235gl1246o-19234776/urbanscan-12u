"""X-band link budget and downlink capacity."""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass

from . import constants as c


def fspl_db(frequency_hz: float, distance_m: float) -> float:
    return 20.0 * math.log10(4.0 * math.pi * distance_m * frequency_hz / 299_792_458.0)


def antenna_gain_dbi(diameter_m: float, frequency_hz: float, efficiency: float = 0.55) -> float:
    wavelength = 299_792_458.0 / frequency_hz
    return 10.0 * math.log10(efficiency * (math.pi * diameter_m / wavelength) ** 2)


@dataclass(frozen=True)
class LinkReport:
    frequency_ghz: float
    distance_km: float
    tx_power_w: float
    eirp_dbw: float
    fspl_db: float
    rx_gain_dbi: float
    received_power_dbw: float
    cn0_db_hz: float
    eb_n0_db: float
    required_eb_n0_db: float
    margin_db: float
    pass_seconds: int
    pass_volume_gb: float
    ok: bool


def link_report(pass_seconds: int = 600) -> LinkReport:
    tx_power_dbw = 10.0 * math.log10(c.TX_POWER_W)
    eirp = tx_power_dbw + c.TX_GAIN_DBI - c.IMPLEMENTATION_LOSS_DB
    fspl = fspl_db(c.X_BAND_HZ, c.ALTITUDE_M)
    rx_gain = antenna_gain_dbi(c.RX_ANTENNA_M, c.X_BAND_HZ)
    received = eirp - fspl + rx_gain
    noise_density = -228.6 + 10.0 * math.log10(c.SYSTEM_TEMPERATURE_K)
    cn0 = received - noise_density
    eb_n0 = cn0 - 10.0 * math.log10(c.DATA_RATE_BPS)
    margin = eb_n0 - c.REQUIRED_EBN0_DB
    volume_gb = c.DATA_RATE_BPS * pass_seconds / 8.0 / 1e9
    return LinkReport(
        frequency_ghz=c.X_BAND_HZ / 1e9,
        distance_km=c.ALTITUDE_M / 1000.0,
        tx_power_w=c.TX_POWER_W,
        eirp_dbw=eirp,
        fspl_db=fspl,
        rx_gain_dbi=rx_gain,
        received_power_dbw=received,
        cn0_db_hz=cn0,
        eb_n0_db=eb_n0,
        required_eb_n0_db=c.REQUIRED_EBN0_DB,
        margin_db=margin,
        pass_seconds=pass_seconds,
        pass_volume_gb=volume_gb,
        ok=margin >= 3.0,
    )


def as_dict(report: LinkReport) -> dict:
    return asdict(report)
