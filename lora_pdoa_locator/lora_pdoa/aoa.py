"""Angle of arrival from an intra-device phase difference.

For a 2-element interferometer with baseline vector ``e`` (unit, pointing from
antenna 1 to antenna 2) and antenna spacing ``d``, a far-field plane wave from
unit direction ``u`` produces an inter-channel phase difference

    dphi = (2*pi/lambda) * d * (e . u) = (2*pi/lambda) * d * cos(psi)

where ``psi`` is the angle between the baseline and the direction to the source.
Inverting gives ``cos(psi) = dphi * lambda / (2*pi*d)``.

A single baseline cannot distinguish the two directions that are mirror images
across the baseline axis (the classic interferometer cone ambiguity, which in
2-D collapses to a left/right pair). We resolve it with the configured boresight:
the candidate lying on the boresight side of the baseline is chosen.
"""

from __future__ import annotations

import math
from typing import Tuple

import numpy as np


def max_unambiguous_spacing(wavelength_m: float) -> float:
    """Largest antenna spacing with no phase-wrap ambiguity (lambda / 2)."""
    return wavelength_m / 2.0


def phase_to_psi(delta_phi: float, spacing_m: float, wavelength_m: float) -> float:
    """Angle ``psi`` (radians, in [0, pi]) between baseline and source direction."""
    cos_psi = delta_phi * wavelength_m / (2.0 * math.pi * spacing_m)
    cos_psi = max(-1.0, min(1.0, cos_psi))  # clip numerical / over-range values
    return math.acos(cos_psi)


def aoa_bearing(
    delta_phi: float,
    baseline_angle_rad: float,
    boresight_rad: float,
    spacing_m: float,
    wavelength_m: float,
) -> float:
    """Absolute bearing (radians from +x, CCW) from a phase difference.

    Parameters
    ----------
    delta_phi : float
        Calibrated inter-channel phase difference (antenna2 relative to
        antenna1), radians.
    baseline_angle_rad : float
        Absolute orientation of the antenna1 -> antenna2 baseline.
    boresight_rad : float
        Absolute boresight direction; the source is assumed to be on this side.
    spacing_m, wavelength_m : float
        Array geometry / signal wavelength.
    """
    psi = phase_to_psi(delta_phi, spacing_m, wavelength_m)

    # Two candidate bearings, mirror images across the baseline axis.
    cand_a = baseline_angle_rad + psi
    cand_b = baseline_angle_rad - psi

    boresight = np.array([math.cos(boresight_rad), math.sin(boresight_rad)])
    ua = np.array([math.cos(cand_a), math.sin(cand_a)])
    ub = np.array([math.cos(cand_b), math.sin(cand_b)])

    # Pick the candidate that points toward the boresight side of the baseline.
    chosen = cand_a if float(ua @ boresight) >= float(ub @ boresight) else cand_b
    # Normalise to (-pi, pi].
    return (chosen + math.pi) % (2.0 * math.pi) - math.pi


def bearing_to_source(
    delta_phi: float,
    baseline_angle_rad: float,
    boresight_rad: float,
    spacing_m: float,
    wavelength_m: float,
) -> Tuple[float, float]:
    """Convenience wrapper returning ``(psi, bearing)`` both in radians."""
    psi = phase_to_psi(delta_phi, spacing_m, wavelength_m)
    bearing = aoa_bearing(
        delta_phi, baseline_angle_rad, boresight_rad, spacing_m, wavelength_m
    )
    return psi, bearing
