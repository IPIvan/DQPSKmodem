import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from lora_pdoa.dsp import (
    detect_burst,
    estimate_phase_difference,
    phase_difference_quality,
    wrap_phase,
)


def test_wrap_phase():
    assert np.isclose(wrap_phase(0.0), 0.0)
    assert np.isclose(wrap_phase(np.pi + 0.1), -np.pi + 0.1, atol=1e-9)
    assert np.isclose(wrap_phase(-np.pi - 0.1), np.pi - 0.1, atol=1e-9)


def test_estimate_phase_difference_recovers_known_offset():
    rng = np.random.default_rng(1)
    x = (rng.normal(size=4096) + 1j * rng.normal(size=4096)).astype(np.complex64)
    for true_dphi in [0.0, 0.5, -1.2, 2.5]:
        y = x * np.exp(1j * true_dphi)
        est = estimate_phase_difference(x, y)
        assert np.isclose(wrap_phase(est - true_dphi), 0.0, atol=1e-4)


def test_estimate_phase_difference_robust_to_noise():
    rng = np.random.default_rng(2)
    n = 20000
    x = np.exp(1j * rng.uniform(0, 2 * np.pi, n)).astype(np.complex64)
    true_dphi = 0.7
    noise = 0.3 * (rng.normal(size=n) + 1j * rng.normal(size=n))
    y = x * np.exp(1j * true_dphi) + noise
    est = estimate_phase_difference(x, y)
    assert abs(wrap_phase(est - true_dphi)) < 0.05


def test_quality_high_for_clean_copy():
    rng = np.random.default_rng(3)
    x = (rng.normal(size=1000) + 1j * rng.normal(size=1000)).astype(np.complex64)
    y = x * np.exp(1j * 0.3)
    assert phase_difference_quality(x, y) > 0.999


def test_detect_burst_finds_middle_burst():
    n = 4000
    x = 0.01 * (np.random.default_rng(4).normal(size=(2, n))
                + 1j * np.random.default_rng(5).normal(size=(2, n)))
    x[:, 1500:2500] += 1.0  # inject a strong burst
    span = detect_burst(x.astype(np.complex64), threshold_db=6.0, guard=0)
    assert span is not None
    start, stop = span
    assert 1400 <= start <= 1600
    assert 2400 <= stop <= 2600


def test_detect_burst_none_on_pure_noise():
    x = (0.01 * np.random.default_rng(6).normal(size=(2, 4000))).astype(np.complex64)
    assert detect_burst(x, threshold_db=20.0) is None
