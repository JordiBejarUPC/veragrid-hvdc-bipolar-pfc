# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
import numpy as np
import pandas as pd
import timeit
from typing import List, Tuple, Union
from scipy import sparse as sp
from scipy.sparse import csc_matrix as csc
from scipy.sparse import lil_matrix

from VeraGridEngine import ShuntControlMode
from VeraGridEngine.Utils.Sparse.csc_numba import csc_diagonal_from_array, csc_diagonal_from_complex_array
from VeraGridEngine.Compilers.circuit_to_data import NumericalCircuit
from VeraGridEngine.Simulations.PowerFlow.NumericalMethods.common_functions import (compute_power, polar_to_rect)
from VeraGridEngine.Simulations.OPF.opf_options import OptimalPowerFlowOptions
from VeraGridEngine.enumerations import AcOpfMode, BusMode, TapPhaseControl, TapModuleControl, ShuntControlMode
from VeraGridEngine.basic_structures import Vec, CxVec, IntVec, Logger, csr_matrix, csc_matrix
from VeraGridEngine.Simulations.PowerFlow.NumericalMethods.common_functions import get_Sf, get_St
from VeraGridEngine.Simulations.OPF.NumericalMethods.newton_raphson_ips_fx import IpsSolution
from VeraGridEngine.Simulations.OPF.Formulations.NonLinear.ac_opf_problem import NonlinearOPFResults


def diags(array: Vec | CxVec) -> csc_matrix:
    """
    Build a scipy CSC diagonal matrix from an array, storing every diagonal entry (zeros included).
    It reproduces the legacy ``VeraGridEngine.Utils.Sparse.csc.diags`` removed upstream, which this
    formulation builds its scipy-based derivatives with.
    :param array: real or complex diagonal values
    :return: CSC matrix (len(array) x len(array))
    """
    m: int = len(array)

    # keep the complex dtype when the diagonal is complex, otherwise build a real matrix
    if array.dtype == complex:
        return csc_matrix(csc_diagonal_from_complex_array(array), shape=(m, m))
    else:
        return csc_matrix(csc_diagonal_from_array(array), shape=(m, m))


