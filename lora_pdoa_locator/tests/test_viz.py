import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from lora_pdoa.config import Config, SignalConfig, Station
from lora_pdoa.pipeline import Locator
from lora_pdoa.simulate import synth_scene

matplotlib = pytest.importorskip("matplotlib")  # skip whole module if absent


def _config():
    signal = SignalConfig(center_freq_hz=868.1e6, sample_rate_hz=2e6, gain_db=40)
    spacing = signal.wavelength_m / 2
    return Config(
        signal=signal,
        stations=[
            Station("A", "A", (0.0, 0.0), 90.0, spacing),
            Station("B", "B", (60.0, 0.0), 90.0, spacing),
        ],
    )


def test_plot_scene_writes_png(tmp_path):
    matplotlib.use("Agg")
    from lora_pdoa.viz import plot_scene

    config = _config()
    source = (30.0, 40.0)
    captures = synth_scene(config, source, n_samples=8192, snr_db=30, seed=1)
    result = Locator(config).locate(captures)
    assert result.ok

    out = tmp_path / "map.png"
    fig = plot_scene(config, result, source_true=source, out_path=str(out))
    assert out.exists() and out.stat().st_size > 0

    import matplotlib.pyplot as plt
    plt.close(fig)


def test_plot_scene_handles_no_fix(tmp_path):
    matplotlib.use("Agg")
    from lora_pdoa.viz import plot_scene

    config = _config()
    rng = np.random.default_rng(0)
    noise = (0.001 * (rng.normal(size=(2, 4096))
                      + 1j * rng.normal(size=(2, 4096)))).astype(np.complex64)
    result = Locator(config).locate({"A": noise, "B": noise})
    assert not result.ok

    out = tmp_path / "nofix.png"
    fig = plot_scene(config, result, out_path=str(out))  # must not raise
    assert out.exists()

    import matplotlib.pyplot as plt
    plt.close(fig)
