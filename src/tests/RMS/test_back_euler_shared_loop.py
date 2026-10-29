"""Backward Euler formulations use one integration and Newton policy."""

import numpy as np
from scipy import sparse
from unittest.mock import Mock
from VeraGridEngine.Simulations.Rms.numerical import back_euler_fx

from VeraGridEngine.Simulations.Rms.numerical.back_euler_fx import (
    BackEulerImplicitIntegration,
)
def test_linear_fallback_reaches_lsqr_after_failed_direct_and_regularized_solves(monkeypatch):
    calls = Mock()
    direct = Mock(side_effect=RuntimeError("singular"))
    regularized = Mock(return_value=np.array([np.nan]))
    least_squares = Mock(return_value=(np.array([2.0]),))
    calls.attach_mock(direct, "direct")
    calls.attach_mock(regularized, "regularized")
    calls.attach_mock(least_squares, "lsqr")

    monkeypatch.setattr(back_euler_fx, "solve_rms_newton_correction", direct)
    monkeypatch.setattr(back_euler_fx.sp.linalg, "spsolve", regularized)
    monkeypatch.setattr(back_euler_fx.sp.linalg, "lsqr", least_squares)
    solver = BackEulerImplicitIntegration.__new__(BackEulerImplicitIntegration)
    solver._sparse_solver_backend_provider = None
    correction = solver._solve_linear_correction(sparse.csc_matrix([[1.0]]), np.array([1.0]), None)
    np.testing.assert_array_equal(correction, [2.0])
    assert [call[0] for call in calls.mock_calls] == ["direct", "regularized", "regularized", "lsqr"]
