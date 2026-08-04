"""Synthetic data generator — exercise the whole pipeline without hardware.

It builds a LoRa-like chirp burst, places a source at a chosen (x, y) position,
and renders the 2-channel capture each B210 would see: the true geometric
inter-channel phase difference, plus the device's fixed calibration offset,
plus AWGN. Feeding these captures back through :class:`~lora_pdoa.pipeline.Locator`
must recover the source position.
"""

from __future__ import annotations

import math
from typing import Dict, Optional

import numpy as np

from .config import Config, Station


def make_lora_chirp(
    n_samples: int,
    sample_rate_hz: float,
    bandwidth_hz: float,
    spreading_factor: int = 7,
    rng: Optional[np.random.Generator] = None,
) -> np.ndarray:
    """A short chain of CSS up-chirps resembling a LoRa preamble.

    LoRa is chirp-spread-spectrum: each symbol sweeps linearly across the
    bandwidth. For localization we only need a coherent, non-trivial waveform —
    the exact SF/CR do not matter — but a real chirp keeps the model honest.
    """
    if rng is None:
        rng = np.random.default_rng(0)
    sym_len = int((2 ** spreading_factor) * sample_rate_hz / bandwidth_hz)
    sym_len = max(sym_len, 16)
    t = np.arange(sym_len) / sample_rate_hz
    k = bandwidth_hz / (sym_len / sample_rate_hz)  # chirp rate (Hz/s)
    phase = 2.0 * math.pi * (-bandwidth_hz / 2.0 * t + 0.5 * k * t ** 2)
    one_chirp = np.exp(1j * phase).astype(np.complex64)

    reps = int(np.ceil(n_samples / sym_len))
    sig = np.tile(one_chirp, reps)[:n_samples]
    return sig.astype(np.complex64)


def true_phase_difference(
    station: Station, source_xy, wavelength_m: float
) -> float:
    """Geometric inter-channel phase difference (antenna2 vs antenna1), radians."""
    px, py = station.position_m
    sx, sy = float(source_xy[0]), float(source_xy[1])
    ux, uy = sx - px, sy - py
    norm = math.hypot(ux, uy)
    if norm == 0:
        return 0.0
    ux, uy = ux / norm, uy / norm  # unit direction to source

    ba = station.baseline_angle_rad
    ex, ey = math.cos(ba), math.sin(ba)  # unit baseline vector (ant1 -> ant2)
    proj = ex * ux + ey * uy             # = cos(psi)
    return (2.0 * math.pi / wavelength_m) * station.antenna_spacing_m * proj


def synth_station_capture(
    config: Config,
    station: Station,
    source_xy,
    n_samples: int = 8192,
    snr_db: float = 20.0,
    burst_frac: float = 0.5,
    rng: Optional[np.random.Generator] = None,
) -> np.ndarray:
    """Render a ``(2, N)`` capture for one B210.

    A burst occupies the middle ``burst_frac`` of the buffer; the rest is noise
    only, so :func:`~lora_pdoa.dsp.detect_burst` has something to find.
    """
    if rng is None:
        rng = np.random.default_rng()

    burst_len = int(n_samples * burst_frac)
    start = (n_samples - burst_len) // 2

    chirp = make_lora_chirp(
        burst_len, config.signal.sample_rate_hz,
        bandwidth_hz=min(125e3, config.signal.sample_rate_hz / 2), rng=rng,
    )

    ch1 = np.zeros(n_samples, dtype=np.complex64)
    ch1[start:start + burst_len] = chirp

    dphi = true_phase_difference(station, source_xy, config.wavelength_m)
    dphi += station.phase_cal_rad  # device-specific inter-channel offset
    ch2 = ch1 * np.exp(1j * dphi).astype(np.complex64)

    sig_power = 1.0  # |chirp| == 1
    noise_power = sig_power / (10.0 ** (snr_db / 10.0))
    sigma = math.sqrt(noise_power / 2.0)
    for ch in (ch1, ch2):
        ch += (rng.normal(0, sigma, n_samples)
               + 1j * rng.normal(0, sigma, n_samples)).astype(np.complex64)

    return np.stack([ch1, ch2], axis=0)


def synth_scene(
    config: Config,
    source_xy,
    n_samples: int = 8192,
    snr_db: float = 20.0,
    seed: Optional[int] = None,
) -> Dict[str, np.ndarray]:
    """Generate captures for every station in the config for one source."""
    rng = np.random.default_rng(seed)
    return {
        st.name: synth_station_capture(
            config, st, source_xy, n_samples=n_samples, snr_db=snr_db, rng=rng
        )
        for st in config.stations
    }
