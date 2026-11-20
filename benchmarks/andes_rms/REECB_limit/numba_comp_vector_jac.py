import numpy as np
import math
from numpy import nan
from VeraGridEngine.Utils.Symbolic.symbolic import heaviside_num as _heaviside

def audit_numba_comp_vector_jac_filler(vrs, diff, vprms, cprms, h, data_out):
    vars = vrs
    data_out[0, :] = 1.0
    data_out[1, :] = -(_heaviside(vrs[1,:] ** 2.0 - vrs[2,:] ** 2.0 - 1e-06) * (2.0 * vrs[1,:] / ((_heaviside(2 * np.sqrt(vrs[1,:] ** 2.0 - vrs[2,:] ** 2.0)) + _heaviside(-(2 * np.sqrt(vrs[1,:] ** 2.0 - vrs[2,:] ** 2.0)))) * (2 * np.sqrt(vrs[1,:] ** 2.0 - vrs[2,:] ** 2.0)) + (1.0 - (_heaviside(2 * np.sqrt(vrs[1,:] ** 2.0 - vrs[2,:] ** 2.0)) + _heaviside(-(2 * np.sqrt(vrs[1,:] ** 2.0 - vrs[2,:] ** 2.0)))))) * _heaviside(vrs[1,:] ** 2.0 - vrs[2,:] ** 2.0)))
    data_out[2, :] = -(_heaviside(vrs[1,:] ** 2.0 - vrs[2,:] ** 2.0 - 1e-06) * (-(2.0 * vrs[2,:]) / ((_heaviside(2 * np.sqrt(vrs[1,:] ** 2.0 - vrs[2,:] ** 2.0)) + _heaviside(-(2 * np.sqrt(vrs[1,:] ** 2.0 - vrs[2,:] ** 2.0)))) * (2 * np.sqrt(vrs[1,:] ** 2.0 - vrs[2,:] ** 2.0)) + (1.0 - (_heaviside(2 * np.sqrt(vrs[1,:] ** 2.0 - vrs[2,:] ** 2.0)) + _heaviside(-(2 * np.sqrt(vrs[1,:] ** 2.0 - vrs[2,:] ** 2.0)))))) * _heaviside(vrs[1,:] ** 2.0 - vrs[2,:] ** 2.0)))