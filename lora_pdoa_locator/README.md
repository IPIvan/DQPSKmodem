# LoRa PDOA Locator

Locate a LoRa radio source (a "LoRa dongle" transmitter) by the **phase-difference
of arrival (PDOA)** method, using **two Ettus B210** SDRs.

## Coherency model — "coherent only 2×2"

The whole design follows from one hardware constraint: each B210 is phase-coherent
across its **2 RX channels**, but the **two B210 devices are not coherent with each
other** (no shared 10 MHz / PPS reference between them).

```
        B210  #A  (2 coherent RX)            B210  #B  (2 coherent RX)
        ant1 ── ant2   spacing d             ant1 ── ant2   spacing d
             \  /                                  \  /
              \/  phase interferometer              \/  phase interferometer
           bearing β_A  ───────┐          ┌─────── bearing β_B
                                │          │
                                ▼          ▼
                        triangulate the two bearings  →  (x, y) of the source
```

* **Within one B210 (2×2 coherent):** the two antennas form a phase
  interferometer. The measured inter-channel phase difference gives the **angle
  of arrival (bearing)** of the source relative to that array.
* **Across the two B210s (not coherent):** we never compare phase between
  devices. Instead each device independently produces a bearing, and the two
  bearings from two known positions are crossed by **triangulation** to fix the
  source location.

Because the devices are unsynchronized, they do **not** need to sample the same
instant — each just has to catch the same (periodic) LoRa transmission and solve
its own bearing. This is exactly what "coherent only 2×2" allows and no more.

## The physics

For a 2-element array with spacing `d` and wavelength `λ = c/f`, a far-field
plane wave arriving at angle `ψ` from the antenna baseline produces an
inter-channel phase difference

```
Δφ = (2π / λ) · d · cos(ψ)
```

Inverting gives `cos(ψ) = Δφ·λ / (2π·d)`. The source then lies along the bearing
`ψ` off the baseline; the configured **boresight** resolves the left/right mirror
ambiguity. Keep **`d ≤ λ/2`** to avoid phase-wrap ambiguity (the config
validator warns otherwise).

A source at position **s** seen from station `i` at **Pᵢ** with bearing `βᵢ` lies
on the ray `Pᵢ + t·(cos βᵢ, sin βᵢ)`. Two such rays are crossed in the
least-squares sense to estimate **s** (`triangulation.py`).

## Layout

```
lora_pdoa_locator/
├── lora_pdoa/
│   ├── config.py         # JSON config: signal + per-station geometry & calibration
│   ├── dsp.py            # phase-difference estimator + robust burst detector
│   ├── aoa.py            # phase difference  → bearing (with ambiguity resolution)
│   ├── triangulation.py  # bearings          → (x, y) least-squares fix
│   ├── pipeline.py       # capture           → per-station bearing → position
│   ├── receiver.py       # live UHD capture from two B210s (2 coherent ch each)
│   ├── simulate.py       # synthetic LoRa scene generator (no hardware needed)
│   └── viz.py            # map plot: stations, bearing arrows, source fix
├── scripts/
│   ├── run_locator.py    # main entry point (live or --simulate)
│   └── calibrate.py      # measure each B210's inter-channel phase offset
├── config/stations.example.json
└── tests/                # pytest suite, runs fully without hardware
```

## Quick start (no hardware)

```bash
pip install -r requirements.txt          # numpy + pytest

# Simulate a source at (30, 40) m at 20 dB SNR and locate it:
python scripts/run_locator.py --config config/stations.example.json \
    --simulate 30 40 --snr 20

# ...and save a map (stations + bearing arrows + source fix) to a PNG:
python scripts/run_locator.py --config config/stations.example.json \
    --simulate 30 40 --snr 20 --plot map.png

# Run the test suite:
python -m pytest tests/ -q
```

The `--plot` map draws each B210 station as a triangle with a dotted boresight
arrow, a solid **bearing arrow** along its measured angle of arrival, and the
triangulated source as a star (with the true position as an open circle in
simulation). The two bearing arrows visibly cross at the source:

```
       ★  source (bearing arrows cross here)
      /  \
     /    \
    ▲      ▲
    A      B
```

`plot_scene(config, result, source_true=..., out_path=...)` in `lora_pdoa.viz`
is also callable directly from your own code.

Example output:

```
[sim] true source at x=+30.0 m, y=+40.0 m, SNR=20 dB
  [A] bearing= +53.08 deg  dphi=+108.33 deg  quality=0.99
  [B] bearing=+126.84 deg  dphi=-108.13 deg  quality=0.99
  => source at x=+30.0 m, y=+40.0 m (residual=0.00 m, GDOP~1.3)
```

## Field procedure (live)

1. **Build two 2-element arrays.** Each B210 drives two matched antennas spaced
   `d ≤ λ/2` apart, connected to RX A and RX B with equal-length cables.
2. **Survey the geometry.** Put each station's `position_m`, `boresight_deg`
   (the direction it faces) and `antenna_spacing_m` into a JSON config
   (copy `config/stations.example.json`). Use a common local frame: +x East,
   +y North, metres.
3. **Calibrate each device.** Split one common signal into both RX inputs and run
   `python scripts/calibrate.py --config config/stations.json`; paste the printed
   `phase_cal_rad` into each station. This removes the B210's fixed start-up
   inter-channel offset.
4. **Set the signal.** `center_freq_hz` to your LoRa channel (e.g. 868.1 MHz EU,
   915 MHz US, 433 MHz), `sample_rate_hz` wide enough for the LoRa bandwidth.
5. **Locate.** `python scripts/run_locator.py --config config/stations.json`.

## Accuracy notes & limitations

* **Bearing precision** improves with SNR, integration length (`--nsamps`), and a
  wider (but still ≤ λ/2) baseline. The energy detector integrates the whole
  burst coherently, so even weak LoRa packets give a stable phase.
* **Geometry matters.** Two nearly-parallel bearings give a poor crossing; the
  reported `GDOP` (condition number) flags this. Place the two stations so the
  source is seen from well-separated angles.
* **Front/back & mirror ambiguity** of a single 2-element array is resolved only
  by the configured boresight — point each array roughly toward the search area.
* **Simplifications:** 2-D fix (co-planar), plane-wave/far-field assumption,
  energy-based burst detection (a LoRa preamble de-chirp could raise sensitivity
  further). These are called out in the code where they apply.

## Relationship to this repository

This project is self-contained under `lora_pdoa_locator/` and shares the
repository's SDR / GNU Radio theme (the existing π/4-DQPSK modem). It uses UHD
directly rather than a GNU Radio flowgraph because the multi-device,
2×2-coherent capture and custom phase processing are clearer as plain Python.
```
