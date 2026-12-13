"""Orbit, ground-track and revisit calculations."""
from __future__ import annotations

import math
from dataclasses import dataclass

from . import constants as c


def orbital_period_s(altitude_m: float) -> float:
    a = c.RE + altitude_m
    return 2.0 * math.pi * math.sqrt(a ** 3 / c.MU)


def orbital_velocity_m_s(altitude_m: float) -> float:
    return math.sqrt(c.MU / (c.RE + altitude_m))


def sso_inclination_deg(altitude_m: float) -> float:
    """Inclination that gives one nodal revolution per tropical year."""
    a = c.RE + altitude_m
    n = math.sqrt(c.MU / a ** 3)
    target_precession = 2.0 * math.pi / (c.DAYS_PER_YEAR * c.SECONDS_PER_DAY)
    cos_i = -target_precession / (1.5 * c.J2 * n * (c.RE / a) ** 2)
    return math.degrees(math.acos(max(-1.0, min(1.0, cos_i))))


def ground_track(altitude_m: float, inclination_deg: float, duration_days: float,
                 step_s: float = 30.0) -> tuple[list[float], list[float], list[float]]:
    """Simplified circular-orbit ground track with J2 nodal precession."""
    a = c.RE + altitude_m
    n = math.sqrt(c.MU / a ** 3)
    inc = math.radians(inclination_deg)
    raan_rate = 2.0 * math.pi / (c.DAYS_PER_YEAR * c.SECONDS_PER_DAY)
    times: list[float] = []
    lats: list[float] = []
    lons: list[float] = []
    steps = int(duration_days * c.SECONDS_PER_DAY / step_s)
    for index in range(steps + 1):
        t = index * step_s
        u = n * t
        lat = math.asin(math.sin(inc) * math.sin(u))
        lon = math.atan2(math.cos(inc) * math.sin(u), math.cos(u)) - c.OMEGA_E * t + raan_rate * t
        lon = (lon + math.pi) % (2.0 * math.pi) - math.pi
        times.append(t)
        lats.append(math.degrees(lat))
        lons.append(math.degrees(lon))
    return times, lats, lons


def haversine_km(lat1_deg: float, lon1_deg: float, lat2_deg: float, lon2_deg: float) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (lat1_deg, lon1_deg, lat2_deg, lon2_deg))
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2.0 * c.RE / 1000.0 * math.asin(min(1.0, math.sqrt(a)))


@dataclass(frozen=True)
class RevisitReport:
    target: str
    latitude_deg: float
    longitude_deg: float
    access_radius_km: float
    passes: int
    min_days: float | None
    mean_days: float | None
    max_days: float | None


def revisit_stats(target: str, latitude_deg: float, longitude_deg: float,
                  altitude_m: float = c.ALTITUDE_M, days: float = 30.0,
                  step_s: float = 30.0, off_nadir_deg: float = 30.0,
                  swath_km: float = c.SWATH_TARGET_KM) -> RevisitReport:
    inc = sso_inclination_deg(altitude_m)
    # Agile pointing widens the access circle beyond the instantaneous swath.
    pointing_radius_km = altitude_m * math.tan(math.radians(off_nadir_deg)) / 1000.0
    access_radius = max(swath_km / 2.0, pointing_radius_km)
    times, lats, lons = ground_track(altitude_m, inc, days, step_s)

    pass_times: list[float] = []
    in_pass = False
    last_hit = -1e9
    pass_start = 0.0
    pass_end = 0.0
    for t, lat, lon in zip(times, lats, lons):
        hit = haversine_km(lat, lon, latitude_deg, longitude_deg) <= access_radius
        if hit and not in_pass:
            in_pass = True
            pass_start = t
        if hit:
            pass_end = t
            last_hit = t
        elif in_pass and t - last_hit > 2.0 * step_s:
            in_pass = False
            pass_times.append((pass_start + pass_end) / 2.0)
    if in_pass:
        pass_times.append((pass_start + pass_end) / 2.0)

    intervals = [
        (b - a) / c.SECONDS_PER_DAY
        for a, b in zip(pass_times, pass_times[1:])
        if b > a
    ]
    return RevisitReport(
        target=target,
        latitude_deg=latitude_deg,
        longitude_deg=longitude_deg,
        access_radius_km=access_radius,
        passes=len(pass_times),
        min_days=min(intervals) if intervals else None,
        mean_days=sum(intervals) / len(intervals) if intervals else None,
        max_days=max(intervals) if intervals else None,
    )
