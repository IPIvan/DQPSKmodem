"""Map plot of the localization result: stations, bearing arrows, source fix.

matplotlib is imported lazily so the rest of the package (and the test suite)
runs without it. Use a non-interactive backend when only saving to file.
"""

from __future__ import annotations

import math
from typing import Optional, Sequence

import numpy as np

from .config import Config
from .pipeline import LocationResult

# A distinct colour per station (cycled if more than provided).
_STATION_COLORS = ["#1f77b4", "#d62728", "#2ca02c", "#9467bd", "#ff7f0e"]


def _require_mpl(save_only: bool):
    try:
        import matplotlib  # type: ignore
        if save_only:
            matplotlib.use("Agg")  # headless: render to file without a display
        import matplotlib.pyplot as plt  # type: ignore
    except ImportError as exc:  # pragma: no cover - optional dependency
        raise ImportError(
            "matplotlib is required for plotting. Install it with "
            "`pip install matplotlib` (not needed for the core pipeline)."
        ) from exc
    return plt


def plot_scene(
    config: Config,
    result: LocationResult,
    source_true: Optional[Sequence[float]] = None,
    out_path: Optional[str] = None,
    show: bool = False,
    title: Optional[str] = None,
):
    """Draw a top-down map of the localization.

    * Each station is a coloured marker with a short arrow showing its boresight.
    * Each detected station emits a bearing **arrow** along its measured angle of
      arrival; the arrows cross at the estimated source.
    * The triangulated source is a star; an optional ``source_true`` (e.g. from
      the simulator) is drawn as an open circle, with an error line between them.

    Returns the matplotlib Figure. Saves to ``out_path`` if given.
    """
    plt = _require_mpl(save_only=out_path is not None and not show)

    by_name = {s.name: s for s in config.stations}
    fixes = {f.name: f for f in result.fixes}

    # Collect all points of interest to frame the view.
    pts = [np.asarray(s.position_m, float) for s in config.stations]
    if result.ok:
        pts.append(np.asarray(result.position_m, float))
    if source_true is not None:
        pts.append(np.asarray(source_true, float))
    pts = np.asarray(pts)

    lo = pts.min(axis=0)
    hi = pts.max(axis=0)
    span = float(max(hi[0] - lo[0], hi[1] - lo[1], 1.0))
    margin = 0.2 * span

    fig, ax = plt.subplots(figsize=(7.5, 7.5))

    # Arrow length: reach a bit past the estimated source so the crossing shows.
    def _arrow_len(station_pos):
        if result.ok:
            d = float(np.hypot(*(np.asarray(result.position_m) - station_pos)))
            return max(d * 1.1, 0.25 * span)
        return 0.6 * span

    boresight_len = 0.12 * span

    for i, station in enumerate(config.stations):
        color = _STATION_COLORS[i % len(_STATION_COLORS)]
        p = np.asarray(station.position_m, float)

        # Station marker + label.
        ax.plot(p[0], p[1], "^", color=color, markersize=12,
                markeredgecolor="black", zorder=5)
        ax.annotate(f"  {station.name}", p, color=color, fontweight="bold",
                    fontsize=11, zorder=6)

        # Boresight indicator (thin dashed arrow — the direction the array faces).
        b = station.boresight_rad
        ax.annotate(
            "", xy=(p[0] + boresight_len * math.cos(b),
                    p[1] + boresight_len * math.sin(b)),
            xytext=(p[0], p[1]),
            arrowprops=dict(arrowstyle="->", color=color, lw=1.0, ls=":",
                            alpha=0.7),
            zorder=3,
        )

        # Bearing arrow (the measured angle of arrival).
        fix = fixes.get(station.name)
        if fix is not None and fix.detected:
            L = _arrow_len(p)
            tip = (p[0] + L * math.cos(fix.bearing_rad),
                   p[1] + L * math.sin(fix.bearing_rad))
            ax.annotate(
                "", xy=tip, xytext=(p[0], p[1]),
                arrowprops=dict(arrowstyle="-|>", color=color, lw=2.2,
                                alpha=0.9),
                zorder=4,
            )
            ax.annotate(f"{fix.bearing_deg:+.1f}°",
                        (p[0] + 0.45 * L * math.cos(fix.bearing_rad),
                         p[1] + 0.45 * L * math.sin(fix.bearing_rad)),
                        color=color, fontsize=9, zorder=6)

    # True source (simulation reference).
    if source_true is not None:
        st = np.asarray(source_true, float)
        ax.plot(st[0], st[1], "o", markersize=13, markerfacecolor="none",
                markeredgecolor="black", markeredgewidth=1.6,
                label="true source", zorder=7)

    # Estimated source.
    if result.ok:
        s = np.asarray(result.position_m, float)
        ax.plot(s[0], s[1], "*", markersize=20, color="gold",
                markeredgecolor="black", markeredgewidth=1.0,
                label="estimated source", zorder=8)
        if source_true is not None:
            st = np.asarray(source_true, float)
            ax.plot([s[0], st[0]], [s[1], st[1]], "k--", lw=1.0, alpha=0.6,
                    zorder=2)
            err = float(np.hypot(*(s - st)))
            ax.annotate(f"  err {err:.1f} m",
                        0.5 * (s + st), fontsize=9, color="black", zorder=9)

    ax.set_xlim(lo[0] - margin, hi[0] + margin)
    ax.set_ylim(lo[1] - margin, hi[1] + margin)
    ax.set_aspect("equal", adjustable="box")
    ax.grid(True, ls=":", alpha=0.5)
    ax.set_xlabel("x / East (m)")
    ax.set_ylabel("y / North (m)")

    if title is None:
        if result.ok and result.triangulation is not None:
            title = (f"LoRa PDOA fix  —  residual "
                     f"{result.triangulation.residual_m:.2f} m, "
                     f"GDOP ~{result.triangulation.condition:.1f}")
        else:
            title = "LoRa PDOA — no fix (need >= 2 detected stations)"
    ax.set_title(title)
    handles, labels = ax.get_legend_handles_labels()
    if labels:
        ax.legend(loc="best", fontsize=9)
    fig.tight_layout()

    if out_path is not None:
        fig.savefig(out_path, dpi=130)
    if show:  # pragma: no cover - interactive only
        plt.show()
    return fig
