#!/usr/bin/env python3
"""Measure the fixed inter-channel phase offset of each B210.

Every B210 starts up with an unknown, constant phase difference between its two
RX channels (independent ADC/DSP start-up, cabling). This offset must be removed
before a phase difference means an angle.

Procedure (per device):
    1. Feed the SAME signal into both RX inputs: split a CW tone (or the antenna
       feed) with a matched power splitter and equal-length cables. The true
       inter-channel phase difference is then 0.
    2. Run this script. Whatever phase it measures IS the calibration offset.
    3. Copy the printed `phase_cal_rad` value into that station's config entry.

Re-run after any retune or power-cycle if you need best accuracy.
"""

from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from lora_pdoa.config import load_config                       # noqa: E402
from lora_pdoa.dsp import (                                     # noqa: E402
    detect_burst, estimate_phase_difference, phase_difference_quality, slice_burst,
)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    ap.add_argument("--nsamps", type=int, default=32768)
    ap.add_argument("--station", help="calibrate only this station name")
    args = ap.parse_args()

    config = load_config(args.config)
    from lora_pdoa.receiver import CoherentPair

    import math
    for st in config.stations:
        if args.station and st.name != args.station:
            continue
        pair = CoherentPair(st, config.signal)
        pair.open()
        try:
            cap = pair.capture(args.nsamps)
        finally:
            pair.close()

        span = detect_burst(cap, threshold_db=3.0)
        if span is not None:
            cap = slice_burst(cap, span)
        dphi = estimate_phase_difference(cap[0], cap[1])
        q = phase_difference_quality(cap[0], cap[1])
        print(f"[{st.name}] phase_cal_rad = {dphi:+.6f}  "
              f"({math.degrees(dphi):+.2f} deg)  coherence={q:.3f}")
        if q < 0.9:
            print(f"[{st.name}] WARNING low coherence — check the common-signal "
                  f"injection before trusting this value", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