class NonlinearBipolarOPFProblem:
    __slots__ = (
        "options",
        "nc",
        "logger",
        "optimize_nodal_capacity",
        "capacity_nodes_idx",
        "nodal_capacity_sign",
        "results",
        "Sbase",
        "from_idx",
        "to_idx",
        "indices",
        "slack",
        "k_m",
        "k_tau",
        "k_mtau",
        "slackgens",
        "Sd",
        "Pg_max",
        "Pg_min",
        "Qg_max",
        "Qg_min",
        "ngen",
        "id_sh",
        "sh_bus_idx",
        "nsh",
        "admittances",
        "Qsh_max",
        "Qsh_min",
        "Vm_max",
        "Vm_min",
        "id_Vm_min0",
        "id_Vm_max0",
        "pf",
        "tanmax",
        "pv",
        "pq",
        "nbr",
        "br_idx",
        "br_mon_idx",
        "dc_current_rate_idx",
        "gen_disp_idx",
        "gen_disp_idx_sh",
        "Cfmon",
        "Cfmon_t",
        "Ctmon",
        "Ctmon_t",
        "R",
        "X",
        "nbus",
        "n_slack",
        "ntapm",
        "ntapt",
        "npv",
        "npq",
        "n_br_mon",
        "n_gen_disp",
        "n_gen_disp_sh",
        "ind_gens",
        "gen_nondisp_idx",
        "gen_bus_idx",
        "Sg_undis",
        "rates",
        "rates2",
        "Va_max",
        "Va_min",
        "Ybus_indptr",
        "Ybus_cols",
        "Ybus_indices",
        "Ybus_diag_pos",
        "Cdispgen",
        "Cdispgen_t",
        "Cdispgen_sh",
        "Cdispgen_sh_t",
        "Inom",
        "c0",
        "c1",
        "c2",
        "objective_scale",
        "c0n",
        "c1n",
        "c2n",
        "Pg_case0",
        "Qg_case0",
        "tapm_max",
        "tapm_min",
        "tapt_max",
        "tapt_min",
        "all_tap_m",
        "all_tap_tau",
        "hvdc_nondisp_idx",
        "hvdc_disp_idx",
        "f_nd_hvdc",
        "t_nd_hvdc",
        "Pf_nondisp",
        "n_disp_hvdc",
        "f_disp_hvdc",
        "t_disp_hvdc",
        "P_hvdc_max",
        "nsl",
        "c_s",
        "c_v",
        "nslcap",
        "slcap0",
        "neq",
        "nineq",
        "Pg",
        "Qg",
        "Vm",
        "Va",
        "tap_m",
        "tap_tau",
        "Pfdc",
        # AC/DC + VSC extension
        "dc_bus_idx",
        "ac_bus_idx",
        "n_dc_bus",
        "Va_set",
        "grounded_idx",
        "n_grounded",
        "vsc_idx",
        "nvsc",
        "F_vsc",
        "T_vsc",
        "vsc_alpha1",
        "vsc_alpha2",
        "vsc_alpha3",
        "vsc_rate_pu",
        "vsc_lim_idx",
        "n_vsc_lim",
        "n_vsc_vars",
        "Pt_vsc",
        "Qt_vsc",
        "Ifp_vsc",
        "Fn_vsc",
        "It_vsc",
        "sl_vsc",
        "c_vsc",
        "n_sl_vsc",
        "sl_sf",
        "sl_st",
        "sl_vmax",
        "sl_vmin",
        "slcap",
        "x0",
        "NV",
        "V",
        "Scalc",
        "allSf",
        "allSt",
        "Sf",
        "St",
        "Sf2",
        "St2",
    )

    def __init__(self,
                 nc: NumericalCircuit,
                 options: OptimalPowerFlowOptions,
                 logger: Logger,
                 pf_init: bool = True,
                 Sbus_pf: Union[CxVec, None] = None,
                 voltage_pf: Union[CxVec, None] = None,
                 optimize_nodal_capacity: bool = False,
                 nodal_capacity_sign: float = 1.0,
                 capacity_nodes_idx: Union[IntVec, None] = None,
                 ):

        self.options = options
        self.nc = nc
        self.logger = logger
        self.optimize_nodal_capacity = optimize_nodal_capacity
        self.capacity_nodes_idx = capacity_nodes_idx
        self.nodal_capacity_sign = nodal_capacity_sign
        self.results = NonlinearOPFResults()

        # Parameters

        self.Sbase = nc.Sbase
        self.from_idx = nc.passive_branch_data.F
        self.to_idx = nc.passive_branch_data.T

        self.indices = nc.get_simulation_indices(Sbus=Sbus_pf)
        self.slack = self.indices.vd
        self.k_m = np.zeros(0, dtype=int)
        self.k_tau = np.zeros(0, dtype=int)
        self.k_mtau = np.zeros(0, dtype=int)
        self.analyze_branch_controls()

        # np.isin (not ==) so this works for >1 slack bus, which AC/DC grids need
        # For the single-slack case this is identical to the previous behaviour
        self.slackgens = np.flatnonzero(np.isin(self.nc.generator_data.get_bus_indices(), self.slack))

        self.Sd = - nc.load_data.get_injections_per_bus() / self.Sbase

        if optimize_nodal_capacity:
            self.Pg_max = nc.generator_data.p / self.Sbase
            self.Pg_min = nc.generator_data.p / self.Sbase
        else:
            self.Pg_max = nc.generator_data.pmax / self.Sbase
            self.Pg_min = nc.generator_data.pmin / self.Sbase

        self.Pg_max[self.slackgens] = nc.generator_data.pmax[self.slackgens] / self.Sbase
        self.Pg_min[self.slackgens] = nc.generator_data.pmin[self.slackgens] / self.Sbase
        self.Qg_max = nc.generator_data.qmax / self.Sbase
        self.Qg_min = nc.generator_data.qmin / self.Sbase

        self.ngen = len(self.Pg_max)

        # Shunt elements are treated as generators with fixed P.
        # As such, their limits are added in the generator limits array.

        self.id_sh = np.where(nc.shunt_data.control_mode_int == ShuntControlMode.Continuous.idx())[0]
        self.sh_bus_idx = nc.shunt_data.get_bus_indices()[self.id_sh]
        self.nsh = len(self.id_sh)

        # Since controllable shunts will be treated as generators, we deactivate them to avoid its computation in the
        # Admittance matrix. Then, the admittance elements are stored.

        # TODO: this modifies the original data, better to make a copy of Y for shunts
        nc.shunt_data.Y[self.id_sh] = 0 + 0j
        self.admittances = nc.get_admittance_matrices()

        self.Qsh_max = nc.shunt_data.qmax[self.id_sh] / self.Sbase
        self.Qsh_min = nc.shunt_data.qmin[self.id_sh] / self.Sbase

        self.Pg_max = np.r_[self.Pg_max, np.zeros(self.nsh)]
        self.Pg_min = np.r_[self.Pg_min, np.zeros(self.nsh)]

        self.Qg_max = np.r_[self.Qg_max, self.Qsh_max]
        self.Qg_min = np.r_[self.Qg_min, self.Qsh_min]

        self.Vm_max = nc.bus_data.Vmax
        self.Vm_min = nc.bus_data.Vmin

        self.id_Vm_min0 = np.where(self.Vm_min == 0)[0]

        if len(self.id_Vm_min0) != 0:
            for i in self.id_Vm_min0:
                self.logger.add_warning('Lower voltage limits are set to 0. Correcting to 0.9 p.u.',
                                        device="Bus " + str(i))
                self.Vm_min[self.id_Vm_min0] = 0.9

        self.id_Vm_max0 = np.where(self.Vm_max < self.Vm_min)[0]

        if len(self.id_Vm_max0) != 0:
            for i in self.id_Vm_max0:
                self.logger.add_warning('Upper voltage limits are set lower to the lower limit. Correcting to 1.1 p.u.',
                                        device="Bus " + str(i))
                self.Vm_max[self.id_Vm_max0] = 1.1

        self.pf = nc.generator_data.get_pf()
        self.tanmax = ((1 - self.pf ** 2) ** (1 / 2)) / (self.pf + 1e-15)

        # Grounded DC buses (only flagged when compiled with consider_grounded_buses=True).
        # As in the power flow (bus_data.set_bus_mode), Vm is fixed to 0 and P is free: the ground
        # absorbs the current. Their real nodal-balance row is replaced by Vm = 0 in update(), so
        # they are left out of the pv / pq voltage constraints.
        is_grounded = np.asarray(nc.bus_data.is_grounded, dtype=bool)
        self.grounded_idx = np.flatnonzero(is_grounded)
        self.n_grounded = len(self.grounded_idx)

        self.pv = np.flatnonzero((self.Vm_max == self.Vm_min) & ~is_grounded)
        self.pq = np.flatnonzero((self.Vm_max != self.Vm_min) & ~is_grounded)

        # AC/DC + VSC extension -------------------------------------------------------------
        # DC buses: identified by the is_dc flag. Their voltage angle is meaningless, so the
        # imaginary nodal-balance row is replaced by Va[dc] = 0 in update()
        is_dc = np.asarray(nc.bus_data.is_dc, dtype=bool)
        self.dc_bus_idx = np.flatnonzero(is_dc)
        self.ac_bus_idx = np.flatnonzero(~is_dc)
        self.n_dc_bus = len(self.dc_bus_idx)

        # VSCs: bus_from (F) is the DC pole bus, bus_dc_n (Fn) the neutral bus (-1 if monopolar) and
        # bus_to (T) the AC bus. Controls are ignored; the converter is a free P/Q device bounded by its
        # loss equation and AC current limit. Per-VSC state: Pt, Qt (AC side), Ifp (pole current), It.
        self.nvsc = int(nc.converter_data.nelm)
        self.vsc_idx = np.arange(self.nvsc, dtype=int)
        self.F_vsc = np.asarray(nc.converter_data.F, dtype=int)
        self.Fn_vsc = np.asarray(nc.converter_data.F_dcn, dtype=int)
        self.T_vsc = np.asarray(nc.converter_data.T, dtype=int)
        self.vsc_alpha1 = np.asarray(nc.converter_data.alpha1, dtype=float)
        self.vsc_alpha2 = np.asarray(nc.converter_data.alpha2, dtype=float)
        self.vsc_alpha3 = np.asarray(nc.converter_data.alpha3, dtype=float)
        self.vsc_rate_pu = np.asarray(nc.converter_data.rates, dtype=float) / self.Sbase
        self.vsc_lim_idx = np.flatnonzero(self.vsc_rate_pu > 0.0)
        self.n_vsc_lim = len(self.vsc_lim_idx)
        # In ACOPFslacks mode the VSC current limit gets a soft slack
        if options.acopf_mode == AcOpfMode.ACOPFslacks:
            self.n_sl_vsc = self.n_vsc_lim
            self.c_vsc = np.full(self.n_vsc_lim, 100.0)
        else:
            self.n_sl_vsc = 0
            self.c_vsc = np.zeros(0)
        # New variables appended at the end of x: Pt, Qt, Ifp, It (4*nvsc) + sl_vsc
        self.n_vsc_vars = 4 * self.nvsc + self.n_sl_vsc

        # DC has no reactive power: set Q = 0 for dispatchable generators sitting on DC buses
        if self.n_dc_bus and self.ngen:
            gen_is_dc = is_dc[nc.generator_data.get_bus_indices()]
            dc_gen = np.flatnonzero(gen_is_dc)
            if len(dc_gen):
                self.Qg_max[dc_gen] = 0.0
                self.Qg_min[dc_gen] = 0.0
        # --------------------------------------------------------------------------------------

        # Check the active elements and their operational limits.
        self.nbr = nc.passive_branch_data.nelm
        self.br_idx = np.arange(self.nbr)
        # Monitored DC lines get a current limit (see dc_current_rate_idx) instead of the power limit of the AC branches
        br_mon_all = nc.passive_branch_data.get_monitor_enabled_indices()
        br_is_dc = nc.passive_branch_data.dc[br_mon_all] != 0
        self.br_mon_idx = br_mon_all[~br_is_dc]
        self.dc_current_rate_idx = br_mon_all[br_is_dc]
        self.gen_disp_idx = nc.generator_data.get_dispatchable_active_indices()
        self.gen_disp_idx_sh = np.r_[self.gen_disp_idx, np.arange(self.ngen, self.ngen + self.nsh)]
        self.Cfmon = nc.passive_branch_data.monitored_Cf(self.br_mon_idx)
        self.Cfmon_t = self.Cfmon.T
        self.Ctmon = nc.passive_branch_data.monitored_Ct(self.br_mon_idx)
        self.Ctmon_t = self.Ctmon.T

        self.R = nc.passive_branch_data.R
        self.X = nc.passive_branch_data.X

        # Sizing of the problem
        self.nbus = nc.bus_data.nbus
        self.n_slack = len(self.slack)
        self.ntapm = len(self.k_m)
        self.ntapt = len(self.k_tau)
        self.npv = len(self.pv)
        self.npq = len(self.pq)
        self.n_br_mon = len(self.br_mon_idx)
        self.n_gen_disp = len(self.gen_disp_idx)
        self.n_gen_disp_sh = self.n_gen_disp + self.nsh

        self.ind_gens = np.arange(len(self.Pg_max))
        self.gen_nondisp_idx = nc.generator_data.get_non_dispatchable_indices()
        self.gen_bus_idx = np.r_[self.nc.generator_data.get_bus_indices(), self.sh_bus_idx]
        self.Sg_undis = (nc.generator_data.get_injections() / self.Sbase)[self.gen_nondisp_idx]
        self.rates = nc.passive_branch_data.rates / self.Sbase  # Line loading limits. If the grid is not well conditioned, add constant value (i.e. +100)
        self.rates2 = np.power(self.rates[self.br_mon_idx], 2.0)
        self.Va_max = nc.bus_data.angle_max  # This limits are not really used as of right now.
        self.Va_min = nc.bus_data.angle_min

        # Relevant ids
        self.Ybus_indptr = self.admittances.Ybus.indptr
        self.Ybus_cols, self.Ybus_indices = self.admittances.Ybus.nonzero()

        # positions of the diagonal in the CSC scheme
        self.Ybus_diag_pos = np.where(self.Ybus_indices == self.Ybus_cols)[0]

        # TODO: Maybe an opportunity to use some sort of function so this is clearer?
        self.Cdispgen = csc_matrix((np.ones(self.n_gen_disp),
                                    (self.gen_bus_idx[self.gen_disp_idx],
                                     np.arange(self.n_gen_disp))),
                                   shape=(self.nbus, self.n_gen_disp))
        self.Cdispgen_t = self.Cdispgen.T

        self.Cdispgen_sh = csc_matrix((np.ones(self.n_gen_disp_sh),
                                       (self.gen_bus_idx[self.gen_disp_idx_sh],
                                        np.arange(self.n_gen_disp_sh))),
                                      shape=(self.nbus, self.n_gen_disp_sh))
        self.Cdispgen_sh_t = self.Cdispgen_sh.T

        self.Inom = nc.generator_data.snom[self.gen_disp_idx] / self.Sbase

        self.c0 = np.r_[nc.generator_data.cost_0[self.gen_disp_idx], np.zeros(self.nsh)]
        self.c1 = np.r_[nc.generator_data.cost_1[self.gen_disp_idx], np.zeros(self.nsh)]
        self.c2 = np.r_[nc.generator_data.cost_2[self.gen_disp_idx], np.zeros(self.nsh)]
        # Large PGLIB cases benefit from a slightly stronger objective scaling to
        # keep the economic gradient visible in the KKT system, while the smaller
        # regression fixtures are more stable with the historical factor.
        self.objective_scale = 1e-3 if self.nbus >= 1000 else 1e-4

        self.c0n = nc.generator_data.cost_0[self.gen_nondisp_idx]
        self.c1n = nc.generator_data.cost_1[self.gen_nondisp_idx]
        self.c2n = nc.generator_data.cost_2[self.gen_nondisp_idx]
        self.Pg_case0 = np.r_[nc.generator_data.p[self.gen_disp_idx] / self.Sbase, np.zeros(self.nsh)]
        self.Qg_case0 = np.r_[nc.generator_data.q[self.gen_disp_idx] / self.Sbase, np.zeros(self.nsh)]

        # Transformer operational limits
        self.tapm_max = nc.active_branch_data.tap_module_max[self.k_m]
        self.tapm_min = nc.active_branch_data.tap_module_min[self.k_m]
        self.tapt_max = nc.active_branch_data.tap_angle_max[self.k_tau]
        self.tapt_min = nc.active_branch_data.tap_angle_min[self.k_tau]

        # We grab all tapm even when uncontrolled since the indexing is needed
        self.all_tap_m = nc.active_branch_data.tap_module
        # if the tapt of the same trafo is variable.
        # We grab all tapt even when uncontrolled since the indexing is needed if
        self.all_tap_tau = nc.active_branch_data.tap_angle
        # the tapm of the same trafo is variable.

        # TODO: Simplify this using a method in the hvdc_data class
        self.hvdc_nondisp_idx = np.where(nc.hvdc_data.dispatchable == 0)[0]
        self.hvdc_disp_idx = np.where(nc.hvdc_data.dispatchable == 1)[0]

        self.f_nd_hvdc = nc.hvdc_data.F[self.hvdc_nondisp_idx]
        self.t_nd_hvdc = nc.hvdc_data.T[self.hvdc_nondisp_idx]
        self.Pf_nondisp = nc.hvdc_data.Pset[self.hvdc_nondisp_idx]

        self.n_disp_hvdc = len(self.hvdc_disp_idx)
        self.f_disp_hvdc = nc.hvdc_data.F[self.hvdc_disp_idx]
        self.t_disp_hvdc = nc.hvdc_data.T[self.hvdc_disp_idx]
        self.P_hvdc_max = nc.hvdc_data.rates[self.hvdc_disp_idx]

        if options.acopf_mode == AcOpfMode.ACOPFslacks:
            self.nsl = 2 * self.npq + 2 * self.n_br_mon
            # Slack relaxations for constraints

            # Cost squared since the slack is also squared
            self.c_s = np.power(nc.passive_branch_data.overload_cost[self.br_mon_idx] + 0.1, 1.0)  # TODO power of 1???
            self.c_v = nc.bus_data.cost_v[self.pq] + 0.1

        else:
            self.nsl = 0
            self.c_s = np.zeros(0)
            self.c_v = np.zeros(0)

        if optimize_nodal_capacity:
            self.nslcap = len(capacity_nodes_idx)
            self.slcap0 = np.zeros(self.nslcap)

        else:
            self.nslcap = 0
            self.slcap0 = np.zeros(0)

        # +2*nvsc equalities: VSC loss + current-definition
        self.neq = 2 * self.nbus + self.n_slack + self.npv + 2 * self.nvsc

        # +1*nvsc (It >= 0) inequality
        # +1*n_vsc_lim (It <= rate/Sbase) inequality
        # +1*n_sl_vsc (sl_vsc >= 0) inequality
        n_vsc_ineq = self.nvsc + self.n_vsc_lim + self.n_sl_vsc
        # +2*len(dc_current_rate_idx) (If <= Imax, -If <= Imax) DC line current limits, at the very end of hval
        n_vsc_ineq += 2 * len(self.dc_current_rate_idx)
        if options.ips_control_q_limits:
            self.nineq = (2 * self.n_br_mon + 2 * self.npq + self.n_gen_disp + 4 * self.n_gen_disp_sh + 2 * self.ntapm
                          + 2 * self.ntapt + 2 * self.n_disp_hvdc + self.nsl + self.nslcap + n_vsc_ineq)
        else:
            # No Reactive constraint (power curve)
            self.nineq = (2 * self.n_br_mon + 2 * self.npq + 4 * self.n_gen_disp_sh + 2 * self.ntapm + 2 * self.ntapt
                          + 2 * self.n_disp_hvdc + self.nsl + self.nslcap + n_vsc_ineq)

        # Variables

        if pf_init:
            # Keep the PF voltage state when available, but seed generator
            # outputs from the benchmark case data. Sharing a bus net injection
            # equally across co-located generators destroys the original MATPOWER
            # dispatch pattern and is especially harmful on large PEGASE cases.
            self.Pg = self.Pg_case0.copy()
            self.Qg = self.Qg_case0.copy()

            # With VSCs the generators start at the PF too, to be consistent with the VSC flows
            if options.acopf_Sg0 is not None:
                Sg0 = options.acopf_Sg0[nc.generator_data.original_idx][self.gen_disp_idx] / self.Sbase
                self.Pg[:self.n_gen_disp] = Sg0.real
                self.Qg[:self.n_gen_disp] = Sg0.imag

            self.Vm = np.abs(voltage_pf)
            self.Va = np.angle(voltage_pf)
            self.tap_m = nc.active_branch_data.tap_module[self.k_m]
            self.tap_tau = nc.active_branch_data.tap_angle[self.k_tau]
            self.Pfdc = nc.hvdc_data.Pset[self.hvdc_disp_idx]

            # A non-converged PF seed can still point to the right basin, but its
            # raw state may sit far outside the OPF box constraints. Clamp the
            # primal initialization back into the feasible bounds before the IPS
            # barrier variables are constructed.
            self.Pg[:self.n_gen_disp] = np.clip(self.Pg[:self.n_gen_disp],
                                                self.Pg_min[self.gen_disp_idx],
                                                self.Pg_max[self.gen_disp_idx])
            self.Qg[:self.n_gen_disp] = np.clip(self.Qg[:self.n_gen_disp],
                                                self.Qg_min[self.gen_disp_idx],
                                                self.Qg_max[self.gen_disp_idx])
            self.Vm = np.clip(self.Vm, self.Vm_min, self.Vm_max)
            self.tap_m = np.clip(self.tap_m, self.tapm_min, self.tapm_max)
            self.tap_tau = np.clip(self.tap_tau, self.tapt_min, self.tapt_max)

            if self.n_disp_hvdc:
                self.Pfdc = np.clip(self.Pfdc,
                                    -self.P_hvdc_max / self.Sbase,
                                    self.P_hvdc_max / self.Sbase)
            else:
                pass

        else:
            # The MATPOWER/PGLIB files already carry a meaningful generator
            # dispatch. Use that as the primal seed instead of midpoint values,
            # which are often far from the feasible AC basin on large cases.
            self.Pg = self.Pg_case0.copy()
            self.Qg = self.Qg_case0.copy()
            ref_angle = np.angle(nc.bus_data.Vbus[self.slack[0]]) if self.n_slack else 0.0
            # Match MATPOWER/MIPS interior initialization: start from a flat angle
            # profile instead of inheriting a stressed network state.
            self.Va = np.full(self.nbus, ref_angle)
            self.Vm = (self.Vm_max + self.Vm_min) / 2
            self.tap_m = nc.active_branch_data.tap_module[self.k_m]
            self.tap_tau = nc.active_branch_data.tap_angle[self.k_tau]
            self.Pfdc = np.zeros(self.n_disp_hvdc)

            # The case-file generator seed can still sit outside the OPF box on
            # stressed benchmarks. Clamp it before constructing the IPS state.
            self.Pg[:self.n_gen_disp] = np.clip(self.Pg[:self.n_gen_disp],
                                                self.Pg_min[self.gen_disp_idx],
                                                self.Pg_max[self.gen_disp_idx])
            self.Qg[:self.n_gen_disp] = np.clip(self.Qg[:self.n_gen_disp],
                                                self.Qg_min[self.gen_disp_idx],
                                                self.Qg_max[self.gen_disp_idx])

        if options.acopf_mode == AcOpfMode.ACOPFslacks:
            self.sl_sf = np.ones(self.n_br_mon)
            self.sl_st = np.ones(self.n_br_mon)
            self.sl_vmax = np.ones(self.npq)
            self.sl_vmin = np.ones(self.npq)
        else:
            self.sl_sf = np.zeros(0)
            self.sl_st = np.zeros(0)
            self.sl_vmax = np.zeros(0)
            self.sl_vmin = np.zeros(0)

        if optimize_nodal_capacity:
            self.slcap = np.zeros(self.nslcap)
        else:
            self.slcap = np.zeros(0)

        # DC bus polarity (Va = 0 positive, Va = pi negative) taken from the initial voltage (PF when pf_init)
        if self.n_dc_bus:
            self.Va_set = np.where(np.cos(self.Va[self.dc_bus_idx]) < 0.0, np.pi, 0.0)
            self.Va[self.dc_bus_idx] = self.Va_set
        else:
            self.Va_set = np.zeros(0)

        # Grounded buses start at their fixed value Vm = 0
        if self.n_grounded:
            self.Vm[self.grounded_idx] = 0.0

        # Without a PF operating point the VSCs start at zero flow with It = 1 p.u.: at Pt = Qt = 0 the curdef row
        # does not see Pt (d/dPt = -2 Pt = 0), and with a small It (0.1) the interior point drifts to the spurious
        # KKT point It = Pt = Qt = 0 (converter carrying no power), depending on the rest of the constraints
        self.Pt_vsc = np.zeros(self.nvsc)
        self.Qt_vsc = np.zeros(self.nvsc)
        self.It_vsc = np.ones(self.nvsc)
        self.Ifp_vsc = np.zeros(self.nvsc)

        # VSCs at the PF operating point. From zero flow, a pole can get trapped at It = Pt = Qt = 0 (the curdef
        # gradient vanishes). A strictly-positive It (>= 0.1) keeps the subblock Jacobian away from singularity
        if pf_init and options.acopf_St_vsc0 is not None and options.acopf_If_vsc0 is not None:
            St0 = options.acopf_St_vsc0[nc.converter_data.original_idx] / self.Sbase
            self.Pt_vsc = St0.real
            self.Qt_vsc = St0.imag
            self.It_vsc = np.maximum(np.abs(St0) / self.Vm[self.T_vsc], 0.1)
            self.Ifp_vsc = options.acopf_If_vsc0[nc.converter_data.original_idx]

        # sl_vsc only exists in ACOPFslacks mode (mirrors the sl_sf/... block above)
        if options.acopf_mode == AcOpfMode.ACOPFslacks:
            self.sl_vsc = np.ones(self.n_sl_vsc)
        else:
            self.sl_vsc = np.zeros(0)
        # ------------------------------------------------------------------------------------

        self.x0 = self.var2x()
        self.NV = len(self.x0)

        # Predefine some global electrical variable
        self.V = polar_to_rect(self.Vm, self.Va)
        self.Scalc = compute_power(self.admittances.Ybus, self.V)

        self.allSf = get_Sf(k=self.br_idx, Vm=self.Vm, V=self.V,
                            yff=self.admittances.yff, yft=self.admittances.yft,
                            F=self.from_idx, T=self.to_idx)

        self.allSt = get_St(k=self.br_idx, Vm=self.Vm, V=self.V,
                            ytf=self.admittances.ytf, ytt=self.admittances.ytt,
                            F=self.from_idx, T=self.to_idx)

        self.Sf = self.allSf[self.br_mon_idx]
        self.St = self.allSt[self.br_mon_idx]

        self.Sf2 = np.conj(self.Sf) * self.Sf
        self.St2 = np.conj(self.St) * self.St

    def analyze_branch_controls(self) -> None:
        """
        Analyze the control branches and compute the indices
        :return: None
        """
        k_pf_tau = list()
        k_pt_tau = list()
        k_qf_m = list()
        k_qt_m = list()
        k_v_m = list()

        for k in range(self.nc.nbr):

            ctrl_m = self.nc.active_branch_data.tap_module_control_mode[k]
            ctrl_tau = self.nc.active_branch_data.tap_phase_control_mode[k]

            # analyze tap-module controls
            if ctrl_m == TapModuleControl.Vm.idx():

                # In any other case, the voltage is managed by the tap module
                k_v_m.append(k)

            elif ctrl_m == TapModuleControl.Qf.idx():

                k_qf_m.append(k)

            elif ctrl_m == TapModuleControl.Qt.idx():
                k_qt_m.append(k)

            elif ctrl_m == TapModuleControl.fixed.idx():
                pass

            else:
                raise Exception(f"Unknown tap phase module mode {ctrl_m}")

            # analyze tap-phase controls
            if ctrl_tau == TapPhaseControl.Pf.idx():
                k_pf_tau.append(k)

            elif ctrl_tau == TapPhaseControl.Pt.idx():
                k_pt_tau.append(k)

            elif ctrl_tau == TapPhaseControl.fixed.idx():
                if ctrl_m == TapModuleControl.fixed.idx():
                    conv_type = 1

            # elif ctrl_tau == TapPhaseControl.Droop:
            #     pass

            elif ctrl_tau == 0:
                pass

            else:
                raise Exception(f"Unknown tap phase control mode {ctrl_tau}")

        # convert lists to integer arrays
        k_pf_tau = np.array(k_pf_tau, dtype=int)
        k_pt_tau = np.array(k_pt_tau, dtype=int)
        k_qf_m = np.array(k_qf_m, dtype=int)
        k_qt_m = np.array(k_qt_m, dtype=int)
        k_v_m = np.array(k_v_m, dtype=int)

        self.k_m = np.r_[k_v_m, k_qf_m, k_qt_m]
        self.k_tau = np.r_[k_pf_tau, k_pt_tau]
        self.k_mtau = np.intersect1d(self.k_m, self.k_tau)

    def var2x(self) -> Vec:
        return np.r_[
            self.Va,
            self.Vm,
            self.Pg,
            self.Qg,
            self.sl_sf,
            self.sl_st,
            self.sl_vmax,
            self.sl_vmin,
            self.slcap,
            self.tap_m,
            self.tap_tau,
            self.Pfdc,
            self.Pt_vsc,
            self.Qt_vsc,
            self.Ifp_vsc,
            self.It_vsc,
            self.sl_vsc,
        ]

    def x2var(self, x: Vec):
        a = 0
        b = self.nbus

        self.Va = x[a: b]
        a = b
        b += self.nbus

        self.Vm = x[a: b]
        a = b
        b += self.n_gen_disp_sh

        self.Pg = x[a: b]
        a = b
        b += self.n_gen_disp_sh

        self.Qg = x[a: b]
        a = b

        if self.options.acopf_mode == AcOpfMode.ACOPFslacks:
            b += self.n_br_mon

            self.sl_sf = x[a: b]
            a = b
            b += self.n_br_mon

            self.sl_st = x[a: b]
            a = b
            b += self.npq

            self.sl_vmax = x[a: b]
            a = b
            b += self.npq

            self.sl_vmin = x[a: b]
            a = b
            b += self.nslcap

        else:
            b += self.nslcap
            # Create empty arrays for not used variables
            self.sl_sf = np.zeros(0)
            self.sl_st = np.zeros(0)
            self.sl_vmax = np.zeros(0)
            self.sl_vmin = np.zeros(0)

        self.slcap = x[a:b]
        a = b
        b += self.ntapm

        self.tap_m = x[a: b]
        a = b
        b += self.ntapt

        self.tap_tau = x[a: b]
        a = b
        b += self.n_disp_hvdc

        self.Pfdc = x[a: b]
        a = b
        b += self.nvsc

        self.Pt_vsc = x[a: b]
        a = b
        b += self.nvsc

        self.Qt_vsc = x[a: b]
        a = b
        b += self.nvsc

        self.Ifp_vsc = x[a: b]
        a = b
        b += self.nvsc

        self.It_vsc = x[a: b]
        a = b

        if self.options.acopf_mode == AcOpfMode.ACOPFslacks:
            b += self.n_sl_vsc
            self.sl_vsc = x[a: b]
        else:
            self.sl_vsc = np.zeros(0)

    def update(self, x: Vec) -> Tuple[Vec, Vec, Vec]:

        # Set the new values for the variables.
        self.x2var(x)

        # Update the admittances matrices in case there are changes to the taps
        if self.ntapm + self.ntapt != 0:

            prev_all_tap_m = self.all_tap_m.copy()
            prev_all_tap_tau = self.all_tap_tau.copy()
            self.all_tap_m[self.k_m] = self.tap_m
            self.all_tap_tau[self.k_tau] = self.tap_tau

            self.admittances.modify_taps_all(m=prev_all_tap_m,
                                             m2=self.all_tap_m,
                                             tau=prev_all_tap_tau,
                                             tau2=self.all_tap_tau)

        else:
            pass

        # Compute the electrical balance
        self.V = polar_to_rect(self.Vm, self.Va)
        self.Scalc = compute_power(self.admittances.Ybus, self.V)

        Pgen = np.zeros(self.nbus)
        Qgen = np.zeros(self.nbus)
        np.add.at(Pgen, self.gen_bus_idx[self.gen_disp_idx_sh], self.Pg)  # Variable generation
        np.add.at(Pgen, self.gen_bus_idx[self.gen_nondisp_idx], self.Sg_undis.real)  # Variable generation
        np.add.at(Qgen, self.gen_bus_idx[self.gen_disp_idx_sh], self.Qg)  # Fixed generation
        np.add.at(Qgen, self.gen_bus_idx[self.gen_nondisp_idx], self.Sg_undis.imag)  # Fixed generation

        dS = self.Scalc + self.Sd - Pgen - 1j * Qgen  # Nodal power balance

        if self.nslcap != 0:
            dS[self.capacity_nodes_idx] -= self.slcap  # Nodal capacity slack generator addition

        for link in range(self.n_disp_hvdc):
            dS[self.f_disp_hvdc[link]] += self.Pfdc[link]  # Variable DC links. Lossless model (Pdc_From = Pdc_To)
            dS[self.t_disp_hvdc[link]] -= self.Pfdc[link]

        for nd_link in range(len(self.hvdc_nondisp_idx)):
            dS[self.f_nd_hvdc[nd_link]] += self.Pf_nondisp[nd_link]  # Fixed DC links
            dS[self.t_nd_hvdc[nd_link]] -= self.Pf_nondisp[nd_link]

        # VSC contribution to the AC nodal balance
        for k in range(self.nvsc):
            dS[self.T_vsc[k]] += self.Pt_vsc[k] + 1j * self.Qt_vsc[k]  # AC bus

        # VSC DC currents Ifn = -Ifp at the neutral bus
        I_conv = np.zeros(self.nbus)
        for k in range(self.nvsc):
            I_conv[self.F_vsc[k]] += self.Ifp_vsc[k]
            if self.Fn_vsc[k] > -1:
                I_conv[self.Fn_vsc[k]] -= self.Ifp_vsc[k]

        # DC bus current balance: Re(I_conv + Ybus V - conj(S_inj / V)) = 0
        S_inj = Pgen + 1j * Qgen - self.Sd
        I_passive = self.admittances.Ybus @ self.V
        I_inj = np.conj(S_inj / (self.V + 1e-20))
        dI = (I_conv + I_passive - I_inj).real

        # VSC DC powers, used in the loss equation
        Vdc_p_vsc = self.Vm[self.F_vsc] * np.cos(self.Va[self.F_vsc])
        Vdc_n_vsc = np.zeros(self.nvsc)
        has_return = self.Fn_vsc > -1
        Vdc_n_vsc[has_return] = self.Vm[self.Fn_vsc[has_return]] * np.cos(self.Va[self.Fn_vsc[has_return]])
        Pfp_vsc = Vdc_p_vsc * self.Ifp_vsc
        Pfn_vsc = -Vdc_n_vsc * self.Ifp_vsc

        self.allSf = get_Sf(k=self.br_idx, Vm=self.Vm, V=self.V,
                            yff=self.admittances.yff, yft=self.admittances.yft,
                            F=self.from_idx, T=self.to_idx, )
        self.allSt = get_St(k=self.br_idx, Vm=self.Vm, V=self.V,
                            ytf=self.admittances.ytf, ytt=self.admittances.ytt,
                            F=self.from_idx, T=self.to_idx, )

        self.Sf = self.allSf[self.br_mon_idx]
        self.St = self.allSt[self.br_mon_idx]

        self.Sf2 = np.conj(self.Sf) * self.Sf
        self.St2 = np.conj(self.St) * self.St

        fval = self.objective_scale * (
                np.sum((self.c0 + self.c1 * self.Pg * self.Sbase + self.c2 * np.power(self.Pg * self.Sbase, 2)))
                + np.sum(self.c_s * (self.sl_sf + self.sl_st)) + np.sum(self.c_v * (self.sl_vmax + self.sl_vmin))
                + np.sum(self.c_vsc * self.sl_vsc)
                + np.sum(self.nodal_capacity_sign * self.slcap))

        # DC buses have no meaningful voltage angle and their imaginary
        # nodal balance row is structurally 0 == 0, which would make the KKT
        # singular. Replace that degenerate row with the constraint Va[dc] = Va_set
        g_imag = dS.imag.copy()
        if self.n_dc_bus:
            g_imag[self.dc_bus_idx] = self.Va[self.dc_bus_idx] - self.Va_set

        # DC buses: the real nodal balance row is replaced by the current balance
        g_real = dS.real.copy()
        if self.n_dc_bus:
            g_real[self.dc_bus_idx] = dI[self.dc_bus_idx]

        # Grounded buses: Vm fixed to 0 and P free (the ground absorbs the current)
        if self.n_grounded:
            g_real[self.grounded_idx] = self.Vm[self.grounded_idx]

        # VSC equality constraints (It auxiliary-variable formulation):
        #   loss:   a1 + a2*It + a3*It^2 - Pt - (Vdc_p - Vdc_n)*Ifp = 0
        #   curdef: It^2 * Vm[T]^2 - (Pt^2 + Qt^2) = 0     (It = sqrt(Pt^2+Qt^2)/Vm[T])
        if self.nvsc:
            loss_vsc = (self.vsc_alpha1
                        + self.vsc_alpha2 * self.It_vsc
                        + self.vsc_alpha3 * self.It_vsc * self.It_vsc
                        - self.Pt_vsc - Pfp_vsc - Pfn_vsc)
            vm_t = self.Vm[self.T_vsc]
            curdef_vsc = (self.It_vsc * self.It_vsc * vm_t * vm_t
                          - self.Pt_vsc * self.Pt_vsc - self.Qt_vsc * self.Qt_vsc)
        else:
            loss_vsc = np.zeros(0)
            curdef_vsc = np.zeros(0)

        gval = np.r_[g_real, g_imag, self.Va[self.slack],
               self.Vm[self.pv] - self.Vm_max[self.pv],
               loss_vsc, curdef_vsc]

        if self.options.acopf_mode == AcOpfMode.ACOPFslacks:

            sl_sf = self.sl_sf
            sl_st = self.sl_st
            sl_vmax = self.sl_vmax
            sl_vmin = self.sl_vmin
        else:
            sl_sf = np.zeros(self.n_br_mon)
            sl_st = np.zeros(self.n_br_mon)
            sl_vmax = np.zeros(self.npq)
            sl_vmin = np.zeros(self.npq)

        if self.options.ips_control_q_limits:  # if reactive power control...
            v_g = self.Vm[self.gen_bus_idx[self.gen_disp_idx]]
            ctrlq_ineq = (np.power(self.Qg[:self.n_gen_disp], 2.0)
                          + np.power(self.Pg[:self.n_gen_disp], 2.0)
                          - np.power(v_g * self.Inom, 2.0))
        else:
            ctrlq_ineq = np.zeros(0)

        if self.n_disp_hvdc != 0:
            hvdc_ineq1 = self.Pfdc - self.P_hvdc_max
            hvdc_ineq2 = - self.P_hvdc_max - self.Pfdc
        else:
            hvdc_ineq1 = np.zeros(0)
            hvdc_ineq2 = np.zeros(0)

        # Nodal capacity sign constraint: bound slcap to the right direction
        # sign > 0 (maximize generation): slcap <= 0 -> slcap <= 0
        # sign < 0 (maximize load): slcap >= 0 -> -slcap <= 0
        if self.nslcap != 0:
            slcap_ineq = np.sign(self.nodal_capacity_sign) * self.slcap
        else:
            slcap_ineq = np.zeros(0)

        # VSC inequalities (appended at the very end of hval; Hx rows must follow this order):
        #   It >= 0   ->  -It <= 0
        #   It <= rate/Sbase
        if self.nvsc:
            vsc_it_pos = - self.It_vsc
            vsc_cur_lim = self.It_vsc[self.vsc_lim_idx] - self.vsc_rate_pu[self.vsc_lim_idx]
            if self.n_sl_vsc:
                vsc_cur_lim = vsc_cur_lim - self.sl_vsc
                vsc_sl_pos = - self.sl_vsc
            else:
                vsc_sl_pos = np.zeros(0)
        else:
            vsc_it_pos = np.zeros(0)
            vsc_cur_lim = np.zeros(0)
            vsc_sl_pos = np.zeros(0)

        # DC line current limits: If - Imax <= 0 ; -If - Imax <= 0, with If = Gf @ (Vm cos Va) (Va is 0 or pi on the
        # DC buses) and Imax = rate / Sbase
        If_dc = self.admittances.Yf[self.dc_current_rate_idx, :].real @ (self.Vm * np.cos(self.Va))
        Imax_dc = self.rates[self.dc_current_rate_idx]

        hval = np.r_[
            self.Sf2.real - self.rates2 - sl_sf,  # rates "lower limit"
            self.St2.real - self.rates2 - sl_st,  # rates "upper limit"
            self.Vm[self.pq] - self.Vm_max[self.pq] - sl_vmax,  # voltage module upper limit
            self.Pg - self.Pg_max[self.gen_disp_idx_sh],  # generator P upper limits
            self.Qg - self.Qg_max[self.gen_disp_idx_sh],  # generator Q upper limits
            self.Vm_min[self.pq] - self.Vm[self.pq] - sl_vmin,  # voltage module lower limit
            self.Pg_min[self.gen_disp_idx_sh] - self.Pg,  # generator P lower limits
            self.Qg_min[self.gen_disp_idx_sh] - self.Qg,  # generation Q lower limits
            - self.sl_sf,  # Slack variable for Sf >0
            - self.sl_st,  # Slack variable for St >0
            - self.sl_vmax,  # Slack variable for Vmax >0
            - self.sl_vmin,  # Slack variable for Vmin >0
            self.tap_m - self.tapm_max,  # Tap module upper bound
            self.tapm_min - self.tap_m,  # Tap module lower bound
            self.tap_tau - self.tapt_max,  # Tap module lower bound
            self.tapt_min - self.tap_tau,  # Tap phase lower bound
            ctrlq_ineq,
            hvdc_ineq1,
            hvdc_ineq2,
            slcap_ineq,  # Nodal capacity sign bound
            vsc_it_pos,  # VSC: It >= 0
            vsc_cur_lim,  # VSC: AC current limit
            vsc_sl_pos,  # VSC: sl_vsc >= 0 (ACOPFslacks only)
            If_dc - Imax_dc,  # DC line current upper limit
            - If_dc - Imax_dc,  # DC line current lower limit
        ]

        return fval, gval, hval

    def get_jacobians_and_hessians(self, mu: Vec, lam: Vec, compute_hessians: bool) -> Tuple[
        Vec, csc_matrix, csc_matrix,
        csc_matrix, csc_matrix, csc_matrix]:
        """

        TODO: we should split this function into functions outside the class, that should make it more manageable
              one for each of these: fx, Gx, Hx, fxx, Gxx, Hxx, and leave this function just to call them

        :param mu:
        :param lam:
        :param compute_hessians:
        :return: fx, Gx, Hx, fxx, Gxx, Hxx
        """

        # The DC-bus imaginary nodal balance rows were replaced by the linear
        # constraint Va[dc]=0, which results in a zero Hessian.
        # Thus, make their multipliers zero
        if compute_hessians and self.n_grounded:
            lam = np.array(lam, dtype=float, copy=True)
            lam[self.grounded_idx] = 0.0

        # The DC-bus real nodal balance rows were replaced by the current balance: their multipliers
        # go to the current-balance hessian (lam_i) and are removed from the power-balance hessian
        if compute_hessians and self.n_dc_bus:
            lam = np.array(lam, dtype=float, copy=True)
            lam[self.nbus + self.dc_bus_idx] = 0.0
            lam_i = np.zeros(self.nbus)
            lam_i[self.dc_bus_idx] = lam[self.dc_bus_idx]
            lam[self.dc_bus_idx] = 0.0

        # Number of variables of the typical power flow (V, th, P, Q). Used to ease readability
        npfvar = 2 * self.nbus + 2 * self.n_gen_disp_sh

        # AC/DC + VSC extension
        nvc = self.n_vsc_vars
        _vsc_k = np.arange(self.nvsc, dtype=int)
        vsc_col0 = (npfvar + self.nsl + self.nslcap
                    + self.ntapm + self.ntapt + self.n_disp_hvdc)
        col_Pt = vsc_col0 + _vsc_k
        col_Qt = vsc_col0 + self.nvsc + _vsc_k
        col_Ifp = vsc_col0 + 2 * self.nvsc + _vsc_k
        col_It = vsc_col0 + 3 * self.nvsc + _vsc_k
        col_sl_vsc = vsc_col0 + 4 * self.nvsc + np.arange(self.n_sl_vsc, dtype=int)

        if self.options.ips_control_q_limits:  # if reactive power control...
            nqct = self.n_gen_disp
        else:
            nqct = 0

        Vmat = diags(self.V)
        # E = dV/dVm = exp(j*Va). Equal to V/Vm, but also defined at Vm = 0 (grounded DMR bus)
        eva = np.exp(1j * self.Va)
        E = diags(eva)
        Ibus = self.admittances.Ybus @ self.V

        self.all_tap_m[self.k_m] = self.tap_m
        self.all_tap_tau[self.k_tau] = self.tap_tau

        # Useful pre-constructed matrices:
        diags_gensh_disp_ones = diags(np.ones(self.n_gen_disp_sh))
        diags_bus_ones = diags(np.ones(self.nbus))
        diags_pq_ones = diags(np.ones(self.npq))
        diags_disp_hvdc_ones = diags(np.ones(self.n_disp_hvdc))
        diags_br_mon_ones = diags(np.ones(self.n_br_mon))

        # OBJECTIVE FUNCTION GRAD --------------------------------------------------------------------------------------
        ts_fx = timeit.default_timer()
        fx = np.zeros(self.NV)

        if self.nslcap == 0:
            fx[2 * self.nbus: 2 * self.nbus + self.n_gen_disp_sh] = (2 * self.c2 * self.Pg * (self.Sbase * self.Sbase)
                                                                     + self.c1 * self.Sbase) * self.objective_scale

            if self.options.acopf_mode == AcOpfMode.ACOPFslacks:
                fx[npfvar: npfvar + self.n_br_mon] = self.c_s
                fx[npfvar + self.n_br_mon: npfvar + 2 * self.n_br_mon] = self.c_s
                fx[npfvar + 2 * self.n_br_mon: npfvar + 2 * self.n_br_mon + self.npq] = self.c_v
                fx[npfvar + 2 * self.n_br_mon + self.npq: npfvar + 2 * self.n_br_mon + 2 * self.npq] = self.c_v
        else:
            fx[npfvar + self.nsl: npfvar + self.nsl + self.nslcap] = self.nodal_capacity_sign

        # VSC current-limit slack penalty uses the same objective scaling.
        if self.n_sl_vsc:
            fx[col_sl_vsc] = self.objective_scale * self.c_vsc

        te_fx = timeit.default_timer()
        # EQUALITY CONSTRAINTS GRAD ------------------------------------------------------------------------------------
        """
        The following comments illustrate the shapes of the equality constraints gradients.

        Gx =
            NV
        +----------+
        | GS.real  | N
        +----------+
        | GS.imag  | N        (DC-bus rows = Va[dc] = 0)
        +----------+
        | GTH      | nslack
        +----------+
        | Gvm      | npv
        +----------+
        | G_loss   | nvsc     a1 + a2*It + a3*It^2 - Pt - (Vdc_p - Vdc_n)*Ifp = 0
        +----------+
        | G_curdef | nvsc     It^2*Vm[T]^2 - Pt^2 - Qt^2 = 0
        +----------+

        where Gx has shape
            (N + N + nslack + npv + nvsc + nvsc,
             N + N + Ng + Ng + nsl + nslcap + ntapm + ntapt + ndc
                 + 4*nvsc + n_sl_vsc),
        nslack is the number of slack buses and nsl the number of AC slack
        variables. 

        We also add the set of columns vsc = Pt|Qt|Ifp|It|slV

        GS =
            N     N     Ng    Ng    nsl   slc  tapm  tapt  ndc       vsc
        +------+-----+-----+-----+-----+-----+-----+-----+-----+---------------+
        | GSva | GSvm| GSpg| GSqg| Gsl | Gslc| Gtm | Gtt |GSpfdc| GSpt GSqt     | N
        |      |     |     |     |     |     |     |     |      | GSifp GSit Gslv|
        +------+-----+-----+-----+-----+-----+-----+-----+-----+---------------+

        GTH =
           N    N   Ng   Ng  nsl  slc tapm tapt ndc  vsc
        +-----+---+----+----+----+----+----+----+----+-----+
        | GTHx|0  | 0  | 0  | 0  | 0  | 0  | 0  | 0  |  0  |   (1 at Va[slack])
        +-----+---+----+----+----+----+----+----+----+-----+

        Gvm =
           N    N    Ng   Ng  nsl  slc tapm tapt ndc  vsc
        +----+-----+----+----+----+----+----+----+----+-----+
        |  0 | Gvmx| 0  | 0  | 0  | 0  | 0  | 0  | 0  |  0  |   (1 at Vm[pv])
        +----+-----+----+----+----+----+----+----+----+-----+

        G_loss =
           N    N    Ng   Ng  nsl  slc tapm tapt ndc  vsc
        +----+----+----+----+----+----+----+----+----+-----+
        | Glv| Glv| 0  | 0  | 0  | 0  | 0  | 0  | 0  | Gl  |   nvsc
        +----+----+----+----+----+----+----+----+----+-----+
            Gl: -1 @Pt, -Udc @Ifp, (a2 + 2*a3*It) @It, d(-Udc*Ifp) @Vm,Va of F and Fn, 0 @slV

        G_curdef =
           N    N    Ng   Ng  nsl  slc tapm tapt ndc  vsc
        +----+----+----+----+----+----+----+----+----+-----+
        |  0 | Gc | 0  | 0  | 0  | 0  | 0  | 0  | 0  | Gc2 |   nvsc
        +----+----+----+----+----+----+----+----+----+-----+
            Gc : 2*It^2*Vm[T]  (at the Vm[T] column of the Vm group)
            Gc2: -2*Pt @Pt, -2*Qt @Qt, 2*It*Vm[T]^2 @It, 0 @slV
        """

        ts_gx = timeit.default_timer()

        dataYbus_Vmat = self.admittances.Ybus.data * self.V[self.Ybus_cols]

        # GSvm = Vmat @ (np.conj(diags(Ibus)) + np.conj(self.admittances.Ybus @ Vmat)) @ diags(1/Vm)
        #      = diags(E * conj(Ibus)) + Vmat @ conj(Ybus @ diags(E))   (no division by Vm)
        data = self.admittances.Ybus.data * eva[self.Ybus_cols]
        GSvm = csc_matrix((np.conj(data) * self.V[self.Ybus_indices], self.Ybus_indices, self.Ybus_indptr),
                          shape=(self.nbus, self.nbus)) + diags(eva * np.conj(Ibus))

        # GSva = 1j * Vmat @ (np.conj(diags(Ibus)) - np.conj(self.admittances.Ybus @ Vmat))
        data = - dataYbus_Vmat.copy()
        #np.add.at(data, self.Ybus_diag_pos, Ibus)
        np.add.at(data, self.Ybus_diag_pos, Ibus[self.Ybus_cols[self.Ybus_diag_pos]])
        GSva = csc_matrix((np.conj(data) * 1j * self.V[self.Ybus_indices], self.Ybus_indices, self.Ybus_indptr),
                          shape=(self.nbus, self.nbus))

        GSpg = - self.Cdispgen_sh
        GSqg = -1j * self.Cdispgen_sh

        GTH = lil_matrix((len(self.slack), self.NV))
        for i, ss in enumerate(self.slack):
            GTH[i, ss] = 1.

        Gvm = lil_matrix((len(self.pv), self.NV))
        for i, ss in enumerate(self.pv):
            Gvm[i, self.nbus + ss] = 1.

        dSbusdm, dSfdm, dStdm, dSbusdt, dSfdt, dStdt = self.compute_branch_power_derivatives()

        if self.ntapm > 0:
            Gtapm = dSbusdm
        else:

            Gtapm = csc((self.nbus, self.ntapm), dtype=complex)

        if self.ntapt > 0:
            Gtapt = dSbusdt
        else:
            Gtapt = csc((self.nbus, self.ntapt), dtype=complex)

        GSpfdc = lil_matrix((self.nbus, self.n_disp_hvdc), dtype=complex)
        for k_link in range(self.n_disp_hvdc):
            GSpfdc[self.f_disp_hvdc[k_link], k_link] = 1.0  # TODO: check that this is correct
            GSpfdc[self.t_disp_hvdc[k_link], k_link] = -1.0  # TODO: check that this is correct

        Gslack = csc((self.nbus, self.nsl), dtype=complex)

        Gslcap = lil_matrix((self.nbus, self.nslcap), dtype=complex)
        if self.nslcap != 0:
            for idslcap, capbus in enumerate(self.capacity_nodes_idx):
                Gslcap[capbus, idslcap] = -1

        # VSC nodal-injection columns (same role as GSpfdc for the HVDC links):
        # dS[T] += Pt + 1j*Qt   (AC bus). Ifp only enters the DC current balance and the loss equation
        has_return = self.Fn_vsc > -1
        k_n = _vsc_k[has_return]
        Fn_b = self.Fn_vsc[has_return]
        cos_p = np.cos(self.Va[self.F_vsc])
        sin_p = np.sin(self.Va[self.F_vsc])
        cos_n = np.cos(self.Va[Fn_b])
        sin_n = np.sin(self.Va[Fn_b])
        vm_p = self.Vm[self.F_vsc]
        vm_n = self.Vm[Fn_b]
        ifp_b = self.Ifp_vsc[has_return]
        Vdc_p_vsc = vm_p * cos_p
        Vdc_n_vsc = np.zeros(self.nvsc)
        Vdc_n_vsc[has_return] = vm_n * cos_n
        Udc_vsc = Vdc_p_vsc - Vdc_n_vsc

        GSpt = csc_matrix((np.ones(self.nvsc, dtype=complex), (self.T_vsc, _vsc_k)),
                          shape=(self.nbus, self.nvsc))
        GSqt = csc_matrix((1j * np.ones(self.nvsc), (self.T_vsc, _vsc_k)),
                          shape=(self.nbus, self.nvsc))
        GSifp = csc((self.nbus, self.nvsc), dtype=complex)
        GSit = csc((self.nbus, self.nvsc), dtype=complex)
        GSslvsc = csc((self.nbus, self.n_sl_vsc), dtype=complex)

        GS = sp.hstack([GSva, GSvm, GSpg, GSqg, Gslack, Gslcap, Gtapm, Gtapt, GSpfdc,
                        GSpt, GSqt, GSifp, GSit, GSslvsc])

        GS_real = GS.real
        GS_imag = GS.imag

        # DC buses have no meaningful angle: replace their (degenerate) imaginary
        # nodal-balance row with the linear constraint Va[dc] = 0.
        if self.n_dc_bus:
            keep = np.ones(self.nbus)
            keep[self.dc_bus_idx] = 0.0
            GS_imag = sp.diags(keep) @ GS_imag
            GS_imag = GS_imag + csc_matrix(
                (np.ones(self.n_dc_bus), (self.dc_bus_idx, self.dc_bus_idx)),
                shape=(self.nbus, self.NV))

        # DC buses current balance
        #   dI = Re(I_conv + Ybus V - conj(S_inj / (V + 1e-20)))
        if self.n_dc_bus:
            Pgen = np.zeros(self.nbus)
            Qgen = np.zeros(self.nbus)
            np.add.at(Pgen, self.gen_bus_idx[self.gen_disp_idx_sh], self.Pg)
            np.add.at(Pgen, self.gen_bus_idx[self.gen_nondisp_idx], self.Sg_undis.real)
            np.add.at(Qgen, self.gen_bus_idx[self.gen_disp_idx_sh], self.Qg)
            np.add.at(Qgen, self.gen_bus_idx[self.gen_nondisp_idx], self.Sg_undis.imag)
            S_inj = Pgen + 1j * Qgen - self.Sd

            GIva = (self.admittances.Ybus @ diags(1j * self.V)
                    + diags(-1j * np.conj(S_inj) * np.conj(self.V) / np.conj(self.V + 1e-20) ** 2))
            GIvm = self.admittances.Ybus @ E + diags(np.conj(S_inj) * np.conj(eva) / np.conj(self.V + 1e-20) ** 2)
            GIpg = diags(-1.0 / np.conj(self.V + 1e-20)) @ self.Cdispgen_sh
            GIqg = diags(1j / np.conj(self.V + 1e-20)) @ self.Cdispgen_sh
            GIifp = csc_matrix((np.r_[np.ones(self.nvsc), -np.ones(len(k_n))],
                                (np.r_[self.F_vsc, Fn_b], np.r_[_vsc_k, k_n])),
                               shape=(self.nbus, self.nvsc))
            GI = sp.hstack([GIva, GIvm, GIpg, GIqg,
                            csc((self.nbus, self.nsl + self.nslcap + self.ntapm + self.ntapt
                                 + self.n_disp_hvdc + 2 * self.nvsc)),
                            GIifp,
                            csc((self.nbus, self.nvsc + self.n_sl_vsc))])

            keep = np.ones(self.nbus)
            keep[self.dc_bus_idx] = 0.0
            GS_real = sp.diags(keep) @ GS_real + sp.diags(1.0 - keep) @ GI.real

        # Grounded buses: replace their real nodal-balance row with the linear constraint
        # Vm[gnd] = 0 (a single 1 at the Vm[gnd] column)
        if self.n_grounded:
            keep = np.ones(self.nbus)
            keep[self.grounded_idx] = 0.0
            GS_real = sp.diags(keep) @ GS_real
            GS_real = GS_real + csc_matrix(
                (np.ones(self.n_grounded), (self.grounded_idx, self.nbus + self.grounded_idx)),
                shape=(self.nbus, self.NV))

        # VSC equality rows: loss and current Ilim definition (curdef)
        #   loss   = a1 + a2*It + a3*It^2 - Pt - (Vdc_p - Vdc_n)*Ifp
        #   curdef = It^2*Vm[T]^2 - Pt^2 - Qt^2
        vm_t = self.Vm[self.T_vsc]
        # Form triplets (row, column, value)
        loss_r = np.concatenate([_vsc_k, _vsc_k, _vsc_k, _vsc_k, _vsc_k, k_n, k_n])
        loss_c = np.concatenate([col_Pt, col_Ifp, col_It,
                                 self.nbus + self.F_vsc, self.F_vsc, self.nbus + Fn_b, Fn_b])
        loss_v = np.concatenate([-np.ones(self.nvsc), -Udc_vsc,
                                 self.vsc_alpha2 + 2.0 * self.vsc_alpha3 * self.It_vsc,
                                 -cos_p * self.Ifp_vsc, vm_p * sin_p * self.Ifp_vsc,
                                 cos_n * ifp_b, -vm_n * sin_n * ifp_b])
        G_loss = csc_matrix((loss_v, (loss_r, loss_c)), shape=(self.nvsc, self.NV))

        curd_r = np.concatenate([_vsc_k, _vsc_k, _vsc_k, _vsc_k])
        curd_c = np.concatenate([self.nbus + self.T_vsc, col_Pt, col_Qt, col_It])
        curd_v = np.concatenate([2.0 * self.It_vsc ** 2 * vm_t,
                                 -2.0 * self.Pt_vsc,
                                 -2.0 * self.Qt_vsc,
                                 2.0 * self.It_vsc * vm_t ** 2])
        G_curdef = csc_matrix((curd_v, (curd_r, curd_c)), shape=(self.nvsc, self.NV))

        Gx = sp.vstack([GS_real, GS_imag, GTH, Gvm, G_loss, G_curdef]).tocsc()

        te_gx = timeit.default_timer()

        # INEQUALITY CONSTRAINTS GRAD ----------------------------------------------------------------------------------

        """
        The following comments illustrate the shapes of the inequality
        constraints gradient

        Hx =
            NV
        +---------+
        | HSf     | M
        +---------+
        | HSt     | M
        +---------+
        | Hvu     | N
        +---------+
        | Hpu     | Ng
        +---------+
        | Hqu     | Ng
        +---------+
        | Hvl     | N
        +---------+
        | Hpl     | Ng
        +---------+
        | Hql     | Ng
        +---------+
        | Hslsf   | M
        +---------+
        | Hslst   | M
        +---------+
        | Hslvmax | npq
        +---------+
        | Hslvmin | npq
        +---------+
        | Htapmu  | ntapm
        +---------+
        | Htapml  | ntapm
        +---------+
        | Htaptu  | ntapt
        +---------+
        | Htaptl  | ntapt
        +---------+
        | Hqmax   | Ng (if ctQ==True), 0 else
        +---------+
        | Hdcu    | ndc
        +---------+
        | Hdcl    | ndc
        +---------+
        | Hslcap  | nslcap
        +---------+
        | Hvscit  | nvsc       -It <= 0            
        +---------+
        | Hvsccur | n_vsc_lim   It - rate/Sb (- slV) <= 0
        +---------+
        | Hvscsl  | n_sl_vsc
        +---------+
        """
        ts_hx = timeit.default_timer()

        Yf_mon = self.admittances.Yf[self.br_mon_idx, :]
        Yt_mon = self.admittances.Yt[self.br_mon_idx, :]

        Vfmat = diags(self.V[self.nc.passive_branch_data.F[self.br_mon_idx]])
        Vtmat = diags(self.V[self.nc.passive_branch_data.T[self.br_mon_idx]])

        IfCJmat = np.conj(diags(Yf_mon @ self.V))
        ItCJmat = np.conj(diags(Yt_mon @ self.V))

        Sfmat = diags(self.Sf)
        Stmat = diags(self.St)

        # thisfitswell_Cf@E = csc(((self.V / self.Vm)[self.from_idx[self.br_mon_idx]], (self.br_idx[self.br_mon_idx],self.from_idx[self.br_mon_idx])), shape = (self.n_br_mon, self.nbus))

        Sfvm = IfCJmat @ self.Cfmon @ E + Vfmat @ np.conj(Yf_mon @ E)
        Stvm = ItCJmat @ self.Ctmon @ E + Vtmat @ np.conj(Yt_mon @ E)

        Sfva = 1j * (IfCJmat @ self.Cfmon @ Vmat - Vfmat @ np.conj(Yf_mon @ Vmat))
        Stva = 1j * (ItCJmat @ self.Ctmon @ Vmat - Vtmat @ np.conj(Yt_mon @ Vmat))

        Hpu = sp.hstack([lil_matrix((self.n_gen_disp_sh, 2 * self.nbus)), diags_gensh_disp_ones,
                         lil_matrix((self.n_gen_disp_sh, self.NV - 2 * self.nbus - self.n_gen_disp_sh))])
        Hpl = sp.hstack([lil_matrix((self.n_gen_disp_sh, 2 * self.nbus)), - diags_gensh_disp_ones,
                         lil_matrix((self.n_gen_disp_sh, self.NV - 2 * self.nbus - self.n_gen_disp_sh))])
        Hqu = sp.hstack(
            [lil_matrix((self.n_gen_disp_sh, 2 * self.nbus + self.n_gen_disp_sh)), diags_gensh_disp_ones,
             lil_matrix((self.n_gen_disp_sh, self.NV - 2 * self.nbus - 2 * self.n_gen_disp_sh))])
        Hql = sp.hstack(
            [lil_matrix((self.n_gen_disp_sh, 2 * self.nbus + self.n_gen_disp_sh)), - diags_gensh_disp_ones,
             lil_matrix((self.n_gen_disp_sh, self.NV - 2 * self.nbus - 2 * self.n_gen_disp_sh))])

        if self.options.acopf_mode == AcOpfMode.ACOPFslacks:

            Hvu = sp.hstack([lil_matrix((self.npq, self.nbus)), diags_bus_ones[self.pq, :],
                             lil_matrix((self.npq, 2 * self.n_gen_disp_sh + 2 * self.n_br_mon)),
                             - diags_pq_ones, lil_matrix(
                    (self.npq, self.npq + self.nslcap + self.ntapm + self.ntapt + self.n_disp_hvdc + nvc))])

            Hvl = sp.hstack(
                [lil_matrix((self.npq, self.nbus)), -diags_bus_ones[self.pq, :],
                 lil_matrix((self.npq, 2 * self.n_gen_disp_sh + 2 * self.n_br_mon + self.npq)),
                 - diags_pq_ones,
                 lil_matrix((self.npq, self.nslcap + self.ntapm + self.ntapt + self.n_disp_hvdc + nvc))])

            Hslsf = sp.hstack([lil_matrix((self.n_br_mon, npfvar)), - diags_br_mon_ones,
                               lil_matrix((self.n_br_mon,
                                           self.n_br_mon + 2 * self.npq + self.nslcap + self.ntapm + self.ntapt + self.n_disp_hvdc + nvc))])

            Hslst = sp.hstack([lil_matrix((self.n_br_mon, npfvar + self.n_br_mon)), - diags_br_mon_ones,
                               lil_matrix((self.n_br_mon,
                                           2 * self.npq + self.nslcap + self.ntapm + self.ntapt + self.n_disp_hvdc + nvc))])

            Hslvmax = sp.hstack([lil_matrix((self.npq, npfvar + 2 * self.n_br_mon)), - diags_pq_ones,
                                 lil_matrix(
                                     (self.npq,
                                      self.npq + self.nslcap + self.ntapm + self.ntapt + self.n_disp_hvdc + nvc))])

            Hslvmin = sp.hstack(
                [lil_matrix((self.npq, npfvar + 2 * self.n_br_mon + self.npq)), - diags_pq_ones,
                 lil_matrix((self.npq, self.nslcap + self.ntapm + self.ntapt + self.n_disp_hvdc + nvc))])

        else:
            # In standard ACOPF mode the Vm block still spans every bus, so the
            # voltage-limit Jacobian must point to the actual PQ-bus columns
            # inside that full-size Vm block instead of assuming the first
            # ``npq`` Vm variables correspond to the PQ buses.
            Hvu = sp.hstack([lil_matrix((self.npq, self.nbus)), diags_bus_ones[self.pq, :],
                             lil_matrix((self.npq, self.NV - 2 * self.nbus))])
            Hvl = sp.hstack([lil_matrix((self.npq, self.nbus)), - diags_bus_ones[self.pq, :],
                             lil_matrix((self.npq, self.NV - 2 * self.nbus))])
            Hslsf = lil_matrix((0, self.NV))
            Hslst = lil_matrix((0, self.NV))
            Hslvmax = lil_matrix((0, self.NV))
            Hslvmin = lil_matrix((0, self.NV))

        if (self.ntapm + self.ntapt) != 0:

            Sftapm = dSfdm[self.br_mon_idx, :].copy()
            Sftapt = dSfdt[self.br_mon_idx, :].copy()
            Sttapm = dStdm[self.br_mon_idx, :].copy()
            Sttapt = dStdt[self.br_mon_idx, :].copy()

            SfX = sp.hstack(
                [Sfva, Sfvm, lil_matrix((self.n_br_mon, 2 * self.n_gen_disp_sh + self.nsl + self.nslcap)), Sftapm,
                 Sftapt,
                 lil_matrix((self.n_br_mon, self.n_disp_hvdc))])
            StX = sp.hstack(
                [Stva, Stvm, lil_matrix((self.n_br_mon, 2 * self.n_gen_disp_sh + self.nsl + self.nslcap)), Sttapm,
                 Sttapt,
                 lil_matrix((self.n_br_mon, self.n_disp_hvdc))])

            if self.options.acopf_mode == AcOpfMode.ACOPFslacks:

                # Equivalent to HSf = 2 * (Sfmat.real @ SfX.real + Sfmat.imag @ SfX.imag) + Hslsf

                HSfdata = self.Sf.real[SfX.row] * SfX.data.real + self.Sf.imag[SfX.row] * SfX.data.imag
                HSf = 2 * csc((HSfdata, (SfX.row, SfX.col)), shape=(self.n_br_mon, self.NV)) + Hslsf

                HStdata = self.St.real[SfX.row] * StX.data.real + self.St.imag[StX.row] * StX.data.imag
                HSt = 2 * csc((HStdata, (StX.row, StX.col)), shape=(self.n_br_mon, self.NV)) + Hslst

            else:

                # Equivalent to HSf = 2 * (Sfmat.real @ SfX.real + Sfmat.imag @ SfX.imag)

                HSfdata = self.Sf.real[SfX.row] * SfX.data.real + self.Sf.imag[SfX.row] * SfX.data.imag
                HSf = 2 * csc((HSfdata, (SfX.row, SfX.col)), shape=(self.n_br_mon, self.NV))

                HStdata = self.St.real[StX.row] * StX.data.real + self.St.imag[StX.row] * StX.data.imag
                HSt = 2 * csc((HStdata, (StX.row, StX.col)), shape=(self.n_br_mon, self.NV))

            if self.ntapm != 0:
                Htapmu = sp.hstack(
                    [lil_matrix((self.ntapm, npfvar + self.nsl + self.nslcap)), diags(np.ones(self.ntapm)),
                     lil_matrix((self.ntapm, self.ntapt + self.n_disp_hvdc + nvc))])

                Htapml = sp.hstack(
                    [lil_matrix((self.ntapm, npfvar + self.nsl + self.nslcap)), diags(- np.ones(self.ntapm)),
                     lil_matrix((self.ntapm, self.ntapt + self.n_disp_hvdc + nvc))])

            else:
                Htapmu = lil_matrix((0, self.NV))
                Htapml = lil_matrix((0, self.NV))

            if self.ntapt != 0:
                Htaptu = sp.hstack(
                    [lil_matrix((self.ntapt, npfvar + self.nsl + self.nslcap + self.ntapm)),
                     diags(np.ones(self.ntapt)),
                     lil_matrix((self.ntapt, self.n_disp_hvdc + nvc))])
                Htaptl = sp.hstack([lil_matrix((self.ntapt, npfvar + self.nsl + self.nslcap + self.ntapm)),
                                    diags(- np.ones(self.ntapt)),
                                    lil_matrix((self.ntapt, self.n_disp_hvdc + nvc))])

            else:
                Htaptu = lil_matrix((0, self.NV))
                Htaptl = lil_matrix((0, self.NV))

        else:
            Sftapm = lil_matrix((self.n_br_mon, self.ntapm))
            Sttapm = lil_matrix((self.n_br_mon, self.ntapm))
            Sftapt = lil_matrix((self.n_br_mon, self.ntapt))
            Sttapt = lil_matrix((self.n_br_mon, self.ntapt))
            Htapmu = lil_matrix((self.ntapm, self.NV))
            Htapml = lil_matrix((self.ntapm, self.NV))
            Htaptu = lil_matrix((self.ntapt, self.NV))
            Htaptl = lil_matrix((self.ntapt, self.NV))

            SfX = sp.hstack(
                [Sfva, Sfvm,
                 lil_matrix((self.n_br_mon, 2 * self.n_gen_disp_sh + self.nsl + self.nslcap + self.n_disp_hvdc))])
            StX = sp.hstack(
                [Stva, Stvm,
                 lil_matrix((self.n_br_mon, 2 * self.n_gen_disp_sh + self.nsl + self.nslcap + self.n_disp_hvdc))])

            if self.options.acopf_mode == AcOpfMode.ACOPFslacks:

                # HSf = 2 * (Sfmat.real @ SfX.real + Sfmat.imag @ SfX.imag) + Hslsf
                # HSt = 2 * (Stmat.real @ StX.real + Stmat.imag @ StX.imag)

                HSfdata = self.Sf.real[SfX.row] * SfX.data.real + self.Sf.imag[SfX.row] * SfX.data.imag
                HSf = 2 * csc((HSfdata, (SfX.row, SfX.col)), shape=(self.n_br_mon, self.NV)) + Hslsf

                HStdata = self.St.real[StX.row] * StX.data.real + self.St.imag[StX.row] * StX.data.imag
                HSt = 2 * csc((HStdata, (StX.row, StX.col)), shape=(self.n_br_mon, self.NV)) + Hslst

            else:

                # HSf = 2 * (Sfmat.real @ SfX.real + Sfmat.imag @ SfX.imag)
                # HSt = 2 * (Stmat.real @ StX.real + Stmat.imag @ StX.imag)

                HSfdata = self.Sf.real[SfX.row] * SfX.data.real + self.Sf.imag[SfX.row] * SfX.data.imag
                HSf = 2 * csc((HSfdata, (SfX.row, SfX.col)), shape=(self.n_br_mon, self.NV))

                HStdata = self.St.real[StX.row] * StX.data.real + self.St.imag[StX.row] * StX.data.imag
                HSt = 2 * csc((HStdata, (StX.row, StX.col)), shape=(self.n_br_mon, self.NV))

        if self.options.ips_control_q_limits:  # if reactive power control...
            # tanmax curves (simplified capability curves of generators)
            Hqmaxp = 2 * self.Pg[:self.n_gen_disp]
            Hqmaxq = 2 * self.Qg[:self.n_gen_disp]

            # Hqmaxv = - 2 * diags(np.power(self.Inom, 2.0)) * self.Cdispgen_t @ diags(
            #     self.Vm)
            Hqmaxv_data = np.power(self.Inom, 2) * self.Vm[self.gen_bus_idx[self.gen_disp_idx]]
            Hqmaxv = csc((- 2 * Hqmaxv_data, (np.arange(self.n_gen_disp), self.gen_bus_idx[self.gen_disp_idx])),
                         shape=(self.n_gen_disp, self.nbus))

            Hqmax = sp.hstack(
                [lil_matrix((nqct, self.nbus)), Hqmaxv, diags(Hqmaxp), lil_matrix((nqct, self.nsh)), diags(Hqmaxq),
                 lil_matrix((nqct, self.nsh)),
                 lil_matrix((nqct, self.nsl + self.nslcap + self.ntapm + self.ntapt + self.n_disp_hvdc + nvc))])
        else:
            Hqmax = lil_matrix((nqct, self.NV))

        Hdcu = sp.hstack([lil_matrix((self.n_disp_hvdc, self.NV - self.n_disp_hvdc - nvc)),
                          diags_disp_hvdc_ones, lil_matrix((self.n_disp_hvdc, nvc))])
        Hdcl = sp.hstack([lil_matrix((self.n_disp_hvdc, self.NV - self.n_disp_hvdc - nvc)),
                          - diags_disp_hvdc_ones, lil_matrix((self.n_disp_hvdc, nvc))])

        # Nodal capacity sign constraint Jacobian: d/dx(sign * slcap) = sign * I at slcap positions
        if self.nslcap != 0:
            Hslcap = sp.hstack([lil_matrix((self.nslcap, npfvar + self.nsl)),
                                diags(np.sign(self.nodal_capacity_sign) * np.ones(self.nslcap)),
                                lil_matrix((self.nslcap, self.ntapm + self.ntapt + self.n_disp_hvdc + nvc))])
        else:
            Hslcap = lil_matrix((0, self.NV))

        # VSC inequality rows (same role as Hdcu/Hdcl for the HVDC links):
        #   -It <= 0 ; It - rate/Sbase (- sl_vsc) <= 0 ; -sl_vsc <= 0
        Hvscit = csc_matrix((-np.ones(self.nvsc), (_vsc_k, col_It)),
                            shape=(self.nvsc, self.NV))
        if self.n_vsc_lim:
            _j = np.arange(self.n_vsc_lim)
            cur_r = list(_j)
            cur_c = list(col_It[self.vsc_lim_idx])
            cur_v = [1.0] * self.n_vsc_lim
            if self.n_sl_vsc:
                cur_r += list(_j)
                cur_c += list(col_sl_vsc)
                cur_v += [-1.0] * self.n_vsc_lim
            Hvsccur = csc_matrix((cur_v, (cur_r, cur_c)), shape=(self.n_vsc_lim, self.NV))
        else:
            Hvsccur = csc((0, self.NV))
        if self.n_sl_vsc:
            _j = np.arange(self.n_sl_vsc)
            Hvscsl = csc_matrix((-np.ones(self.n_sl_vsc), (_j, col_sl_vsc)),
                                shape=(self.n_sl_vsc, self.NV))
        else:
            Hvscsl = csc((0, self.NV))

        # DC line current limit rows: If - Imax (upper) and -If - Imax (lower), with If = Gf @ (Vm cos Va)
        #   dIf/dVa = -Gf diag(Vm sin Va) ; dIf/dVm = Gf diag(cos Va)
        Gf_dc = self.admittances.Yf[self.dc_current_rate_idx, :].real
        dIf_dx = sp.hstack([Gf_dc @ diags(-self.Vm * np.sin(self.Va)),
                            Gf_dc @ diags(np.cos(self.Va)),
                            csc((len(self.dc_current_rate_idx), self.NV - 2 * self.nbus))])
        HIdcu = dIf_dx
        HIdcl = - dIf_dx

        Hx = sp.vstack([
            HSf,
            HSt,
            Hvu,
            Hpu,
            Hqu,
            Hvl,
            Hpl,
            Hql,
            Hslsf,
            Hslst,
            Hslvmax,
            Hslvmin,
            Htapmu,
            Htapml,
            Htaptu,
            Htaptl,
            Hqmax,
            Hdcu,
            Hdcl,
            Hslcap,
            Hvscit,
            Hvsccur,
            Hvscsl,
            HIdcu,
            HIdcl,
        ])

        Hx = Hx.tocsc()
        te_hx = timeit.default_timer()

        # HESSIANS ---------------------------------------------------------------------------------------------------------

        if compute_hessians:

            # OBJECTIVE FUNCTION HESS --------------------------------------------------------------------------------------
            ts_fxx = timeit.default_timer()
            if self.nslcap == 0:
                fxx = diags((np.r_[
                    np.zeros(2 * self.nbus),
                    2 * self.c2 * (self.Sbase * self.Sbase),
                    np.zeros(self.n_gen_disp_sh + self.nsl + self.nslcap + self.ntapm + self.ntapt
                             + self.n_disp_hvdc + nvc)
                ]) * self.objective_scale).tocsc()
            else:
                fxx = csc((self.NV, self.NV))

            te_fxx = timeit.default_timer()
            # EQUALITY CONSTRAINTS HESS ------------------------------------------------------------------------------------
            '''
            The following matrix represents the structure of the hessian matrix for the equality constraints

                         N         N         Ng        Ng       nsl       ntapm       ntapt       ndc        vsc
                    +---------+---------+---------+---------+---------+-----------+-----------+----------+----------+
               N    |  Gvava  |  Gvavm  |  Gvapg  |  Gvaqg  |  Gvasl  |  Gvatapm  |  Gvatapt  |  Gvapdc  | Gvavsc   |
                    +---------+---------+---------+---------+---------+-----------+-----------+----------+----------+
               N    |  Gvmva  |  Gvmvm  |  Gvmpg  |  Gvmqg  |  Gvmsl  |  Gvmtapm  |  Gvmtapt  |  Gvmpdc  | Gvmvsc   |
                    +---------+---------+---------+---------+---------+-----------+-----------+----------+----------+
               Ng   |  Gpgva  |  Gpgvm  |  Gpgpg  |  Gpgqg  |  Gpgsl  |  Gpgtapm  |  Gpgtapt  |  Gpgpdc  | Gpgvsc   |
                    +---------+---------+---------+---------+---------+-----------+-----------+----------+----------+
               Ng   |  Gqgva  |  Gqgvm  |  Gqgpg  |  Gqgqg  |  Gqgsl  |  Gqgtapm  |  Gqgtapt  |  Gqgpdc  | Gqgvsc   |
                    +---------+---------+---------+---------+---------+-----------+-----------+----------+----------+
               nsl  |  Gslva  |  Gslvm  |  Gslpg  |  Gslqg  |  Gslsl  |  Gsltapm  |  Gsltapt  |  Gslpdc  | Gslvsc   |
                    +---------+---------+---------+---------+---------+-----------+-----------+----------+----------+
              ntapm | Gtapmva | Gtapmvm | Gtapmpg | Gtapmqg | Gtapmsl | Gtapmtapm | Gtapmtapt | Gtapmpdc | Gtapmvsc |
                    +---------+---------+---------+---------+---------+-----------+-----------+----------+----------+
              ntapt | Gtaptva | Gtaptvm | Gtaptpg | Gtaptqg | Gtaptsl | Gtapttapm | Gtapttapt | Gtaptpdc | Gtaptvsc |
                    +---------+---------+---------+---------+---------+-----------+-----------+----------+----------+
               ndc  | Gpdcva  | Gpdcvm  | Gpdcpg  | Gpdcqg  | Gpdcsl  | Gpdctapm  | Gpdctapt  | Gpdcpdc  | Gpdcvsc  |
                    +---------+---------+---------+---------+---------+-----------+-----------+----------+----------+
               vsc  | Gvscva  | Gvscvm  | Gvscpg  | Gvscqg  | Gvscsl  | Gvsctapm  | Gvsctapt  | Gvscpdc  | Gvscvsc  |
                    +---------+---------+---------+---------+---------+-----------+-----------+----------+----------+

            The VSC extension adds a trailing variable group
            vsc = [Pt | Qt | Pf | It | slV] (one extra row/col band), so Gxx is
            full (NV x NV). The Pfdc/AC blocks above are unchanged. The only
            non-zero VSC second derivatives come from the two new equality rows
            (weighted by their multipliers lam_loss, lam_curd):

              loss   : d2/dIt2 = 2*a3
              curdef : d2/dIt2 = 2*Vm[T]^2 ;  d2/dVm[T]2 = 2*It^2 ;
                       d2/dIt dVm[T] = 4*It*Vm[T] ;  d2/dPt2 = d2/dQt2 = -2
            '''
            ts_gxx = timeit.default_timer()
            # P
            lam_p = lam[0: self.nbus]
            lam_diag_p = diags(lam_p)

            B_p = np.conj(self.admittances.Ybus @ Vmat)
            # data = self.admittances.Ybus.data * self.V[self.Ybus_indices]
            # B_p = csc_matrix((np.conj(data), self.Ybus_indices, self.Ybus_indptr),
            #                  shape=(self.nbus, self.nbus)).transpose()

            D_p = np.conj(self.admittances.Ybus).T @ Vmat
            # data = np.conj(self.admittances.Ybus.data) * self.V[self.Ybus_cols]
            # D_p = csc_matrix((data, (self.Ybus_cols, self.Ybus_indices)),
            #                  shape=(self.nbus, self.nbus)).transpose()

            I_p = np.conj(Vmat) @ (D_p @ lam_diag_p - diags(D_p @ lam_p))
            F_p = lam_diag_p @ Vmat @ (B_p - diags(np.conj(Ibus)))
            C_p = lam_diag_p @ Vmat @ B_p

            # Terms with Vm derivatives: diags(1/Vm) @ Vmat = E, written without dividing by Vm
            B_E = np.conj(self.admittances.Ybus @ E)
            I_pE = np.conj(E) @ (D_p @ lam_diag_p - diags(D_p @ lam_p))
            F_pE = lam_diag_p @ E @ (B_p - diags(np.conj(Ibus)))
            C_pE = lam_diag_p @ E @ B_E

            Gaa_p = I_p + F_p
            Gva_p = 1j * (I_pE - F_pE)
            Gvv_p = C_pE + C_pE.T

            # Q
            lam_q = lam[self.nbus: 2 * self.nbus]
            lam_diag_q = diags(lam_q)

            B_q = np.conj(self.admittances.Ybus @ Vmat)
            D_q = np.conj(self.admittances.Ybus).T @ Vmat
            I_q = np.conj(Vmat) @ (D_q @ lam_diag_q - diags(D_q @ lam_q))
            F_q = lam_diag_q @ Vmat @ (B_q - diags(np.conj(Ibus)))
            C_q = lam_diag_q @ Vmat @ B_q

            I_qE = np.conj(E) @ (D_q @ lam_diag_q - diags(D_q @ lam_q))
            F_qE = lam_diag_q @ E @ (B_q - diags(np.conj(Ibus)))
            C_qE = lam_diag_q @ E @ B_E

            Gaa_q = I_q + F_q
            Gva_q = 1j * (I_qE - F_qE)
            Gvv_q = C_qE + C_qE.T

            Gaa = Gaa_p.real + Gaa_q.imag
            Gva = Gva_p.real + Gva_q.imag
            Gav = Gva.T
            Gvv = Gvv_p.real + Gvv_q.imag

            (GSdmdm, dSfdmdm, dStdmdm,
             GSdmdvm, dSfdmdvm, dStdmdvm,
             GSdmdva, dSfdmdva, dStdmdva,
             GSdmdt, dSfdmdt, dStdmdt,
             GSdtdt, dSfdtdt, dStdtdt,
             GSdtdvm, dSfdtdvm, dStdtdvm,
             GSdtdva, dSfdtdva, dStdtdva) = self.compute_branch_power_second_derivatives(lam[0: 2 * self.nbus],
                                                                                         mu[0: 2 * self.n_br_mon])

            if self.ntapm + self.ntapt != 0:
                G1 = sp.hstack(
                    [Gaa, Gav, lil_matrix((self.nbus, 2 * self.n_gen_disp_sh + self.nsl + self.nslcap)), GSdmdva,
                     GSdtdva,
                     lil_matrix((self.nbus, self.n_disp_hvdc + nvc))])
                G2 = sp.hstack(
                    [Gva, Gvv, lil_matrix((self.nbus, 2 * self.n_gen_disp_sh + self.nsl + self.nslcap)), GSdmdvm,
                     GSdtdvm,
                     lil_matrix((self.nbus, self.n_disp_hvdc + nvc))])
                G3 = sp.hstack(
                    [GSdmdva.T, GSdmdvm.T, lil_matrix((self.ntapm, 2 * self.n_gen_disp_sh + self.nsl + self.nslcap)),
                     GSdmdm, GSdmdt.T, lil_matrix((self.ntapm, self.n_disp_hvdc + nvc))])
                G4 = sp.hstack(
                    [GSdtdva.T, GSdtdvm.T, lil_matrix((self.ntapt, 2 * self.n_gen_disp_sh + self.nsl + self.nslcap)),
                     GSdmdt, GSdtdt, lil_matrix((self.ntapt, self.n_disp_hvdc + nvc))])

                Gxx = sp.vstack(
                    [G1, G2, lil_matrix((2 * self.n_gen_disp_sh + self.nsl + self.nslcap, self.NV)), G3, G4,
                     lil_matrix((self.n_disp_hvdc + nvc, self.NV))]).tocsc()

            else:
                G1 = sp.hstack(
                    [Gaa, Gav,
                     lil_matrix((self.nbus,
                                 2 * self.n_gen_disp_sh + self.nsl + self.nslcap + self.n_disp_hvdc + nvc))])
                G2 = sp.hstack(
                    [Gva, Gvv,
                     lil_matrix((self.nbus,
                                 2 * self.n_gen_disp_sh + self.nsl + self.nslcap + self.n_disp_hvdc + nvc))])
                Gxx = sp.vstack(
                    [G1, G2, lil_matrix((2 * self.n_gen_disp_sh + self.nsl + self.nslcap
                                         + self.n_disp_hvdc + nvc, self.NV))]).tocsc()

            # VSC equality-constraint second derivatives (loss + Ilim rows),
            # weighted by their multipliers. -It<=0 / It-rate<=0 are linear.
            if self.nvsc:
                base = 2 * self.nbus + self.n_slack + self.npv
                lam_loss = lam[base: base + self.nvsc]
                lam_curd = lam[base + self.nvsc: base + 2 * self.nvsc]
                col_Vm_t = self.nbus + self.T_vsc
                hr = np.concatenate([col_It,
                                     col_It, col_Vm_t, col_It, col_Vm_t,
                                     col_Pt, col_Qt])
                hc = np.concatenate([col_It,
                                     col_It, col_Vm_t, col_Vm_t, col_It,
                                     col_Pt, col_Qt])
                hv = np.concatenate([lam_loss * 2.0 * self.vsc_alpha3,
                                     lam_curd * 2.0 * vm_t ** 2,
                                     lam_curd * 2.0 * self.It_vsc ** 2,
                                     lam_curd * 4.0 * self.It_vsc * vm_t,
                                     lam_curd * 4.0 * self.It_vsc * vm_t,
                                     lam_curd * (-2.0) * np.ones(self.nvsc),
                                     lam_curd * (-2.0) * np.ones(self.nvsc)])
                Gxx = (Gxx + csc_matrix((hv, (hr, hc)), shape=(self.NV, self.NV))).tocsc()

                # Pfp = Vm[F]*cos(Va[F])*Ifp and Pfn = -Vm[Fn]*cos(Va[Fn])*Ifp enter the loss row with a
                # minus sign (multiplier lam_loss).
                # Second derivatives of Vm*cos(Va)*Ifp: (Vm,Ifp) cos(Va), (Va,Ifp) -Vm*sin(Va),
                # (Va,Va) -Vm*cos(Va)*Ifp, (Vm,Va) -sin(Va)*Ifp
                col_Va_f = self.F_vsc
                col_Vm_f = self.nbus + self.F_vsc
                col_Va_n = Fn_b
                col_Vm_n = self.nbus + Fn_b
                col_Ifp_n = col_Ifp[has_return]
                rows_p = np.concatenate([col_Vm_f, col_Ifp, col_Va_f, col_Ifp, col_Va_f, col_Vm_f, col_Va_f])
                cols_p = np.concatenate([col_Ifp, col_Vm_f, col_Ifp, col_Va_f, col_Va_f, col_Va_f, col_Vm_f])
                d2_p = np.concatenate([cos_p, cos_p, -vm_p * sin_p, -vm_p * sin_p,
                                       -vm_p * cos_p * self.Ifp_vsc,
                                       -sin_p * self.Ifp_vsc, -sin_p * self.Ifp_vsc])
                rows_n = np.concatenate([col_Vm_n, col_Ifp_n, col_Va_n, col_Ifp_n, col_Va_n, col_Vm_n, col_Va_n])
                cols_n = np.concatenate([col_Ifp_n, col_Vm_n, col_Ifp_n, col_Va_n, col_Va_n, col_Va_n, col_Vm_n])
                d2_n = np.concatenate([cos_n, cos_n, -vm_n * sin_n, -vm_n * sin_n,
                                       -vm_n * cos_n * ifp_b,
                                       -sin_n * ifp_b, -sin_n * ifp_b])
                hr = np.concatenate([rows_p, rows_n])
                hc = np.concatenate([cols_p, cols_n])
                hv = np.concatenate([np.tile(-lam_loss, 7) * d2_p,  # loss row: -Pfp
                                     np.tile(lam_loss[has_return], 7) * d2_n])  # loss row: -Pfn
                Gxx = (Gxx + csc_matrix((hv, (hr, hc)), shape=(self.NV, self.NV))).tocsc()

            # DC current balance second derivatives, weighted by lam_i:
            #   dI = Re(Ybus V) + I_conv - Re(T),   T = conj(S_inj / (V + 1e-20))
            # Network term Re(Ybus V): a = Ybus^T lam_i
            #   (Va,Va) Re(-a V),   (Vm,Va) Re(1j a e^{jVa}),   (Vm,Vm) 0
            # Injection term -Re(T) at its own bus:
            #   (Vm,Vm) 2 conj(S) conj(E)^2 / conj(V + 1e-20)^3
            #   (Va,Va) conj(S) conj(V) / conj(V + 1e-20)^2 - 2 conj(S) conj(V)^2 / conj(V + 1e-20)^3
            #   (Vm,Va) 1j conj(S) conj(E) / conj(V + 1e-20)^2 - 2j conj(S) conj(E) conj(V) / conj(V + 1e-20)^3
            #   (Pg,Vm) -conj(E) / conj(V + 1e-20)^2,  (Pg,Va) 1j conj(V) / conj(V + 1e-20)^2
            #   (Qg,Vm) 1j conj(E) / conj(V + 1e-20)^2,  (Qg,Va) conj(V) / conj(V + 1e-20)^2
            if self.n_dc_bus:
                a = self.admittances.Ybus.T @ lam_i
                cS = np.conj(S_inj)
                cE = np.conj(eva)
                cV = np.conj(self.V)
                Hvava = diags((-a * self.V).real
                              - lam_i * (cS * cV / np.conj(self.V + 1e-20) ** 2
                                         - 2.0 * cS * cV ** 2 / np.conj(self.V + 1e-20) ** 3).real)
                Hvmva = diags((1j * a * eva).real
                              - lam_i * (1j * cS * cE / np.conj(self.V + 1e-20) ** 2
                                         - 2j * cS * cE * cV / np.conj(self.V + 1e-20) ** 3).real)
                Hvmvm = diags(- lam_i * (2.0 * cS * cE ** 2 / np.conj(self.V + 1e-20) ** 3).real)
                Hvmpg = diags(- lam_i * (-cE / np.conj(self.V + 1e-20) ** 2).real) @ self.Cdispgen_sh
                Hvapg = diags(- lam_i * (1j * cV / np.conj(self.V + 1e-20) ** 2).real) @ self.Cdispgen_sh
                Hvmqg = diags(- lam_i * (1j * cE / np.conj(self.V + 1e-20) ** 2).real) @ self.Cdispgen_sh
                Hvaqg = diags(- lam_i * (cV / np.conj(self.V + 1e-20) ** 2).real) @ self.Cdispgen_sh
                n_gs = self.n_gen_disp_sh
                GIxx = sp.bmat([[Hvava, Hvmva, Hvapg, Hvaqg],
                                [Hvmva, Hvmvm, Hvmpg, Hvmqg],
                                [Hvapg.T, Hvmpg.T, csc((n_gs, n_gs)), csc((n_gs, n_gs))],
                                [Hvaqg.T, Hvmqg.T, csc((n_gs, n_gs)), csc((n_gs, n_gs))]])
                GIxx = sp.block_diag([GIxx, csc((self.NV - npfvar, self.NV - npfvar))])
                Gxx = (Gxx + GIxx).tocsc()

            te_gxx = timeit.default_timer()
            # INEQUALITY CONSTRAINTS HESS ----------------------------------------------------------------------------------
            '''
            The following matrix represents the structure of the hessian matrix for the inequality constraints

                        N         N         Ng        Ng       nsl       ntapm       ntapt       ndc        vsc
                   +---------+---------+---------+---------+---------+-----------+-----------+----------+----------+
              N    |  Hvava  |  Hvavm  |  Hvapg  |  Hvaqg  |  Hvasl  |  Hvatapm  |  Hvatapt  |  Hvapdc  | Hvavsc   |
                   +---------+---------+---------+---------+---------+-----------+-----------+----------+----------+
              N    |  Hvmva  |  Hvmvm  |  Hvmpg  |  Hvmqg  |  Hvmsl  |  Hvmtapm  |  Hvmtapt  |  Hvmpdc  | Hvmvsc   |
                   +---------+---------+---------+---------+---------+-----------+-----------+----------+----------+
              Ng   |  Hpgva  |  Hpgvm  |  Hpgpg  |  Hpgqg  |  Hpgsl  |  Hpgtapm  |  Hpgtapt  |  Hpgpdc  | Hpgvsc   |
                   +---------+---------+---------+---------+---------+-----------+-----------+----------+----------+
              Ng   |  Hqgva  |  Hqgvm  |  Hqgpg  |  Hqgqg  |  Hqgsl  |  Hqgtapm  |  Hqgtapt  |  Hqgpdc  | Hqgvsc   |
                   +---------+---------+---------+---------+---------+-----------+-----------+----------+----------+
              nsl  |  Hslva  |  Hslvm  |  Hslpg  |  Hslqg  |  Hslsl  |  Hsltapm  |  Hsltapt  |  Hslpdc  | Hslvsc   |
                   +---------+---------+---------+---------+---------+-----------+-----------+----------+----------+
             ntapm | Htapmva | Htapmvm | Htapmpg | Htapmqg | Htapmsl | Htapmtapm | Htapmtapt | Htapmpdc | Htapmvsc |
                   +---------+---------+---------+---------+---------+-----------+-----------+----------+----------+
             ntapt | Htaptva | Htaptvm | Htaptpg | Htaptqg | Htaptsl | Htapttapm | Htapttapt | Htaptpdc | Htaptvsc |
                   +---------+---------+---------+---------+---------+-----------+-----------+----------+----------+
              ndc  | Hpdcva  | Hpdcvm  | Hpdcpg  | Hpdcqg  | Hpdcsl  | Hpdctapm  | Hpdctapt  | Hpdcpdc  | Hpdcvsc  |
                   +---------+---------+---------+---------+---------+-----------+-----------+----------+----------+
              vsc  | Hvscva  | Hvscvm  | Hvscpg  | Hvscqg  | Hvscsl  | Hvsctapm  | Hvsctapt  | Hvscpdc  | Hvscvsc  |
                   +---------+---------+---------+---------+---------+-----------+-----------+----------+----------+

            Hxx is padded to the full (NV x NV) including the trailing
            vsc = [Pt | Qt | Pf | It | slV] band. The three VSC inequalities
            (-It <= 0, It - rate/Sb (- slV) <= 0, -slV <= 0) are all linear, so
            their second derivative is zero
               '''

            ts_hxx = timeit.default_timer()

            muf = mu[0: self.n_br_mon]
            mut = mu[self.n_br_mon: 2 * self.n_br_mon]
            muf_mat = diags(muf)
            mut_mat = diags(mut)
            Smuf_mat = diags(Sfmat.conj() @ muf)
            Smut_mat = diags(Stmat.conj() @ mut)

            Af = np.conj(Yf_mon).T @ Smuf_mat @ self.Cfmon
            Bf = np.conj(Vmat) @ Af @ Vmat
            Df = diags(Af @ self.V) @ np.conj(Vmat)
            Ef = diags(Af.T @ np.conj(self.V)) @ Vmat
            Ff = Bf + Bf.T
            Sfvava = Ff - Df - Ef
            # diags(1/Vm) @ (Bf - Bf.T - Df + Ef) and diags(1/Vm) @ Ff @ diags(1/Vm), without dividing by Vm
            Sfvmva = 1j * (np.conj(E) @ Af @ Vmat - E @ Af.T @ np.conj(Vmat)
                           - diags(Af @ self.V) @ np.conj(E) + diags(Af.T @ np.conj(self.V)) @ E)
            Sfvavm = Sfvmva.T
            BfE = np.conj(E) @ Af @ E
            Sfvmvm = BfE + BfE.T

            if self.options.ips_control_q_limits:  # using reactive power control

                # TODO: Avoid negative slicing

                b = None  # This allows proper slicing of the mu vector when n_disp_hvdc is 0.
                if self.n_disp_hvdc != 0:
                    b = - 2 * self.n_disp_hvdc

                Hqpgpg = diags(
                    np.r_[np.array([2] * self.n_gen_disp) * mu[- self.n_gen_disp - 2 * self.n_disp_hvdc:b],
                    np.zeros(self.nsh)]
                )

                Hqqgqg = diags(
                    np.r_[np.array([2] * self.n_gen_disp) * mu[- self.n_gen_disp - 2 * self.n_disp_hvdc:b],
                    np.zeros(self.nsh)]
                )

                Hqvmvm = (self.Cdispgen @ diags(mu[- self.n_gen_disp - 2 * self.n_disp_hvdc: b])
                          @ (- 2 * diags(np.power(self.Inom, 2.0)) * self.Cdispgen_t))
            else:
                Hqpgpg = lil_matrix((self.n_gen_disp_sh, self.n_gen_disp_sh))
                Hqqgqg = lil_matrix((self.n_gen_disp_sh, self.n_gen_disp_sh))
                Hqvmvm = lil_matrix((self.nbus, self.nbus))

            Hfvava = 2 * (Sfvava + Sfva.T @ muf_mat @ np.conj(Sfva)).real
            Hfvmva = 2 * (Sfvmva + Sfvm.T @ muf_mat @ np.conj(Sfva)).real
            Hfvavm = 2 * (Sfvavm + Sfva.T @ muf_mat @ np.conj(Sfvm)).real
            Hfvmvm = 2 * (Sfvmvm + Sfvm.T @ muf_mat @ np.conj(Sfvm)).real

            At = np.conj(Yt_mon).T @ Smut_mat @ self.Ctmon
            Bt = np.conj(Vmat) @ At @ Vmat
            Dt = diags(At @ self.V) @ np.conj(Vmat)
            Et = diags(At.T @ np.conj(self.V)) @ Vmat
            Ft = Bt + Bt.T
            Stvava = Ft - Dt - Et
            Stvmva = 1j * (np.conj(E) @ At @ Vmat - E @ At.T @ np.conj(Vmat)
                           - diags(At @ self.V) @ np.conj(E) + diags(At.T @ np.conj(self.V)) @ E)
            Stvavm = Stvmva.T
            BtE = np.conj(E) @ At @ E
            Stvmvm = BtE + BtE.T

            Htvava = 2 * (Stvava + Stva.T @ mut_mat @ np.conj(Stva)).real
            Htvmva = 2 * (Stvmva + Stvm.T @ mut_mat @ np.conj(Stva)).real
            Htvavm = 2 * (Stvavm + Stva.T @ mut_mat @ np.conj(Stvm)).real
            Htvmvm = 2 * (Stvmvm + Stvm.T @ mut_mat @ np.conj(Stvm)).real

            if self.ntapm + self.ntapt != 0:

                Hftapmva = 2 * (dSfdmdva.T + Sftapm.T @ muf_mat @ np.conj(Sfva)).real
                Hftapmvm = 2 * (dSfdmdvm.T + Sftapm.T @ muf_mat @ np.conj(Sfvm)).real
                Hftaptva = 2 * (dSfdtdva.T + Sftapt.T @ muf_mat @ np.conj(Sfva)).real
                Hftaptvm = 2 * (dSfdtdvm.T + Sftapt.T @ muf_mat @ np.conj(Sfvm)).real
                Hftapmtapm = 2 * (dSfdmdm.T + Sftapm.T @ muf_mat @ np.conj(Sftapm)).real
                Hftapttapt = 2 * (dSfdtdt.T + Sftapt.T @ muf_mat @ np.conj(Sftapt)).real
                Hftapmtapt = 2 * (dSfdmdt.T + Sftapm.T @ muf_mat @ np.conj(Sftapt)).real

                Httapmva = 2 * (dStdmdva.T + Sttapm.T @ mut_mat @ np.conj(Stva)).real
                Httapmvm = 2 * (dStdmdvm.T + Sttapm.T @ mut_mat @ np.conj(Stvm)).real
                Httaptva = 2 * (dStdtdva.T + Sttapt.T @ mut_mat @ np.conj(Stva)).real
                Httaptvm = 2 * (dStdtdvm.T + Sttapt.T @ mut_mat @ np.conj(Stvm)).real
                Httapmtapm = 2 * (dStdmdm.T + Sttapm.T @ mut_mat @ np.conj(Sttapm)).real
                Httapttapt = 2 * (dStdtdt.T + Sttapt.T @ mut_mat @ np.conj(Sttapt)).real
                Httapmtapt = 2 * (dStdmdt.T + Sttapm.T @ mut_mat @ np.conj(Sttapt)).real

                H1 = sp.hstack([Hfvava + Htvava,
                                Hfvavm + Htvavm,
                                lil_matrix((self.nbus, 2 * self.n_gen_disp_sh + self.nsl + self.nslcap)),
                                Hftapmva.T + Httapmva.T,
                                Hftaptva.T + Httaptva.T,
                                lil_matrix((self.nbus, self.n_disp_hvdc + nvc))])

                H2 = sp.hstack([Hfvmva + Htvmva,
                                Hfvmvm + Htvmvm + Hqvmvm,
                                lil_matrix((self.nbus, 2 * self.n_gen_disp_sh + self.nsl + self.nslcap)),
                                Hftapmvm.T + Httapmvm.T,
                                Hftaptvm.T + Httaptvm.T,
                                lil_matrix((self.nbus, self.n_disp_hvdc + nvc))])

                H3 = sp.hstack(
                    [lil_matrix((self.n_gen_disp_sh, 2 * self.nbus)), Hqpgpg, lil_matrix(
                        (self.n_gen_disp_sh,
                         self.n_gen_disp_sh + self.nsl + self.nslcap + self.ntapm + self.ntapt + self.n_disp_hvdc + nvc))])

                H4 = sp.hstack(
                    [lil_matrix((self.n_gen_disp_sh,
                                 2 * self.nbus + self.n_gen_disp_sh)),
                     Hqqgqg,
                     lil_matrix((self.n_gen_disp_sh,
                                 self.nsl + self.nslcap + self.ntapm + self.ntapt + self.n_disp_hvdc + nvc))])

                H5 = sp.hstack([Hftapmva + Httapmva,
                                Hftapmvm + Httapmvm,
                                lil_matrix((self.ntapm, 2 * self.n_gen_disp_sh + self.nsl + self.nslcap)),
                                Hftapmtapm + Httapmtapm,
                                Hftapmtapt + Httapmtapt,
                                lil_matrix((self.ntapm, self.n_disp_hvdc + nvc))])

                H6 = sp.hstack([Hftaptva + Httaptva,
                                Hftaptvm + Httaptvm,
                                lil_matrix((self.ntapt, 2 * self.n_gen_disp_sh + self.nsl + self.nslcap)),
                                Hftapmtapt.T + Httapmtapt.T,
                                Hftapttapt + Httapttapt,
                                lil_matrix((self.ntapt, self.n_disp_hvdc + nvc))])

                Hxx = sp.vstack([H1, H2, H3, H4, lil_matrix((self.nsl + self.nslcap, self.NV)), H5, H6,
                                 lil_matrix((self.n_disp_hvdc + nvc, self.NV))]).tocsc()

            else:
                H1 = sp.hstack([Hfvava + Htvava,
                                Hfvavm + Htvavm,
                                lil_matrix((self.nbus,
                                            2 * self.n_gen_disp_sh + self.nsl + self.nslcap + self.n_disp_hvdc + nvc))])

                H2 = sp.hstack([Hfvmva + Htvmva,
                                Hfvmvm + Htvmvm + Hqvmvm,
                                lil_matrix((self.nbus,
                                            2 * self.n_gen_disp_sh + self.nsl + self.nslcap + self.n_disp_hvdc + nvc))])

                H3 = sp.hstack([lil_matrix((self.n_gen_disp_sh, 2 * self.nbus)),
                                Hqpgpg,
                                lil_matrix((self.n_gen_disp_sh,
                                            self.n_gen_disp_sh + self.nsl + self.nslcap + self.n_disp_hvdc + nvc))])

                H4 = sp.hstack([lil_matrix((self.n_gen_disp_sh, 2 * self.nbus + self.n_gen_disp_sh)), Hqqgqg,
                                lil_matrix((self.n_gen_disp_sh, self.nsl + self.nslcap + self.n_disp_hvdc + nvc))])

                Hxx = sp.vstack([H1, H2, H3, H4,
                                 lil_matrix((self.nsl + self.nslcap + self.n_disp_hvdc + nvc, self.NV))]).tocsc()

            # DC line current limits (last 2*n_dc rows of hval): h_u = If - Imax, h_l = -If - Imax
            #   sum mu * d2h = sum (mu_u - mu_l) d2If, and d2If enters through Vm_j cos(Va_j),
            #   weighted by w = Gf^T (mu_u - mu_l): (Va,Va) -Vm cos Va ; (Vm,Va) -sin Va ; (Vm,Vm) 0
            n_dc = len(self.dc_current_rate_idx)
            if n_dc:
                mu_idc_u = mu[self.nineq - 2 * n_dc: self.nineq - n_dc]
                mu_idc_l = mu[self.nineq - n_dc: self.nineq]
                w = Gf_dc.T @ (mu_idc_u - mu_idc_l)
                col_va = np.arange(self.nbus)
                col_vm = self.nbus + col_va
                hr = np.concatenate([col_va, col_vm, col_va])
                hc = np.concatenate([col_va, col_va, col_vm])
                hv = np.concatenate([- w * self.Vm * np.cos(self.Va),
                                     - w * np.sin(self.Va),
                                     - w * np.sin(self.Va)])
                Hxx = (Hxx + csc((hv, (hr, hc)), shape=(self.NV, self.NV))).tocsc()

            te_hxx = timeit.default_timer()
        else:
            # Return empty structures
            fxx = csc((self.NV, self.NV))
            Gxx = csc((self.NV, self.NV))
            Hxx = csc((self.NV, self.NV))
            ts_fxx = 0
            te_fxx = 0
            ts_gxx = 0
            te_gxx = 0
            ts_hxx = 0
            te_hxx = 0

        # # Save to csv fx, Gx, Hx, fxx, Gxx, Hxx
        #
        # fx.tofile('fx_n.csv', sep=',')
        # Gx.toarray().tofile('Gx_n.csv', sep=',')
        # Hx.toarray().tofile('Hx_n.csv', sep=',')
        # fxx.toarray().tofile('fxx_n.csv', sep=',')
        # Gxx.toarray().tofile('Gxx_n.csv', sep=',')
        # Hxx.toarray().tofile('Hxx_n.csv', sep=',')

        #
        # print(1000 * np.array([te_fx - ts_fx,
        #                        te_gx - ts_gx,
        #                        te_hx - ts_hx,
        #                        te_fxx - ts_fxx,
        #                        te_gxx - ts_gxx,
        #                        te_hxx - ts_hxx]), 100 * np.array([te_fx - ts_fx,
        #                                                           te_gx - ts_gx,
        #                                                           te_hx - ts_hx,
        #                                                           te_fxx - ts_fxx,
        #                                                           te_gxx - ts_gxx,
        #                                                           te_hxx - ts_hxx]) / (te_hxx - ts_fx))

        return fx, Gx, Hx, fxx, Gxx, Hxx

    def compute_branch_power_derivatives(self) -> Tuple[
        csr_matrix, lil_matrix, lil_matrix, csr_matrix, lil_matrix, lil_matrix]:
        """
        TODO: Move outside of the class
        :return: First power derivatives with respect to the tap variables
                [dSbusdm, dSfdm, dStdm, dSbusdt, dSfdtau, dStdtau]
        """
        ys = 1.0 / (self.R + 1.0j * self.X + 1e-20)

        nbr = len(self.all_tap_m)
        dSfdm = lil_matrix((nbr, self.ntapm), dtype=complex)
        dStdm = lil_matrix((nbr, self.ntapm), dtype=complex)
        dSfdtau = lil_matrix((nbr, self.ntapt), dtype=complex)
        dStdtau = lil_matrix((nbr, self.ntapt), dtype=complex)

        for k_pos, k in enumerate(self.k_m):
            Vf = self.V[self.from_idx[k]]
            Vt = self.V[self.to_idx[k]]
            mp = self.all_tap_m[k]
            tau = self.all_tap_tau[k]
            yk = ys[k]
            mp2 = np.power(mp, 2)

            # First derivatives with respect to the tap module.
            # Each branch is computed individually and stored
            dSfdm[k, k_pos] = Vf * (
                    (-2 * np.conj(yk * Vf) / np.power(mp, 3)) + np.conj(yk * Vt) / (mp2 * np.exp(1j * tau)))
            dStdm[k, k_pos] = Vt * (np.conj(yk * Vf) / (mp2 * np.exp(-1j * tau)))

        for k_pos, k in enumerate(self.k_tau):
            Vf = self.V[self.from_idx[k]]
            Vt = self.V[self.to_idx[k]]
            mp = self.all_tap_m[k]
            tau = self.all_tap_tau[k]
            yk = ys[k]

            # First derivatives with respect to the tap phase.
            # Each branch is computed individually and stored
            dSfdtau[k, k_pos] = Vf * 1j * np.conj(yk * Vt) / (mp * np.exp(1j * tau))
            dStdtau[k, k_pos] = Vt * -1j * np.conj(yk * Vf) / (mp * np.exp(-1j * tau))

        # Bus power injection is computed using the 'from' and 'to' powers and their connectivity matrices
        dSbusdm = self.admittances.Cf.T @ dSfdm + self.admittances.Ct.T @ dStdm
        dSbusdt = self.admittances.Cf.T @ dSfdtau + self.admittances.Ct.T @ dStdtau

        return dSbusdm, dSfdm, dStdm, dSbusdt, dSfdtau, dStdtau

    def compute_branch_power_second_derivatives(self, lam: Vec, mu: Vec) -> Tuple[
        lil_matrix, lil_matrix, lil_matrix,
        lil_matrix, lil_matrix, lil_matrix,
        lil_matrix, lil_matrix, lil_matrix,
        lil_matrix, lil_matrix, lil_matrix,
        lil_matrix, lil_matrix, lil_matrix,
        lil_matrix, lil_matrix, lil_matrix,
        lil_matrix, lil_matrix, lil_matrix]:

        """
        TODO: Move outside of the class
        :param lam: Lambda multiplier
        :param mu: Mu multiplier
        :return: Power second derivatives with respect to tap variables

        """
        ys = 1.0 / (self.R + 1.0j * self.X + 1e-20)

        dSbusdmdm = lil_matrix((self.ntapm, self.ntapm))
        dSfdmdm = lil_matrix((self.ntapm, self.ntapm), dtype=complex)
        dStdmdm = lil_matrix((self.ntapm, self.ntapm), dtype=complex)

        dSbusdmdva = lil_matrix((self.nbus, self.ntapm))
        dSfdmdva = lil_matrix((self.nbus, self.ntapm), dtype=complex)
        dStdmdva = lil_matrix((self.nbus, self.ntapm), dtype=complex)

        dSbusdmdvm = lil_matrix((self.nbus, self.ntapm))
        dSfdmdvm = lil_matrix((self.nbus, self.ntapm), dtype=complex)
        dStdmdvm = lil_matrix((self.nbus, self.ntapm), dtype=complex)

        dSbusdtdt = lil_matrix((self.ntapt, self.ntapt))
        dSfdtdt = lil_matrix((self.ntapt, self.ntapt), dtype=complex)
        dStdtdt = lil_matrix((self.ntapt, self.ntapt), dtype=complex)

        dSbusdtdva = lil_matrix((self.nbus, self.ntapt))
        dSfdtdva = lil_matrix((self.nbus, self.ntapt), dtype=complex)
        dStdtdva = lil_matrix((self.nbus, self.ntapt), dtype=complex)

        dSbusdtdvm = lil_matrix((self.nbus, self.ntapt))
        dSfdtdvm = lil_matrix((self.nbus, self.ntapt), dtype=complex)
        dStdtdvm = lil_matrix((self.nbus, self.ntapt), dtype=complex)

        dSbusdmdt = lil_matrix((self.ntapt, self.ntapm))
        dSfdmdt = lil_matrix((self.ntapt, self.ntapm), dtype=complex)
        dStdmdt = lil_matrix((self.ntapt, self.ntapm), dtype=complex)

        for m_pos, k in enumerate(self.k_m):
            f = self.from_idx[k]
            t = self.to_idx[k]
            Vf = self.V[f]
            Vt = self.V[t]
            mp = self.all_tap_m[k]
            tau = self.all_tap_tau[k]
            yk = ys[k]
            tap_unit = np.exp(1j * tau)
            tap_unit_c = np.exp(-1j * tau)

            # For each line with a module controlled transformer, compute its second derivatives w.r.t. the tap module and
            # the rest of the variables.
            mp2 = mp * mp
            mp3 = mp2 * mp
            mp4 = mp3 * mp
            dSfdmdm_ = Vf * ((6 * np.conj(yk * Vf) / mp4) - 2 * np.conj(yk * Vt) / (mp3 * tap_unit))
            dStdmdm_ = - Vt * 2 * np.conj(yk * Vf) / (mp3 * tap_unit_c)

            dSfdmdva_f = Vf * 1j * np.conj(yk * Vt) / (mp2 * tap_unit)
            dSfdmdva_t = - Vf * 1j * np.conj(yk * Vt) / (mp2 * tap_unit)

            dStdmdva_f = - Vt * 1j * np.conj(yk * Vf) / (mp2 * tap_unit_c)
            dStdmdva_t = Vt * 1j * np.conj(yk * Vf) / (mp2 * tap_unit_c)

            dSfdmdvm_f = Vf * (1 / self.Vm[f]) * ((-4 * np.conj(yk * Vf) / mp3) + np.conj(yk * Vt) / (mp2 * tap_unit))
            dSfdmdvm_t = Vf * (1 / self.Vm[t]) * np.conj(yk * Vt) / (mp2 * tap_unit)

            dStdmdvm_f = Vt * (1 / self.Vm[f]) * np.conj(yk * Vf) / (mp2 * tap_unit_c)
            dStdmdvm_t = Vt * (1 / self.Vm[t]) * np.conj(yk * Vf) / (mp2 * tap_unit_c)

            lin = np.where(self.k_tau == k)[0]  # TODO: should pass along the control type and check that instead

            if len(lin) != 0:
                tau_pos: int = int(lin[0])
                # If the trafo is controlled for both module and phase, compute these derivatives. Otherwise, they are 0
                dSfdmdt_ = - Vf * 1j * (np.conj(yk * Vt) / (mp2 * tap_unit))
                dStdmdt_ = Vt * 1j * (np.conj(yk * Vf) / (mp2 * tap_unit_c))

                dSbusdmdt[tau_pos, m_pos] = ((dSfdmdt_ * lam[f]).real + (dSfdmdt_ * lam[f + self.nbus]).imag
                                             + (dStdmdt_ * lam[t]).real + (dStdmdt_ * lam[t + self.nbus]).imag)
                if k in self.br_mon_idx:
                    # This is only included if the branch is monitored.
                    mon_pos: int = int(np.where(self.br_mon_idx == k)[0][0])
                    dSfdmdt[tau_pos, m_pos] = dSfdmdt_ * self.Sf[mon_pos].conj() * mu[mon_pos]
                    dStdmdt[tau_pos, m_pos] = dStdmdt_ * self.St[mon_pos].conj() * mu[mon_pos + self.n_br_mon]

            # Compute the hessian terms merging Sf and St into Sbus
            dSbusdmdm[m_pos, m_pos] = ((dSfdmdm_ * lam[f]).real + (dSfdmdm_ * lam[f + self.nbus]).imag
                                       + (dStdmdm_ * lam[t]).real + (dStdmdm_ * lam[t + self.nbus]).imag)
            dSbusdmdva[f, m_pos] = ((dSfdmdva_f * lam[f]).real + (dSfdmdva_f * lam[f + self.nbus]).imag
                                    + (dStdmdva_f * lam[t]).real + (dStdmdva_f * lam[t + self.nbus]).imag)
            dSbusdmdva[t, m_pos] = ((dSfdmdva_t * lam[f]).real + (dSfdmdva_t * lam[f + self.nbus]).imag
                                    + (dStdmdva_t * lam[t]).real + (dStdmdva_t * lam[t + self.nbus]).imag)
            dSbusdmdvm[f, m_pos] = ((dSfdmdvm_f * lam[f]).real + (dSfdmdvm_f * lam[f + self.nbus]).imag
                                    + (dStdmdvm_f * lam[t]).real + (dStdmdvm_f * lam[t + self.nbus]).imag)
            dSbusdmdvm[t, m_pos] = ((dSfdmdvm_t * lam[f]).real + (dSfdmdvm_t * lam[f + self.nbus]).imag
                                    + (dStdmdvm_t * lam[t]).real + (dStdmdvm_t * lam[t + self.nbus]).imag)

            if k in self.br_mon_idx:
                # Hessian terms, only for monitored lines
                mon_pos = int(np.where(self.br_mon_idx == k)[0][0])
                dSfdmdm[m_pos, m_pos] = dSfdmdm_ * self.Sf[mon_pos].conj() * mu[mon_pos]
                dStdmdm[m_pos, m_pos] = dStdmdm_ * self.St[mon_pos].conj() * mu[mon_pos + self.n_br_mon]
                dSfdmdva[f, m_pos] = dSfdmdva_f * self.Sf[mon_pos].conj() * mu[mon_pos]
                dStdmdva[f, m_pos] = dStdmdva_f * self.St[mon_pos].conj() * mu[mon_pos + self.n_br_mon]
                dSfdmdva[t, m_pos] = dSfdmdva_t * self.Sf[mon_pos].conj() * mu[mon_pos]
                dStdmdva[t, m_pos] = dStdmdva_t * self.St[mon_pos].conj() * mu[mon_pos + self.n_br_mon]
                dSfdmdvm[f, m_pos] = dSfdmdvm_f * self.Sf[mon_pos].conj() * mu[mon_pos]
                dStdmdvm[f, m_pos] = dStdmdvm_f * self.St[mon_pos].conj() * mu[mon_pos + self.n_br_mon]
                dSfdmdvm[t, m_pos] = dSfdmdvm_t * self.Sf[mon_pos].conj() * mu[mon_pos]
                dStdmdvm[t, m_pos] = dStdmdvm_t * self.St[mon_pos].conj() * mu[mon_pos + self.n_br_mon]

        for k_pos, k in enumerate(self.k_tau):
            f = self.from_idx[k]
            t = self.to_idx[k]
            Vf = self.V[f]
            Vt = self.V[t]
            Vmf = abs(Vf)
            Vmt = abs(Vt)
            mp = self.all_tap_m[k]
            tau = self.all_tap_tau[k]
            yk = ys[k]
            tap = mp * np.exp(1j * tau)
            tap_c = mp * np.exp(-1j * tau)

            # Same procedure for phase controlled transformers
            dSfdtdt_ = Vf * np.conj(yk * Vt) / tap
            dStdtdt_ = Vt * np.conj(yk * Vf) / tap_c

            dSfdtdva_f = - Vf * np.conj(yk * Vt) / tap
            dSfdtdva_t = Vf * np.conj(yk * Vt) / tap

            dStdtdva_f = - Vt * np.conj(yk * Vf) / tap_c
            dStdtdva_t = Vt * np.conj(yk * Vf) / tap_c

            dSfdtdvm_f = 1.0j * Vf / Vmf * np.conj(yk * Vt) / tap
            dSfdtdvm_t = 1.0j * Vf / Vmt * np.conj(yk * Vt) / tap

            dStdtdvm_f = -1.0j * Vt / Vmf * np.conj(yk * Vf) / tap_c
            dStdtdvm_t = -1.0j * Vt / Vmt * np.conj(yk * Vf) / tap_c

            # Merge Sf and St in Sbus
            dSbusdtdt[k_pos, k_pos] = ((dSfdtdt_ * lam[f]).real + (dSfdtdt_ * lam[f + self.nbus]).imag
                                       + (dStdtdt_ * lam[t]).real + (dStdtdt_ * lam[t + self.nbus]).imag)
            dSbusdtdva[f, k_pos] = ((dSfdtdva_f * lam[f]).real + (dSfdtdva_f * lam[f + self.nbus]).imag
                                    + (dStdtdva_f * lam[t]).real + (dStdtdva_f * lam[t + self.nbus]).imag)
            dSbusdtdva[t, k_pos] = ((dSfdtdva_t * lam[f]).real + (dSfdtdva_t * lam[f + self.nbus]).imag
                                    + (dStdtdva_t * lam[t]).real + (dStdtdva_t * lam[t + self.nbus]).imag)
            dSbusdtdvm[f, k_pos] = ((dSfdtdvm_f * lam[f]).real + (dSfdtdvm_f * lam[f + self.nbus]).imag
                                    + (dStdtdvm_f * lam[t]).real + (dStdtdvm_f * lam[t + self.nbus]).imag)
            dSbusdtdvm[t, k_pos] = ((dSfdtdvm_t * lam[f]).real + (dSfdtdvm_t * lam[f + self.nbus]).imag
                                    + (dStdtdvm_t * lam[t]).real + (dStdtdvm_t * lam[t + self.nbus]).imag)
            dSbusdtdt[k_pos, k_pos] = ((dSfdtdt_ * lam[f]).real + (dSfdtdt_ * lam[f + self.nbus]).imag
                                       + (dStdtdt_ * lam[t]).real + (dStdtdt_ * lam[t + self.nbus]).imag)

            if k in self.br_mon_idx:
                mon_pos = int(np.where(self.br_mon_idx == k)[0][0])
                dSfdtdt[k_pos, k_pos] = dSfdtdt_ * self.Sf[mon_pos].conj() * mu[mon_pos]
                dStdtdt[k_pos, k_pos] = dStdtdt_ * self.St[mon_pos].conj() * mu[mon_pos + self.n_br_mon]
                dSfdtdva[f, k_pos] = dSfdtdva_f * self.Sf[mon_pos].conj() * mu[mon_pos]
                dStdtdva[f, k_pos] = dStdtdva_f * self.St[mon_pos].conj() * mu[mon_pos + self.n_br_mon]
                dSfdtdva[t, k_pos] = dSfdtdva_t * self.Sf[mon_pos].conj() * mu[mon_pos]
                dStdtdva[t, k_pos] = dStdtdva_t * self.St[mon_pos].conj() * mu[mon_pos + self.n_br_mon]
                dSfdtdvm[f, k_pos] = dSfdtdvm_f * self.Sf[mon_pos].conj() * mu[mon_pos]
                dStdtdvm[f, k_pos] = dStdtdvm_f * self.St[mon_pos].conj() * mu[mon_pos + self.n_br_mon]
                dSfdtdvm[t, k_pos] = dSfdtdvm_t * self.Sf[mon_pos].conj() * mu[mon_pos]
                dStdtdvm[t, k_pos] = dStdtdvm_t * self.St[mon_pos].conj() * mu[mon_pos + self.n_br_mon]
                dSfdtdt[k_pos, k_pos] = dSfdtdt_ * self.Sf[mon_pos].conj() * mu[mon_pos]
                dStdtdt[k_pos, k_pos] = dStdtdt_ * self.St[mon_pos].conj() * mu[mon_pos + self.n_br_mon]

        return (dSbusdmdm, dSfdmdm, dStdmdm,
                dSbusdmdvm, dSfdmdvm, dStdmdvm,
                dSbusdmdva, dSfdmdva, dStdmdva,
                dSbusdmdt, dSfdmdt, dStdmdt,
                dSbusdtdt, dSfdtdt, dStdtdt,
                dSbusdtdvm, dSfdtdvm, dStdtdvm,
                dSbusdtdva, dSfdtdva, dStdtdva)

    def get_x_names(self) -> List[str]:
        """
        Names matching X
        :return:
        """
        cols = [f"dVa[{i}]" for i in range(self.nbus)]
        cols += [f"dVm[{i}]" for i in range(self.nbus)]
        cols += [f"dPg[{i}]" for i in range(self.n_gen_disp_sh)]
        cols += [f"dQg[{i}]" for i in range(self.n_gen_disp_sh)]
        if self.options.acopf_mode == AcOpfMode.ACOPFslacks:
            cols += [f"dsl_sf[{i}]" for i in range(self.n_br_mon)]
            cols += [f"dsl_st[{i}]" for i in range(self.n_br_mon)]
            cols += [f"dsl_vmax[{i}]" for i in range(self.npq)]
            cols += [f"dsl_vmin[{i}]" for i in range(self.npq)]
        if self.nslcap:
            cols += [f"dslcap[{i}]" for i in range(self.nslcap)]
        cols += [f"dtap_m[{i}]" for i in range(self.ntapm)]
        cols += [f"dtap_tau[{i}]" for i in range(self.ntapt)]
        cols += [f"dPfdc[{i}]" for i in range(self.n_disp_hvdc)]
        cols += [f"dPt_vsc[{i}]" for i in range(self.nvsc)]
        cols += [f"dQt_vsc[{i}]" for i in range(self.nvsc)]
        cols += [f"dIfp_vsc[{i}]" for i in range(self.nvsc)]
        cols += [f"dIt_vsc[{i}]" for i in range(self.nvsc)]
        cols += [f"dsl_vsc[{i}]" for i in range(self.n_sl_vsc)]
        return cols

    def get_g_names(self) -> List[str]:
        """
        Names matching G (equality constraints), same order as gval in update()
        :return:
        """
        is_dc = np.zeros(self.nbus, dtype=bool)
        is_dc[self.dc_bus_idx] = True

        is_grounded = np.zeros(self.nbus, dtype=bool)
        is_grounded[self.grounded_idx] = True

        rows = [f"dVm_gnd[{i}]" if is_grounded[i] else f"dP[{i}]" for i in range(self.nbus)]
        rows += [f"dVa_dc[{i}]" if is_dc[i] else f"dQ[{i}]" for i in range(self.nbus)]
        rows += [f"dVa_slack[{i}]" for i in range(self.n_slack)]
        rows += [f"dVm_pv[{i}]" for i in range(self.npv)]
        rows += [f"dloss_vsc[{i}]" for i in range(self.nvsc)]
        rows += [f"dcurdef_vsc[{i}]" for i in range(self.nvsc)]
        return rows

    def get_h_names(self) -> List[str]:
        """
        Names matching H (inequality constraints), same order as hval in update()
        :return:
        """
        rows = [f"dSf_max[{i}]" for i in range(self.n_br_mon)]
        rows += [f"dSt_max[{i}]" for i in range(self.n_br_mon)]
        rows += [f"dVm_max[{i}]" for i in range(self.npq)]
        rows += [f"dPg_max[{i}]" for i in range(self.n_gen_disp_sh)]
        rows += [f"dQg_max[{i}]" for i in range(self.n_gen_disp_sh)]
        rows += [f"dVm_min[{i}]" for i in range(self.npq)]
        rows += [f"dPg_min[{i}]" for i in range(self.n_gen_disp_sh)]
        rows += [f"dQg_min[{i}]" for i in range(self.n_gen_disp_sh)]
        if self.options.acopf_mode == AcOpfMode.ACOPFslacks:
            rows += [f"dsl_sf_pos[{i}]" for i in range(self.n_br_mon)]
            rows += [f"dsl_st_pos[{i}]" for i in range(self.n_br_mon)]
            rows += [f"dsl_vmax_pos[{i}]" for i in range(self.npq)]
            rows += [f"dsl_vmin_pos[{i}]" for i in range(self.npq)]
        rows += [f"dtap_m_max[{i}]" for i in range(self.ntapm)]
        rows += [f"dtap_m_min[{i}]" for i in range(self.ntapm)]
        rows += [f"dtap_tau_max[{i}]" for i in range(self.ntapt)]
        rows += [f"dtap_tau_min[{i}]" for i in range(self.ntapt)]
        if self.options.ips_control_q_limits:
            rows += [f"dctrl_q[{i}]" for i in range(self.n_gen_disp)]
        rows += [f"dPfdc_max[{i}]" for i in range(self.n_disp_hvdc)]
        rows += [f"dPfdc_min[{i}]" for i in range(self.n_disp_hvdc)]
        if self.nslcap:
            rows += [f"dslcap_sign[{i}]" for i in range(self.nslcap)]
        rows += [f"dIt_vsc_pos[{i}]" for i in range(self.nvsc)]
        rows += [f"dIt_vsc_max[{i}]" for i in range(self.n_vsc_lim)]
        rows += [f"dsl_vsc_pos[{i}]" for i in range(self.n_sl_vsc)]
        rows += [f"dIf_dc_max[{i}]" for i in range(len(self.dc_current_rate_idx))]
        rows += [f"dIf_dc_min[{i}]" for i in range(len(self.dc_current_rate_idx))]
        return rows

    def get_solution(self, ips_results: IpsSolution, verbose: int = 0, plot_error: bool = False):
        """

        :param ips_results:
        :param verbose:
        :param plot_error:
        :return:
        """
        self.x2var(ips_results.x)

        # Save Results DataFrame for tests
        # pd.DataFrame(Va).transpose().to_csv('REEresth.csv')
        # pd.DataFrame(Vm).transpose().to_csv('REEresV.csv')
        # pd.DataFrame(Pg_dis).transpose().to_csv('REEresP.csv')
        # pd.DataFrame(Qg_dis).transpose().to_csv('REEresQ.csv')

        Pg = np.zeros(self.ngen + self.nsh)
        Qg = np.zeros(self.ngen + self.nsh)

        Pg[self.gen_disp_idx_sh] = self.Pg
        Qg[self.gen_disp_idx_sh] = self.Qg
        Pg[self.gen_nondisp_idx] = np.real(self.Sg_undis)
        Qg[self.gen_nondisp_idx] = np.imag(self.Sg_undis)

        # The IPS problem uses p.u. balance equations and a scaled objective; undo both factors for economic results.
        lambda_scale: float = self.objective_scale * self.Sbase
        if lambda_scale > 0.0:
            lam_p: Vec = ips_results.lam[:self.nbus] / lambda_scale
            lam_q: Vec = ips_results.lam[self.nbus: 2 * self.nbus] / lambda_scale
        else:
            lam_p = ips_results.lam[:self.nbus]
            lam_q = ips_results.lam[self.nbus: 2 * self.nbus]

        loading = np.abs(self.allSf) / (self.rates + 1e-9)
        # Monitored DC lines are limited in current: their loading is |If| / Imax
        If_dc = self.admittances.Yf[self.dc_current_rate_idx, :].real @ (self.Vm * np.cos(self.Va))
        loading[self.dc_current_rate_idx] = np.abs(If_dc) / (self.rates[self.dc_current_rate_idx] + 1e-9)

        if self.options.acopf_mode == AcOpfMode.ACOPFslacks:
            overloads_sf = (np.power(np.power(self.rates[self.br_mon_idx], 2) + self.sl_sf, 0.5)
                            - self.rates[self.br_mon_idx]) * self.Sbase
            overloads_st = (np.power(np.power(self.rates[self.br_mon_idx], 2) + self.sl_st, 0.5)
                            - self.rates[self.br_mon_idx]) * self.Sbase

        else:
            overloads_sf = np.zeros_like(self.rates)
            overloads_st = np.zeros_like(self.rates)

        hvdc_power = self.nc.hvdc_data.Pset.copy()
        hvdc_power[self.hvdc_disp_idx] = self.Pfdc
        hvdc_loading = hvdc_power / (self.nc.hvdc_data.rates + 1e-9)
        tap_module = np.zeros(self.nc.nbr)
        tap_phase = np.zeros(self.nc.nbr)
        tap_module[self.k_m] = self.tap_m
        # Normalize controllable tap angles so equivalent solutions compare
        # consistently across solver trajectories.
        tap_phase[self.k_tau] = np.angle(np.exp(1j * self.tap_tau))
        Pcost = np.zeros(self.ngen + self.nsh)

        Pcost[self.gen_disp_idx_sh] = (self.c0 + self.c1 * Pg[self.gen_disp_idx_sh]
                                       + self.c2 * np.power(Pg[self.gen_disp_idx_sh], 2.0))

        Pcost[self.gen_nondisp_idx] = (self.c0n + self.c1n * np.real(self.Sg_undis)
                                       + self.c2n * np.power(np.real(self.Sg_undis), 2.0))

        nodal_capacity = self.slcap * self.Sbase

        vsc_loading = np.zeros(self.nvsc)
        if self.n_vsc_lim:
            vsc_loading[self.vsc_lim_idx] = (self.It_vsc[self.vsc_lim_idx]
                                             / self.vsc_rate_pu[self.vsc_lim_idx])

        tend = timeit.default_timer()

        if self.options.verbose > 0:
            df_bus = pd.DataFrame(data={'Va (rad)': self.Va, 'Vm (p.u.)': self.Vm,
                                        'dual price (€/MW)': lam_p, 'dual price (€/MVAr)': lam_q})
            df_gen = pd.DataFrame(data={'P (MW)': Pg * self.Sbase, 'Q (MVAr)': Qg * self.Sbase})
            df_linkdc = pd.DataFrame(data={'P_dc (MW)': self.Pfdc * self.Sbase})

            df_slsf = pd.DataFrame(data={'Slacks Sf': self.sl_sf})
            df_slst = pd.DataFrame(data={'Slacks St': self.sl_st})
            df_slvmax = pd.DataFrame(data={'Slacks Vmax': self.sl_vmax})
            df_slvmin = pd.DataFrame(data={'Slacks Vmin': self.sl_vmin})
            df_trafo_m = pd.DataFrame(data={'V (p.u.)': self.tap_m}, index=self.k_m)
            df_trafo_tau = pd.DataFrame(data={'Tau (rad)': self.tap_tau}, index=self.k_tau)
            # df_times = pd.DataFrame(data=times[1:], index=list(range(result.iterations)),
            #                         columns=['t_modadm', 't_f', 't_g', 't_h', 't_fx', 't_gx',
            #                                  't_hx', 't_fxx', 't_gxx', 't_hxx', 't_nrstep',
            #                                  't_mult', 't_steps', 't_cond', 't_iter'])

            print("Bus:\n", df_bus)
            print("V-Trafos:\n", df_trafo_m)
            print("Tau-Trafos:\n", df_trafo_tau)
            print("Gen:\n", df_gen)
            print("Link DC:\n", df_linkdc)

            print('Qshunt min: ' + str(self.Qsh_min))

            if self.options.acopf_mode == AcOpfMode.ACOPFslacks:
                print("Slacks:\n", df_slsf)
                print("Slacks:\n", df_slst)
                print("Slacks:\n", df_slvmax)
                print("Slacks:\n", df_slvmin)

            if self.optimize_nodal_capacity:
                df_nodal_cap = pd.DataFrame(data={'Nodal capacity (MW)': self.slcap * self.Sbase},
                                            index=self.capacity_nodes_idx)
                print("Nodal Capacity:\n", df_nodal_cap)
            print("Error", ips_results.error)
            print("Gamma", ips_results.gamma)
            print("Sf", self.Sf)

            # if self.options.verbose > 1:
            #     print('Times:\n', df_times)
            #     print('Relative times:\n', 100 * df_times[['t_modadm', 't_f', 't_g', 't_h', 't_fx', 't_gx',
            #                                                't_hx', 't_fxx', 't_gxx', 't_hxx', 't_nrstep',
            #                                                't_mult', 't_steps', 't_cond', 't_iter']].div(
            #         df_times['t_iter'],
            #         axis=0))

        if plot_error:
            ips_results.plot_error()

        if not ips_results.converged or ips_results.converged:

            for i in range(self.nbus):
                if abs(ips_results.dlam[i]) >= 1e-3:
                    self.logger.add_warning('Nodal Power Balance convergence tolerance not achieved',
                                            device_property="dlam",
                                            device=str(i),
                                            value=str(ips_results.dlam[i]),
                                            expected_value='< 1e-3')

                if abs(ips_results.dlam[self.nbus + i]) >= 1e-3:  # TODO: What is the difference with the previous?
                    self.logger.add_warning('Nodal Power Balance convergence tolerance not achieved',
                                            device_property="dlam",
                                            device=str(i),
                                            value=str(ips_results.dlam[i + self.nbus]),
                                            expected_value='< 1e-3')

            for pvbus in range(self.npv):
                if abs(ips_results.dlam[2 * self.nbus + 1 + pvbus]) >= 1e-3:
                    self.logger.add_warning('PV voltage module convergence tolerance not achieved',
                                            device_property="dlam",
                                            device=str(self.pv[pvbus]),
                                            value=str((ips_results.dlam[2 * self.nbus + 1 + pvbus])),
                                            expected_value='< 1e-3')

            for k in range(self.n_br_mon):
                muz_f = abs(ips_results.z[k] * ips_results.mu[k])
                muz_t = abs(ips_results.z[k + self.n_br_mon] * ips_results.mu[k + self.n_br_mon])
                if muz_f >= 1e-3:
                    self.logger.add_warning('Branch rating "from" multipliers did not reach the tolerance',
                                            device_property="mu · z",
                                            device=str(self.br_mon_idx[k]),
                                            value=str(muz_f),
                                            expected_value='< 1e-3')
                if muz_t >= 1e-3:
                    self.logger.add_warning('Branch rating "to" multipliers did not reach the tolerance',
                                            device_property="mu · z",
                                            device=str(self.br_mon_idx[k]),
                                            value=str(muz_t),
                                            expected_value='< 1e-3')

            # VSC inequalities (-It<=0, It-rate<=0) and DC line current limits follow the HVDC rows
            _vsc_tail = self.nvsc + self.n_vsc_lim + self.n_sl_vsc + 2 * len(self.dc_current_rate_idx)
            for link in range(self.n_disp_hvdc):
                muz_f = abs(ips_results.z[self.nineq - _vsc_tail - 2 * self.n_disp_hvdc + link]
                            * ips_results.mu[self.nineq - _vsc_tail - 2 * self.n_disp_hvdc + link])
                muz_t = abs(
                    ips_results.z[self.nineq - _vsc_tail - self.n_disp_hvdc + link] * ips_results.mu[
                        self.nineq - _vsc_tail - self.n_disp_hvdc + link])
                if muz_f >= 1e-3:
                    self.logger.add_warning('HVDC rating "from" multipliers did not reach the tolerance',
                                            device_property="mu · z",
                                            device=str(link),
                                            value=str(muz_f),
                                            expected_value='< 1e-3')
                if muz_t >= 1e-3:
                    self.logger.add_warning('HVDC rating "to" multipliers did not reach the tolerance',
                                            device_property="mu · z",
                                            device=str(link),
                                            value=str(muz_t),
                                            expected_value='< 1e-3')

            if self.options.acopf_mode == AcOpfMode.ACOPFslacks:
                for k in range(self.n_br_mon):
                    if overloads_sf[k] > self.options.ips_tolerance * self.Sbase:
                        self.logger.add_warning('Branch overload in the from sense (MVA)',
                                                device=str(self.br_mon_idx[k]),
                                                device_property="Slack",
                                                value=str(overloads_sf[k]),
                                                expected_value=f'< {self.options.ips_tolerance * self.Sbase}')

                    if overloads_st[k] > self.options.ips_tolerance * self.Sbase:
                        self.logger.add_warning('Branch overload in the to sense (MVA)',
                                                device=str(self.br_mon_idx[k]),
                                                device_property="Slack",
                                                value=str(overloads_st[k]),
                                                expected_value=f'< {self.options.ips_tolerance * self.Sbase}')

                for i in range(self.npq):
                    if self.sl_vmax[i] > self.options.ips_tolerance:
                        self.logger.add_warning('Overvoltage',
                                                device_property="Slack",
                                                device=str(self.pq[i]),
                                                value=str(self.sl_vmax[i]),
                                                expected_value=f'>{self.options.ips_tolerance}')
                    if self.sl_vmin[i] > self.options.ips_tolerance:
                        self.logger.add_warning('Undervoltage',
                                                device_property="Slack",
                                                device=str(self.pq[i]),
                                                value=str(self.sl_vmin[i]),
                                                expected_value=f'> {self.options.ips_tolerance}')

        if verbose > 0:
            if len(self.logger):
                self.logger.print()

        # VSC DC power Pfp + Pfn = (Vdc_p - Vdc_n) * Ifp
        Udc_vsc = self.Vm[self.F_vsc] * np.cos(self.Va[self.F_vsc])
        has_return = self.Fn_vsc > -1
        Udc_vsc[has_return] -= self.Vm[self.Fn_vsc[has_return]] * np.cos(self.Va[self.Fn_vsc[has_return]])
        Pf_vsc = Udc_vsc * self.Ifp_vsc

        self.results = NonlinearOPFResults(Va=self.Va, Vm=self.Vm, S=self.Scalc,
                                           Sf=self.allSf, St=self.allSt, loading=loading,
                                           Pg=Pg[:self.ngen], Qg=Qg[:self.ngen], Qsh=Qg[self.ngen:],
                                           Pcost=Pcost[:self.ngen],
                                           tap_module=tap_module,
                                           tap_phase=tap_phase,
                                           hvdc_Pf=hvdc_power, hvdc_loading=hvdc_loading,
                                           vsc_Pt=self.Pt_vsc, vsc_Qt=self.Qt_vsc,
                                           vsc_Pf=Pf_vsc, vsc_It=self.It_vsc,
                                           vsc_loading=vsc_loading,
                                           lam_p=lam_p, lam_q=lam_q,
                                           sl_sf=self.sl_sf, sl_st=self.sl_st, sl_vmax=self.sl_vmax,
                                           sl_vmin=self.sl_vmin,
                                           nodal_capacity=nodal_capacity,
                                           error=ips_results.error,
                                           converged=ips_results.converged,
                                           iterations=ips_results.iterations)

        return self.results
