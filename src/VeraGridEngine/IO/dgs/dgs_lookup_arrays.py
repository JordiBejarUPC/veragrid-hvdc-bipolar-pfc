"""Symbolic forms of native PowerFactory lookup arrays."""
import math

from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, heaviside


def linear_lookup_expression(argument: Expr, points: list[list[float]]) -> Expr:
    """Build PF lapprox: linear intervals with constant endpoint extrapolation.

    Strictly increasing knots give continuous interpolation and an exact symbolic
    derivative on each interval. Repeated knots require separate native evidence.
    """
    if len(points) < 2 or any(len(point) != 2 for point in points):
        raise ValueError('Linear lookup requires at least two x/y points')
    if not all(math.isfinite(value) for point in points for value in point):
        raise ValueError('Linear lookup points must be finite')
    if any(right[0] <= left[0] for left, right in zip(points, points[1:])):
        raise ValueError('Linear lookup requires strictly increasing knots')
    slopes = [(right[1] - left[1]) / (right[0] - left[0])
              for left, right in zip(points, points[1:])]
    result: Expr = Const(points[0][1])
    previous_slope = 0.0
    for point, slope in zip(points, slopes + [0.0]):
        offset = argument - Const(point[0])
        result = result + Const(slope - previous_slope) * offset * heaviside(offset)
        previous_slope = slope
    return result
