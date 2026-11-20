import numpy as np
import math
from numpy import nan
from VeraGridEngine.Utils.Symbolic.symbolic import heaviside_num as _heaviside

def audit_numba_comp_vector_circle(vrs, diff, vprms, cprms):
    vars = vrs
    n_models = vars.shape[1]
    out = np.zeros((1, n_models), dtype=np.float64)
    out[0, :] = vrs[0,:] - (_heaviside(vrs[1,:] ** 2.0 - vrs[2,:] ** 2.0 - 1e-06) * np.sqrt(vrs[1,:] ** 2.0 - vrs[2,:] ** 2.0) + (1.0 - _heaviside(vrs[1,:] ** 2.0 - vrs[2,:] ** 2.0 - 1e-06)) * 0.0)
    return out