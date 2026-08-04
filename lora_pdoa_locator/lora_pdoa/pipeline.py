"""End-to-end localization pipeline (hardware-agnostic).

The pipeline accepts one complex capture buffer per station (shape ``(2, N)`` —
the two coherent channels of one B210) and produces a source position estimate.
It is deliberately decoupled from UHD so it can be driven identically by the
live receiver and by the simulator / unit tests.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

import numpy as np

from .aoa import bearing_to_source
from .config import Config
from .dsp import (
    detect_burst,
    estimate_phase_difference,
    phase_difference_quality,
    slice_burst,
    wrap_phase,
)
from .triangulation import TriangulationResult, triangulate


@dataclass
class StationFix:
    """Per-station (per-B210) intermediate result."""

    name: str
    detected: bool
    delta_phi_rad: float          # calibrated inter-channel phase difference
    psi_rad: float                # angle between baseline and source direction
    bearing_rad: float            # absolute bearing toward the source
    quality: float                # channel coherence magnitude in [0, 1]
    burst_span: Optional[tuple]   # (start, stop) sample indices, or None

    @property
    def bearing_deg(self) -> float:
        return float(np.degrees(self.bearing_rad))


@dataclass
class LocationResult:
    fixes: List[StationFix]
    position_m: Optional[np.ndarray]
    triangulation: Optional[TriangulationResult]

    @property
    def ok(self) -> bool:
        return self.position_m is not None

    def summary(self) -> str:
        lines = []
        for f in self.fixes:
            if f.detected:
                lines.append(
                    f"  [{f.name}] bearing={f.bearing_deg:+7.2f} deg  "
                    f"dphi={np.degrees(f.delta_phi_rad):+7.2f} deg  "
                    f"quality={f.quality:.2f}"
                )
            else:
                lines.append(f"  [{f.name}] no burst detected")
        if self.ok:
            x, y = self.position_m
            tri = self.triangulation
            lines.append(
                f"  => source at x={x:+.1f} m, y={y:+.1f} m "
                f"(residual={tri.residual_m:.2f} m, GDOP~{tri.condition:.1f})"
            )
        else:
            lines.append("  => no position fix")
        return "\n".join(lines)


class Locator:
    """Turn per-station captures into a source location."""

    def __init__(self, config: Config, threshold_db: float = 6.0, guard: int = 8):
        self.config = config
        self.threshold_db = threshold_db
        self.guard = guard

    def process_station(self, station, capture: np.ndarray) -> StationFix:
        """Compute a bearing from one B210's 2-channel capture."""
        capture = np.asarray(capture)
        if capture.ndim != 2 or capture.shape[0] != 2:
            raise ValueError(
                f"station {station.name!r}: capture must have shape (2, N), "
                f"got {capture.shape}"
            )

        span = detect_burst(
            capture, threshold_db=self.threshold_db, guard=self.guard
        )
        if span is None:
            return StationFix(
                name=station.name,
                detected=False,
                delta_phi_rad=float("nan"),
                psi_rad=float("nan"),
                bearing_rad=float("nan"),
                quality=0.0,
                burst_span=None,
            )

        burst = slice_burst(capture, span)
        ch1, ch2 = burst[0], burst[1]

        raw_dphi = estimate_phase_difference(ch1, ch2)
        dphi = float(wrap_phase(raw_dphi - station.phase_cal_rad))
        quality = phase_difference_quality(ch1, ch2)

        psi, bearing = bearing_to_source(
            dphi,
            station.baseline_angle_rad,
            station.boresight_rad,
            station.antenna_spacing_m,
            self.config.wavelength_m,
        )

        return StationFix(
            name=station.name,
            detected=True,
            delta_phi_rad=dphi,
            psi_rad=psi,
            bearing_rad=bearing,
            quality=quality,
            burst_span=span,
        )

    def locate(self, captures: Dict[str, np.ndarray]) -> LocationResult:
        """Run the full pipeline over ``{station_name: (2, N) capture}``."""
        fixes: List[StationFix] = []
        for station in self.config.stations:
            if station.name not in captures:
                fixes.append(
                    StationFix(station.name, False, float("nan"), float("nan"),
                               float("nan"), 0.0, None)
                )
                continue
            fixes.append(self.process_station(station, captures[station.name]))

        detected = [f for f in fixes if f.detected]
        by_name = {s.name: s for s in self.config.stations}

        if len(detected) < 2:
            return LocationResult(fixes=fixes, position_m=None, triangulation=None)

        positions = [by_name[f.name].position_m for f in detected]
        bearings = [f.bearing_rad for f in detected]
        tri = triangulate(positions, bearings)

        return LocationResult(
            fixes=fixes, position_m=tri.position_m, triangulation=tri
        )
