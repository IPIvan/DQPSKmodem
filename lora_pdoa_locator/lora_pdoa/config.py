"""Configuration model and JSON loader for the PDOA locator.

Geometry conventions (all angles in degrees in the config file, radians inside
the code; all positions in metres in a local ENU-style frame where +x is East
and +y is North, angles measured counter-clockwise from +x):

    position_m        : [x, y] location of the device (antenna 1 of the pair).
    boresight_deg     : absolute direction the antenna pair "looks" at, i.e. the
                        array normal. The source is assumed to be on this side
                        of the baseline (this resolves the front/back mirror
                        ambiguity inherent to a 2-element interferometer).
    antenna_spacing_m : distance d between the two coherent antennas. Keep
                        d <= lambda/2 to avoid phase-wrap ambiguity.
    phase_cal_rad     : fixed inter-channel phase offset of this specific B210
                        (measured with `scripts/calibrate.py`). It is subtracted
                        from every raw phase measurement.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from typing import List, Sequence

SPEED_OF_LIGHT = 299_792_458.0  # m/s


@dataclass
class SignalConfig:
    center_freq_hz: float
    sample_rate_hz: float
    gain_db: float = 40.0

    @property
    def wavelength_m(self) -> float:
        return SPEED_OF_LIGHT / self.center_freq_hz


@dataclass
class Station:
    name: str
    serial: str
    position_m: Sequence[float]
    boresight_deg: float
    antenna_spacing_m: float
    phase_cal_rad: float = 0.0

    def __post_init__(self) -> None:
        if len(self.position_m) != 2:
            raise ValueError(
                f"station {self.name!r}: position_m must be [x, y], got {self.position_m!r}"
            )
        self.position_m = (float(self.position_m[0]), float(self.position_m[1]))

    @property
    def boresight_rad(self) -> float:
        return math.radians(self.boresight_deg)

    @property
    def baseline_angle_rad(self) -> float:
        """Absolute orientation of the antenna1 -> antenna2 baseline.

        The baseline is perpendicular to the boresight; boresight = baseline + 90 deg.
        """
        return self.boresight_rad - math.pi / 2.0


@dataclass
class Config:
    signal: SignalConfig
    stations: List[Station] = field(default_factory=list)

    @property
    def wavelength_m(self) -> float:
        return self.signal.wavelength_m

    def validate(self) -> List[str]:
        """Return a list of human-readable warnings (empty if all good)."""
        warnings: List[str] = []
        if len(self.stations) < 2:
            warnings.append(
                f"need at least 2 stations for a 2-D fix, found {len(self.stations)}"
            )
        half_lambda = self.wavelength_m / 2.0
        for st in self.stations:
            if st.antenna_spacing_m > half_lambda + 1e-9:
                warnings.append(
                    f"station {st.name!r}: spacing {st.antenna_spacing_m:.3f} m > "
                    f"lambda/2 ({half_lambda:.3f} m) -> phase ambiguity possible"
                )
        return warnings


def load_config(path: str) -> Config:
    """Load a :class:`Config` from a JSON file (see config/stations.example.json)."""
    with open(path, "r", encoding="utf-8") as fh:
        raw = json.load(fh)

    sig = raw["signal"]
    signal = SignalConfig(
        center_freq_hz=float(sig["center_freq_hz"]),
        sample_rate_hz=float(sig["sample_rate_hz"]),
        gain_db=float(sig.get("gain_db", 40.0)),
    )

    stations = [
        Station(
            name=str(s["name"]),
            serial=str(s.get("serial", "")),
            position_m=s["position_m"],
            boresight_deg=float(s["boresight_deg"]),
            antenna_spacing_m=float(s["antenna_spacing_m"]),
            phase_cal_rad=float(s.get("phase_cal_rad", 0.0)),
        )
        for s in raw["stations"]
    ]

    return Config(signal=signal, stations=stations)
