"""Optical design calculations for the 12U payload."""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass

from . import constants as c


def gsd_m(pixel_pitch_um: float, altitude_m: float, focal_length_m: float) -> float:
    """Ground sample distance from pixel pitch, altitude and focal length."""
    return (pixel_pitch_um * 1e-6) * altitude_m / focal_length_m


def swath_km(detector_width_mm: float, altitude_m: float, focal_length_m: float) -> float:
    return (detector_width_mm * 1e-3) * altitude_m / focal_length_m / 1000.0


def detector_pixels(detector_width_mm: float, pixel_pitch_um: float) -> int:
    return int(round(detector_width_mm * 1000.0 / pixel_pitch_um))


def diffraction_gsd_m(aperture_m: float, altitude_m: float, wavelength_m: float = c.WAVELENGTH_M) -> float:
    """Rayleigh diffraction limit projected to the ground (1.22 λ H / D)."""
    return 1.22 * wavelength_m * altitude_m / aperture_m


def required_focal_length_m(gsd_target_m: float, altitude_m: float, pixel_pitch_um: float) -> float:
    return (pixel_pitch_um * 1e-6) * altitude_m / gsd_target_m


@dataclass(frozen=True)
class OpticsReport:
    gsd_m: float
    swath_km: float
    pixels: int
    diffraction_gsd_m: float
    required_focal_length_m: float
    focal_length_margin_m: float
    gsd_ok: bool
    swath_ok: bool
    diffraction_ok: bool


def optics_report() -> OpticsReport:
    gsd = gsd_m(c.PIXEL_PITCH_UM, c.ALTITUDE_M, c.FOCAL_LENGTH_M)
    swath = swath_km(c.DETECTOR_WIDTH_MM, c.ALTITUDE_M, c.FOCAL_LENGTH_M)
    pixels = detector_pixels(c.DETECTOR_WIDTH_MM, c.PIXEL_PITCH_UM)
    diffraction = diffraction_gsd_m(c.APERTURE_M, c.ALTITUDE_M)
    required_f = required_focal_length_m(c.GSD_TARGET_M, c.ALTITUDE_M, c.PIXEL_PITCH_UM)
    return OpticsReport(
        gsd_m=gsd,
        swath_km=swath,
        pixels=pixels,
        diffraction_gsd_m=diffraction,
        required_focal_length_m=required_f,
        focal_length_margin_m=c.FOCAL_LENGTH_M - required_f,
        gsd_ok=abs(gsd - c.GSD_TARGET_M) / c.GSD_TARGET_M <= 0.02,
        swath_ok=swath >= c.SWATH_TARGET_KM * 0.95,
        diffraction_ok=diffraction <= c.GSD_TARGET_M,
    )


def as_dict(report: OpticsReport) -> dict:
    return asdict(report)
