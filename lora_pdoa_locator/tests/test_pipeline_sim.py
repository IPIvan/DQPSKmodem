import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from lora_pdoa.config import Config, SignalConfig, Station
from lora_pdoa.pipeline import Locator
from lora_pdoa.simulate import synth_scene


def _config(spacing=None):
    signal = SignalConfig(center_freq_hz=868.1e6, sample_rate_hz=2e6, gain_db=40)
    spacing = spacing if spacing is not None else signal.wavelength_m / 2
    stations = [
        Station("A", "A", (0.0, 0.0), boresight_deg=90.0,
                antenna_spacing_m=spacing),
        Station("B", "B", (60.0, 0.0), boresight_deg=90.0,
                antenna_spacing_m=spacing),
    ]
    return Config(signal=signal, stations=stations)


def test_pipeline_recovers_source_high_snr():
    config = _config()
    source = (30.0, 45.0)
    captures = synth_scene(config, source, n_samples=8192, snr_db=40, seed=7)
    result = Locator(config).locate(captures)
    assert result.ok
    assert np.linalg.norm(result.position_m - np.array(source)) < 2.0


def test_pipeline_handles_calibration_offset():
    config = _config()
    # Give each device a nonzero start-up inter-channel offset, then tell the
    # locator about it via phase_cal_rad — the fix must stay accurate.
    config.stations[0].phase_cal_rad = 0.6
    config.stations[1].phase_cal_rad = -0.9
    source = (25.0, 55.0)
    captures = synth_scene(config, source, n_samples=8192, snr_db=40, seed=8)
    result = Locator(config).locate(captures)
    assert result.ok
    assert np.linalg.norm(result.position_m - np.array(source)) < 3.0


def test_pipeline_no_fix_when_only_one_station_sees_burst():
    config = _config()
    captures = synth_scene(config, (30.0, 40.0), n_samples=8192, snr_db=40, seed=9)
    # Wipe station B's capture to pure (tiny) noise so no burst is detected.
    rng = np.random.default_rng(0)
    captures["B"] = (0.001 * (rng.normal(size=(2, 8192))
                              + 1j * rng.normal(size=(2, 8192)))).astype(np.complex64)
    result = Locator(config).locate(captures)
    assert not result.ok
    names_detected = [f.name for f in result.fixes if f.detected]
    assert names_detected == ["A"]


def test_pipeline_bearing_accuracy_moderate_snr():
    config = _config()
    source = (40.0, 80.0)
    errs = []
    for seed in range(10):
        captures = synth_scene(config, source, n_samples=16384, snr_db=15, seed=seed)
        result = Locator(config).locate(captures)
        if result.ok:
            errs.append(np.linalg.norm(result.position_m - np.array(source)))
    assert len(errs) >= 8
    assert np.median(errs) < 10.0
