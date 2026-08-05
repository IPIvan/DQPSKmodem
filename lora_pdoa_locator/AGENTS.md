# AGENTS.md — lora_pdoa_locator

Context for AI coding agents (Codex CLI, etc.) continuing this project.

## What this is

Localization of a LoRa radio source by **phase-difference-of-arrival (PDOA)**
using **two Ettus B210** SDRs. Self-contained under `lora_pdoa_locator/`.

## The one constraint everything follows from: "coherent only 2×2"

* Each B210 has **2 phase-coherent RX channels** (shared LO) → one device is a
  2-element interferometer that measures a **bearing** (angle of arrival).
* The **two B210 devices are NOT coherent** with each other (no shared 10 MHz /
  PPS). So we never compare phase across devices; each device makes its own
  bearing and the two bearings from known positions are fused by
  **triangulation** into an (x, y) fix.
* Because devices are unsynchronized they need not sample the same instant —
  each just has to catch the same (periodic) LoRa packet. Do not "fix" this by
  assuming cross-device sample alignment; the architecture deliberately avoids it.

## Physics (do not re-derive — reuse these)

Interferometer, spacing `d`, wavelength `λ = c/f`, angle `ψ` from baseline:

```
Δφ = (2π/λ)·d·cos(ψ)            →     cos(ψ) = Δφ·λ / (2π·d)
```

* Inter-channel phase estimate: `Δφ = angle(Σ conj(x1)·x2)` (coherent over the
  whole burst; robust at low SNR). Common LO ⇒ CFO cancels in this product.
* Keep `d ≤ λ/2` or the phase wraps (config validator warns).
* Bearing has a left/right mirror ambiguity resolved by the configured
  `boresight` (source assumed on the boresight side).
* Triangulation: source on ray `Pᵢ + t·(cos βᵢ, sin βᵢ)`; least-squares crossing
  of the two rays (`triangulation.py`).
* Fix accuracy scales ~ `σ_θ·R²/B` (bearing error × range² / baseline) — the
  baseline dominates; short baselines only localize near targets.

## Geometry conventions

Local ENU frame: **+x = East, +y = North, metres**; angles CCW from +x.
Config angles are in **degrees**, converted to radians inside the code.
`boresight_deg` = direction the array faces (= array normal). Baseline =
boresight − 90°.

## Module map (`lora_pdoa/`)

| File | Responsibility |
|------|----------------|
| `config.py` | JSON config → `Config`/`Station`; `validate()` warnings |
| `dsp.py` | phase-diff estimator, coherence quality, robust burst detector |
| `aoa.py` | phase diff → bearing (ambiguity resolution, λ/2 helper) |
| `triangulation.py` | bearings → (x,y) LS fix, residual, forward-check, GDOP |
| `pipeline.py` | `Locator`: captures → per-station bearing → position |
| `receiver.py` | live UHD capture of two B210s (2 coh. ch each) — `uhd` lazy |
| `simulate.py` | synthetic LoRa chirp scene generator |
| `viz.py` | map plot (stations, bearing arrows, source) — `matplotlib` lazy |

Entry points: `scripts/run_locator.py` (live or `--simulate`, `--plot`),
`scripts/calibrate.py` (per-device inter-channel phase offset).

## How to run

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# simulate + map, no hardware:
python scripts/run_locator.py --config config/stations.example.json \
    --simulate 30 40 --snr 20 --plot map.png

python -m pytest -q          # 20 tests, must pass without hardware
```

## Conventions / invariants (keep these)

* **Core depends on numpy only.** `matplotlib` (viz) and `uhd` (receiver) are
  **imported lazily** so the pipeline and the whole test suite run without them.
* **Tests must run without hardware and without matplotlib** (viz tests use
  `pytest.importorskip`). Never make the core import `uhd` or `matplotlib` at
  module top level.
* The pipeline is hardware-agnostic: it takes `{station_name: (2, N) complex}`
  captures. Drive new sources (files, other SDRs) by producing that dict.
* Keep angles/units consistent with the conventions above; add a test when you
  touch the DSP/geometry math.

## Backlog / good next steps

* **Uncertainty ellipse** on the map from `σ_θ` + geometry (Jacobian / GDOP);
  visualize when the baseline is too short for the range.
* **Preamble de-chirp** front end (`preamble.py`): correlate LoRa up-chirps for
  low-SNR detection + timing/CFO sync, feeding a cleaner window to
  `estimate_phase_difference`. See README "why only the preamble".
* **3+ stations**: pipeline already triangulates N bearings; add configs/tests
  and make residual meaningful (with 2 stations it is always ~0).
* **Packaging**: add `pyproject.toml` + console_scripts entry point so it runs
  as `lora-locate ...` instead of `python scripts/...`.
* **Real-map overlay**: optional geographic (lat/lon) frame + OSM tiles.
* **Bearings-only tracking**: fuse bearings over time / platform motion for a
  synthetic long baseline (better with limited hardware — see the trade-off
  discussion in the project history).

## Gotchas

* With **2 stations** two lines always cross exactly ⇒ `residual ≈ 0`; use the
  vs-truth error in simulation as the accuracy metric, not residual.
* Example spacing is 0.16 m (just under λ/2 at 868.1 MHz ≈ 0.173 m).
* Don't commit `config/stations.json` (device serials) — it is gitignored;
  `config/stations.example.json` is the template.
