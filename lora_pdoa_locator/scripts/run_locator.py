#!/usr/bin/env python3
"""Locate a LoRa source from two B210 stations, or from a simulated scene.

Live capture (needs UHD + two B210s):
    python scripts/run_locator.py --config config/stations.json

Simulation (no hardware, for testing the geometry / config):
    python scripts/run_locator.py --config config/stations.example.json \
        --simulate 30 40 --snr 20
"""

from __future__ import annotations

import argparse
import os
import sys

# Allow running straight from the repo without installing the package.
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from lora_pdoa.config import load_config          # noqa: E402
from lora_pdoa.pipeline import Locator             # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True, help="path to stations JSON config")
    ap.add_argument("--nsamps", type=int, default=8192,
                    help="samples to capture per station (default 8192)")
    ap.add_argument("--threshold-db", type=float, default=6.0,
                    help="burst-detector margin above noise floor (dB)")
    ap.add_argument("--simulate", nargs=2, type=float, metavar=("X", "Y"),
                    help="skip hardware; simulate a source at X Y metres")
    ap.add_argument("--snr", type=float, default=20.0,
                    help="simulated SNR in dB (with --simulate)")
    ap.add_argument("--seed", type=int, default=None,
                    help="RNG seed for the simulator")
    ap.add_argument("--plot", metavar="PATH",
                    help="save a map (stations, bearing arrows, source) to PATH")
    args = ap.parse_args()

    config = load_config(args.config)
    for w in config.validate():
        print(f"[warn] {w}", file=sys.stderr)

    if args.simulate is not None:
        from lora_pdoa.simulate import synth_scene
        captures = synth_scene(
            config, args.simulate, n_samples=args.nsamps,
            snr_db=args.snr, seed=args.seed,
        )
        print(f"[sim] true source at x={args.simulate[0]:+.1f} m, "
              f"y={args.simulate[1]:+.1f} m, SNR={args.snr:.0f} dB")
    else:
        from lora_pdoa.receiver import DualStationReceiver
        rx = DualStationReceiver(config)
        rx.open()
        try:
            captures = rx.capture(args.nsamps)
        finally:
            rx.close()

    locator = Locator(config, threshold_db=args.threshold_db)
    result = locator.locate(captures)
    print(result.summary())

    if args.plot:
        from lora_pdoa.viz import plot_scene
        source_true = args.simulate if args.simulate is not None else None
        plot_scene(config, result, source_true=source_true, out_path=args.plot)
        print(f"[plot] saved map to {args.plot}")

    return 0 if result.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
