"""Low-level signal-processing helpers used by the locator.

These functions are hardware-agnostic: they operate on captured complex
baseband and are fully exercised by the simulator and the unit tests.
"""

from __future__ import annotations

from typing import Optional, Tuple

import numpy as np


def wrap_phase(phase: np.ndarray) -> np.ndarray:
    """Wrap angle(s) to the (-pi, pi] interval."""
    return (np.asarray(phase) + np.pi) % (2.0 * np.pi) - np.pi


def estimate_phase_difference(x_ref: np.ndarray, x_other: np.ndarray) -> float:
    """Estimate the phase of ``x_other`` relative to ``x_ref``.

    Both inputs are complex baseband captures of the *same* signal on two
    phase-coherent channels of one B210. Because the two channels see the same
    waveform up to a constant phase rotation ``x_other ~= x_ref * exp(j*dphi)``,
    the maximum-likelihood estimate of ``dphi`` for AWGN is the angle of the
    conjugate inner product, which coherently integrates over all samples and so
    is very robust at low SNR.

    Returns ``dphi = angle(sum(conj(x_ref) * x_other))`` in radians.
    """
    x_ref = np.asarray(x_ref).ravel()
    x_other = np.asarray(x_other).ravel()
    if x_ref.shape != x_other.shape:
        raise ValueError("x_ref and x_other must have the same length")
    # np.vdot conjugates its first argument: sum(conj(x_ref) * x_other).
    return float(np.angle(np.vdot(x_ref, x_other)))


def phase_difference_quality(x_ref: np.ndarray, x_other: np.ndarray) -> float:
    """Coherence magnitude in [0, 1] between the two channels.

    1.0 means the two channels are a perfect phase-rotated copy of each other
    (ideal for a phase measurement); values near 0 mean the estimate is noise.
    """
    x_ref = np.asarray(x_ref).ravel()
    x_other = np.asarray(x_other).ravel()
    num = np.abs(np.vdot(x_ref, x_other))
    den = np.sqrt(np.vdot(x_ref, x_ref).real * np.vdot(x_other, x_other).real)
    if den <= 0:
        return 0.0
    return float(num / den)


def _moving_average(power: np.ndarray, window: int) -> np.ndarray:
    if window <= 1:
        return power
    kernel = np.ones(window, dtype=float) / window
    return np.convolve(power, kernel, mode="same")


def _longest_run(mask: np.ndarray) -> Tuple[int, int]:
    """Return (start, stop) of the longest contiguous ``True`` run in ``mask``."""
    best_len, best = 0, (0, 0)
    i, n = 0, len(mask)
    while i < n:
        if mask[i]:
            j = i
            while j < n and mask[j]:
                j += 1
            if j - i > best_len:
                best_len, best = j - i, (i, j)
            i = j
        else:
            i += 1
    return best


def detect_burst(
    x: np.ndarray,
    threshold_db: float = 6.0,
    min_len: int = 64,
    guard: int = 0,
    smooth: Optional[int] = None,
    noise_percentile: float = 25.0,
) -> Optional[Tuple[int, int]]:
    """Locate a transmit burst (e.g. a LoRa packet) inside a capture buffer.

    Energy detector hardened for two realistic failure modes:

    * **Half-full buffers.** The noise floor is a low percentile of the power
      (25th by default), not the median, so it stays valid even when the burst
      fills a large fraction of the buffer (a plain median would sit on the
      signal and hide the burst).
    * **Sparse noise crossings.** The power is smoothed with a short moving
      average and only the *longest contiguous* run above threshold is returned,
      so isolated noise spikes cannot stretch the detected span end-to-end.

    Parameters
    ----------
    x : ndarray
        Complex capture, shape ``(N,)`` for one channel or ``(C, N)`` for C
        channels of one coherent device.
    threshold_db : float
        Detection margin above the noise floor.
    min_len : int
        Reject bursts shorter than this many samples.
    guard : int
        Trim this many samples from each end of the detected burst (drops the
        rising/falling edges where the phase estimate is less reliable).
    smooth : int, optional
        Moving-average window for the power envelope (defaults to ``min_len//2``).
    noise_percentile : float
        Percentile of the (smoothed) power used as the noise-floor estimate.

    Returns
    -------
    (start, stop) sample indices (Python slice semantics), or ``None`` if no
    burst is found.
    """
    x = np.asarray(x)
    if x.ndim == 1:
        power = np.abs(x) ** 2
    else:
        power = np.mean(np.abs(x) ** 2, axis=0)

    if smooth is None:
        smooth = max(1, min_len // 2)
    envelope = _moving_average(power.astype(float), smooth)

    noise_floor = np.percentile(envelope, noise_percentile)
    if noise_floor <= 0:
        noise_floor = float(np.mean(envelope))
    if noise_floor <= 0:
        return None

    threshold = noise_floor * (10.0 ** (threshold_db / 10.0))
    mask = envelope > threshold
    if not mask.any():
        return None

    start, stop = _longest_run(mask)
    start += guard
    stop -= guard
    if stop - start < min_len:
        return None
    return start, stop


def slice_burst(x: np.ndarray, span: Tuple[int, int]) -> np.ndarray:
    """Return the columns ``x[..., start:stop]`` for a detected burst span."""
    start, stop = span
    return x[..., start:stop]
