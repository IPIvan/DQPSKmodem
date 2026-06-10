"""
Embedded Python Blocks:

Each time this file is saved, GRC will instantiate the first class it finds
to get ports and parameters of your block. The arguments to __init__  will
be the parameters. All of them are required to have default values!
"""
# pi/4 DQPSK differential encoder / created by Ivan Penchev Ivanov aka IP_Ivanov
import numpy as np
from gnuradio import gr


class blk(gr.sync_block):
    """pi/4 DQPSK differential encoder.

    Differentially encodes a stream of unit-magnitude phase-transition
    symbols by forming the running (cumulative) complex product:

        out[n] = out[n-1] * in[n]

    The previous output sample is carried across work() calls so the
    encoding is continuous over the whole stream.
    """

    def __init__(self, example_param=1.0):  # only default arguments here
        """arguments to this function show up as parameters in GRC"""
        gr.sync_block.__init__(
            self,
            name='pi/4 DiffEncoder',   # will show up in GRC
            in_sig=[np.complex64],
            out_sig=[np.complex64]
        )
        # Kept for GRC interface compatibility; not used by the encoder.
        self.example_param = example_param
        # Process in blocks of 256 samples (matches the upstream symbol rate).
        self.set_output_multiple(256)
        # Initial reference symbol (phase = 0) carried across work() calls.
        self.last_output_item = np.complex64(1.0)

    def work(self, input_items, output_items):
        # Differential encoding is a running product. np.cumprod does the
        # whole block at once, seeded with the carried-over last output.
        out = self.last_output_item * np.cumprod(input_items[0])

        # Re-normalise to the unit circle so floating-point rounding does
        # not let the magnitude drift over long-running streams.
        out /= np.abs(out)

        output_items[0][:] = out
        self.last_output_item = out[-1]
        return len(out)
