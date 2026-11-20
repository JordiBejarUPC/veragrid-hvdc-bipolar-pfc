import numpy as np
import math
from numpy import nan
from VeraGridEngine.Utils.Symbolic.symbolic import heaviside_num as _heaviside

def audit_numba_comp_circle(vrs, diff, vprms, cprms):
    vars = vrs
    out = np.zeros(1, dtype=np.float64)
    out[0] = vrs[0] - (_heaviside(vrs[1] ** 2.0 - vrs[2] ** 2.0 - 1e-06) * np.sqrt(vrs[1] ** 2.0 - vrs[2] ** 2.0) + (1.0 - _heaviside(vrs[1] ** 2.0 - vrs[2] ** 2.0 - 1e-06)) * 0.0)
    return out