# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""
Derivative checks for the bipolar AC/DC OPF formulation
(``acdc_bipolar_opf_formulation.NonlinearBipolarOPFProblem``).

The class has two functions that must agree with each other:

* ``update(x)`` -> f(x), g(x), h(x): the model equations (the reference).
* ``get_jacobians_and_hessians()`` -> fx, Gx, Hx, fxx, Gxx, Hxx: their
  hand-written derivatives.

Each test perturbs one variable at a time (x[j] +/- eps), re-evaluates
``update`` and builds the numerical derivative by central differences::

    dg/dx_j ~ (g(x + eps e_j) - g(x - eps e_j)) / (2 eps)

which is then compared with the analytic matrix. On failure the worst entries
are reported with the row / column names given by ``get_x_names``,
``get_g_names`` and ``get_h_names``, so the wrong derivative can be located
directly in ``get_jacobians_and_hessians``.

Same grid, operating point and tolerances as the monopolar checks in
``test_acdc_opf_assumptions.py``. Run from ``src``::

    python -m pytest tests/NonLinearOPF/test_acdc_bipolar_opf.py -v
"""

import os
from typing import List

import numpy as np
import VeraGridEngine.api as gce
from VeraGridEngine.Compilers.circuit_to_data import compile_numerical_circuit_at
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Simulations.OPF.Formulations.acdc_bipolar_opf_formulation import (
    NonlinearBipolarOPFProblem)
from VeraGridEngine.Simulations.PowerFlow.Formulations.pf_generalized_formulation import (
    PfGeneralizedFormulation)
from VeraGridEngine.Simulations.PowerFlow.NumericalMethods.newton_raphson_fx import (
    newton_raphson_fx)

GRIDS = os.path.join('data', 'grids')
OPF_GRID = os.path.join(GRIDS, 'AC-DC OPF.veragrid')

EPS = 1e-6          # finite-difference step
TOL_JAC = 1e-5      # tolerance for fx, Gx, Hx
TOL_HESS = 1e-4     # tolerance for Gxx, Hxx
N_WORST = 10        # entries listed in the failure report


# ----------------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------------

def _solve_generalized_pf(grid):
    """Solve the generalized AC/DC power flow, used as the operating point."""
    options = gce.PowerFlowOptions(gce.SolverType.NR, verbose=0, control_q=False,
                                   retry_with_other_methods=False,
                                   control_taps_phase=True, max_iter=80,
                                   controls_start_tolerance=1e-6)
    nc = gce.compile_numerical_circuit_at(
        grid, t_idx=None, apply_temperature=False,
        branch_tolerance_mode=gce.BranchImpedanceMode.Specified,
        use_stored_guess=False,
        control_taps_modules=options.control_taps_modules,
        control_taps_phase=options.control_taps_phase,
        control_remote_voltage=options.control_remote_voltage)
    island = nc.split_into_islands(consider_hvdc_as_island_links=True)[0]
    logger = Logger()
    qmax, qmin = island.get_reactive_power_limits()
    problem = PfGeneralizedFormulation(
        V0=island.bus_data.Vbus, S0=island.get_power_injections_pu(),
        I0=island.get_current_injections_pu(),
        Y0=island.get_admittance_injections_pu(),
        Qmin=qmin, Qmax=qmax, nc=island, options=options, logger=logger)
    solution = newton_raphson_fx(problem=problem, tol=options.tolerance,
                                 max_iter=options.max_iter,
                                 trust=options.trust_radius, verbose=0,
                                 logger=logger)
    return problem, solution


def _build_problem(path=OPF_GRID, acopf_mode=gce.AcOpfMode.ACOPFstd):
    """Construct a NonlinearBipolarOPFProblem on the AC/DC island."""
    nc = compile_numerical_circuit_at(gce.open_file(path), t_idx=None)
    isl = nc.split_into_islands(ignore_single_node_islands=True,
                                consider_hvdc_as_island_links=True)[0]
    opt = gce.OptimalPowerFlowOptions(ips_method=gce.SolverType.NR,
                                      ips_tolerance=1e-8, acopf_mode=acopf_mode)
    return NonlinearBipolarOPFProblem(
        nc=isl, options=opt, pf_init=True,
        Sbus_pf=nc.bus_data.installed_power[isl.bus_data.original_idx],
        voltage_pf=nc.bus_data.Vbus[isl.bus_data.original_idx], logger=Logger())


def _problem_at_pf_point(path=OPF_GRID):
    """OPF problem with its state set to the converged generalized-PF point."""
    grid = gce.open_file(path)
    pfp, sol = _solve_generalized_pf(grid)
    assert bool(sol.converged)
    Vm = np.abs(sol.V)
    Pt = np.asarray(pfp.Pt_vsc)
    Qt = np.asarray(pfp.Qt_vsc)
    Pf = np.asarray(pfp.Pfp_vsc)
    p = _build_problem(path)
    p.Vm = Vm.copy()
    p.Va = np.angle(sol.V)
    p.Va[p.dc_bus_idx] = 0.0
    p.Pt_vsc = Pt.copy()
    p.Qt_vsc = Qt.copy()
    p.Ifp_vsc = Pf / (Vm[p.F_vsc] * np.cos(p.Va[p.F_vsc]))  # monopolar: Udc = Vdc_p
    p.It_vsc = np.sqrt(Pt * Pt + Qt * Qt) / Vm[p.T_vsc]
    return p, p.var2x().copy()


def _mismatch_report(title: str, analytic, numeric,
                     row_names: List[str], col_names: List[str],
                     tol: float, n_worst: int = N_WORST) -> str:
    """
    Table of the worst analytic vs numeric entries above the tolerance, labelled by name.

    :param title: matrix name shown in the header (e.g. "Gx")
    :param analytic: analytic matrix (2D) or vector (1D)
    :param numeric: finite-difference matrix or vector, same shape
    :param row_names: names of the rows (ignored for 1D inputs)
    :param col_names: names of the columns
    :param tol: only entries with an error above this value are listed
    :param n_worst: number of entries to list
    :return: multi-line report
    """
    a = np.atleast_2d(analytic)
    n = np.atleast_2d(numeric)
    if np.ndim(analytic) == 1:
        row_names = [title]

    err = np.abs(a - n)
    order = np.argsort(err, axis=None)[::-1][:n_worst]
    n_bad = int(np.sum(err > tol))
    lines = [f"{title} mismatch: {n_bad} entries above {tol:.0e} (max error {err.max():.3e}):",
             f"  {'row':<22}{'col':<22}{'analytic':>14}{'numeric':>14}{'error':>12}"]
    for flat in order:
        i, j = np.unravel_index(flat, err.shape)
        if err[i, j] <= tol:
            break
        lines.append(f"  {row_names[i]:<22}{col_names[j]:<22}"
                     f"{a[i, j]:>14.6g}{n[i, j]:>14.6g}{err[i, j]:>12.3e}")
    return "\n".join(lines)


# ----------------------------------------------------------------------------
# Derivative checks
# ----------------------------------------------------------------------------

def test_jacobians_match_finite_difference():
    """
    Every analytic fx, Gx and Hx entry matches central finite differences of
    f, g and h computed with update().
    """
    p, x = _problem_at_pf_point()
    x_names = p.get_x_names()
    g_names = p.get_g_names()
    h_names = p.get_h_names()

    # the report labels are only meaningful if the name lists have the right size
    assert len(x_names) == p.NV
    assert len(g_names) == p.neq
    assert len(h_names) == p.nineq

    lam = np.zeros(p.neq)
    mu = np.zeros(p.nineq)
    p.update(x)
    fx, Gx, Hx, _, _, _ = p.get_jacobians_and_hessians(
        mu=mu, lam=lam, compute_hessians=False)
    Gx = Gx.toarray()
    Hx = Hx.toarray()
    fx = np.asarray(fx).ravel()

    assert Gx.shape == (p.neq, p.NV)
    assert Hx.shape == (p.nineq, p.NV)
    assert fx.shape == (p.NV,)

    Gn = np.zeros((p.neq, p.NV))
    Hn = np.zeros((p.nineq, p.NV))
    fn = np.zeros(p.NV)
    for j in range(p.NV):
        xp = x.copy()
        xp[j] += EPS
        f1, g1, h1 = p.update(xp)
        xm = x.copy()
        xm[j] -= EPS
        f2, g2, h2 = p.update(xm)
        Gn[:, j] = (g1 - g2) / (2 * EPS)
        Hn[:, j] = (h1 - h2) / (2 * EPS)
        fn[j] = (f1 - f2) / (2 * EPS)

    assert np.max(np.abs(Gx - Gn)) < TOL_JAC, _mismatch_report("Gx", Gx, Gn, g_names, x_names, TOL_JAC)
    assert np.max(np.abs(Hx - Hn)) < TOL_JAC, _mismatch_report("Hx", Hx, Hn, h_names, x_names, TOL_JAC)
    assert np.max(np.abs(fx - fn)) < TOL_JAC, _mismatch_report("fx", fx, fn, [], x_names, TOL_JAC)


def test_hessians_match_finite_difference():
    """
    Analytic Gxx = sum(lam_i * d2g_i/dx2) and Hxx = sum(mu_i * d2h_i/dx2) match
    central finite differences of Gx^T lam and Hx^T mu, with random multipliers
    so that every row contributes.
    """
    p, x = _problem_at_pf_point()
    x_names = p.get_x_names()

    rng = np.random.default_rng(0)
    lam = rng.standard_normal(p.neq)
    mu = rng.standard_normal(p.nineq)
    p.update(x)
    _, _, _, _, Gxx, Hxx = p.get_jacobians_and_hessians(
        mu=mu, lam=lam, compute_hessians=True)
    Gxx = Gxx.toarray()
    Hxx = Hxx.toarray()
    assert Gxx.shape == (p.NV, p.NV)
    assert Hxx.shape == (p.NV, p.NV)
    assert np.allclose(Gxx, Gxx.T, atol=1e-7), _mismatch_report(
        "Gxx vs Gxx^T", Gxx, Gxx.T, x_names, x_names, 1e-7)

    Gn = np.zeros((p.NV, p.NV))
    Hn = np.zeros((p.NV, p.NV))
    for j in range(p.NV):
        xp = x.copy()
        xp[j] += EPS
        p.update(xp)
        _, Gp, Hp, _, _, _ = p.get_jacobians_and_hessians(
            mu=mu, lam=lam, compute_hessians=False)
        xm = x.copy()
        xm[j] -= EPS
        p.update(xm)
        _, Gm, Hm, _, _, _ = p.get_jacobians_and_hessians(
            mu=mu, lam=lam, compute_hessians=False)
        Gn[:, j] = (Gp.T.dot(lam) - Gm.T.dot(lam)) / (2 * EPS)
        Hn[:, j] = (Hp.T.dot(mu) - Hm.T.dot(mu)) / (2 * EPS)

    assert np.max(np.abs(Gxx - Gn)) < TOL_HESS, _mismatch_report("Gxx", Gxx, Gn, x_names, x_names, TOL_HESS)
    assert np.max(np.abs(Hxx - Hn)) < TOL_HESS, _mismatch_report("Hxx", Hxx, Hn, x_names, x_names, TOL_HESS)
