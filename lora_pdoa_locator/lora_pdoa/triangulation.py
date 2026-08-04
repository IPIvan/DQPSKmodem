"""Triangulate a source position from two or more bearings.

Each station ``i`` at position ``P_i`` reports an absolute bearing ``b_i`` toward
the source, so the source lies on the ray ``P_i + t * (cos b_i, sin b_i)``, t>0.
With >= 2 non-parallel bearings the crossing point is found in the total
least-squares sense: minimise the sum of squared perpendicular distances from
the estimate to every bearing line.

For a bearing line, the unit normal is ``n_i = (-sin b_i, cos b_i)`` and every
point ``s`` on the line satisfies ``n_i . s = n_i . P_i``. Stacking these linear
constraints and solving ``A s = c`` by least squares yields the fix.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Sequence

import numpy as np


@dataclass
class TriangulationResult:
    position_m: np.ndarray            # (2,) estimated source position
    residual_m: float                 # RMS perpendicular distance to the lines
    forward_ok: List[bool]            # per-station: is the fix in front (t>0)?
    condition: float                  # condition number of the geometry (GDOP-ish)


def bearings_to_position(
    positions: Sequence[Sequence[float]],
    bearings_rad: Sequence[float],
) -> np.ndarray:
    """Least-squares crossing point of the bearing lines. Returns ``(2,)``."""
    P = np.asarray(positions, dtype=float)
    b = np.asarray(bearings_rad, dtype=float)
    if P.ndim != 2 or P.shape[1] != 2:
        raise ValueError("positions must have shape (M, 2)")
    if b.shape[0] != P.shape[0]:
        raise ValueError("need one bearing per station")
    if P.shape[0] < 2:
        raise ValueError("need at least 2 bearings for a 2-D fix")

    n = np.stack([-np.sin(b), np.cos(b)], axis=1)   # (M, 2) line normals
    c = np.sum(n * P, axis=1)                        # (M,)
    sol, *_ = np.linalg.lstsq(n, c, rcond=None)
    return sol


def triangulate(
    positions: Sequence[Sequence[float]],
    bearings_rad: Sequence[float],
) -> TriangulationResult:
    """Full triangulation with residual, forward-check and geometry conditioning."""
    P = np.asarray(positions, dtype=float)
    b = np.asarray(bearings_rad, dtype=float)
    s = bearings_to_position(P, b)

    # Perpendicular distance of the solution to each bearing line.
    n = np.stack([-np.sin(b), np.cos(b)], axis=1)
    perp = n @ s - np.sum(n * P, axis=1)
    residual = float(np.sqrt(np.mean(perp ** 2)))

    # Is the source in front of each array (positive travel along the bearing)?
    u = np.stack([np.cos(b), np.sin(b)], axis=1)
    t = np.sum((s - P) * u, axis=1)
    forward_ok = [bool(ti > 0) for ti in t]

    # Conditioning of the intersection geometry (large => near-parallel bearings).
    sv = np.linalg.svd(n, compute_uv=False)
    condition = float(sv[0] / sv[-1]) if sv[-1] > 0 else float("inf")

    return TriangulationResult(
        position_m=s,
        residual_m=residual,
        forward_ok=forward_ok,
        condition=condition,
    )
