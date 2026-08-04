"""Live capture from Ettus B210 SDRs via the UHD Python API.

Coherency model
---------------
Each B210 is opened as its *own* MultiUSRP with 2 RX channels. Those two
channels share the device LO and are streamed from a single, time-aligned
``recv`` call, so they are phase-coherent -> a valid 2-element interferometer.

The two B210 devices are opened independently and are NOT synchronized to a
common 10 MHz / PPS reference ("coherent only 2x2"). We therefore never compare
phase *across* devices. Each device catches the same periodic LoRa transmission
on its own and yields its own bearing; the bearings are fused by triangulation.

This module is only needed for live operation and imports ``uhd`` lazily, so the
rest of the package (and the test suite) runs without UHD installed.
"""

from __future__ import annotations

from typing import Dict, List

import numpy as np

from .config import Config, Station


def _require_uhd():
    try:
        import uhd  # type: ignore
    except ImportError as exc:  # pragma: no cover - hardware-only path
        raise ImportError(
            "The UHD Python API is required for live capture. Install Ettus UHD "
            "with Python bindings (see README). It is not needed for simulation."
        ) from exc
    return uhd


class CoherentPair:
    """One B210 streaming its 2 phase-coherent RX channels."""

    def __init__(self, station: Station, signal, uhd_module=None):
        self._uhd = uhd_module or _require_uhd()
        self.station = station
        self.signal = signal
        self._usrp = None
        self._streamer = None

    def open(self) -> None:  # pragma: no cover - hardware-only path
        uhd = self._uhd
        args = f"serial={self.station.serial}" if self.station.serial else ""
        usrp = uhd.usrp.MultiUSRP(args)

        # Lock the second channel's LO/DSP to the first for repeatable inter-
        # channel phase, and tune both channels identically.
        usrp.set_rx_rate(self.signal.sample_rate_hz)
        for ch in (0, 1):
            usrp.set_rx_freq(
                uhd.types.TuneRequest(self.signal.center_freq_hz), ch
            )
            usrp.set_rx_gain(self.signal.gain_db, ch)

        st_args = uhd.usrp.StreamArgs("fc32", "sc16")
        st_args.channels = [0, 1]
        self._streamer = usrp.get_rx_stream(st_args)
        self._usrp = usrp

    def capture(self, n_samples: int) -> np.ndarray:  # pragma: no cover
        """Return a coherent ``(2, n_samples)`` complex64 capture."""
        if self._streamer is None:
            self.open()
        uhd = self._uhd
        streamer = self._streamer

        buff = np.zeros((2, n_samples), dtype=np.complex64)
        md = uhd.types.RXMetadata()

        stream_cmd = uhd.types.StreamCMD(uhd.types.StreamMode.num_done)
        stream_cmd.num_samps = n_samples
        stream_cmd.stream_now = True
        streamer.issue_stream_cmd(stream_cmd)

        max_samps = streamer.get_max_num_samps()
        received = 0
        while received < n_samples:
            recv = streamer.recv(
                buff[:, received:received + max_samps], md, timeout=1.0
            )
            if md.error_code != uhd.types.RXMetadataErrorCode.none:
                raise RuntimeError(f"UHD RX error: {md.error_code}")
            if recv == 0:
                break
            received += recv
        return buff[:, :received]

    def close(self) -> None:  # pragma: no cover - hardware-only path
        self._streamer = None
        self._usrp = None


class DualStationReceiver:
    """Manage the two independent (2x2-coherent) B210 stations."""

    def __init__(self, config: Config, uhd_module=None):
        self.config = config
        self._pairs: List[CoherentPair] = [
            CoherentPair(st, config.signal, uhd_module=uhd_module)
            for st in config.stations
        ]

    def open(self) -> None:  # pragma: no cover - hardware-only path
        for p in self._pairs:
            p.open()

    def capture(self, n_samples: int) -> Dict[str, np.ndarray]:  # pragma: no cover
        """Capture ``n_samples`` from every station.

        The devices are unsynchronized, so the two buffers are not sample-aligned
        in absolute time; this is fine because each device produces its bearing
        independently. For a reliable simultaneous grab, run against a periodic
        LoRa beacon and keep ``n_samples`` long enough to contain a full packet.
        """
        return {p.station.name: p.capture(n_samples) for p in self._pairs}

    def close(self) -> None:  # pragma: no cover - hardware-only path
        for p in self._pairs:
            p.close()
