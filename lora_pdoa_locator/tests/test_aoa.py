import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from lora_pdoa.aoa import aoa_bearing, max_unambiguous_spacing, phase_to_psi

WAVELENGTH = 299_792_458.0 / 868.1e6  # ~0.345 m


def test_max_unambiguous_spacing():
    assert np.isclose(max_unambiguous_spacing(WAVELENGTH), WAVELENGTH / 2)


def test_phase_to_psi_broadside_is_90deg():
    # Zero phase difference => source is broadside (perpendicular to baseline).
    psi = phase_to_psi(0.0, WAVELENGTH / 2, WAVELENGTH)
    assert np.isclose(psi, math.pi / 2)


def test_phase_to_psi_clips_over_range():
    # Beyond +/- the max phase, cos(psi) is clipped into [-1, 1] (no crash).
    psi = phase_to_psi(10.0, WAVELENGTH / 2, WAVELENGTH)
    assert 0.0 <= psi <= math.pi


def test_bearing_boresight_north_source_north():
    # Baseline along x (ant1->ant2 = +x), boresight north (+y). Source due north
    # => broadside => dphi 0 => bearing should be +90 deg (north).
    spacing = WAVELENGTH / 2
    baseline_angle = 0.0
    boresight = math.pi / 2
    bearing = aoa_bearing(0.0, baseline_angle, boresight, spacing, WAVELENGTH)
    assert np.isclose(math.degrees(bearing), 90.0, atol=1e-6)


def test_bearing_resolves_to_boresight_side():
    # A non-zero phase difference must resolve onto the boresight (north) side,
    # i.e. the chosen bearing points into the +y half-plane.
    spacing = WAVELENGTH / 2
    baseline_angle = 0.0
    boresight = math.pi / 2
    for dphi in [0.5, -0.5, 1.0, -1.0, 2.0, -2.0]:
        bearing = aoa_bearing(dphi, baseline_angle, boresight, spacing, WAVELENGTH)
        assert math.sin(bearing) >= -1e-9, f"bearing went to back lobe for {dphi}"
