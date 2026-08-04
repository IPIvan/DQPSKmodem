"""
lora_pdoa — Localization of a LoRa radio source by phase-difference-of-arrival
(PDOA) using two Ettus B210 SDRs.

Coherency model ("coherent only 2x2"):
    * Each B210 exposes 2 phase-coherent RX channels (they share one LO), so a
      single device forms a 2-element phase interferometer that measures an
      angle of arrival (AoA / bearing) toward the source.
    * The two B210 devices are NOT coherent with each other (no shared
      10 MHz / PPS across devices). Therefore cross-device phase is meaningless
      and the two per-device bearings are combined by geometric triangulation,
      not by a single 4-element beamformer.

Pipeline: capture -> burst detection -> intra-device phase difference ->
angle of arrival -> triangulation of the two bearings -> (x, y) position fix.
"""

from .config import Config, Station, SignalConfig, load_config, SPEED_OF_LIGHT
from .dsp import wrap_phase, estimate_phase_difference, detect_burst
from .aoa import phase_to_psi, aoa_bearing, max_unambiguous_spacing
from .triangulation import bearings_to_position, triangulate
from .pipeline import Locator, StationFix, LocationResult
from .viz import plot_scene

__all__ = [
    "Config",
    "Station",
    "SignalConfig",
    "load_config",
    "SPEED_OF_LIGHT",
    "wrap_phase",
    "estimate_phase_difference",
    "detect_burst",
    "phase_to_psi",
    "aoa_bearing",
    "max_unambiguous_spacing",
    "bearings_to_position",
    "triangulate",
    "Locator",
    "StationFix",
    "LocationResult",
    "plot_scene",
]

__version__ = "0.1.0"
