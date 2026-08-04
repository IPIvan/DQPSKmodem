import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from lora_pdoa.triangulation import bearings_to_position, triangulate


def test_two_bearings_cross_at_known_point():
    # Two stations on the x-axis; a source directly above the midpoint.
    p1 = (0.0, 0.0)
    p2 = (100.0, 0.0)
    source = (50.0, 50.0)

    def bearing(p):
        return math.atan2(source[1] - p[1], source[0] - p[0])

    b1, b2 = bearing(p1), bearing(p2)
    est = bearings_to_position([p1, p2], [b1, b2])
    assert np.allclose(est, source, atol=1e-6)


def test_triangulate_reports_forward_and_residual():
    p1 = (0.0, 0.0)
    p2 = (80.0, 0.0)
    source = (20.0, 40.0)

    def bearing(p):
        return math.atan2(source[1] - p[1], source[0] - p[0])

    res = triangulate([p1, p2], [bearing(p1), bearing(p2)])
    assert np.allclose(res.position_m, source, atol=1e-6)
    assert res.residual_m < 1e-6
    assert all(res.forward_ok)
    assert np.isfinite(res.condition)


def test_near_parallel_bearings_have_high_condition():
    # Both stations look almost the same direction => ill-conditioned geometry.
    p1 = (0.0, 0.0)
    p2 = (1.0, 0.0)
    source = (0.5, 10000.0)

    def bearing(p):
        return math.atan2(source[1] - p[1], source[0] - p[0])

    res = triangulate([p1, p2], [bearing(p1), bearing(p2)])
    assert res.condition > 50.0
