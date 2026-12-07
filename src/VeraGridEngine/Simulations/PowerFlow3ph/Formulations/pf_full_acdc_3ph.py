# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from typing import Tuple, List, Callable
import numba as nb
from math import fsum
import numpy as np
from scipy.sparse import lil_matrix, csc_matrix, vstack, diags, bmat
from scipy.sparse.linalg import splu, SuperLU, spsolve
from VeraGridEngine.DataStructures.numerical_circuit import NumericalCircuit
from VeraGridEngine.Simulations.PowerFlow.power_flow_results import NumericPowerFlowResults
from VeraGridEngine.Simulations.PowerFlow.power_flow_options import PowerFlowOptions
from VeraGridEngine.Simulations.Derivatives.ac_jacobian import make_lookup
from VeraGridEngine.Simulations.PowerFlow.NumericalMethods.common_functions import (
    compute_fx_error, power_flow_post_process_nonlinear_3ph, floating_star_currents, floating_star_powers,
    asynchronous_gen_currents, asynchronous_impedance, active_power_mismatch, solve_slip
)
from VeraGridEngine.Simulations.PowerFlow.NumericalMethods.discrete_controls import (
    compute_slack_distribution, switch_lcc_power_orders, redistribute_lcc_orders,
    select_lcc_margin_source, select_shared_bus_lcc_margin)
from VeraGridEngine.Simulations.PowerFlow.Formulations.pf_formulation_template import PfFormulationTemplate
from VeraGridEngine.Simulations.PowerFlow.NumericalMethods.common_functions import (compute_current,
                                                                                    compute_power,
                                                                                    compute_fx,
                                                                                    polar_to_rect,
                                                                                    fortescue_012_to_abc)
from VeraGridEngine.Topology.simulation_indices import compile_types
from VeraGridEngine.basic_structures import Vec, IntVec, CxVec, CxMat, BoolVec, Logger
from VeraGridEngine.Utils.Sparse.csc2 import CscTuple, csc_empty, csc_resize, scipy_to_mat, mat_to_scipy
from VeraGridEngine.enumerations import BusMode, WindingType, GeneratorType, GeneratorControlMode, ShuntConnectionType, LccControlType, ConverterControlType
from VeraGridEngine.Simulations.PowerFlow3ph.Formulations.positive_sequence_control import PositiveSequenceControl
from VeraGridEngine.Simulations.PowerFlow3ph.Formulations.common_mode_control import CommonModeControl
from VeraGridEngine.Simulations.PowerFlow3ph.Formulations.facts_3ph import Facts3Ph


def converter_positive_sequence_currents(phase_voltage: CxMat, power: CxVec) -> CxMat:
    """Compute balanced converter phase-current injections on the system base.

    ``power`` is total three-phase complex injection in system per unit, and
    ``phase_voltage`` contains phase-to-neutral voltage phasors in per unit.
    The returned phase currents use the corresponding per-phase current base.

    :param phase_voltage: Converter terminal voltages, shape (n, 3).
    :param power: Total converter complex power injections, shape (n,).
    :return: Positive-sequence phase current injections, shape (n, 3).
    :raises ValueError: If array shapes disagree or positive-sequence voltage is zero.
    """
    if phase_voltage.ndim != 2 or phase_voltage.shape[1] != 3 or power.shape != (phase_voltage.shape[0],):
        raise ValueError("Converter voltages must have shape (n, 3) and powers shape (n,)")
    else:
        pass

    # The existing three-phase formulation uses this ABC phase rotation.
    rotation: CxVec = np.exp(-2j * np.pi / 3.0 * np.arange(3))
    voltage_positive: CxVec = phase_voltage @ rotation.conj() / 3.0
    if np.any(~np.isfinite(voltage_positive)) or np.any(np.abs(voltage_positive) == 0.0):
        raise ValueError("Converter positive-sequence voltage must be finite and nonzero")
    else:
        pass
    if np.any(~np.isfinite(power)):
        raise ValueError("Converter power must be finite")
    else:
        pass

    # Total three-phase system-base power equals U1 * conjugate(I1).
    current_positive: CxVec = np.conj(power / voltage_positive)
    return current_positive[:, None] * rotation[None, :]


def converter_positive_sequence_current_derivative(
        phase_voltage: CxMat, power: CxVec, voltage_change: CxMat, power_change: CxVec) -> CxMat:
    """Evaluate the directional derivative of converter phase currents.

    :param phase_voltage: Terminal phase voltages, shape (n, 3).
    :param power: Total complex power injections, shape (n,).
    :param voltage_change: Perturbations in phase voltage, shape (n, 3).
    :param power_change: Perturbations in total power, shape (n,).
    :return: Phase current directional derivatives, shape (n, 3).
    :raises ValueError: If voltage, power or perturbations are invalid.
    """
    # Share input and singular-voltage validation with the current evaluator.
    converter_positive_sequence_currents(phase_voltage, power)
    if voltage_change.shape != phase_voltage.shape or power_change.shape != power.shape:
        raise ValueError("Converter perturbation shapes must match voltage and power")
    else:
        pass
    if np.any(~np.isfinite(voltage_change)) or np.any(~np.isfinite(power_change)):
        raise ValueError("Converter perturbations must be finite")
    else:
        pass
    rotation: CxVec = np.exp(-2j * np.pi / 3.0 * np.arange(3))
    voltage_positive: CxVec = phase_voltage @ rotation.conj() / 3.0
    change_positive: CxVec = voltage_change @ rotation.conj() / 3.0
    current_change: CxVec = np.conj(power_change / voltage_positive
                                    - power * change_positive / voltage_positive ** 2)
    return current_change[:, None] * rotation[None, :]


def add_converter_phase_currents(currents: CxVec, bus_lookup: IntVec, bus_indices: IntVec,
                                 voltage: CxVec, power: CxVec) -> None:
    """Accumulate positive-sequence injections at converter AC terminals.

    Multiple converters may share a bus; indexed accumulation preserves every
    contribution. A common neutral voltage cancels in the sequence projection.

    :param currents: Retained conductor current vector, modified in place.
    :param bus_lookup: Full NABC conductor to retained-conductor mapping.
    :param bus_indices: AC bus index for each active converter.
    :param voltage: Retained conductor voltages in per unit.
    :param power: Total converter complex power injections in system per unit.
    :return: None.
    :raises ValueError: If converter buses lack any AC phase or indices are invalid.
    """
    if bus_indices.ndim != 1 or power.shape != bus_indices.shape:
        raise ValueError("Converter bus and power arrays must have matching shapes")
    else:
        pass
    if np.any(bus_indices < 0) or np.any(4 * bus_indices + 3 >= len(bus_lookup)):
        raise ValueError("Converter AC bus index is out of range")
    else:
        pass
    phases: np.ndarray = bus_lookup[4 * bus_indices[:, None] + np.arange(1, 4)]
    if np.any(phases < 0) or np.any(phases >= len(voltage)) or len(currents) != len(voltage):
        raise ValueError("Converter AC terminals require three retained phases")
    else:
        pass
    phase_currents: CxMat = converter_positive_sequence_currents(voltage[phases], power)
    np.add.at(currents, phases.ravel(), phase_currents.ravel())


def vsc_power_balance(voltage_ac: Vec, voltage_positive: Vec, voltage_return: Vec,
                      current_dc: Vec, active_power: Vec, reactive_power: Vec,
                      loss_constant: Vec, loss_linear: Vec, loss_quadratic: Vec) -> Tuple[Vec, np.ndarray]:
    """Evaluate VSC loss balance and its local analytical derivatives.

    This is the same sign convention as the balanced AC/DC formulation:
    AC terminal power and positive-pole DC current are positive entering the
    converter, and the residual is loss minus total terminal power. Voltages,
    powers, current and loss coefficients use the system per-unit base.

    :param voltage_ac: Positive-sequence AC voltage magnitude.
    :param voltage_positive: Signed positive DC terminal voltage.
    :param voltage_return: Signed return voltage, or zero for an implicit return.
    :param current_dc: Positive-pole current leaving the DC bus.
    :param active_power: Active power entering the converter at its AC terminal.
    :param reactive_power: Reactive power entering the converter at its AC terminal.
    :param loss_constant: Constant loss coefficient.
    :param loss_linear: Linear current loss coefficient.
    :param loss_quadratic: Quadratic current loss coefficient.
    :return: Residual and derivative columns ordered as the first six arguments.
    :raises ValueError: If inputs are nonfinite or incompatible.
    """
    arrays: Tuple[Vec, ...] = (voltage_ac, voltage_positive, voltage_return, current_dc,
                               active_power, reactive_power, loss_constant, loss_linear, loss_quadratic)
    if voltage_ac.ndim != 1 or any(array.shape != voltage_ac.shape for array in arrays):
        raise ValueError("VSC balance arrays must be one-dimensional and have matching shapes")
    else:
        pass
    if any(np.any(~np.isfinite(array)) for array in arrays) or np.any(voltage_ac <= 0.0):
        raise ValueError("VSC balance inputs must be finite and AC voltage positive")
    else:
        pass
    apparent: Vec = np.hypot(active_power, reactive_power)
    # The norm is nonsmooth at zero current. Use the zero member of its
    # generalized derivative, which preserves an exact zero-transfer solution.
    current_ac: Vec = apparent / voltage_ac
    loss: Vec = loss_constant + loss_linear * current_ac + loss_quadratic * current_ac ** 2
    voltage_dc: Vec = voltage_positive - voltage_return
    residual: Vec = loss - active_power - voltage_dc * current_dc
    d_loss_d_current: Vec = loss_linear + 2.0 * loss_quadratic * current_ac
    ratio: Vec = np.zeros_like(apparent)
    np.divide(d_loss_d_current, apparent * voltage_ac, out=ratio, where=apparent != 0.0)
    derivative: np.ndarray = np.column_stack((
        -d_loss_d_current * current_ac / voltage_ac,
        -current_dc,
        current_dc,
        -voltage_dc,
        ratio * active_power - 1.0,
        ratio * reactive_power,
    ))
    return residual, derivative


def lcc_bridge_equations(voltage_ac: Vec, voltage_positive: Vec, voltage_return: Vec,
                         positive_base: Vec, return_base: Vec, ac_base: Vec,
                         current_dc: Vec, reactive_ac: Vec, alpha: Vec, overlap: Vec,
                         direction: Vec, ratio: Vec, tap: Vec, reactance: Vec,
                         resistance: Vec, bridges: Vec, system_base: float) -> Tuple[np.ndarray, np.ndarray]:
    """Evaluate LCC bridge, overlap and reactive equations and derivatives.

    This is the existing balanced LCC model evaluated at positive-sequence AC
    voltage. Its DC pole voltages use their individual physical voltage bases.
    Derivative columns are voltage_ac, voltage_positive, voltage_return,
    current_dc, reactive_ac, alpha and overlap, respectively.

    :param voltage_ac: Positive-sequence AC voltage magnitude in pu.
    :param voltage_positive: Signed active-pole voltage in pu.
    :param voltage_return: Signed return voltage in pu, or zero if implicit.
    :param positive_base: Active-pole DC voltage base in kV.
    :param return_base: Return-bus voltage base in kV, or zero if implicit.
    :param ac_base: AC line-to-line voltage base in kV.
    :param current_dc: Current leaving each active-pole DC bus in pu.
    :param reactive_ac: Reactive power entering each converter in system pu.
    :param alpha: Firing angles in radians.
    :param overlap: Commutation overlap angles in radians.
    :param direction: Rectifier/inverter mode multiplied by pole sign.
    :param ratio: Valve-to-primary transformer voltage ratio.
    :param tap: Transformer tap divisor.
    :param reactance: Per-bridge commutation reactance in ohms.
    :param resistance: Per-bridge commutation resistance in ohms.
    :param bridges: Number of six-pulse bridges.
    :param system_base: System power base in MVA.
    :return: Residual array (n, 3) and derivative array (n, 3, 7).
    :raises ValueError: If data has invalid shapes, values, or physical bases.
    """
    arrays: Tuple[Vec, ...] = (voltage_ac, voltage_positive, voltage_return, positive_base, return_base,
                               ac_base, current_dc, reactive_ac, alpha, overlap, direction, ratio, tap,
                               reactance, resistance, bridges)
    if voltage_ac.ndim != 1 or any(item.shape != voltage_ac.shape for item in arrays):
        raise ValueError("LCC arrays must be one-dimensional and have matching shapes")
    else:
        pass
    if (any(np.any(~np.isfinite(item)) for item in arrays) or not np.isfinite(system_base)
            or system_base <= 0.0 or np.any(voltage_ac <= 0.0) or np.any(positive_base <= 0.0)
            or np.any(return_base < 0.0) or np.any(ac_base <= 0.0) or np.any(ratio <= 0.0)
            or np.any(tap <= 0.0) or np.any(reactance <= 0.0) or np.any(resistance < 0.0)
            or np.any(bridges <= 0.0) or np.any(np.abs(direction) != 1.0)):
        raise ValueError("Invalid LCC electrical data, voltage, or direction")
    else:
        pass
    valve_scale: Vec = ac_base * ratio / tap
    valve_voltage: Vec = voltage_ac * valve_scale
    current_scale: Vec = -direction * system_base / positive_base
    valve_current: Vec = current_scale * current_dc
    voltage_dc: Vec = voltage_positive * positive_base - voltage_return * return_base
    k: float = 3.0 * np.sqrt(2.0) / np.pi
    impedance: Vec = 3.0 * reactance / np.pi + 2.0 * resistance
    angle_sum: Vec = alpha + overlap
    harmonic: Vec = 2.0 * overlap + np.sin(2.0 * alpha) - np.sin(2.0 * angle_sum)
    reactive_scale: Vec = 3.0 * bridges / (4.0 * np.pi * reactance * system_base)
    bridge: Vec = (direction * voltage_dc - bridges * (k * valve_voltage * np.cos(alpha)
                                                        - impedance * valve_current)) / positive_base
    commutation: Vec = np.cos(alpha) - np.cos(angle_sum) - np.sqrt(2.0) * reactance * valve_current / valve_voltage
    reactive: Vec = reactive_ac - reactive_scale * valve_voltage ** 2 * harmonic
    derivative: np.ndarray = np.zeros((len(voltage_ac), 3, 7))
    derivative[:, 0, 0] = -bridges * k * valve_scale * np.cos(alpha) / positive_base
    derivative[:, 0, 1] = direction
    derivative[:, 0, 2] = -direction * return_base / positive_base
    derivative[:, 0, 3] = bridges * impedance * current_scale / positive_base
    derivative[:, 0, 5] = bridges * k * valve_voltage * np.sin(alpha) / positive_base
    derivative[:, 1, 0] = np.sqrt(2.0) * reactance * valve_current * valve_scale / valve_voltage ** 2
    derivative[:, 1, 3] = -np.sqrt(2.0) * reactance * current_scale / valve_voltage
    derivative[:, 1, 5] = -np.sin(alpha) + np.sin(angle_sum)
    derivative[:, 1, 6] = np.sin(angle_sum)
    derivative[:, 2, 0] = -2.0 * reactive_scale * valve_voltage * valve_scale * harmonic
    derivative[:, 2, 4] = 1.0
    derivative[:, 2, 5] = -reactive_scale * valve_voltage ** 2 * (2.0 * np.cos(2.0 * alpha)
                                                                     - 2.0 * np.cos(2.0 * angle_sum))
    derivative[:, 2, 6] = -reactive_scale * valve_voltage ** 2 * (2.0 - 2.0 * np.cos(2.0 * angle_sum))
    return np.column_stack((bridge, commutation, reactive)), derivative


class DcCurrentBalance3Ph:
    """Vectorized DC network current balance in signed bus-voltage coordinates.

    This block owns only DC nodal equations. Grounding and voltage-control
    equations are selected by the enclosing coupled formulation, which must
    also check every physical KCL row after applying a coordinate reference.
    """

    __slots__ = ("bus_indices", "bus_lookup", "branch_indices", "converter_indices",
                 "conductance", "converter_incidence", "positive_terminals",
                 "exp_bus_local", "exp_power", "exp_alpha")

    def __init__(self, nc: NumericalCircuit) -> None:
        """Compile active DC branches and converter poles into sparse matrices.

        :param nc: Compiled circuit, in its current island ordering.
        :raises ValueError: If active DC topology or electrical data is invalid.
        """
        buses: IntVec = np.flatnonzero(nc.bus_data.is_dc & (nc.bus_data.active != 0))
        lookup: IntVec = np.full(nc.nbus, -1, dtype=int)
        lookup[buses] = np.arange(len(buses))
        branch = nc.passive_branch_data
        indices: IntVec = np.flatnonzero(branch.active & (branch.dc != 0))
        if (np.any(branch.F[indices] < 0) or np.any(branch.F[indices] >= nc.nbus)
                or np.any(branch.T[indices] < 0) or np.any(branch.T[indices] >= nc.nbus)):
            raise ValueError("DC branch terminal index is out of range")
        else:
            pass
        f: IntVec = lookup[branch.F[indices]]
        t: IntVec = lookup[branch.T[indices]]
        resistance: Vec = branch.R[indices]
        tap_f: Vec = branch.virtual_tap_f[indices] * nc.active_branch_data.tap_module[indices]
        tap_t: Vec = branch.virtual_tap_t[indices]
        if (np.any(f < 0) or np.any(t < 0) or np.any(~np.isfinite(resistance))
                or np.any(resistance <= 0.0) or np.any(~np.isfinite(tap_f))
                or np.any(~np.isfinite(tap_t)) or np.any(tap_f <= 0.0) or np.any(tap_t <= 0.0)
                or np.any(branch.X[indices] != 0.0) or np.any(branch.B[indices] != 0.0)
                or np.any(nc.active_branch_data.tap_angle[indices] != 0.0)):
            raise ValueError("Invalid DC branch terminals, impedance, or tap")
        else:
            pass
        shunt: CxVec = nc.get_Yshunt_bus_pu()[buses]
        if np.any(~np.isfinite(shunt)) or np.any(shunt.imag != 0.0):
            raise ValueError("DC bus shunt admittance must be finite and real")
        else:
            pass
        series: Vec = 1.0 / resistance
        half_shunt: Vec = branch.G[indices] / 2.0
        if np.any(~np.isfinite(half_shunt)):
            raise ValueError("DC branch shunt conductance must be finite")
        else:
            pass
        diagonal: IntVec = np.arange(len(buses))
        rows: IntVec = np.concatenate((f, f, t, t, diagonal))
        cols: IntVec = np.concatenate((f, t, f, t, diagonal))
        values: Vec = np.concatenate(((series + half_shunt) / tap_f ** 2,
                                       -series / (tap_f * tap_t), -series / (tap_f * tap_t),
                                       (series + half_shunt) / tap_t ** 2, shunt.real))
        self.conductance: csc_matrix = csc_matrix((values, (rows, cols)), shape=(len(buses), len(buses)))
        converters = nc.converter_data
        converter_indices: IntVec = np.flatnonzero(converters.active)
        positive_buses: IntVec = converters.F[converter_indices]
        if np.any(positive_buses < 0) or np.any(positive_buses >= nc.nbus):
            raise ValueError("Converter positive DC terminal index is out of range")
        else:
            pass
        positive: IntVec = lookup[positive_buses]
        negative_buses: IntVec = converters.F_dcn[converter_indices]
        has_return: BoolVec = negative_buses >= 0
        if (np.any(positive < 0) or np.any(negative_buses < -1)
                or np.any(negative_buses[has_return] >= len(lookup))):
            raise ValueError("Converter DC terminal is not an active DC bus")
        else:
            pass
        negative: IntVec = lookup[negative_buses[has_return]]
        if np.any(negative < 0):
            raise ValueError("Converter return terminal is not an active DC bus")
        else:
            pass
        columns: IntVec = np.arange(len(converter_indices))
        self.converter_incidence: csc_matrix = csc_matrix(
            (np.concatenate((np.ones(len(columns)), -np.ones(len(negative)))),
             (np.concatenate((positive, negative)), np.concatenate((columns, columns[has_return])))),
            shape=(len(buses), len(columns)))
        self.bus_indices: IntVec = buses
        self.bus_lookup: IntVec = lookup
        self.branch_indices: IntVec = indices
        self.converter_indices: IntVec = converter_indices
        self.positive_terminals: IntVec = positive
        exp_idx: IntVec = nc.load_data.exp_load_idx
        exp_dc_mask: BoolVec = nc.bus_data.is_dc[nc.load_data.bus_idx[exp_idx]]
        exp_dc: IntVec = exp_idx[exp_dc_mask]
        self.exp_bus_local: IntVec = lookup[nc.load_data.bus_idx[exp_dc]]
        if np.any(self.exp_bus_local < 0):
            raise ValueError("Exponential DC load bus is not an active DC bus")
        else:
            pass
        self.exp_power: Vec = -nc.load_data.S.real[exp_dc] / nc.Sbase
        self.exp_alpha: Vec = nc.load_data.alpha[exp_dc]

    def residual(self, voltage: Vec, power_injection: Vec, current_injection: Vec,
                 converter_current: Vec) -> Vec:
        """Evaluate physical DC KCL with signed injections and voltage.

        :param voltage: Signed DC bus voltages in per unit.
        :param power_injection: Constant-power injections on the system base.
        :param current_injection: Fixed signed current injections in per unit.
        :param converter_current: Converter positive-pole currents leaving the DC bus in per unit.
        :return: Current leaving each DC bus minus current injected at that bus.
        :raises ValueError: If vector sizes or constant-power voltages are invalid.
        """
        n: int = len(self.bus_indices)
        if (voltage.shape != (n,) or power_injection.shape != (n,) or current_injection.shape != (n,)
                or converter_current.shape != (len(self.converter_indices),)):
            raise ValueError("DC current balance vector shapes do not match compiled topology")
        else:
            pass
        if (np.any(~np.isfinite(voltage)) or np.any(~np.isfinite(power_injection))
                or np.any(~np.isfinite(current_injection)) or np.any(~np.isfinite(converter_current))
                or np.any((voltage == 0.0) & (power_injection != 0.0))):
            raise ValueError("DC current balance received nonfinite data or power at zero voltage")
        else:
            pass
        power_current: Vec = np.zeros(n)
        np.divide(power_injection, voltage, out=power_current, where=voltage != 0.0)
        exp_current: Vec = np.zeros(n)
        if len(self.exp_bus_local) > 0:
            v_exp: Vec = voltage[self.exp_bus_local]
            if np.any(v_exp == 0.0):
                raise ValueError("DC current balance received exponential load at zero voltage")
            else:
                pass
            vm_exp: Vec = np.maximum(np.abs(v_exp), 1e-6)
            i_exp: Vec = self.exp_power * np.power(vm_exp, self.exp_alpha) / v_exp
            exp_current = np.bincount(self.exp_bus_local, weights=i_exp, minlength=n)
        else:
            pass
        return (self.conductance @ voltage - current_injection - power_current - exp_current
                + self.converter_incidence @ converter_current)

    def voltage_jacobian(self, voltage: Vec, power_injection: Vec) -> csc_matrix:
        """Return the DC KCL derivative with respect to signed bus voltages.

        :param voltage: Signed DC bus voltages in per unit.
        :param power_injection: Constant-power injections on the system base.
        :return: Sparse CSC derivative matrix.
        :raises ValueError: If vector sizes or constant-power voltages are invalid.
        """
        n: int = len(self.bus_indices)
        if (voltage.shape != (n,) or power_injection.shape != (n,)
                or np.any(~np.isfinite(voltage)) or np.any(~np.isfinite(power_injection))
                or np.any((voltage == 0.0) & (power_injection != 0.0))):
            raise ValueError("Invalid DC voltage or power in Jacobian")
        else:
            pass
        diagonal: Vec = np.zeros(n)
        np.divide(power_injection, voltage ** 2, out=diagonal, where=voltage != 0.0)
        if len(self.exp_bus_local) > 0:
            v_exp: Vec = voltage[self.exp_bus_local]
            if np.any(v_exp == 0.0):
                raise ValueError("Invalid DC voltage for exponential load in Jacobian")
            else:
                pass
            vm_raw: Vec = np.abs(v_exp)
            vm_exp: Vec = np.maximum(vm_raw, 1e-6)
            active_exp: Vec = np.where(vm_raw > 1e-6, self.exp_alpha - 1.0, -1.0)
            d_exp: Vec = -self.exp_power * active_exp * np.power(vm_exp, self.exp_alpha) / (v_exp ** 2)
            diagonal += np.bincount(self.exp_bus_local, weights=d_exp, minlength=n)
        else:
            pass
        return (self.conductance + diags(diagonal, format='csc')).tocsc()


@nb.njit(cache=True)
def dIbus_dV_numba_sparse_csc(
        Yx: CxVec,
        Yp: IntVec,
        Yi: IntVec,
        V: CxVec,
        Vm: Vec,
        Iinj: CxVec,
        Ifixed: CxVec,
        bus_lookup: IntVec,
        load_bus_idx: IntVec,
        Sstar: CxVec,
        Sfloating: CxVec,
        Sdelta: CxVec,
        Istar: CxVec,
        Idelta: CxVec,
        Ifloating: CxVec,
        source_dVa: np.ndarray,
        source_dVm: np.ndarray,
        scale: float) -> Tuple[CxVec, CxVec]:
    """Differentiate the evaluated current residual in Ybus CSC order.

    For ``E = V / |V|`` and ``R = (Ybus @ V - Iinj) / E``, each stored
    ``(row, column)`` receives the network derivative minus the injection
    derivative, divided by the row's ``E``. The angle diagonal also contains
    ``-1j * R[row]`` from differentiating that row's voltage rotation.

    ``source_dVa`` and ``source_dVm`` have shape ``(original_buses, 4, 4)``;
    their last axes are the injected-current terminal and changed-voltage
    terminal, in NABC order. ``Ifixed`` covers only ordinary fixed-power
    generator injections; local sequence sources and loads use the tensors.

    :param Yx: Ybus data in CSC order.
    :param Yp: Ybus CSC column pointers.
    :param Yi: Ybus CSC row indices.
    :param V: Conductor voltages.
    :param Vm: Voltage magnitudes.
    :param Iinj: Evaluated current injections in system pu.
    :param Ifixed: Injections with a fixed-power diagonal derivative.
    :param bus_lookup: Full NABC to retained conductor lookup.
    :param load_bus_idx: Original bus index for each load.
    :param Sstar: Star load powers.
    :param Sfloating: Floating-star load powers.
    :param Sdelta: Delta load powers.
    :param Istar: Star load current parameters.
    :param Idelta: Delta load current parameters.
    :param Ifloating: Floating-star load current parameters.
    :param source_dVa: Other local source angle derivatives in system pu.
    :param source_dVm: Other local source magnitude derivatives in system pu.
    :param scale: Three-phase to system-base current conversion.
    :return: Magnitude and angle derivative data aligned with ``Yx``.
    """
    n: int = len(Yp) - 1
    E: CxVec = V / Vm
    Icalc: CxVec = np.zeros(n, dtype=np.complex128)
    dI_dVm_x: CxVec = Yx.copy()
    dI_dVa_x: CxVec = Yx.copy()

    # A load touches only its own NABC bus. Reindex its four terminals to a
    # one-load problem so the derivative clones follow the evaluator's exact
    # connection and missing-phase branches.
    local_dVa: np.ndarray = source_dVa.copy()
    local_dVm: np.ndarray = source_dVm.copy()
    local_bus_idx: IntVec = np.zeros(1, dtype=np.int32)
    local_lookup: IntVec = np.empty(4, dtype=np.int32)
    local_voltage: CxVec = np.empty(4, dtype=np.complex128)
    local_change: CxVec = np.zeros(4, dtype=np.complex128)
    retained_slot: IntVec = np.empty(n, dtype=np.int32)
    for slot in range(len(bus_lookup)):
        retained: int = bus_lookup[slot]
        if retained >= 0:
            retained_slot[retained] = slot
        else:
            pass

    for load in range(len(load_bus_idx)):
        bus: int = load_bus_idx[load]
        start: int = 4 * load
        end: int = start + 4
        star_power: CxVec = Sstar[start:end]
        floating_power: CxVec = Sfloating[start:end]
        delta_power: CxVec = Sdelta[start:end]
        star_current: CxVec = Istar[start:end]
        delta_current: CxVec = Idelta[start:end]
        floating_current: CxVec = Ifloating[start:end]

        for phase in range(4):
            conductor: int = bus_lookup[4 * bus + phase]
            if conductor >= 0:
                local_lookup[phase] = phase
                local_voltage[phase] = V[conductor]
            else:
                local_lookup[phase] = -1
                local_voltage[phase] = 0j

        for column_phase in range(4):
            conductor = bus_lookup[4 * bus + column_phase]
            if conductor >= 0:
                local_change[column_phase] = 1j * V[conductor]
                power_angle: CxVec = compute_power_load_derivatives(
                    bus_idx=local_bus_idx,
                    bus_lookup=local_lookup,
                    V=local_voltage,
                    dV=local_change,
                    Sstar=star_power,
                    Sfloating=floating_power,
                    Sdelta=delta_power)
                current_angle: CxVec = compute_current_load_derivatives(
                    bus_idx=local_bus_idx,
                    bus_lookup=local_lookup,
                    V=local_voltage,
                    dV=local_change,
                    Istar=star_current,
                    Idelta=delta_current,
                    Ifloating=floating_current)

                local_change[column_phase] = V[conductor] / Vm[conductor]
                power_magnitude: CxVec = compute_power_load_derivatives(
                    bus_idx=local_bus_idx,
                    bus_lookup=local_lookup,
                    V=local_voltage,
                    dV=local_change,
                    Sstar=star_power,
                    Sfloating=floating_power,
                    Sdelta=delta_power)
                current_magnitude: CxVec = compute_current_load_derivatives(
                    bus_idx=local_bus_idx,
                    bus_lookup=local_lookup,
                    V=local_voltage,
                    dV=local_change,
                    Istar=star_current,
                    Idelta=delta_current,
                    Ifloating=floating_current)

                for row_phase in range(4):
                    if local_lookup[row_phase] >= 0:
                        local_dVa[bus, row_phase, column_phase] += scale * (
                            power_angle[row_phase] + current_angle[row_phase])
                        local_dVm[bus, row_phase, column_phase] += scale * (
                            power_magnitude[row_phase] + current_magnitude[row_phase])
                    else:
                        pass
                local_change[column_phase] = 0j
            else:
                pass

    # Stream the network current and its polar voltage derivatives in the
    # original CSC column order, without constructing intermediate matrices.
    for j in range(n):
        for k in range(Yp[j], Yp[j + 1]):
            i: int = Yi[k]
            network_current: complex = Yx[k] * V[j]
            Icalc[i] += network_current
            dI_dVm_x[k] = Yx[k] * E[j]
            dI_dVa_x[k] = 1j * network_current

    # The Ybus pattern also stores zero entries for local terminal pairs, so
    # every cross-phase load/source derivative has a matching CSC position.
    # Subtract injection derivatives, then differentiate the row rotation.
    for j in range(n):
        column_slot: int = retained_slot[j]
        for k in range(Yp[j], Yp[j + 1]):
            i = Yi[k]
            row_slot: int = retained_slot[i]
            if row_slot // 4 == column_slot // 4:
                bus = column_slot // 4
                dI_dVm_x[k] -= local_dVm[bus, row_slot % 4, column_slot % 4]
                dI_dVa_x[k] -= local_dVa[bus, row_slot % 4, column_slot % 4]
            else:
                pass
            if i == j:
                dI_dVm_x[k] += Ifixed[j] / Vm[j]
                dI_dVa_x[k] -= 1j * Ifixed[j]
            else:
                pass
            dI_dVm_x[k] /= E[i]
            dI_dVa_x[k] /= E[i]
            if i == j:
                dI_dVa_x[k] -= 1j * (Icalc[j] - Iinj[j]) / E[j]
            else:
                pass

    return dI_dVm_x, dI_dVa_x


@nb.jit(nopython=True)
def pack_J_Ibus_csc(
        Yx: CxVec,
        Yp: IntVec,
        Yi: IntVec,
        V: CxVec,
        idx_dtheta: IntVec,
        idx_dVm: IntVec,
        idx_dP: IntVec,
        idx_dQ: IntVec,
        lookup_dP: IntVec,
        lookup_dQ: IntVec,
        Iinj: CxVec,
        Ifixed: CxVec,
        bus_lookup: IntVec,
        load_bus_idx: IntVec,
        Sstar: CxVec,
        Sfloating: CxVec,
        Sdelta: CxVec,
        Istar: CxVec,
        Idelta: CxVec,
        Ifloating: CxVec,
        source_dVa: np.ndarray,
        source_dVm: np.ndarray,
        scale: float) -> CscTuple:
    """Pack the complex current derivatives into the real solver Jacobian.

    Columns follow ``[angle(idx_dtheta), magnitude(idx_dVm)]``. Rows follow
    ``[real residual(idx_dP), imaginary residual(idx_dQ)]``. The derivative
    kernel shares Ybus's CSC pattern; this function only selects and packs
    those values in the original sparse assembly order.

    :param Yx: Ybus data in CSC order.
    :param Yp: Ybus CSC column pointers.
    :param Yi: Ybus CSC row indices.
    :param V: Retained conductor voltages.
    :param Iinj: Evaluated current injections in system pu.
    :param Ifixed: Fixed-power current injections in system pu.
    :param bus_lookup: Full NABC to retained conductor lookup.
    :param load_bus_idx: Original bus index for each load.
    :param Sstar: Star load powers.
    :param Sfloating: Floating-star load powers.
    :param Sdelta: Delta load powers.
    :param Istar: Star load current parameters.
    :param Idelta: Delta load current parameters.
    :param Ifloating: Floating-star load current parameters.
    :param source_dVa: Local source angle derivatives indexed by bus, row and column terminal.
    :param source_dVm: Local source magnitude derivatives with the same indexing.
    :param scale: Three-phase to system-base current conversion.
    :param idx_dtheta: Conductors whose voltage angles are solver variables.
    :param idx_dVm: Conductors whose voltage magnitudes are solver variables.
    :param idx_dP: Conductors whose real current residuals are equations.
    :param idx_dQ: Conductors whose imaginary current residuals are equations.
    :param lookup_dP: Retained conductor to real row lookup.
    :param lookup_dQ: Retained conductor to imaginary row lookup.
    :return: Real current-equation Jacobian in CSC format.
    """

    # Compute complex current derivatives before selecting real solver rows.
    dI_dVm_x, dI_dVa_x = dIbus_dV_numba_sparse_csc(
        Yx=Yx,
        Yp=Yp,
        Yi=Yi,
        V=V,
        Vm=np.abs(V),
        Iinj=Iinj,
        Ifixed=Ifixed,
        bus_lookup=bus_lookup,
        load_bus_idx=load_bus_idx,
        Sstar=Sstar,
        Sfloating=Sfloating,
        Sdelta=Sdelta,
        Istar=Istar,
        Idelta=Idelta,
        Ifloating=Ifloating,
        source_dVa=source_dVa,
        source_dVm=source_dVm,
        scale=scale)

    nj = len(idx_dtheta) + len(idx_dVm)
    nnz_estimate = 5 * len(dI_dVm_x)
    _, _, J_indices, J_indptr, J_data = csc_empty(
        nj,
        nj,
        nnz_estimate,
        False)

    # get length of vectors
    n_no_slack = len(idx_dtheta)

    # nonzeros in J
    nnz = 0
    p = 0
    J_indptr[p] = nnz

    # J1 and J3 -----------------------------------------------------------------------------------------
    for j in idx_dtheta:  # columns

        # J1
        for k in range(Yp[j], Yp[j + 1]):  # rows
            i = Yi[k]
            ii = lookup_dP[i]

            # The lookup marks unselected rows with -1; an empty selection has no element to compare.
            if ii > -1 and idx_dtheta[ii] == i:
                J_data[nnz] = dI_dVa_x[k].real
                J_indices[nnz] = ii
                nnz += 1

        # J3
        for k in range(Yp[j], Yp[j + 1]):  # rows
            i = Yi[k]
            ii = lookup_dQ[i]

            # The lookup marks unselected rows with -1; an empty selection has no element to compare.
            if ii > -1 and idx_dQ[ii] == i:
                J_data[nnz] = dI_dVa_x[k].imag
                J_indices[nnz] = ii + n_no_slack
                nnz += 1

        p += 1
        J_indptr[p] = nnz

    # J2 and J4 -----------------------------------------------------------------------------------------
    for j in idx_dVm:  # columns

        # J2
        for k in range(Yp[j], Yp[j + 1]):
            i = Yi[k]  # row at Y
            ii = lookup_dP[i]

            # The lookup marks unselected rows with -1; an empty selection has no element to compare.
            if ii > -1 and idx_dtheta[ii] == i:
                J_data[nnz] = dI_dVm_x[k].real
                J_indices[nnz] = ii
                nnz += 1

        # J4
        for k in range(Yp[j], Yp[j + 1]):  # rows
            i = Yi[k]
            ii = lookup_dQ[i]

            # The lookup marks unselected rows with -1; an empty selection has no element to compare.
            if ii > -1 and idx_dQ[ii] == i:
                J_data[nnz] = dI_dVm_x[k].imag
                J_indices[nnz] = ii + n_no_slack
                nnz += 1

        p += 1
        J_indptr[p] = nnz

    J_indptr[p] = nnz
    return csc_resize((nj, nj, J_indices, J_indptr, J_data), nnz)


def calc_autodiff_jacobian(func: Callable[[Vec], Vec], x: Vec, h: float = 1e-6) -> CscTuple:
    """
    Compute the Jacobian matrix of `func` at `x` using finite differences.
    df/dx = (f(x+h) - f(x)) / h

    :param func: function accepting a vector x and args, and returning either a vector or a
                 tuple where the first argument is a vector and the second.
    :param x: Point at which to evaluate the Jacobian (numpy array).
    :param h: Small step for finite difference.
    :return: Jacobian matrix as a CSC matrix.
    """
    nx = len(x)
    f0 = func(x)

    n_rows = len(f0)

    jac = lil_matrix((n_rows, nx))

    for j in range(nx):
        x_plus_h = np.copy(x)
        x_plus_h[j] += h
        f_plus_h = func(x_plus_h)
        row = (f_plus_h - f0) / h

        any_nan = np.isnan(row)
        if any_nan.any():
            print(any_nan.any())

        for i in range(n_rows):
            if row[i] != 0.0:
                jac[i, j] = row[i]

    return scipy_to_mat(jac.tocsc())



@nb.jit(cache=True)
def lookup_from_mask(mask: BoolVec) -> IntVec:
    """
    This function builds the lookup vector based on the information provided by the mask vector.
    The mask is a boolean vector with True for existing buses and False for non-existing buses.
    The lookup vector will save a -1 for non-existing buses and will order the existing buses from 0 to n.
    :param mask: Boolean vector with True for existing buses and False for non-existing buses.
    :return: lookup
    """
    lookup = np.full(len(mask), -1, dtype=nb.int64)
    counter = 0
    for i, m in enumerate(mask):
        if m:
            lookup[i] = counter
            counter += 1

    return lookup


def compute_ybus_generator(nc: NumericalCircuit) -> Tuple[csc_matrix]:
    """
    Compute the Ybus matrix for a generator in a 3-phase system with neutral.
    It is used only during the short-circuit analysis, not in power flow simulations.
    :param nc: NumericalCircuit
    :return: Ybus
    """

    n = nc.bus_data.nbus
    m = nc.generator_data.nelm

    Ybus_gen = lil_matrix((4 * n, 4 * n), dtype=complex)
    idx4 = np.array([0, 1, 2, 3])

    for k in range(m):
        f = nc.generator_data.bus_idx[k]
        f4 = 4 * f + idx4

        r0 = nc.generator_data.r0[k]
        x0 = nc.generator_data.x0[k]
        r1 = nc.generator_data.r1[k]
        x1 = nc.generator_data.x1[k]
        r2 = nc.generator_data.r2[k]
        x2 = nc.generator_data.x2[k]

        # Fortescue
        Zabc = fortescue_012_to_abc(complex(r0, x0), complex(r1, x1), complex(r2, x2))
        Ybus_gen[np.ix_(f4[1:4], f4[1:4])] = np.linalg.inv(Zabc)

    return Ybus_gen.tocsc()


def compute_ybus(nc: NumericalCircuit, converter_buses: IntVec | None = None) -> Tuple[csc_matrix, csc_matrix, csc_matrix, CxVec, BoolVec, IntVec, IntVec]:
    """
    Compute admittances and masks

    The mask is a boolean vector that indicates which bus phases are active

    The bus_idx_lookup will relate the original bus indices with the sliced bus indices
    This is useful for managing the sliced bus indices in the power flow problem. For instance:

    original_pq_buses = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20]
    mask = [0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0]

    And the lookup becomes:
    bus_idx_lookup = [0, 1, -1, 2, -1, 3, -1, 4, -1, 5, -1, 6, -1, 7, -1, 8, -1, 9, -1, 10, -1]

    And then it will be simple to get the sliced bus indices that we finally need:
    sliced_pq_buses = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10]


    :param nc: NumericalCircuit
    :return: Ybus, Yf, Yt, Yshunt_bus, mask, bus_idx_lookup
    """

    n = nc.bus_data.nbus
    m = nc.passive_branch_data.nelm
    Cf = lil_matrix((4 * m, 4 * n), dtype=int)
    Ct = lil_matrix((4 * m, 4 * n), dtype=int)
    Yf = lil_matrix((4 * m, 4 * n), dtype=complex)
    Yt = lil_matrix((4 * m, 4 * n), dtype=complex)

    idx4 = np.array([0, 1, 2, 3])  # array that we use to generate the 3-phase indices

    R = np.zeros(4 * m, dtype=bool)

    for k in range(m):
        f = nc.passive_branch_data.F[k]
        t = nc.passive_branch_data.T[k]

        f4 = 4 * f + idx4
        t4 = 4 * t + idx4
        k4 = 4 * k + idx4

        Yf[np.ix_(k4, f4)] = nc.passive_branch_data.Yff3[k4, :]
        Yf[np.ix_(k4, t4)] = nc.passive_branch_data.Yft3[k4, :]
        Yt[np.ix_(k4, f4)] = nc.passive_branch_data.Ytf3[k4, :]
        Yt[np.ix_(k4, t4)] = nc.passive_branch_data.Ytt3[k4, :]

        R[4 * k + 0] = nc.passive_branch_data.phN[k]
        R[4 * k + 1] = nc.passive_branch_data.phA[k]
        R[4 * k + 2] = nc.passive_branch_data.phB[k]
        R[4 * k + 3] = nc.passive_branch_data.phC[k]

        Cf[k4, f4] = 1
        Ct[k4, t4] = 1

    if nc.passive_branch_data.Ycoupling3.nnz > 0:
        mutual: csc_matrix = nc.passive_branch_data.Ycoupling3 @ vstack((Cf, Ct), format='csc')
        Yf += mutual[:4 * m, :]
        Yt += mutual[4 * m:, :]
    else:
        pass

    zero_mask = (R == 0)
    Cfcopy = Cf.copy()
    Ctcopy = Ct.copy()

    Cfcopy[zero_mask, :] = 0
    Ctcopy[zero_mask, :] = 0

    Ctot = Cfcopy + Ctcopy
    col_sums = np.array(Ctot.sum(axis=0))[0, :]
    binary_bus_mask = (col_sums > 0).astype(bool)
    # A converter is a live AC terminal even when no passive branch touches
    # its bus. Preserve its three phase coordinates for KCL and references.
    if converter_buses is not None:
        binary_bus_mask[4 * converter_buses[:, None] + np.arange(1, 4)] = True
    else:
        pass

    F = np.array(nc.passive_branch_data.F, dtype=int)
    T = np.array(nc.passive_branch_data.T, dtype=int)

    # --- build CSR-like incidence list: branches per bus (Numba-friendly) ---
    deg = np.zeros(n, dtype=np.int64)  # number of incident branches per bus (the bus “degree”)
    for k in range(m):
        deg[F[k]] += 1
        deg[T[k]] += 1

    # Index pointer into bus_branches that gives where each bus’s incident branches start and end
    ptr = np.zeros(n + 1, dtype=np.int64)
    for i in range(n):
        ptr[i + 1] = ptr[i] + deg[i]

    bus_branches = np.zeros(ptr[-1], dtype=np.int64)
    fill = np.zeros(n, dtype=np.int64)
    for k in range(m):
        f = F[k]
        t = T[k]

        pos_f = ptr[f] + fill[f]
        bus_branches[pos_f] = k
        fill[f] += 1

        pos_t = ptr[t] + fill[t]
        bus_branches[pos_t] = k
        fill[t] += 1

    bus_has_neutral = np.ones(4 * n, dtype=bool)  # por defecto el neutro del bus está activo

    for bus_idx in range(n):
        start = ptr[bus_idx]
        end = ptr[bus_idx + 1]

        grounded_here = False

        # Only buses with at least one incident branch need the explicit grounding scan.
        # Isolated buses keep the default neutral-active state and fall through untouched.
        if start == end:
            grounded_here = False
        else:
            # Iterate only over branches actually connected to this bus and stop as
            # soon as one grounded-star terminal is found.
            for p in range(start, end):
                k = bus_branches[p]

                # A grounded star or any zig-zag primitive anchors the local neutral reference.
                if F[k] == bus_idx and nc.passive_branch_data.is_transformer[k] and nc.passive_branch_data.conn_f[k] in (
                        WindingType.GroundedStar.idx(), WindingType.NeutralZigZag.idx(),
                        WindingType.FloatingZigZag.idx(), WindingType.GroundedZigZag.idx()):
                    grounded_here = True
                    break
                else:
                    if T[k] == bus_idx and nc.passive_branch_data.is_transformer[k] and nc.passive_branch_data.conn_t[k] in (
                            WindingType.GroundedStar.idx(), WindingType.NeutralZigZag.idx(),
                            WindingType.FloatingZigZag.idx(), WindingType.GroundedZigZag.idx()):
                        grounded_here = True
                        break
                    else:
                        pass

        if grounded_here:
            bus_has_neutral[4 * bus_idx + 0] = False  # desactiva el nodo de neutro del bus
        else:
            pass

    bus_has_neutral[0::4] &= nc.bus_data.bus_types != BusMode.Slack_tpe.value

    grounded_shunt_buses = nc.shunt_data.bus_idx[nc.shunt_data.active & nc.shunt_data.grounds_neutral]
    bus_has_neutral[4 * grounded_shunt_buses] = False
    grounded_load_buses: IntVec = nc.load_data.bus_idx[nc.load_data.active & nc.load_data.grounds_neutral]
    bus_has_neutral[4 * grounded_load_buses] = False

    # Grounded transformers, shunts, loads and slack buses fix their neutral to zero.
    binary_bus_mask[0::4] = binary_bus_mask[0::4] & bus_has_neutral[0::4]

    Ysh_bus = np.zeros((n * 4, n * 4), dtype=complex)
    for k in range(nc.shunt_data.nelm):
        f = nc.shunt_data.bus_idx[k]
        k4 = 4 * k + idx4
        f4 = 4 * f + idx4
        Ysh_bus[np.ix_(f4, f4)] += nc.shunt_data.Y3_star[np.ix_(k4, idx4)] / (nc.Sbase / 3)

    for k in range(nc.load_data.nelm):
        f = nc.load_data.bus_idx[k]
        k4 = 4 * k + idx4
        f4 = 4 * f + idx4
        Ysh_bus[np.ix_(f4, f4)] += nc.load_data.Y3_star[np.ix_(k4, idx4)] / (nc.Sbase / 3)

    Ybus = Cfcopy.T @ Yf + Ctcopy.T @ Yt + Ysh_bus

    Ybus = Ybus[np.ix_(binary_bus_mask, binary_bus_mask)]
    Ysh_bus = Ysh_bus[np.ix_(binary_bus_mask, binary_bus_mask)]
    Yf = Yf[np.ix_(R, binary_bus_mask)]
    Yt = Yt[np.ix_(R, binary_bus_mask)]

    bus_idx_lookup = lookup_from_mask(binary_bus_mask)
    branch_lookup = lookup_from_mask(R)

    Ybus = csc_matrix(Ybus)

    return Ybus.tocsc(), Yf.tocsc(), Yt.tocsc(), Ysh_bus, binary_bus_mask, bus_idx_lookup, branch_lookup


def compute_generators(bus_idx: IntVec,
                       bus_lookup: IntVec,
                       V: CxVec,
                       P: Vec,
                       Q: Vec,
                       control_mode_int: IntVec) -> CxVec:
    """

    :param bus_idx:
    :param bus_lookup:
    :param V:
    :param P:
    :param Q:
    :param control_mode_int:
    :return:
    """
    n = len(V)
    nelm = len(bus_idx)
    Igen = np.zeros(n, dtype=complex)

    for k in range(nelm):

        if control_mode_int[k] == 1:  # GeneratorControlMode.V: 1
            Q[k] = 0.0

        f = bus_idx[k]

        a = 4 * f + 1
        b = 4 * f + 2
        c = 4 * f + 3

        a2 = bus_lookup[a]
        b2 = bus_lookup[b]
        c2 = bus_lookup[c]

        # Fixed-power units can share a terminal with each other and a U1 regulator.
        Igen[a2] += np.conj((P[k] + Q[k] * 1j) / 3 / V[a2])
        Igen[b2] += np.conj((P[k] + Q[k] * 1j) / 3 / V[b2])
        Igen[c2] += np.conj((P[k] + Q[k] * 1j) / 3 / V[c2])

    return Igen


@nb.jit(cache=True)
def compute_current_loads(bus_idx: IntVec,
                          bus_lookup: IntVec,
                          V: CxVec,
                          Istar: CxVec,
                          Idelta: CxVec,
                          Ifloating: CxVec) -> Tuple[CxVec, CxVec, CxVec]:
    """Accumulate constant-current load injections in retained NABC order.

    :param bus_idx: Bus index for each load.
    :param bus_lookup: Full NABC slot to retained conductor lookup.
    :param V: Retained conductor voltages.
    :param Istar: Star branch-current parameters.
    :param Idelta: Delta branch-current parameters.
    :param Ifloating: Floating-star branch-current parameters.
    :return: Injection currents, linearized admittances, and floating neutral voltages.
    """
    n = len(V)
    nelm = len(bus_idx)

    # I = np.zeros(n, dtype=nb.complex128)
    I = np.zeros(n, dtype=np.complex128)

    # zero_load = nb.complex128(0.0)
    zero_load = complex(0.0, 0.0)

    # Un_floating = np.zeros(len(V), dtype=nb.complex128)
    Un_floating = np.zeros(len(V), dtype=np.complex128)

    for k in range(nelm):

        f = bus_idx[k]

        n = 4 * f + 0
        a = 4 * f + 1
        b = 4 * f + 2
        c = 4 * f + 3

        n2 = bus_lookup[n]
        a2 = bus_lookup[a]
        b2 = bus_lookup[b]
        c2 = bus_lookup[c]

        nn = 4 * k + 0
        ab = 4 * k + 1
        bc = 4 * k + 2
        ca = 4 * k + 3

        star = (Istar[ab] != zero_load or Istar[bc] != zero_load or Istar[ca] != zero_load)
        floating = (Ifloating[ab] != zero_load or Ifloating[bc] != zero_load or Ifloating[ca] != zero_load)
        delta = (Idelta[ab] != zero_load or Idelta[bc] != zero_load or Idelta[ca] != zero_load)

        n_connected = (Istar[nn] != zero_load and n2 >= 0)
        a_connected = (Istar[ab] != zero_load and a2 >= 0)
        b_connected = (Istar[bc] != zero_load and b2 >= 0)
        c_connected = (Istar[ca] != zero_load and c2 >= 0)

        ab_connected = (Idelta[ab] != zero_load)
        bc_connected = (Idelta[bc] != zero_load)
        ca_connected = (Idelta[ca] != zero_load)

        voltage_angle_a = np.angle(V[a2]) if a2 >= 0 else 0.0
        voltage_angle_b = np.angle(V[b2]) if b2 >= 0 else 0.0
        voltage_angle_c = np.angle(V[c2]) if c2 >= 0 else 0.0

        voltage_angle_ab = np.angle(V[a2] - V[b2]) if a2 >= 0 and b2 >= 0 else 0.0
        voltage_angle_bc = np.angle(V[b2] - V[c2]) if b2 >= 0 and c2 >= 0 else 0.0
        voltage_angle_ca = np.angle(V[c2] - V[a2]) if c2 >= 0 and a2 >= 0 else 0.0

        if delta and ab_connected and bc_connected and ca_connected:

            if a2 >= 0 and b2 >= 0 and c2 >= 0:
                Iab = np.conj(Idelta[ab] / np.sqrt(3)) * np.exp(1j * voltage_angle_ab)
                Ibc = np.conj(Idelta[bc] / np.sqrt(3)) * np.exp(1j * voltage_angle_bc)
                Ica = np.conj(Idelta[ca] / np.sqrt(3)) * np.exp(1j * voltage_angle_ca)
                I[a2] -= Iab - Ica
                I[b2] -= Ibc - Iab
                I[c2] -= Ica - Ibc

            elif a2 < 0 <= b2 and c2 >= 0:
                Ibc = np.conj(Idelta[bc] / np.sqrt(3)) * np.exp(1j * voltage_angle_bc)
                I[b2] -= Ibc
                I[c2] += Ibc

            elif b2 < 0 <= a2 and c2 >= 0:
                Ica = np.conj(Idelta[ca] / np.sqrt(3)) * np.exp(1j * voltage_angle_ca)
                I[a2] += Ica
                I[c2] -= Ica

            elif c2 < 0 <= a2 and b2 >= 0:
                Iab = np.conj(Idelta[ab] / np.sqrt(3)) * np.exp(1j * voltage_angle_ab)
                I[a2] -= Iab
                I[b2] += Iab

            else:
                pass

        elif delta and ab_connected:

            if a2 >= 0 and b2 >= 0:
                Iab = np.conj(Idelta[ab] / np.sqrt(3)) * np.exp(1j * voltage_angle_ab)
                I[a2] -= Iab
                I[b2] += Iab
            else:
                pass

        elif delta and bc_connected:

            if b2 >= 0 and c2 >= 0:
                Ibc = np.conj(Idelta[bc] / np.sqrt(3)) * np.exp(1j * voltage_angle_bc)
                I[b2] -= Ibc
                I[c2] += Ibc
            else:
                pass

        elif delta and ca_connected:

            if c2 >= 0 and a2 >= 0:
                Ica = np.conj(Idelta[ca] / np.sqrt(3)) * np.exp(1j * voltage_angle_ca)
                I[a2] += Ica
                I[c2] -= Ica
            else:
                pass

        elif star and a_connected and b_connected and c_connected and n_connected:

            Uan = V[a2] - V[n2]
            Ubn = V[b2] - V[n2]
            Ucn = V[c2] - V[n2]

            Ian = np.conj(Istar[ab]) * (Uan / abs(Uan))
            Ibn = np.conj(Istar[bc]) * (Ubn / abs(Ubn))
            Icn = np.conj(Istar[ca]) * (Ucn / abs(Ucn))

            I[a2] -= Ian
            I[b2] -= Ibn
            I[c2] -= Icn
            I[n2] += (Ian + Ibn + Icn)

        elif star and a_connected and b_connected and n_connected:

            Uan = V[a2] - V[n2]
            Ubn = V[b2] - V[n2]

            Ian = np.conj(Istar[ab]) * (Uan / abs(Uan))
            Ibn = np.conj(Istar[bc]) * (Ubn / abs(Ubn))

            I[a2] -= Ian
            I[b2] -= Ibn
            I[n2] += (Ian + Ibn)

        elif star and b_connected and c_connected and n_connected:

            Ubn = V[b2] - V[n2]
            Ucn = V[c2] - V[n2]

            Ibn = np.conj(Istar[bc]) * (Ubn / abs(Ubn))
            Icn = np.conj(Istar[ca]) * (Ucn / abs(Ucn))

            I[b2] -= Ibn
            I[c2] -= Icn
            I[n2] += (Ibn + Icn)

        elif star and a_connected and c_connected and n_connected:

            Uan = V[a2] - V[n2]
            Ucn = V[c2] - V[n2]

            Ian = np.conj(Istar[ab]) * (Uan / abs(Uan))
            Icn = np.conj(Istar[ca]) * (Ucn / abs(Ucn))

            I[a2] -= Ian
            I[c2] -= Icn
            I[n2] += (Ian + Icn)

        elif star and a_connected and n_connected:

            Uan = V[a2] - V[n2]
            Ian = np.conj(Istar[ab]) * (Uan / abs(Uan))
            I[a2] -= Ian
            I[n2] += Ian

        elif star and b_connected and n_connected:

            Ubn = V[b2] - V[n2]
            Ibn = np.conj(Istar[bc]) * (Ubn / abs(Ubn))
            I[b2] -= Ibn
            I[n2] += Ibn

        elif star and c_connected and n_connected:

            Ucn = V[c2] - V[n2]
            Icn = np.conj(Istar[ca]) * (Ucn / abs(Ucn))
            I[c2] -= Icn
            I[n2] += Icn

        elif star and a_connected and b_connected and c_connected:

            if a2 >= 0:
                I[a2] -= np.conj(Istar[ab]) * np.exp(1j * voltage_angle_a)
            if b2 >= 0:
                I[b2] -= np.conj(Istar[bc]) * np.exp(1j * voltage_angle_b)
            if c2 >= 0:
                I[c2] -= np.conj(Istar[ca]) * np.exp(1j * voltage_angle_c)

        elif star and a_connected and b_connected:

            if a2 >= 0:
                I[a2] -= np.conj(Istar[ab]) * np.exp(1j * voltage_angle_a)
            if b2 >= 0:
                I[b2] -= np.conj(Istar[bc]) * np.exp(1j * voltage_angle_b)

        elif star and b_connected and c_connected:

            if b2 >= 0:
                I[b2] -= np.conj(Istar[bc]) * np.exp(1j * voltage_angle_b)
            if c2 >= 0:
                I[c2] -= np.conj(Istar[ca]) * np.exp(1j * voltage_angle_c)

        elif star and a_connected and c_connected:

            if a2 >= 0:
                I[a2] -= np.conj(Istar[ab]) * np.exp(1j * voltage_angle_a)
            if c2 >= 0:
                I[c2] -= np.conj(Istar[ca]) * np.exp(1j * voltage_angle_c)

        elif star and a_connected:
            if a2 >= 0:
                I[a2] -= np.conj(Istar[ab]) * np.exp(1j * voltage_angle_a)

        elif star and b_connected:
            if b2 >= 0:
                I[b2] -= np.conj(Istar[bc]) * np.exp(1j * voltage_angle_b)

        elif star and c_connected:
            if c2 >= 0:
                I[c2] -= np.conj(Istar[ca]) * np.exp(1j * voltage_angle_c)

        elif floating:

            connected_count: int = int(a2 >= 0) + int(b2 >= 0) + int(c2 >= 0)
            Vn_prev: complex = ((V[a2] if a2 >= 0 else 0j)
                                + (V[b2] if b2 >= 0 else 0j)
                                + (V[c2] if c2 >= 0 else 0j)) / max(connected_count, 1)

            if a2 >= 0 and b2 >= 0 and c2 >= 0:
                Ia, Ib, Ic, Un = floating_star_currents(V[a2], V[b2], V[c2],
                                                        Ifloating[ab], Ifloating[bc], Ifloating[ca],
                                                        Vn_prev)
            elif a2 >= 0 and b2 >= 0:
                Ia, Ib, Ic, Un = floating_star_currents(V[a2], V[b2], zero_load,
                                                        Ifloating[ab], Ifloating[bc], zero_load,
                                                        Vn_prev)
            elif b2 >= 0 and c2 >= 0:
                Ia, Ib, Ic, Un = floating_star_currents(zero_load, V[b2], V[c2],
                                                        zero_load, Ifloating[bc], Ifloating[ca],
                                                        Vn_prev)
            elif a2 >= 0 and c2 >= 0:
                Ia, Ib, Ic, Un = floating_star_currents(V[a2], zero_load, V[c2],
                                                        Ifloating[ab], zero_load, Ifloating[ca],
                                                        Vn_prev)
            else:
                Ia, Ib, Ic, Un = zero_load, zero_load, zero_load, zero_load

            if a2 >= 0:
                I[a2] -= Ia
                Un_floating[a2] = Un
            else:
                pass
            if b2 >= 0:
                I[b2] -= Ib
                Un_floating[b2] = Un
            else:
                pass
            if c2 >= 0:
                I[c2] -= Ic
                Un_floating[c2] = Un
            else:
                pass

        else:
            pass

    # Y_current_linear = np.zeros_like(I, dtype=nb.complex128)
    Y_current_linear = np.zeros_like(I, dtype=np.complex128)
    for i in range(len(V)):
        if abs(V[i]) > 1e-12:
            Y_current_linear[i] = I[i] / V[i]

    return I, Y_current_linear, Un_floating


@nb.jit(cache=True)
def compute_current_load_derivatives(bus_idx: IntVec,
                                     bus_lookup: IntVec,
                                     V: CxVec,
                                     dV: CxVec,
                                     Istar: CxVec,
                                     Idelta: CxVec,
                                     Ifloating: CxVec) -> CxVec:
    """Differentiate ``compute_current_loads`` in the direction ``dV``.

    This follows the evaluator's delta, grounded/neutral star, and floating
    star branches in the same order. For a branch voltage ``U``, its current
    is ``conj(I0) * U / |U|``; the derivative includes both the voltage change
    and the change in ``|U|``. A floating star differentiates the evaluator's
    damped secant neutral iterations, including their initial neutral guess.

    :param bus_idx: Bus index for each load.
    :param bus_lookup: Full NABC slot to retained conductor lookup.
    :param V: Retained conductor voltages.
    :param dV: Change in retained conductor voltages.
    :param Istar: Star branch-current parameters.
    :param Idelta: Delta branch-current parameters.
    :param Ifloating: Floating-star branch-current parameters.
    :return: Directional change in unscaled retained load-current injections.
    """
    n: int = len(V)
    nelm: int = len(bus_idx)
    dI: CxVec = np.zeros(n, dtype=np.complex128)
    zero_load: complex = complex(0.0, 0.0)

    for k in range(nelm):
        f: int = bus_idx[k]
        n: int = 4 * f + 0
        a: int = 4 * f + 1
        b: int = 4 * f + 2
        c: int = 4 * f + 3
        n2: int = bus_lookup[n]
        a2: int = bus_lookup[a]
        b2: int = bus_lookup[b]
        c2: int = bus_lookup[c]
        nn: int = 4 * k + 0
        ab: int = 4 * k + 1
        bc: int = 4 * k + 2
        ca: int = 4 * k + 3

        star: bool = (Istar[ab] != zero_load or Istar[bc] != zero_load or Istar[ca] != zero_load)
        floating: bool = (Ifloating[ab] != zero_load or Ifloating[bc] != zero_load or Ifloating[ca] != zero_load)
        delta: bool = (Idelta[ab] != zero_load or Idelta[bc] != zero_load or Idelta[ca] != zero_load)
        n_connected: bool = (Istar[nn] != zero_load and n2 >= 0)
        a_connected: bool = (Istar[ab] != zero_load and a2 >= 0)
        b_connected: bool = (Istar[bc] != zero_load and b2 >= 0)
        c_connected: bool = (Istar[ca] != zero_load and c2 >= 0)
        ab_connected: bool = (Idelta[ab] != zero_load)
        bc_connected: bool = (Idelta[bc] != zero_load)
        ca_connected: bool = (Idelta[ca] != zero_load)

        if delta and ab_connected and bc_connected and ca_connected:
            if a2 >= 0 and b2 >= 0 and c2 >= 0:
                Uab: complex = V[a2] - V[b2]
                Ubc: complex = V[b2] - V[c2]
                Uca: complex = V[c2] - V[a2]
                dUab: complex = dV[a2] - dV[b2]
                dUbc: complex = dV[b2] - dV[c2]
                dUca: complex = dV[c2] - dV[a2]
                Iab: complex = np.conj(Idelta[ab] / np.sqrt(3)) * Uab / abs(Uab)
                Ibc: complex = np.conj(Idelta[bc] / np.sqrt(3)) * Ubc / abs(Ubc)
                Ica: complex = np.conj(Idelta[ca] / np.sqrt(3)) * Uca / abs(Uca)
                dIab: complex = Iab * (dUab / Uab - np.real(np.conj(Uab) * dUab) / abs(Uab) ** 2)
                dIbc: complex = Ibc * (dUbc / Ubc - np.real(np.conj(Ubc) * dUbc) / abs(Ubc) ** 2)
                dIca: complex = Ica * (dUca / Uca - np.real(np.conj(Uca) * dUca) / abs(Uca) ** 2)
                dI[a2] -= dIab - dIca
                dI[b2] -= dIbc - dIab
                dI[c2] -= dIca - dIbc
            elif a2 < 0 <= b2 and c2 >= 0:
                Ubc = V[b2] - V[c2]
                dUbc = dV[b2] - dV[c2]
                Ibc = np.conj(Idelta[bc] / np.sqrt(3)) * Ubc / abs(Ubc)
                dIbc = Ibc * (dUbc / Ubc - np.real(np.conj(Ubc) * dUbc) / abs(Ubc) ** 2)
                dI[b2] -= dIbc
                dI[c2] += dIbc
            elif b2 < 0 <= a2 and c2 >= 0:
                Uca = V[c2] - V[a2]
                dUca = dV[c2] - dV[a2]
                Ica = np.conj(Idelta[ca] / np.sqrt(3)) * Uca / abs(Uca)
                dIca = Ica * (dUca / Uca - np.real(np.conj(Uca) * dUca) / abs(Uca) ** 2)
                dI[a2] += dIca
                dI[c2] -= dIca
            elif c2 < 0 <= a2 and b2 >= 0:
                Uab = V[a2] - V[b2]
                dUab = dV[a2] - dV[b2]
                Iab = np.conj(Idelta[ab] / np.sqrt(3)) * Uab / abs(Uab)
                dIab = Iab * (dUab / Uab - np.real(np.conj(Uab) * dUab) / abs(Uab) ** 2)
                dI[a2] -= dIab
                dI[b2] += dIab
            else:
                pass

        elif delta and ab_connected:
            if a2 >= 0 and b2 >= 0:
                Uab = V[a2] - V[b2]
                dUab = dV[a2] - dV[b2]
                Iab = np.conj(Idelta[ab] / np.sqrt(3)) * Uab / abs(Uab)
                dIab = Iab * (dUab / Uab - np.real(np.conj(Uab) * dUab) / abs(Uab) ** 2)
                dI[a2] -= dIab
                dI[b2] += dIab
            else:
                pass
        elif delta and bc_connected:
            if b2 >= 0 and c2 >= 0:
                Ubc = V[b2] - V[c2]
                dUbc = dV[b2] - dV[c2]
                Ibc = np.conj(Idelta[bc] / np.sqrt(3)) * Ubc / abs(Ubc)
                dIbc = Ibc * (dUbc / Ubc - np.real(np.conj(Ubc) * dUbc) / abs(Ubc) ** 2)
                dI[b2] -= dIbc
                dI[c2] += dIbc
            else:
                pass
        elif delta and ca_connected:
            if c2 >= 0 and a2 >= 0:
                Uca = V[c2] - V[a2]
                dUca = dV[c2] - dV[a2]
                Ica = np.conj(Idelta[ca] / np.sqrt(3)) * Uca / abs(Uca)
                dIca = Ica * (dUca / Uca - np.real(np.conj(Uca) * dUca) / abs(Uca) ** 2)
                dI[a2] += dIca
                dI[c2] -= dIca
            else:
                pass

        elif star and a_connected and b_connected and c_connected and n_connected:
            Uan: complex = V[a2] - V[n2]
            Ubn: complex = V[b2] - V[n2]
            Ucn: complex = V[c2] - V[n2]
            dUan: complex = dV[a2] - dV[n2]
            dUbn: complex = dV[b2] - dV[n2]
            dUcn: complex = dV[c2] - dV[n2]
            Ian: complex = np.conj(Istar[ab]) * Uan / abs(Uan)
            Ibn: complex = np.conj(Istar[bc]) * Ubn / abs(Ubn)
            Icn: complex = np.conj(Istar[ca]) * Ucn / abs(Ucn)
            dIan: complex = Ian * (dUan / Uan - np.real(np.conj(Uan) * dUan) / abs(Uan) ** 2)
            dIbn: complex = Ibn * (dUbn / Ubn - np.real(np.conj(Ubn) * dUbn) / abs(Ubn) ** 2)
            dIcn: complex = Icn * (dUcn / Ucn - np.real(np.conj(Ucn) * dUcn) / abs(Ucn) ** 2)
            dI[a2] -= dIan
            dI[b2] -= dIbn
            dI[c2] -= dIcn
            dI[n2] += dIan + dIbn + dIcn
        elif star and a_connected and b_connected and n_connected:
            Uan = V[a2] - V[n2]
            Ubn = V[b2] - V[n2]
            dUan = dV[a2] - dV[n2]
            dUbn = dV[b2] - dV[n2]
            Ian = np.conj(Istar[ab]) * Uan / abs(Uan)
            Ibn = np.conj(Istar[bc]) * Ubn / abs(Ubn)
            dIan = Ian * (dUan / Uan - np.real(np.conj(Uan) * dUan) / abs(Uan) ** 2)
            dIbn = Ibn * (dUbn / Ubn - np.real(np.conj(Ubn) * dUbn) / abs(Ubn) ** 2)
            dI[a2] -= dIan
            dI[b2] -= dIbn
            dI[n2] += dIan + dIbn
        elif star and b_connected and c_connected and n_connected:
            Ubn = V[b2] - V[n2]
            Ucn = V[c2] - V[n2]
            dUbn = dV[b2] - dV[n2]
            dUcn = dV[c2] - dV[n2]
            Ibn = np.conj(Istar[bc]) * Ubn / abs(Ubn)
            Icn = np.conj(Istar[ca]) * Ucn / abs(Ucn)
            dIbn = Ibn * (dUbn / Ubn - np.real(np.conj(Ubn) * dUbn) / abs(Ubn) ** 2)
            dIcn = Icn * (dUcn / Ucn - np.real(np.conj(Ucn) * dUcn) / abs(Ucn) ** 2)
            dI[b2] -= dIbn
            dI[c2] -= dIcn
            dI[n2] += dIbn + dIcn
        elif star and a_connected and c_connected and n_connected:
            Uan = V[a2] - V[n2]
            Ucn = V[c2] - V[n2]
            dUan = dV[a2] - dV[n2]
            dUcn = dV[c2] - dV[n2]
            Ian = np.conj(Istar[ab]) * Uan / abs(Uan)
            Icn = np.conj(Istar[ca]) * Ucn / abs(Ucn)
            dIan = Ian * (dUan / Uan - np.real(np.conj(Uan) * dUan) / abs(Uan) ** 2)
            dIcn = Icn * (dUcn / Ucn - np.real(np.conj(Ucn) * dUcn) / abs(Ucn) ** 2)
            dI[a2] -= dIan
            dI[c2] -= dIcn
            dI[n2] += dIan + dIcn
        elif star and a_connected and n_connected:
            Uan = V[a2] - V[n2]
            dUan = dV[a2] - dV[n2]
            Ian = np.conj(Istar[ab]) * Uan / abs(Uan)
            dIan = Ian * (dUan / Uan - np.real(np.conj(Uan) * dUan) / abs(Uan) ** 2)
            dI[a2] -= dIan
            dI[n2] += dIan
        elif star and b_connected and n_connected:
            Ubn = V[b2] - V[n2]
            dUbn = dV[b2] - dV[n2]
            Ibn = np.conj(Istar[bc]) * Ubn / abs(Ubn)
            dIbn = Ibn * (dUbn / Ubn - np.real(np.conj(Ubn) * dUbn) / abs(Ubn) ** 2)
            dI[b2] -= dIbn
            dI[n2] += dIbn
        elif star and c_connected and n_connected:
            Ucn = V[c2] - V[n2]
            dUcn = dV[c2] - dV[n2]
            Icn = np.conj(Istar[ca]) * Ucn / abs(Ucn)
            dIcn = Icn * (dUcn / Ucn - np.real(np.conj(Ucn) * dUcn) / abs(Ucn) ** 2)
            dI[c2] -= dIcn
            dI[n2] += dIcn

        elif star and a_connected and b_connected and c_connected:
            Uan = V[a2]
            Ubn = V[b2]
            Ucn = V[c2]
            dUan = dV[a2]
            dUbn = dV[b2]
            dUcn = dV[c2]
            Ian = np.conj(Istar[ab]) * Uan / abs(Uan)
            Ibn = np.conj(Istar[bc]) * Ubn / abs(Ubn)
            Icn = np.conj(Istar[ca]) * Ucn / abs(Ucn)
            dI[a2] -= Ian * (dUan / Uan - np.real(np.conj(Uan) * dUan) / abs(Uan) ** 2)
            dI[b2] -= Ibn * (dUbn / Ubn - np.real(np.conj(Ubn) * dUbn) / abs(Ubn) ** 2)
            dI[c2] -= Icn * (dUcn / Ucn - np.real(np.conj(Ucn) * dUcn) / abs(Ucn) ** 2)
        elif star and a_connected and b_connected:
            Uan = V[a2]
            Ubn = V[b2]
            Ian = np.conj(Istar[ab]) * Uan / abs(Uan)
            Ibn = np.conj(Istar[bc]) * Ubn / abs(Ubn)
            dI[a2] -= Ian * (dV[a2] / Uan - np.real(np.conj(Uan) * dV[a2]) / abs(Uan) ** 2)
            dI[b2] -= Ibn * (dV[b2] / Ubn - np.real(np.conj(Ubn) * dV[b2]) / abs(Ubn) ** 2)
        elif star and b_connected and c_connected:
            Ubn = V[b2]
            Ucn = V[c2]
            Ibn = np.conj(Istar[bc]) * Ubn / abs(Ubn)
            Icn = np.conj(Istar[ca]) * Ucn / abs(Ucn)
            dI[b2] -= Ibn * (dV[b2] / Ubn - np.real(np.conj(Ubn) * dV[b2]) / abs(Ubn) ** 2)
            dI[c2] -= Icn * (dV[c2] / Ucn - np.real(np.conj(Ucn) * dV[c2]) / abs(Ucn) ** 2)
        elif star and a_connected and c_connected:
            Uan = V[a2]
            Ucn = V[c2]
            Ian = np.conj(Istar[ab]) * Uan / abs(Uan)
            Icn = np.conj(Istar[ca]) * Ucn / abs(Ucn)
            dI[a2] -= Ian * (dV[a2] / Uan - np.real(np.conj(Uan) * dV[a2]) / abs(Uan) ** 2)
            dI[c2] -= Icn * (dV[c2] / Ucn - np.real(np.conj(Ucn) * dV[c2]) / abs(Ucn) ** 2)
        elif star and a_connected:
            Uan = V[a2]
            Ian = np.conj(Istar[ab]) * Uan / abs(Uan)
            dI[a2] -= Ian * (dV[a2] / Uan - np.real(np.conj(Uan) * dV[a2]) / abs(Uan) ** 2)
        elif star and b_connected:
            Ubn = V[b2]
            Ibn = np.conj(Istar[bc]) * Ubn / abs(Ubn)
            dI[b2] -= Ibn * (dV[b2] / Ubn - np.real(np.conj(Ubn) * dV[b2]) / abs(Ubn) ** 2)
        elif star and c_connected:
            Ucn = V[c2]
            Icn = np.conj(Istar[ca]) * Ucn / abs(Ucn)
            dI[c2] -= Icn * (dV[c2] / Ucn - np.real(np.conj(Ucn) * dV[c2]) / abs(Ucn) ** 2)

        elif floating:
            connected_count: int = int(a2 >= 0) + int(b2 >= 0) + int(c2 >= 0)
            Vn_prev: complex = ((V[a2] if a2 >= 0 else 0j)
                                + (V[b2] if b2 >= 0 else 0j)
                                + (V[c2] if c2 >= 0 else 0j)) / max(connected_count, 1)
            dVn_prev: complex = ((dV[a2] if a2 >= 0 else 0j)
                                 + (dV[b2] if b2 >= 0 else 0j)
                                 + (dV[c2] if c2 >= 0 else 0j)) / max(connected_count, 1)
            phase_bus: IntVec = np.array([a2, b2, c2], dtype=np.int32)
            phase_parameter: CxVec = np.array([Ifloating[ab], Ifloating[bc], Ifloating[ca]])
            active: BoolVec = np.zeros(3, dtype=np.bool_)
            present_a: bool = a2 >= 0 and abs(V[a2]) > 1e-5
            present_b: bool = b2 >= 0 and abs(V[b2]) > 1e-5
            present_c: bool = c2 >= 0 and abs(V[c2]) > 1e-5
            if present_a and present_b and present_c:
                active[:] = True
            elif present_a and present_b:
                active[0] = True
                active[1] = True
            elif present_b and present_c:
                active[1] = True
                active[2] = True
            elif present_a and present_c:
                active[0] = True
                active[2] = True
            else:
                pass

            active_current: BoolVec = np.zeros(3, dtype=np.bool_)
            for phase in range(3):
                active_current[phase] = active[phase] and abs(phase_parameter[phase]) > 1e-12
            if np.sum(active_current) == 2:
                first_magnitude: float = 0.0
                second_magnitude: float = 0.0
                for phase in range(3):
                    if active_current[phase]:
                        if first_magnitude == 0.0:
                            first_magnitude = abs(phase_parameter[phase])
                        else:
                            second_magnitude = abs(phase_parameter[phase])
                    else:
                        pass
                if abs(first_magnitude - second_magnitude) > 1e-10:
                    raise ValueError('Two-phase floating-star current magnitudes must match')
                else:
                    pass
            else:
                pass

            Vn: complex = Vn_prev
            dVn: complex = dVn_prev
            error: float = 1.0
            iteration: int = 0
            failed: bool = False
            while error > 1e-6 and iteration <= 25 and np.any(active):
                F: complex = 0j
                dF: complex = 0j
                Fd: complex = 0j
                dFd: complex = 0j
                neutral_step: complex = 1e-6 * (1.0 + 1.0j)
                for phase in range(3):
                    if active[phase]:
                        conductor: int = phase_bus[phase]
                        U: complex = V[conductor] - Vn
                        dU: complex = dV[conductor] - dVn
                        Ud: complex = U - neutral_step
                        parameter: complex = np.conj(phase_parameter[phase])
                        if abs(U) >= 1e-12:
                            current: complex = parameter * U / abs(U)
                            derivative: complex = current * (dU / U
                                                             - np.real(np.conj(U) * dU) / abs(U) ** 2)
                            F += current
                            dF += derivative
                        else:
                            pass
                        if abs(Ud) >= 1e-12:
                            moved_current: complex = parameter * Ud / abs(Ud)
                            moved_derivative: complex = moved_current * (dU / Ud
                                                                          - np.real(np.conj(Ud) * dU)
                                                                          / abs(Ud) ** 2)
                            Fd += moved_current
                            dFd += moved_derivative
                        else:
                            pass
                    else:
                        pass
                if abs(F) < 1e-9:
                    break
                else:
                    Jsec: complex = (Fd - F) / neutral_step
                    if Jsec == 0:
                        failed = True
                        break
                    else:
                        dJsec: complex = (dFd - dF) / neutral_step
                        Vn -= 0.7 * F / Jsec
                        dVn -= 0.7 * (dF / Jsec - F * dJsec / Jsec ** 2)
                        error = abs(Vn - Vn_prev)
                        iteration += 1

            if not failed:
                for phase in range(3):
                    if active[phase]:
                        conductor = phase_bus[phase]
                        U = V[conductor] - Vn
                        dU = dV[conductor] - dVn
                        if abs(U) >= 1e-12:
                            current = np.conj(phase_parameter[phase]) * U / abs(U)
                            dI[conductor] -= current * (dU / U
                                                       - np.real(np.conj(U) * dU) / abs(U) ** 2)
                        else:
                            pass
                    else:
                        pass
            else:
                pass
        else:
            pass

    return dI


@nb.jit(cache=True)
def compute_power_load_derivatives(bus_idx: IntVec,
                                     bus_lookup: IntVec,
                                     V: CxVec,
                                     dV: CxVec,
                                     Sstar: CxVec,
                                     Sfloating: CxVec,
                                     Sdelta: CxVec) -> CxVec:
    """Differentiate ``compute_power_loads`` in the direction ``dV``.

    Branch selection and terminal signs mirror the power-load evaluator. A
    branch with voltage ``U`` draws ``conj(S / U)``; its derivative is
    ``-conj(S / U) * conj(dU / U)``. For a floating star, the selected
    quadratic neutral root is differentiated before its branch currents.

    :param bus_idx: Bus index for each load.
    :param bus_lookup: Full NABC slot to retained conductor lookup.
    :param V: Retained conductor voltages.
    :param dV: Change in retained conductor voltages.
    :param Sstar: Star branch powers.
    :param Sdelta: Delta branch powers.
    :param Sfloating: Floating-star branch-power parameters.
    :return: Directional change in unscaled retained load-current injections.
    """
    n: int = len(V)
    nelm: int = len(bus_idx)
    dI: CxVec = np.zeros(n, dtype=np.complex128)
    zero_load: complex = complex(0.0, 0.0)

    for k in range(nelm):
        f: int = bus_idx[k]
        n: int = 4 * f + 0
        a: int = 4 * f + 1
        b: int = 4 * f + 2
        c: int = 4 * f + 3
        n2: int = bus_lookup[n]
        a2: int = bus_lookup[a]
        b2: int = bus_lookup[b]
        c2: int = bus_lookup[c]
        nn: int = 4 * k + 0
        ab: int = 4 * k + 1
        bc: int = 4 * k + 2
        ca: int = 4 * k + 3

        star: bool = (Sstar[ab] != zero_load or Sstar[bc] != zero_load or Sstar[ca] != zero_load)
        floating: bool = (Sfloating[ab] != zero_load or Sfloating[bc] != zero_load or Sfloating[ca] != zero_load)
        delta: bool = (Sdelta[ab] != zero_load or Sdelta[bc] != zero_load or Sdelta[ca] != zero_load)
        n_connected: bool = (Sstar[nn] != zero_load and n2 >= 0)
        a_connected: bool = (Sstar[ab] != zero_load and a2 >= 0)
        b_connected: bool = (Sstar[bc] != zero_load and b2 >= 0)
        c_connected: bool = (Sstar[ca] != zero_load and c2 >= 0)
        ab_connected: bool = (Sdelta[ab] != zero_load)
        bc_connected: bool = (Sdelta[bc] != zero_load)
        ca_connected: bool = (Sdelta[ca] != zero_load)

        if delta and ab_connected and bc_connected and ca_connected:
            if a2 >= 0 and b2 >= 0 and c2 >= 0:
                Uab: complex = V[a2] - V[b2]
                Ubc: complex = V[b2] - V[c2]
                Uca: complex = V[c2] - V[a2]
                dUab: complex = dV[a2] - dV[b2]
                dUbc: complex = dV[b2] - dV[c2]
                dUca: complex = dV[c2] - dV[a2]
                Iab: complex = np.conj(Sdelta[ab] / Uab)
                Ibc: complex = np.conj(Sdelta[bc] / Ubc)
                Ica: complex = np.conj(Sdelta[ca] / Uca)
                dIab: complex = -Iab * np.conj(dUab / Uab)
                dIbc: complex = -Ibc * np.conj(dUbc / Ubc)
                dIca: complex = -Ica * np.conj(dUca / Uca)
                dI[a2] -= dIab - dIca
                dI[b2] -= dIbc - dIab
                dI[c2] -= dIca - dIbc
            elif a2 < 0 <= b2 and c2 >= 0:
                Ubc = V[b2] - V[c2]
                dUbc = dV[b2] - dV[c2]
                Ibc = np.conj(Sdelta[bc] / Ubc)
                dIbc = -Ibc * np.conj(dUbc / Ubc)
                dI[b2] -= dIbc
                dI[c2] += dIbc
            elif b2 < 0 <= a2 and c2 >= 0:
                Uca = V[c2] - V[a2]
                dUca = dV[c2] - dV[a2]
                Ica = np.conj(Sdelta[ca] / Uca)
                dIca = -Ica * np.conj(dUca / Uca)
                dI[a2] += dIca
                dI[c2] -= dIca
            elif c2 < 0 <= a2 and b2 >= 0:
                Uab = V[a2] - V[b2]
                dUab = dV[a2] - dV[b2]
                Iab = np.conj(Sdelta[ab] / Uab)
                dIab = -Iab * np.conj(dUab / Uab)
                dI[a2] -= dIab
                dI[b2] += dIab
            else:
                pass

        elif delta and ab_connected:
            if a2 >= 0 and b2 >= 0:
                Uab = V[a2] - V[b2]
                dUab = dV[a2] - dV[b2]
                Iab = np.conj(Sdelta[ab] / Uab)
                dIab = -Iab * np.conj(dUab / Uab)
                dI[a2] -= dIab
                dI[b2] += dIab
            else:
                pass
        elif delta and bc_connected:
            if b2 >= 0 and c2 >= 0:
                Ubc = V[b2] - V[c2]
                dUbc = dV[b2] - dV[c2]
                Ibc = np.conj(Sdelta[bc] / Ubc)
                dIbc = -Ibc * np.conj(dUbc / Ubc)
                dI[b2] -= dIbc
                dI[c2] += dIbc
            else:
                pass
        elif delta and ca_connected:
            if c2 >= 0 and a2 >= 0:
                Uca = V[c2] - V[a2]
                dUca = dV[c2] - dV[a2]
                Ica = np.conj(Sdelta[ca] / Uca)
                dIca = -Ica * np.conj(dUca / Uca)
                dI[a2] += dIca
                dI[c2] -= dIca
            else:
                pass

        elif star and a_connected and b_connected and c_connected and n_connected:
            Uan: complex = V[a2] - V[n2]
            Ubn: complex = V[b2] - V[n2]
            Ucn: complex = V[c2] - V[n2]
            dUan: complex = dV[a2] - dV[n2]
            dUbn: complex = dV[b2] - dV[n2]
            dUcn: complex = dV[c2] - dV[n2]
            Ian: complex = np.conj(Sstar[ab] / Uan)
            Ibn: complex = np.conj(Sstar[bc] / Ubn)
            Icn: complex = np.conj(Sstar[ca] / Ucn)
            dIan: complex = -Ian * np.conj(dUan / Uan)
            dIbn: complex = -Ibn * np.conj(dUbn / Ubn)
            dIcn: complex = -Icn * np.conj(dUcn / Ucn)
            dI[a2] -= dIan
            dI[b2] -= dIbn
            dI[c2] -= dIcn
            dI[n2] += dIan + dIbn + dIcn
        elif star and a_connected and b_connected and n_connected:
            Uan = V[a2] - V[n2]
            Ubn = V[b2] - V[n2]
            dUan = dV[a2] - dV[n2]
            dUbn = dV[b2] - dV[n2]
            Ian = np.conj(Sstar[ab] / Uan)
            Ibn = np.conj(Sstar[bc] / Ubn)
            dIan = -Ian * np.conj(dUan / Uan)
            dIbn = -Ibn * np.conj(dUbn / Ubn)
            dI[a2] -= dIan
            dI[b2] -= dIbn
            dI[n2] += dIan + dIbn
        elif star and b_connected and c_connected and n_connected:
            Ubn = V[b2] - V[n2]
            Ucn = V[c2] - V[n2]
            dUbn = dV[b2] - dV[n2]
            dUcn = dV[c2] - dV[n2]
            Ibn = np.conj(Sstar[bc] / Ubn)
            Icn = np.conj(Sstar[ca] / Ucn)
            dIbn = -Ibn * np.conj(dUbn / Ubn)
            dIcn = -Icn * np.conj(dUcn / Ucn)
            dI[b2] -= dIbn
            dI[c2] -= dIcn
            dI[n2] += dIbn + dIcn
        elif star and a_connected and c_connected and n_connected:
            Uan = V[a2] - V[n2]
            Ucn = V[c2] - V[n2]
            dUan = dV[a2] - dV[n2]
            dUcn = dV[c2] - dV[n2]
            Ian = np.conj(Sstar[ab] / Uan)
            Icn = np.conj(Sstar[ca] / Ucn)
            dIan = -Ian * np.conj(dUan / Uan)
            dIcn = -Icn * np.conj(dUcn / Ucn)
            dI[a2] -= dIan
            dI[c2] -= dIcn
            dI[n2] += dIan + dIcn
        elif star and a_connected and n_connected:
            Uan = V[a2] - V[n2]
            dUan = dV[a2] - dV[n2]
            Ian = np.conj(Sstar[ab] / Uan)
            dIan = -Ian * np.conj(dUan / Uan)
            dI[a2] -= dIan
            dI[n2] += dIan
        elif star and b_connected and n_connected:
            Ubn = V[b2] - V[n2]
            dUbn = dV[b2] - dV[n2]
            Ibn = np.conj(Sstar[bc] / Ubn)
            dIbn = -Ibn * np.conj(dUbn / Ubn)
            dI[b2] -= dIbn
            dI[n2] += dIbn
        elif star and c_connected and n_connected:
            Ucn = V[c2] - V[n2]
            dUcn = dV[c2] - dV[n2]
            Icn = np.conj(Sstar[ca] / Ucn)
            dIcn = -Icn * np.conj(dUcn / Ucn)
            dI[c2] -= dIcn
            dI[n2] += dIcn

        elif star and a_connected and b_connected and c_connected:
            Uan = V[a2]
            Ubn = V[b2]
            Ucn = V[c2]
            dUan = dV[a2]
            dUbn = dV[b2]
            dUcn = dV[c2]
            Ian = np.conj(Sstar[ab] / Uan)
            Ibn = np.conj(Sstar[bc] / Ubn)
            Icn = np.conj(Sstar[ca] / Ucn)
            dI[a2] += Ian * np.conj(dUan / Uan)
            dI[b2] += Ibn * np.conj(dUbn / Ubn)
            dI[c2] += Icn * np.conj(dUcn / Ucn)
        elif star and a_connected and b_connected:
            Uan = V[a2]
            Ubn = V[b2]
            Ian = np.conj(Sstar[ab] / Uan)
            Ibn = np.conj(Sstar[bc] / Ubn)
            dI[a2] += Ian * np.conj(dV[a2] / Uan)
            dI[b2] += Ibn * np.conj(dV[b2] / Ubn)
        elif star and b_connected and c_connected:
            Ubn = V[b2]
            Ucn = V[c2]
            Ibn = np.conj(Sstar[bc] / Ubn)
            Icn = np.conj(Sstar[ca] / Ucn)
            dI[b2] += Ibn * np.conj(dV[b2] / Ubn)
            dI[c2] += Icn * np.conj(dV[c2] / Ucn)
        elif star and a_connected and c_connected:
            Uan = V[a2]
            Ucn = V[c2]
            Ian = np.conj(Sstar[ab] / Uan)
            Icn = np.conj(Sstar[ca] / Ucn)
            dI[a2] += Ian * np.conj(dV[a2] / Uan)
            dI[c2] += Icn * np.conj(dV[c2] / Ucn)
        elif star and a_connected:
            Uan = V[a2]
            Ian = np.conj(Sstar[ab] / Uan)
            dI[a2] += Ian * np.conj(dV[a2] / Uan)
        elif star and b_connected:
            Ubn = V[b2]
            Ibn = np.conj(Sstar[bc] / Ubn)
            dI[b2] += Ibn * np.conj(dV[b2] / Ubn)
        elif star and c_connected:
            Ucn = V[c2]
            Icn = np.conj(Sstar[ca] / Ucn)
            dI[c2] += Icn * np.conj(dV[c2] / Ucn)

        elif floating:
            if a2 >= 0 and b2 >= 0 and c2 >= 0:
                Ua: complex = V[a2]
                Ub: complex = V[b2]
                Uc: complex = V[c2]
                dUa: complex = dV[a2]
                dUb: complex = dV[b2]
                dUc: complex = dV[c2]
                Sa: complex = Sfloating[ab]
                Sb: complex = Sfloating[bc]
                Sc: complex = Sfloating[ca]
                Ia, Ib, Ic, Un = floating_star_powers(
                    Ua=Ua,
                    Ub=Ub,
                    Uc=Uc,
                    Sa=Sa,
                    Sb=Sb,
                    Sc=Sc)
            elif a2 >= 0 and b2 >= 0:
                Ua = V[a2]
                Ub = V[b2]
                Uc = zero_load
                dUa = dV[a2]
                dUb = dV[b2]
                dUc = zero_load
                Sa = Sfloating[ab]
                Sb = Sfloating[bc]
                Sc = zero_load
                Ia, Ib, Ic, Un = floating_star_powers(
                    Ua=Ua,
                    Ub=Ub,
                    Uc=Uc,
                    Sa=Sa,
                    Sb=Sb,
                    Sc=Sc)
            elif b2 >= 0 and c2 >= 0:
                Ua = zero_load
                Ub = V[b2]
                Uc = V[c2]
                dUa = zero_load
                dUb = dV[b2]
                dUc = dV[c2]
                Sa = zero_load
                Sb = Sfloating[bc]
                Sc = Sfloating[ca]
                Ia, Ib, Ic, Un = floating_star_powers(
                    Ua=Ua,
                    Ub=Ub,
                    Uc=Uc,
                    Sa=Sa,
                    Sb=Sb,
                    Sc=Sc)
            elif a2 >= 0 and c2 >= 0:
                Ua = V[a2]
                Ub = zero_load
                Uc = V[c2]
                dUa = dV[a2]
                dUb = zero_load
                dUc = dV[c2]
                Sa = Sfloating[ab]
                Sb = zero_load
                Sc = Sfloating[ca]
                Ia, Ib, Ic, Un = floating_star_powers(
                    Ua=Ua,
                    Ub=Ub,
                    Uc=Uc,
                    Sa=Sa,
                    Sb=Sb,
                    Sc=Sc)
            else:
                Ua = zero_load
                Ub = zero_load
                Uc = zero_load
                dUa = zero_load
                dUb = zero_load
                dUc = zero_load
                Sa = zero_load
                Sb = zero_load
                Sc = zero_load
                Ia, Ib, Ic, Un = zero_load, zero_load, zero_load, zero_load

            # The selected neutral root satisfies A*Un**2 + B*Un + C = 0.
            A: complex = Sa + Sb + Sc
            if abs(A) <= abs(complex(1e-10, 1e-10)):
                A = complex(1e-10, 1e-10)
            else:
                pass
            B: complex = -(Sa * (Ub + Uc) + Sb * (Ua + Uc) + Sc * (Ua + Ub))
            dB: complex = -(Sa * (dUb + dUc) + Sb * (dUa + dUc) + Sc * (dUa + dUb))
            dC: complex = (Sa * (dUb * Uc + Ub * dUc)
                           + Sb * (dUa * Uc + Ua * dUc)
                           + Sc * (dUa * Ub + Ua * dUb))
            if Un != 0j and 2.0 * A * Un + B != 0j:
                dUn: complex = -(dB * Un + dC) / (2.0 * A * Un + B)
            else:
                dUn = zero_load

            if a2 >= 0 and abs(Ua) > abs(complex(1e-10, 1e-10)) and abs(Ua - Un) > abs(complex(1e-10, 1e-10)):
                dI[a2] += Ia * np.conj((dUa - dUn) / (Ua - Un))
            else:
                pass
            if b2 >= 0 and abs(Ub) > abs(complex(1e-10, 1e-10)) and abs(Ub - Un) > abs(complex(1e-10, 1e-10)):
                dI[b2] += Ib * np.conj((dUb - dUn) / (Ub - Un))
            else:
                pass
            if c2 >= 0 and abs(Uc) > abs(complex(1e-10, 1e-10)) and abs(Uc - Un) > abs(complex(1e-10, 1e-10)):
                dI[c2] += Ic * np.conj((dUc - dUn) / (Uc - Un))
            else:
                pass
        else:
            pass

    return dI

@nb.njit(cache=True)
def exp_branch_current(Snom: complex, Va: complex, Vb: complex, scale: float,
                       alpha: float, beta: float) -> complex:
    """Compute exponential load branch current ``conj(S(V) / (Va - Vb))``.

    :param Snom: Nominal complex branch power in MVA.
    :param Va: From-terminal complex voltage in pu.
    :param Vb: To-terminal complex voltage in pu.
    :param scale: Nominal voltage magnitude base (1.0 for star, sqrt(3) for delta).
    :param alpha: Active power voltage exponent.
    :param beta: Reactive power voltage exponent.
    :return: Complex branch current leaving Va toward Vb.
    """
    U: complex = Va - Vb
    if U == 0.0:
        return 1e20 + 0.0j
    else:
        r: float = abs(U)
        vm: float = max(r / scale, 1e-6)
        S_eff: complex = complex(Snom.real * (vm ** alpha), Snom.imag * (vm ** beta))
        return np.conj(S_eff / U)


@nb.njit(cache=True)
def exp_branch_derivative(Snom: complex, Va: complex, Vb: complex, dVa: complex, dVb: complex,
                          scale: float, alpha: float, beta: float) -> complex:
    """Differentiate ``exp_branch_current`` in the direction ``(dVa, dVb)``.

    :param Snom: Nominal complex branch power in MVA.
    :param Va: From-terminal complex voltage in pu.
    :param Vb: To-terminal complex voltage in pu.
    :param dVa: Directional change in Va.
    :param dVb: Directional change in Vb.
    :param scale: Nominal voltage magnitude base (1.0 for star, sqrt(3) for delta).
    :param alpha: Active power voltage exponent.
    :param beta: Reactive power voltage exponent.
    :return: Directional derivative of branch current.
    """
    U: complex = Va - Vb
    if U == 0.0:
        return 0.0j
    else:
        dU: complex = dVa - dVb
        r: float = abs(U)
        vm_raw: float = r / scale
        if vm_raw > 1e-6:
            vm: float = vm_raw
            dr_over_r: float = (U.real * dU.real + U.imag * dU.imag) / (r * r)
            dS: complex = complex(Snom.real * alpha * (vm ** alpha) * dr_over_r,
                                  Snom.imag * beta * (vm ** beta) * dr_over_r)
        else:
            vm = 1e-6
            dS = 0.0j
        S_eff: complex = complex(Snom.real * (vm ** alpha), Snom.imag * (vm ** beta))
        return np.conj(dS / U) - np.conj(S_eff / U) * np.conj(dU / U)


@nb.njit(cache=True)
def compute_exponential_loads(bus_idx: IntVec, bus_lookup: IntVec, V: CxVec,
                              Sstar: CxVec, Sdelta: CxVec, alpha: Vec, beta: Vec) -> CxVec:
    """Accumulate three-phase exponential load current injections in retained NABC order.

    :param bus_idx: Bus index for each exponential load.
    :param bus_lookup: Full NABC slot to retained conductor lookup.
    :param V: Retained conductor voltages.
    :param Sstar: Star branch nominal powers in MVA.
    :param Sdelta: Delta branch nominal powers in MVA.
    :param alpha: Active power voltage exponents.
    :param beta: Reactive power voltage exponents.
    :return: Unscaled retained load-current injections.
    """
    I: CxVec = np.zeros(len(V), dtype=np.complex128)
    zero_load: complex = 0.0 + 0.0j
    sqrt3: float = np.sqrt(3.0)
    for k in range(len(bus_idx)):
        f: int = bus_idx[k]
        n2: int = bus_lookup[4 * f + 0]
        a2: int = bus_lookup[4 * f + 1]
        b2: int = bus_lookup[4 * f + 2]
        c2: int = bus_lookup[4 * f + 3]
        nn: int = 4 * k + 0
        ab: int = 4 * k + 1
        bc: int = 4 * k + 2
        ca: int = 4 * k + 3
        al: float = alpha[k]
        be: float = beta[k]
        if Sdelta[ab] != zero_load and a2 >= 0 and b2 >= 0:
            Iab: complex = exp_branch_current(Sdelta[ab], V[a2], V[b2], sqrt3, al, be)
            I[a2] -= Iab
            I[b2] += Iab
        else:
            pass
        if Sdelta[bc] != zero_load and b2 >= 0 and c2 >= 0:
            Ibc: complex = exp_branch_current(Sdelta[bc], V[b2], V[c2], sqrt3, al, be)
            I[b2] -= Ibc
            I[c2] += Ibc
        else:
            pass
        if Sdelta[ca] != zero_load and c2 >= 0 and a2 >= 0:
            Ica: complex = exp_branch_current(Sdelta[ca], V[c2], V[a2], sqrt3, al, be)
            I[c2] -= Ica
            I[a2] += Ica
        else:
            pass
        has_n: bool = Sstar[nn] != zero_load and n2 >= 0
        vn: complex = V[n2] if has_n else 0.0j
        if Sstar[ab] != zero_load and a2 >= 0:
            Ia: complex = exp_branch_current(Sstar[ab], V[a2], vn, 1.0, al, be)
            I[a2] -= Ia
            if has_n:
                I[n2] += Ia
            else:
                pass
        else:
            pass
        if Sstar[bc] != zero_load and b2 >= 0:
            Ib: complex = exp_branch_current(Sstar[bc], V[b2], vn, 1.0, al, be)
            I[b2] -= Ib
            if has_n:
                I[n2] += Ib
            else:
                pass
        else:
            pass
        if Sstar[ca] != zero_load and c2 >= 0:
            Ic: complex = exp_branch_current(Sstar[ca], V[c2], vn, 1.0, al, be)
            I[c2] -= Ic
            if has_n:
                I[n2] += Ic
            else:
                pass
        else:
            pass
    return I


@nb.njit(cache=True)
def exponential_load_derivative_blocks(nbus: int, bus_idx: IntVec, bus_lookup: IntVec, V: CxVec,
                                       Sstar: CxVec, Sdelta: CxVec, alpha: Vec, beta: Vec,
                                       scale: float) -> Tuple[np.ndarray, np.ndarray]:
    """Compute per-bus 4x4 polar voltage derivative tensors for exponential loads.

    :param nbus: Number of buses in the AC circuit.
    :param bus_idx: Bus index for each exponential load.
    :param bus_lookup: Full NABC slot to retained conductor lookup.
    :param V: Retained conductor voltages.
    :param Sstar: Star branch nominal powers in MVA.
    :param Sdelta: Delta branch nominal powers in MVA.
    :param alpha: Active power voltage exponents.
    :param beta: Reactive power voltage exponents.
    :param scale: Three-phase to system-base current conversion (3.0 / Sbase).
    :return: Angle and magnitude derivative tensors of shape ``(nbus, 4, 4)``.
    """
    d_va: np.ndarray = np.zeros((nbus, 4, 4), dtype=np.complex128)
    d_vm: np.ndarray = np.zeros((nbus, 4, 4), dtype=np.complex128)
    zero_load: complex = 0.0 + 0.0j
    sqrt3: float = np.sqrt(3.0)
    Vm: Vec = np.abs(V)
    for k in range(len(bus_idx)):
        f: int = bus_idx[k]
        conds: IntVec = np.array([bus_lookup[4 * f + 0], bus_lookup[4 * f + 1],
                                  bus_lookup[4 * f + 2], bus_lookup[4 * f + 3]])
        nn: int = 4 * k + 0
        ab: int = 4 * k + 1
        bc: int = 4 * k + 2
        ca: int = 4 * k + 3
        al: float = alpha[k]
        be: float = beta[k]
        has_n: bool = Sstar[nn] != zero_load and conds[0] >= 0
        vn: complex = V[conds[0]] if has_n else 0.0j
        for col_p in range(4):
            c_idx: int = conds[col_p]
            if c_idx >= 0:
                dV_dir: CxVec = np.zeros(4, dtype=np.complex128)
                for mode in range(2):
                    dV_dir[col_p] = 1j * V[c_idx] if mode == 0 else V[c_idx] / Vm[c_idx]
                    d_local: CxVec = np.zeros(4, dtype=np.complex128)
                    if Sdelta[ab] != zero_load and conds[1] >= 0 and conds[2] >= 0:
                        dIab: complex = exp_branch_derivative(
                            Sdelta[ab], V[conds[1]], V[conds[2]], dV_dir[1], dV_dir[2], sqrt3, al, be)
                        d_local[1] -= dIab
                        d_local[2] += dIab
                    else:
                        pass
                    if Sdelta[bc] != zero_load and conds[2] >= 0 and conds[3] >= 0:
                        dIbc: complex = exp_branch_derivative(
                            Sdelta[bc], V[conds[2]], V[conds[3]], dV_dir[2], dV_dir[3], sqrt3, al, be)
                        d_local[2] -= dIbc
                        d_local[3] += dIbc
                    else:
                        pass
                    if Sdelta[ca] != zero_load and conds[3] >= 0 and conds[1] >= 0:
                        dIca: complex = exp_branch_derivative(
                            Sdelta[ca], V[conds[3]], V[conds[1]], dV_dir[3], dV_dir[1], sqrt3, al, be)
                        d_local[3] -= dIca
                        d_local[1] += dIca
                    else:
                        pass
                    dvn: complex = dV_dir[0] if has_n else 0.0j
                    if Sstar[ab] != zero_load and conds[1] >= 0:
                        dIa: complex = exp_branch_derivative(
                            Sstar[ab], V[conds[1]], vn, dV_dir[1], dvn, 1.0, al, be)
                        d_local[1] -= dIa
                        if has_n:
                            d_local[0] += dIa
                        else:
                            pass
                    else:
                        pass
                    if Sstar[bc] != zero_load and conds[2] >= 0:
                        dIb: complex = exp_branch_derivative(
                            Sstar[bc], V[conds[2]], vn, dV_dir[2], dvn, 1.0, al, be)
                        d_local[2] -= dIb
                        if has_n:
                            d_local[0] += dIb
                        else:
                            pass
                    else:
                        pass
                    if Sstar[ca] != zero_load and conds[3] >= 0:
                        dIc: complex = exp_branch_derivative(
                            Sstar[ca], V[conds[3]], vn, dV_dir[3], dvn, 1.0, al, be)
                        d_local[3] -= dIc
                        if has_n:
                            d_local[0] += dIc
                        else:
                            pass
                    else:
                        pass
                    for row_p in range(4):
                        if conds[row_p] >= 0:
                            if mode == 0:
                                d_va[f, row_p, col_p] += scale * d_local[row_p]
                            else:
                                d_vm[f, row_p, col_p] += scale * d_local[row_p]
                        else:
                            pass
            else:
                pass
    return d_va, d_vm


@nb.njit(cache=True)
def calc_current(Sdelta: complex, Va: complex, Vb: complex):
    """
    Performs I = conj(S / (Va - Vb))
    :param Sdelta:
    :param Va:
    :param Vb:
    :return:
    """
    dV = Va - Vb
    if dV != 0.0:
        return np.conj(Sdelta / dV)
    else:
        return 1e20


@nb.jit(cache=True)
def compute_power_loads(bus_idx: IntVec,
                        bus_lookup: IntVec,
                        V: CxVec,
                        Sstar: CxVec,
                        Sfloating: CxVec,
                        Sdelta: CxVec) -> Tuple[CxVec, CxVec, CxVec]:
    """Accumulate constant-power load injections in retained NABC order.

    :param bus_idx: Bus index for each load.
    :param bus_lookup: Full NABC slot to retained conductor lookup.
    :param V: Retained conductor voltages.
    :param Sstar: Star branch powers.
    :param Sfloating: Floating-star branch powers.
    :param Sdelta: Delta branch powers.
    :return: Injection currents, linearized admittances, and floating neutral voltages.
    """
    n = len(V)
    nelm = len(bus_idx)

    # I = np.zeros(n, dtype=nb.complex128)
    I = np.zeros(n, dtype=np.complex128)

    # zero_load = nb.complex128(0.0)
    zero_load = 0.0 + 0.0j

    # Un_floating = np.zeros(len(V), dtype=nb.complex128)
    Un_floating = np.zeros(len(V), dtype=np.complex128)

    for k in range(nelm):

        f = bus_idx[k]

        n = 4 * f + 0
        a = 4 * f + 1
        b = 4 * f + 2
        c = 4 * f + 3

        n2 = bus_lookup[n]
        a2 = bus_lookup[a]
        b2 = bus_lookup[b]
        c2 = bus_lookup[c]

        nn = 4 * k + 0
        ab = 4 * k + 1
        bc = 4 * k + 2
        ca = 4 * k + 3

        star = (Sstar[ab] != zero_load or Sstar[bc] != zero_load or Sstar[ca] != zero_load)
        floating = (Sfloating[ab] != zero_load or Sfloating[bc] != zero_load or Sfloating[ca] != zero_load)
        delta = (Sdelta[ab] != zero_load or Sdelta[bc] != zero_load or Sdelta[ca] != zero_load)

        n_connected = (Sstar[nn] != zero_load and n2 >= 0)
        a_connected = (Sstar[ab] != zero_load and a2 >= 0)
        b_connected = (Sstar[bc] != zero_load and b2 >= 0)
        c_connected = (Sstar[ca] != zero_load and c2 >= 0)

        ab_connected = (Sdelta[ab] != zero_load)
        bc_connected = (Sdelta[bc] != zero_load)
        ca_connected = (Sdelta[ca] != zero_load)

        if delta and ab_connected and bc_connected and ca_connected:

            if a2 >= 0 and b2 >= 0 and c2 >= 0:
                I[a2] -= calc_current(Sdelta[ab],V[a2], V[b2])
                I[a2] -= calc_current(Sdelta[ca],V[a2], V[c2])
                I[b2] -= calc_current(Sdelta[ab],V[b2], V[a2])
                I[b2] -= calc_current(Sdelta[bc],V[b2], V[c2])
                I[c2] -= calc_current(Sdelta[bc],V[c2], V[b2])
                I[c2] -= calc_current(Sdelta[ca],V[c2], V[a2])

            elif a2 < 0 <= b2 and c2 >= 0:
                I[b2] -= calc_current(Sdelta[bc], V[b2], V[c2])
                I[c2] -= calc_current(Sdelta[bc], V[c2], V[b2])

            elif b2 < 0 <= a2 and c2 >= 0:
                I[a2] -= calc_current(Sdelta[ca], V[a2], V[c2])
                I[c2] -= calc_current(Sdelta[ca], V[c2], V[a2])

            elif c2 < 0 <= a2 and b2 >= 0:
                I[a2] -= calc_current(Sdelta[ab], V[a2], V[b2])
                I[b2] -= calc_current(Sdelta[ab], V[b2], V[a2])

        elif delta and ab_connected:

            if a2 >= 0 and b2 >= 0:
                I[a2] -= calc_current(Sdelta[ab], V[a2], V[b2])
                I[b2] -= calc_current(Sdelta[ab], V[b2], V[a2])
            else:
                pass

        elif delta and bc_connected:

            if b2 >= 0 and c2 >= 0:
                I[b2] -= calc_current(Sdelta[bc], V[b2], V[c2])
                I[c2] -= calc_current(Sdelta[bc], V[c2], V[b2])
            else:
                pass

        elif delta and ca_connected:

            if c2 >= 0 and a2 >= 0:
                I[c2] -= calc_current(Sdelta[ca], V[c2], V[a2])
                I[a2] -= calc_current(Sdelta[ca], V[a2], V[c2])
            else:
                pass

        elif star and a_connected and b_connected and c_connected and n_connected:

            Ian = calc_current(Sstar[ab], V[a2], V[n2])
            Ibn = calc_current(Sstar[bc], V[b2], V[n2])
            Icn = calc_current(Sstar[ca], V[c2], V[n2])

            I[a2] -= Ian
            I[b2] -= Ibn
            I[c2] -= Icn
            I[n2] += (Ian + Ibn + Icn)

        elif star and a_connected and b_connected and n_connected:

            Ian = calc_current(Sstar[ab], V[a2], V[n2])
            Ibn = calc_current(Sstar[bc], V[b2], V[n2])

            I[a2] -= Ian
            I[b2] -= Ibn
            I[n2] += (Ian + Ibn)

        elif star and b_connected and c_connected and n_connected:

            Ibn = calc_current(Sstar[bc], V[b2], V[n2])
            Icn = calc_current(Sstar[ca], V[c2], V[n2])

            I[b2] -= Ibn
            I[c2] -= Icn
            I[n2] += (Ibn + Icn)

        elif star and a_connected and c_connected and n_connected:

            Ian = calc_current(Sstar[ab], V[a2], V[n2])
            Icn = calc_current(Sstar[ca], V[c2], V[n2])

            I[a2] -= Ian
            I[c2] -= Icn
            I[n2] += (Ian + Icn)

        elif star and a_connected and n_connected:

            Ian = calc_current(Sstar[ab], V[a2], V[n2])
            I[a2] -= Ian
            I[n2] += Ian

        elif star and b_connected and n_connected:

            Ibn = calc_current(Sstar[bc], V[b2], V[n2])
            I[b2] -= Ibn
            I[n2] += Ibn

        elif star and c_connected and n_connected:

            Icn = calc_current(Sstar[ca], V[c2], V[n2])
            I[c2] -= Icn
            I[n2] += Icn

        elif star and a_connected and b_connected and c_connected:

            if a2 >= 0:
                I[a2] -= np.conj(Sstar[ab] / (V[a2]))
            if b2 >= 0:
                I[b2] -= np.conj(Sstar[bc] / (V[b2]))
            if c2 >= 0:
                I[c2] -= np.conj(Sstar[ca] / (V[c2]))

        elif star and a_connected and b_connected:

            if a2 >= 0:
                I[a2] -= np.conj(Sstar[ab] / (V[a2]))
            if b2 >= 0:
                I[b2] -= np.conj(Sstar[bc] / (V[b2]))

        elif star and b_connected and c_connected:

            if b2 >= 0:
                I[b2] -= np.conj(Sstar[bc] / (V[b2]))
            if c2 >= 0:
                I[c2] -= np.conj(Sstar[ca] / (V[c2]))

        elif star and a_connected and c_connected:

            if a2 >= 0:
                I[a2] -= np.conj(Sstar[ab] / (V[a2]))
            if c2 >= 0:
                I[c2] -= np.conj(Sstar[ca] / (V[c2]))

        elif star and a_connected:
            if a2 >= 0:
                I[a2] -= np.conj(Sstar[ab] / (V[a2]))

        elif star and b_connected:
            if b2 >= 0:
                I[b2] -= np.conj(Sstar[bc] / (V[b2]))

        elif star and c_connected:
            if c2 >= 0:
                I[c2] -= np.conj(Sstar[ca] / (V[c2]))

        elif floating:

            if a2 >= 0 and b2 >= 0 and c2 >= 0:
                Ia, Ib, Ic, Un = floating_star_powers(V[a2], V[b2], V[c2],
                                                      Sfloating[ab], Sfloating[bc], Sfloating[ca])
                I[a2] -= Ia
                I[b2] -= Ib
                I[c2] -= Ic

            elif a2 >= 0 and b2 >= 0:
                Ia, Ib, Ic, Un = floating_star_powers(V[a2], V[b2], zero_load,
                                                      Sfloating[ab], Sfloating[bc], zero_load)
                I[a2] -= Ia
                I[b2] -= Ib

            elif b2 >= 0 and c2 >= 0:
                Ia, Ib, Ic, Un = floating_star_powers(zero_load, V[b2], V[c2],
                                                      zero_load, Sfloating[bc], Sfloating[ca])
                I[b2] -= Ib
                I[c2] -= Ic

            elif a2 >= 0 and c2 >= 0:
                Ia, Ib, Ic, Un = floating_star_powers(V[a2], zero_load, V[c2],
                                                      Sfloating[ab], zero_load, Sfloating[ca])
                I[a2] -= Ia
                I[c2] -= Ic

            else:
                Un = zero_load

            if a2 >= 0:
                Un_floating[a2] = Un
            else:
                pass
            if b2 >= 0:
                Un_floating[b2] = Un
            else:
                pass
            if c2 >= 0:
                Un_floating[c2] = Un
            else:
                pass

        else:
            pass

    # Y_power_linear = np.zeros_like(I, dtype=nb.complex128)
    Y_power_linear = np.zeros_like(I, dtype=np.complex128)
    for i in range(len(V)):
        if abs(V[i]) > 1e-12:
            Y_power_linear[i] = I[i] / V[i]

    return I, Y_power_linear, Un_floating


@nb.jit(cache=True)
def expand3ph(x: np.ndarray) -> np.ndarray:
    """
    Expands a numpy array to 3-pase copying the same values
    :param x:
    :return:
    """
    n = len(x)
    idx4 = np.array([0, 1, 2, 3])
    x4 = np.zeros(4 * n, dtype=x.dtype)

    for k in range(n):
        x4[4 * k + idx4] = x[k]
    return x4


@nb.jit(cache=True)
def slice_indices(pq: IntVec, bus_lookup: IntVec) -> IntVec:
    """
    Slice the indices based on the bus_lookup
    :param pq: original bus indices
    :param bus_lookup: mapping between original and sliced bus indices
    :return:
    """

    max_nnz = len(pq)
    vec = np.zeros(max_nnz, dtype=nb.int64)
    counter = 0
    for pq_idx in pq:
        val = bus_lookup[pq_idx]
        if val > -1:
            vec[counter] = val
            counter += 1

    return vec[:counter]


@nb.jit(cache=True)
def expand_indices_3ph(x: np.ndarray) -> np.ndarray:
    """
    Expands a numpy array to 3-pase copying the same values
    :param x:
    :return:
    """
    n = len(x)
    idx4 = np.array([0, 1, 2, 3])
    x4 = np.zeros(4 * n, dtype=nb.int64)

    for k in range(n):
        x4[4 * k + idx4] = 4 * x[k] + idx4

    return x4


@nb.jit(cache=True)
def expand_slice_indices_3ph(x: np.ndarray, bus_lookup: IntVec) -> np.ndarray:
    """
    Expands and slices a numpy array to 3-phase copying the same values
    :param x:
    :param bus_lookup:
    :return:
    """
    x3 = expand_indices_3ph(x)

    x3_final = slice_indices(x3, bus_lookup)
    return np.sort(x3_final)


@nb.jit(cache=True)
def expandVoltage3ph(V0: CxVec) -> CxVec:
    """
    Expands a numpy array to 3-pase copying the same values
    :param V0: array of bus voltages in positive sequence
    :return: Array of three-phase voltages in 3-phase ABC
    """
    n = len(V0)
    idx4 = np.array([0, 1, 2, 3], dtype=nb.int64)

    angles = np.array([0, 0, -2 * np.pi / 3, 2 * np.pi / 3], dtype=nb.float64)

    Vm = np.abs(V0)
    Va = np.angle(V0)
    x4 = np.zeros(4 * n, dtype=nb.complex128)

    for k in range(n):
        x4[4 * k] = 1e-4 * np.exp(1j * Va[k])
        x4[4 * k + idx4[1:]] = Vm[k] * np.exp(1j * (Va[k] + angles[1:]))

    return x4


@nb.jit(cache=True)
def expand_magnitudes(magnitude: CxVec, lookup: IntVec) -> CxVec:
    """
    Expands the masked magnitude using the lookup saving zeros where the lookup is -1,
    which means that this bus did not exist, and it was previously eliminated.
    :param magnitude: The magnitude to expand, for instance, the voltage vector at each bus
    :param lookup: The vector which contains the information about the existing and eliminated buses
    :return: magnitude_expanded
    """
    n_buses_total = len(lookup)
    magnitude_expanded = np.zeros(n_buses_total, dtype=nb.complex128)
    for i, value in enumerate(lookup):
        if value < 0:
            magnitude_expanded[i] = nb.complex128(0.0)
        else:
            magnitude_expanded[i] = magnitude[value]

    return magnitude_expanded


@nb.jit(cache=True)
def expand_matrix(magnitude: np.ndarray, lookup: IntVec) -> CxMat:
    """
    Expands a matrix by adding zero rows and columns based on the lookup indices.
    If a lookup value is negative, the corresponding row and column in the matrix
    will be replaced by zeros.

    :param magnitude: 2D numpy array (matrix to expand)
    :param lookup: List of indices for lookup
    :return: Expanded matrix with zeros in the rows and columns where lookup values are negative
    """
    n_buses_total = len(lookup)

    # Initialize the expanded matrix as a zero matrix of the same size as the lookup
    magnitude_expanded = np.zeros((n_buses_total, n_buses_total), dtype=nb.complex128)

    for i, value in enumerate(lookup):
        if value >= 0:
            # Assign the value from the original matrix to the expanded matrix
            magnitude_expanded[i, i] = magnitude[value, value]
        # Else, the row and column for that index will already be zeros by default.

    return magnitude_expanded


def passive_neutral_reduction(nc: NumericalCircuit, ybus: csc_matrix,
                              mask: BoolVec, converter_buses: IntVec | None = None) -> Tuple[IntVec, csc_matrix | None]:
    """Eliminate linear, zero-injection conductors by exact Schur reduction.

    The voltage map reconstructs eliminated voltages without adding a ground or
    constraining a phase common mode. Singular blocks remain explicit.

    :param nc: Compiled network and nonlinear injection connections.
    :param ybus: Admittance matrix after removing absent or grounded conductors.
    :param mask: Full NABC conductor mask corresponding to ybus.
    :param converter_buses: AC buses attached to external converter equations.
    :return: Retained indices and optional full-voltage reconstruction matrix.
    """
    candidates: BoolVec = np.flatnonzero(mask) % 4 == 0
    protected: BoolVec = np.zeros(nc.nbus, dtype=bool)
    # Explicit star P/I loads need their neutral voltage during each iteration.
    for k in range(nc.load_data.nelm):
        if nc.load_data.S3_star[4 * k] != 0 or nc.load_data.I3_star[4 * k] != 0:
            protected[nc.load_data.bus_idx[k]] = True
        else:
            pass
    candidates &= ~np.repeat(protected, 4)[mask]
    neutral_candidates: BoolVec = candidates.copy()
    # Device presence matters: cancelling scheduled powers do not make a bus passive.
    protected = ((nc.bus_data.bus_types != BusMode.PQ_tpe.value)
                 | nc.bus_data.is_vm_controlled | nc.bus_data.is_va_controlled)
    if converter_buses is not None:
        protected[converter_buses] = True
    else:
        pass
    for data in (nc.load_data, nc.generator_data, nc.battery_data, nc.shunt_data):
        protected[data.bus_idx[data.active.astype(bool)]] = True
    for data in (nc.generator_data, nc.battery_data, nc.shunt_data):
        remote: IntVec = data.controllable_bus_idx[data.active.astype(bool)]
        protected[remote[remote >= 0]] = True
    for data in (nc.hvdc_data, nc.converter_data):
        active: BoolVec = data.active.astype(bool)
        protected[data.F[active]] = True
        protected[data.T[active]] = True
    lookup: IntVec = lookup_from_mask(mask)
    for bus in np.flatnonzero(~protected):
        phases: IntVec = lookup[4 * bus + np.arange(1, 4)]
        if np.all(phases >= 0):
            # Keep a local free common mode explicit for reference handling.
            local_block: CxMat = ybus[phases, :][:, phases].toarray()
            if np.linalg.matrix_rank(local_block,
                    tol=32 * np.finfo(float).eps * np.max(abs(local_block))) == 3:
                candidates[phases] = True
            else:
                pass
        else:
            pass
    # If a phase group is singular, preserve the previous neutral-only reduction.
    for selection in (candidates, neutral_candidates):
        keep: IntVec = np.flatnonzero(~selection)
        eliminated: IntVec = np.flatnonzero(selection)
        if len(eliminated) == 0:
            return keep, None
        else:
            pass
        internal_block: csc_matrix = ybus[eliminated, :][:, eliminated].tocsc()
        scale: Vec = np.asarray(abs(internal_block).max(axis=1).toarray()).ravel()
        if np.all(scale > 0) and np.all(np.isfinite(scale)):
            scaling: csc_matrix = diags(1.0 / scale, format='csc')
            try:
                factor: SuperLU = splu(scaling @ internal_block)
                # Individually invertible buses may form a singular floating
                # group. Roundoff pivots retain the explicit physical problem.
                valid: bool = np.all(abs(factor.U.diagonal()) > 32 * np.finfo(float).eps * len(eliminated)
                    * max(1.0, np.max(abs(factor.U.data))))
                if valid:
                    coupling: csc_matrix = (scaling @ ybus[eliminated, :][:, keep]).tocsc()
                    boundary: IntVec = np.flatnonzero(np.diff(coupling.indptr))
                    # Only connected retained columns need a dense solve workspace.
                    response: CxMat = -factor.solve(coupling[:, boundary].toarray())
                    lift: lil_matrix = lil_matrix((ybus.shape[0], len(keep)), dtype=complex)
                    lift[keep, np.arange(len(keep))] = 1.0
                    lift[np.ix_(eliminated, boundary)] = response
                    return keep, lift.tocsc()
                else:
                    pass
            except RuntimeError:
                pass
            else:
                pass
        else:
            pass
    return np.arange(ybus.shape[0]), None


def include_local_couplings_in_ybus_pattern(ybus: csc_matrix,
                                             bus_lookup: IntVec) -> csc_matrix:
    """Store zero CSC entries for every retained terminal pair at each bus.

    A local load or source can couple any NABC terminal to any other one.
    Its derivative must have a CSC slot even when the network admittance at
    that position is zero. Adding stored zeros leaves ``Ybus @ V`` unchanged.

    :param ybus: Retained network admittance in CSC format.
    :param bus_lookup: Full NABC to retained conductor lookup.
    :return: Numerically identical admittance with local device positions stored.
    """
    nbus: int = ybus.shape[0]
    original_bus: IntVec = np.empty(nbus, dtype=np.int32)
    for full in range(len(bus_lookup)):
        retained: int = bus_lookup[full]
        if retained >= 0:
            original_bus[retained] = full // 4
        else:
            pass

    indptr: IntVec = np.empty(nbus + 1, dtype=ybus.indptr.dtype)
    indices: IntVec = np.empty(ybus.nnz + 4 * nbus, dtype=ybus.indices.dtype)
    data: CxVec = np.empty(ybus.nnz + 4 * nbus, dtype=ybus.data.dtype)
    nnz: int = 0
    indptr[0] = 0
    for column in range(nbus):
        start: int = ybus.indptr[column]
        end: int = ybus.indptr[column + 1]
        old_rows: IntVec = ybus.indices[start:end]
        bus: int = original_bus[column]
        terminals: IntVec = bus_lookup[4 * bus:4 * bus + 4]
        rows: IntVec = np.union1d(old_rows, terminals[terminals >= 0])
        size: int = len(rows)
        indices[nnz:nnz + size] = rows
        data[nnz:nnz + size] = 0j
        data[nnz + np.searchsorted(rows, old_rows)] = ybus.data[start:end]
        nnz += size
        indptr[column + 1] = nnz
    return csc_matrix((data[:nnz], indices[:nnz], indptr), shape=ybus.shape)


def asynchronous_current_derivative_blocks(
        voltage: CxVec,
        bus_lookup: IntVec,
        generator_buses: IntVec,
        generator_indices: IntVec,
        connections: IntVec,
        r0: Vec,
        x0: Vec,
        rs: Vec,
        xs: Vec,
        xm: Vec,
        rr: Vec,
        xr: Vec,
        power: Vec,
        nominal_power: Vec,
        system_base: float) -> tuple[np.ndarray, np.ndarray]:
    """Differentiate asynchronous ABC currents, including their solved slip.

    The machine slip solves the same active-power equation as the evaluator.
    Implicit differentiation gives ``ds = -dF_voltage / dF_slip``; the current
    derivative then includes both ``Yabc @ dV`` and ``dYabc/ds @ V * ds``.
    Each returned block is indexed by original bus, injected terminal, and
    changed terminal, in NABC order.

    :param voltage: Retained conductor voltages.
    :param bus_lookup: Full NABC to retained conductor lookup.
    :param generator_buses: Original bus index of each generator.
    :param generator_indices: Active asynchronous generator indices.
    :param connections: Generator connection codes.
    :param r0: Zero-sequence resistance on system base.
    :param x0: Zero-sequence reactance on system base.
    :param rs: Stator resistance on machine base.
    :param xs: Stator reactance on machine base.
    :param xm: Magnetising reactance on machine base.
    :param rr: Rotor resistance on machine base.
    :param xr: Rotor reactance on machine base.
    :param power: Active-power setpoints.
    :param nominal_power: Machine ratings.
    :param system_base: System MVA base.
    :return: Local angle and magnitude injection derivatives in system pu.
    """
    nbus: int = len(bus_lookup) // 4
    d_va: np.ndarray = np.zeros((nbus, 4, 4), dtype=np.complex128)
    d_vm: np.ndarray = np.zeros((nbus, 4, 4), dtype=np.complex128)
    rotation: CxVec = np.exp(-2j * np.pi / 3 * np.arange(3))

    for gen in generator_indices:
        bus: int = generator_buses[gen]
        phases: IntVec = bus_lookup[4 * bus + np.array((1, 2, 3))]
        phase_voltage: CxVec = voltage[phases]
        u1: complex = phase_voltage @ rotation.conj() / 3.0
        slip: float = solve_slip(
            a=-0.05,
            b=-1e-6,
            tol=1e-14,
            max_iter=200,
            u=u1,
            Rs=rs[gen],
            Xs=xs[gen],
            Xm=xm[gen],
            Rr=rr[gen],
            Xr=xr[gen],
            P=power[gen],
            Sr=nominal_power[gen])
        if connections[gen] == ShuntConnectionType.GroundedStar.idx():
            y0: complex = system_base / (nominal_power[gen] * complex(r0[gen], x0[gen]))
        else:
            y0 = 0j

        z1: complex = asynchronous_impedance(
            slip=slip,
            Rs=rs[gen],
            Xs=xs[gen],
            Xm=xm[gen],
            Rr=rr[gen],
            Xr=xr[gen])
        z2: complex = asynchronous_impedance(
            slip=2.0 - slip,
            Rs=rs[gen],
            Xs=xs[gen],
            Xm=xm[gen],
            Rr=rr[gen],
            Xr=xr[gen])
        magnetising: complex = 1j * xm[gen]
        rotor1: complex = rr[gen] / slip + 1j * xr[gen]
        rotor2: complex = rr[gen] / (2.0 - slip) + 1j * xr[gen]
        dz1_ds: complex = (magnetising ** 2 / (magnetising + rotor1) ** 2
                           * (-rr[gen] / slip ** 2))
        dz2_ds: complex = (magnetising ** 2 / (magnetising + rotor2) ** 2
                           * (rr[gen] / (2.0 - slip) ** 2))
        dy1_ds: complex = -dz1_ds / z1 ** 2
        dy2_ds: complex = -dz2_ds / z2 ** 2
        y1: complex = 1.0 / z1
        admittance: np.ndarray = fortescue_012_to_abc(
            z0=y0,
            z1=y1,
            z2=1.0 / z2)
        admittance_slope: np.ndarray = fortescue_012_to_abc(
            z0=0j,
            z1=dy1_ds,
            z2=dy2_ds)
        active_slope: float = -abs(u1) ** 2 * dy1_ds.real

        for phase in range(3):
            change: CxVec = np.zeros(3, dtype=np.complex128)
            change[phase] = 1j * phase_voltage[phase]
            d_u1: complex = change @ rotation.conj() / 3.0
            d_active: float = -2.0 * np.real(np.conj(u1) * d_u1) * y1.real
            d_slip: float = -d_active / active_slope
            d_current: CxVec = -(admittance @ change
                                  + (admittance_slope @ phase_voltage) * d_slip) * nominal_power[gen] / system_base
            d_va[bus, 1:4, phase + 1] += d_current

            change[phase] = phase_voltage[phase] / abs(phase_voltage[phase])
            d_u1 = change @ rotation.conj() / 3.0
            d_active = -2.0 * np.real(np.conj(u1) * d_u1) * y1.real
            d_slip = -d_active / active_slope
            d_current = -(admittance @ change
                          + (admittance_slope @ phase_voltage) * d_slip) * nominal_power[gen] / system_base
            d_vm[bus, 1:4, phase + 1] += d_current

    return d_va, d_vm


@nb.njit
def append_positive_sequence_control_jacobian(
        Jx: Vec,
        Jp: IntVec,
        Ji: IntVec,
        voltage: CxVec,
        idx_dVa: IntVec,
        idx_dVm: IntVec,
        idx_dP: IntVec,
        lookup_p: IntVec,
        lookup_q: IntVec,
        lookup_angle: IntVec,
        lookup_magnitude: IntVec,
        phases: np.ndarray,
        rotation: CxVec,
        limited: BoolVec,
        source_dq: np.ndarray) -> CscTuple:
    """Append controlled-Q columns and U1 or limited-Q rows to a CSC Jacobian.

    :param Jx: Voltage-block CSC data.
    :param Jp: Voltage-block CSC column pointers.
    :param Ji: Voltage-block CSC row indices.
    :param voltage: Retained conductor voltages.
    :param idx_dVa: Angle variable conductors.
    :param idx_dVm: Magnitude variable conductors.
    :param idx_dP: Real current-residual conductors.
    :param lookup_p: Retained conductor to real residual row.
    :param lookup_q: Retained conductor to imaginary residual row.
    :param lookup_angle: Retained conductor to angle column.
    :param lookup_magnitude: Retained conductor to magnitude column.
    :param phases: Retained ABC phase indices for each controlled bus.
    :param rotation: Positive-sequence ABC rotation.
    :param limited: Whether each control uses a fixed-Q equation.
    :param source_dq: Current-injection derivatives by control and NABC terminal.
    :return: Complete real CSC Jacobian before common-mode row replacement.
    """
    n_angle: int = len(idx_dVa)
    n_voltage: int = n_angle + len(idx_dVm)
    n_controls: int = len(limited)
    q_columns: np.ndarray = np.zeros((n_voltage, n_controls))
    control_rows: np.ndarray = np.zeros((n_controls, n_voltage))
    unit: CxVec = voltage / np.abs(voltage)

    for control in range(n_controls):
        u1: complex = 0j
        for phase in range(3):
            u1 += voltage[phases[control, phase]] * np.conj(rotation[phase]) / 3.0

        for phase in range(3):
            conductor: int = phases[control, phase]
            q_change: complex = -source_dq[control, phase + 1] / unit[conductor]
            p_row: int = lookup_p[conductor]
            q_row: int = lookup_q[conductor]
            if p_row >= 0:
                q_columns[p_row, control] += q_change.real
            else:
                pass
            if q_row >= 0:
                q_columns[len(idx_dP) + q_row, control] += q_change.imag
            else:
                pass

            if not limited[control]:
                factor: complex = np.conj(rotation[phase]) / 3.0
                angle_column: int = lookup_angle[conductor]
                magnitude_column: int = lookup_magnitude[conductor]
                if angle_column >= 0:
                    d_u1: complex = 1j * voltage[conductor] * factor
                    control_rows[control, angle_column] = np.real(np.conj(u1) * d_u1) / abs(u1)
                else:
                    pass
                if magnitude_column >= 0:
                    d_u1 = unit[conductor] * factor
                    control_rows[control, n_angle + magnitude_column] = (
                        np.real(np.conj(u1) * d_u1) / abs(u1))
                else:
                    pass
            else:
                pass

    # Count before allocating so the completed matrix has only stored entries.
    nnz: int = len(Jx)
    for column in range(n_voltage):
        for control in range(n_controls):
            if control_rows[control, column] != 0.0:
                nnz += 1
            else:
                pass
    for control in range(n_controls):
        for row in range(n_voltage):
            if q_columns[row, control] != 0.0:
                nnz += 1
            else:
                pass
        if limited[control]:
            nnz += 1
        else:
            pass

    res_dim: int = n_voltage + n_controls
    _, _, res_indices, res_indptr, res_data = csc_empty(
        res_dim,
        res_dim,
        nnz,
        False)
    position: int = 0
    for column in range(n_voltage):
        res_indptr[column] = position
        for k in range(Jp[column], Jp[column + 1]):
            res_indices[position] = Ji[k]
            res_data[position] = Jx[k]
            position += 1
        for control in range(n_controls):
            change: float = control_rows[control, column]
            if change != 0.0:
                res_indices[position] = n_voltage + control
                res_data[position] = change
                position += 1
            else:
                pass
        res_indptr[column + 1] = position

    for control in range(n_controls):
        column = n_voltage + control
        res_indptr[column] = position
        for row in range(n_voltage):
            change = q_columns[row, control]
            if change != 0.0:
                res_indices[position] = row
                res_data[position] = change
                position += 1
            else:
                pass
        if limited[control]:
            res_indices[position] = n_voltage + control
            res_data[position] = 1.0
            position += 1
        else:
            pass
        res_indptr[column + 1] = position

    return res_dim, res_dim, res_indices, res_indptr, res_data


@nb.njit(cache=True)
def apply_common_mode_jacobian(
        Jx: Vec, Jp: IntVec, Ji: IntVec, nrows: int, ncols: int,
        voltage: CxVec, idx_dVa: IntVec, idx_dVm: IntVec,
        constraints_x: CxVec, constraints_p: IntVec, constraints_i: IntVec,
        real_rows: IntVec, imag_rows: IntVec) -> CscTuple:
    """Replace constrained KCL rows with exact linear complex-voltage derivatives.

    The cached constraint matrix contains mean U0, complex U1 and scaled
    physical common-mode balances. Sharing it with the residual preserves
    every row replacement, including partial phases and Schur-reduced networks.

    :param Jx: Analytic current/control CSC values after current projection.
    :param Jp: Analytic Jacobian CSC column pointers.
    :param Ji: Analytic Jacobian CSC row indices.
    :param nrows: Number of residual equations.
    :param ncols: Number of solver variables.
    :param voltage: Retained conductor voltages.
    :param idx_dVa: Conductors with angle variables.
    :param idx_dVm: Conductors with magnitude variables.
    :param constraints_x: Linear complex constraint CSC values.
    :param constraints_p: Constraint CSC column pointers.
    :param constraints_i: Constraint CSC row indices.
    :param real_rows: Real KCL row replaced by each complex constraint.
    :param imag_rows: Imaginary KCL row replaced by each complex constraint.
    :return: CSC Jacobian with the residual's exact voltage constraints.
    """
    replaced: BoolVec = np.zeros(nrows, dtype=np.bool_)
    replaced[real_rows] = True
    replaced[imag_rows] = True
    # Each stored complex voltage coefficient contributes at most four real
    # entries: real/imaginary parts in its angle and magnitude columns.
    _, _, res_indices, res_indptr, res_data = csc_empty(nrows, ncols, len(Jx) + 4 * len(constraints_x), False)
    position: int = 0
    n_angle: int = len(idx_dVa)
    n_voltage: int = n_angle + len(idx_dVm)
    for column in range(ncols):
        res_indptr[column] = position
        column_start: int = position
        for k in range(Jp[column], Jp[column + 1]):
            row: int = Ji[k]
            if not replaced[row]:
                res_indices[position] = row
                res_data[position] = Jx[k]
                position += 1
            else:
                pass
        if column < n_voltage:
            conductor: int = idx_dVa[column] if column < n_angle else idx_dVm[column - n_angle]
            direction: complex = (1j * voltage[conductor] if column < n_angle
                                  else voltage[conductor] / abs(voltage[conductor]))
            for k in range(constraints_p[conductor], constraints_p[conductor + 1]):
                constraint: int = constraints_i[k]
                change: complex = constraints_x[k] * direction
                if change.real != 0.0:
                    res_indices[position] = real_rows[constraint]
                    res_data[position] = change.real
                    position += 1
                else:
                    pass
                if change.imag != 0.0:
                    res_indices[position] = imag_rows[constraint]
                    res_data[position] = change.imag
                    position += 1
                else:
                    pass
        else:
            pass
        # Replacement rows may precede copied KCL rows. Keep canonical CSC
        # ordering so solver conversion need not sort a second matrix.
        if position - column_start > 1:
            order: IntVec = np.argsort(res_indices[column_start:position])
            column_indices: IntVec = res_indices[column_start:position].copy()
            column_values: Vec = res_data[column_start:position].copy()
            res_indices[column_start:position] = column_indices[order]
            res_data[column_start:position] = column_values[order]
        else:
            pass
        res_indptr[column + 1] = position
    return csc_resize((nrows, ncols, res_indices, res_indptr, res_data), position)


def create_J_Ibus_csc(
        Yx: CxVec,
        Yp: IntVec,
        Yi: IntVec,
        V: CxVec,
        idx_dtheta: IntVec,
        idx_dVm: IntVec,
        idx_dP: IntVec,
        idx_dQ: IntVec,
        lookup_p: IntVec,
        lookup_q: IntVec,
        lookup_angle: IntVec,
        lookup_magnitude: IntVec,
        Igen: CxVec,
        Ipower: CxVec,
        Icurrent: CxVec,
        bus_lookup: IntVec,
        load_bus_idx: IntVec,
        Sstar: CxVec,
        Sfloating: CxVec,
        Sdelta: CxVec,
        Istar: CxVec,
        Idelta: CxVec,
        Ifloating: CxVec,
        source_dVa: np.ndarray,
        source_dVm: np.ndarray,
        source_dq: np.ndarray,
        control_phases: np.ndarray,
        control_rotation: CxVec,
        control_limited: BoolVec,
        regular_generator_idx: IntVec,
        asynchronous_generator_idx: IntVec,
        generator_bus_idx: IntVec,
        generator_conn: IntVec,
        generator_p: Vec,
        generator_q: Vec,
        generator_control_mode: IntVec,
        generator_r0: Vec,
        generator_x0: Vec,
        generator_rs: Vec,
        generator_xs: Vec,
        generator_xm: Vec,
        generator_rr: Vec,
        generator_xr: Vec,
        generator_snom: Vec,
        system_base: float) -> CscTuple:
    """Assemble the complete analytic Jacobian from evaluated currents.

    The current arrays must be the same ones used by ``fx``. This function
    prepares injection derivatives, invokes the cache-friendly CSC packer,
    appends positive-sequence control equations, and applies common-mode row
    replacements. All indices refer to retained conductors except the NABC
    bus lookup and original generator/load bus indices.

    :param Yx: Ybus CSC data.
    :param Yp: Ybus CSC column pointers.
    :param Yi: Ybus CSC row indices.
    :param V: Retained conductor voltages.
    :param idx_dtheta: Angle variable conductors.
    :param idx_dVm: Magnitude variable conductors.
    :param idx_dP: Real current-residual conductors.
    :param idx_dQ: Imaginary current-residual conductors.
    :param lookup_p: Cached retained conductor to real residual row lookup.
    :param lookup_q: Cached retained conductor to imaginary residual row lookup.
    :param lookup_angle: Cached retained conductor to angle column lookup.
    :param lookup_magnitude: Cached retained conductor to magnitude column lookup.
    :param Igen: Evaluated generator current injections before system-base scaling.
    :param Ipower: Evaluated power-load current injections before scaling.
    :param Icurrent: Evaluated current-load injections before scaling.
    :param bus_lookup: Original NABC slot to retained conductor lookup.
    :param load_bus_idx: Original bus index of each load.
    :param Sstar: Star load powers.
    :param Sfloating: Floating-star load powers.
    :param Sdelta: Delta load powers.
    :param Istar: Star load current parameters.
    :param Idelta: Delta load current parameters.
    :param Ifloating: Floating-star load current parameters.
    :param source_dVa: Positive-sequence source angle derivatives by local terminal.
    :param source_dVm: Positive-sequence source magnitude derivatives by local terminal.
    :param source_dq: Positive-sequence source reactive-control derivatives.
    :param control_phases: Retained ABC terminal indices of each controlled bus.
    :param control_rotation: Positive-sequence ABC rotation.
    :param control_limited: Fixed-Q equation flags for controlled buses.
    :param regular_generator_idx: Cached ordinary generator indices.
    :param asynchronous_generator_idx: Cached asynchronous generator indices.
    :param generator_bus_idx: Original bus index of each generator.
    :param generator_conn: Generator connection codes.
    :param generator_p: Generator active-power settings.
    :param generator_q: Generator reactive-power settings.
    :param generator_control_mode: Generator control-mode codes.
    :param generator_r0: Zero-sequence machine resistances.
    :param generator_x0: Zero-sequence machine reactances.
    :param generator_rs: Machine stator resistances.
    :param generator_xs: Machine stator reactances.
    :param generator_xm: Machine magnetising reactances.
    :param generator_rr: Machine rotor resistances.
    :param generator_xr: Machine rotor reactances.
    :param generator_snom: Machine nominal MVA ratings.
    :param system_base: System MVA base.
    :return: Complete real Jacobian in CSC format.
    """
    scale: float = 3.0 / system_base
    Iinj: CxVec = scale * (Igen + Ipower + Icurrent)

    Ifixed: CxVec = scale * compute_generators(
        bus_idx=generator_bus_idx[regular_generator_idx],
        bus_lookup=bus_lookup,
        V=V,
        P=generator_p[regular_generator_idx],
        Q=generator_q[regular_generator_idx],
        control_mode_int=generator_control_mode[regular_generator_idx]
    )

    asynchronous_dVa, asynchronous_dVm = asynchronous_current_derivative_blocks(
        voltage=V,
        bus_lookup=bus_lookup,
        generator_buses=generator_bus_idx,
        generator_indices=asynchronous_generator_idx,
        connections=generator_conn,
        r0=generator_r0,
        x0=generator_x0,
        rs=generator_rs,
        xs=generator_xs,
        xm=generator_xm,
        rr=generator_rr,
        xr=generator_xr,
        power=generator_p,
        nominal_power=generator_snom,
        system_base=system_base
    )
    source_dVa += asynchronous_dVa
    source_dVm += asynchronous_dVm

    Jvoltage: CscTuple = pack_J_Ibus_csc(
        Yx=Yx,
        Yp=Yp,
        Yi=Yi,
        V=V,
        idx_dtheta=idx_dtheta,
        idx_dVm=idx_dVm,
        idx_dP=idx_dP,
        idx_dQ=idx_dQ,
        lookup_dP=lookup_p,
        lookup_dQ=lookup_q,
        Iinj=Iinj,
        Ifixed=Ifixed,
        bus_lookup=bus_lookup,
        load_bus_idx=load_bus_idx,
        Sstar=Sstar,
        Sfloating=Sfloating,
        Sdelta=Sdelta,
        Istar=Istar,
        Idelta=Idelta,
        Ifloating=Ifloating,
        source_dVa=source_dVa,
        source_dVm=source_dVm,
        scale=scale
    )

    if len(control_limited) > 0:
        Jcomplete: CscTuple = append_positive_sequence_control_jacobian(
            Jx=Jvoltage[4],
            Jp=Jvoltage[3],
            Ji=Jvoltage[2],
            voltage=V,
            idx_dVa=idx_dtheta,
            idx_dVm=idx_dVm,
            idx_dP=idx_dP,
            lookup_p=lookup_p,
            lookup_q=lookup_q,
            lookup_angle=lookup_angle,
            lookup_magnitude=lookup_magnitude,
            phases=control_phases,
            rotation=control_rotation,
            limited=control_limited,
            source_dq=source_dq
        )
    else:
        Jcomplete = Jvoltage

    return Jcomplete


class PfFullAcDc3Ph(PfFormulationTemplate):
    __slots__ = (
        "Ybus",
        "Yf",
        "Yt",
        "Yshunt_bus",
        "mask",
        "bus_lookup",
        "branch_lookup",
        "Ybus_full",
        "Yf_full",
        "Yt_full",
        "Yshunt_bus_full",
        "bus_lookup_full",
        "retained",
        "voltage_lift",
        "passive_admittance",
        "Un_floating_current",
        "Un_floating_power",
        "logger",
        "nc",
        "S0",
        "Qmin",
        "Qmax",
        "vd",
        "pq",
        "pv",
        "pqv",
        "p",
        "no_slack",
        "idx_dVa",
        "idx_dVm",
        "idx_dP",
        "idx_dQ",
        "lookup_p",
        "lookup_q",
        "lookup_angle",
        "lookup_magnitude",
        "regular_generator_idx",
        "asynchronous_generator_idx",
        "positive_sequence",
        "common_mode",
        "power_bus_idx",
        "power_star",
        "power_delta",
        "power_floating",
        "current_star",
        "current_delta",
        "current_floating",
        "converter_ac_buses",
        "converter_ac_power",
        "exp_bus_idx",
        "exp_star",
        "exp_delta",
        "exp_alpha",
        "exp_beta",
        "facts",
    )

    def __init__(self,
                 V0: CxVec,
                 S0: CxVec,
                 Qmin: Vec,
                 Qmax: Vec,
                 nc: NumericalCircuit,
                 options: PowerFlowOptions,
                 logger: Logger,
                 additional_Sbus: CxVec | None = None,
                 converter_buses: IntVec | None = None) -> None:
        """
        Starting point for the coupled AC/DC three-phase formulation.

        Active converters are rejected until their equations are implemented.
        :param V0: Array of nodal initial solution (3N)
        :param S0: Array of power injections (3N)
        :param Qmin: Array of bus reactive power upper limit (N, not 3N)
        :param Qmax: Array of bus reactive power lower limit (N, not 3N)
        :param nc: NumericalCircuit
        :param options: PowerFlowOptions
        :param additional_Sbus: Additional balanced bus injections in system per unit.
        :param converter_buses: Local AC buses that must remain explicit for converter equations.
        """
        if np.any(nc.converter_data.active):
            raise NotImplementedError("Three-phase AC/DC converter equations are not implemented yet")
        else:
            pass

        self.converter_ac_buses: IntVec = np.empty(0, dtype=int)
        self.converter_ac_power: CxVec = np.empty(0, dtype=complex)

        facts_buses: list[IntVec] = list()
        sh_active: BoolVec = nc.shunt_data.active.astype(bool)
        sh_facts: BoolVec = sh_active & (
            nc.shunt_data.is_statcom | nc.shunt_data.is_svc | nc.shunt_data.is_synchronous_compensator)
        if np.any(sh_facts):
            facts_buses.append(nc.shunt_data.bus_idx[sh_facts])
        else:
            pass
        br_active: BoolVec = nc.passive_branch_data.active != 0
        br_facts: BoolVec = br_active & (
            nc.active_branch_data.is_upfc | nc.active_branch_data.is_tcsc
            | nc.active_branch_data.is_sssc | nc.active_branch_data.is_ipfc)
        if np.any(br_facts):
            facts_buses.append(nc.passive_branch_data.F[br_facts])
            facts_buses.append(nc.passive_branch_data.T[br_facts])
        else:
            pass
        if converter_buses is not None:
            facts_buses.append(converter_buses)
        else:
            pass
        protected_buses: IntVec | None = (np.unique(np.concatenate(facts_buses))
                                          if len(facts_buses) > 0 else None)

        self.Ybus, self.Yf, self.Yt, self.Yshunt_bus, self.mask, self.bus_lookup, self.branch_lookup = compute_ybus(
            nc, protected_buses)
        # Post-processing uses the original conductor layout after passive neutrals are reconstructed.
        self.Ybus_full: csc_matrix = self.Ybus
        self.Yf_full: csc_matrix = self.Yf
        self.Yt_full: csc_matrix = self.Yt
        self.Yshunt_bus_full: CxMat = self.Yshunt_bus
        self.bus_lookup_full: IntVec = self.bus_lookup

        if converter_buses is not None and (np.any(converter_buses < 0) or np.any(converter_buses >= nc.nbus)):
            raise ValueError("Invalid converter bus index")
        else:
            pass
        self.retained, self.voltage_lift = passive_neutral_reduction(nc, self.Ybus, self.mask, protected_buses)
        eliminated: IntVec = np.setdiff1d(np.arange(self.Ybus.shape[0]), self.retained)
        self.passive_admittance: csc_matrix = self.Ybus[eliminated, :]

        if self.voltage_lift is not None:
            # Schur complement of passive N equations, using the existing solver unchanged.
            self.Ybus = (self.Ybus[self.retained, :] @ self.voltage_lift).tocsc()
            self.Yf = (self.Yf @ self.voltage_lift).tocsc()
            self.Yt = (self.Yt @ self.voltage_lift).tocsc()
            self.Yshunt_bus = self.Yshunt_bus[np.ix_(self.retained, self.retained)]
            retained_full: IntVec = np.flatnonzero(self.mask)[self.retained]
            self.mask = np.zeros_like(self.mask)
            self.mask[retained_full] = True
            self.bus_lookup = lookup_from_mask(self.mask)
            self.voltage_lift = self.voltage_lift.tocsr()
            V0new = V0[self.mask]
        else:
            V0new = V0[self.mask]

        # The same CSC traversal must contain every local device coupling.
        self.Ybus = include_local_couplings_in_ybus_pattern(self.Ybus, self.bus_lookup)

        self.Un_floating_current = np.zeros(len(V0new), dtype=complex)
        self.Un_floating_power = np.zeros(len(V0new), dtype=complex)

        PfFormulationTemplate.__init__(self, V0=V0new.astype(complex), options=options)
        self.logger = logger
        self.nc = nc
        self.power_bus_idx: IntVec = nc.load_data.bus_idx
        self.power_star: CxVec = nc.load_data.S3_star.copy()
        self.power_delta: CxVec = nc.load_data.S3_delta.copy()
        self.power_floating: CxVec = nc.load_data.S3_floatingstar.copy()
        exp_ac_mask: BoolVec = (~nc.bus_data.is_dc[nc.load_data.bus_idx[nc.load_data.exp_load_idx]])
        exp_idx: IntVec = nc.load_data.exp_load_idx[exp_ac_mask]
        if len(exp_idx) > 0:
            if np.any(self.power_floating.reshape(-1, 4)[exp_idx] != 0.0):
                raise ValueError("Floating-star exponential loads are not yet supported in 3-phase power flow")
            else:
                pass
            self.power_star.reshape(-1, 4)[exp_idx, :] = 0.0
            self.power_delta.reshape(-1, 4)[exp_idx, :] = 0.0
            self.power_floating.reshape(-1, 4)[exp_idx, :] = 0.0
            self.exp_bus_idx: IntVec = nc.load_data.bus_idx[exp_idx]
            self.exp_star: CxVec = nc.load_data.S3_star.reshape(-1, 4)[exp_idx].ravel()
            self.exp_delta: CxVec = nc.load_data.S3_delta.reshape(-1, 4)[exp_idx].ravel()
            self.exp_alpha: Vec = nc.load_data.alpha[exp_idx]
            self.exp_beta: Vec = nc.load_data.beta[exp_idx]
        else:
            self.exp_bus_idx = np.empty(0, dtype=int)
            self.exp_star = np.empty(0, dtype=complex)
            self.exp_delta = np.empty(0, dtype=complex)
            self.exp_alpha = np.empty(0, dtype=float)
            self.exp_beta = np.empty(0, dtype=float)
        self.current_star: CxVec = nc.load_data.I3_star
        self.current_delta: CxVec = nc.load_data.I3_delta
        self.current_floating: CxVec = nc.load_data.I3_floatingstar
        if additional_Sbus is not None:
            if additional_Sbus.shape != (nc.nbus,):
                raise ValueError("Additional three-phase bus power has an invalid shape")
            else:
                pass
            buses: IntVec = np.flatnonzero(additional_Sbus)
            if len(buses) > 0:
                phase_power: CxVec = np.zeros(4 * len(buses), dtype=complex)
                phase_power.reshape(-1, 4)[:, 1:] = (-additional_Sbus[buses] * nc.Sbase / 3.0)[:, None]
                empty: CxVec = np.zeros(4 * len(buses), dtype=complex)
                self.power_bus_idx = np.concatenate((self.power_bus_idx, buses))
                self.power_star = np.concatenate((self.power_star, phase_power))
                self.power_delta = np.concatenate((self.power_delta, empty))
                self.power_floating = np.concatenate((self.power_floating, empty))
                self.current_star = np.concatenate((self.current_star, empty))
                self.current_delta = np.concatenate((self.current_delta, empty))
                self.current_floating = np.concatenate((self.current_floating, empty))
            else:
                pass
        else:
            pass
        self.S0: CxVec = S0[self.mask].copy()
        self.positive_sequence: PositiveSequenceControl = PositiveSequenceControl(nc, self.bus_lookup)
        self.facts: Facts3Ph = Facts3Ph(nc, self.bus_lookup, self.positive_sequence.bus_idx, logger)
        regular: IntVec = self.positive_sequence.regular_idx
        asynchronous: BoolVec = nc.generator_data.tpe_int[regular] == GeneratorType.Asynchronous.idx()
        self.regular_generator_idx: IntVec = regular[~asynchronous]
        self.asynchronous_generator_idx: IntVec = regular[asynchronous]

        self.Qmin = expand3ph(Qmin)[self.mask] * 100e6
        self.Qmax = expand3ph(Qmax)[self.mask] * 100e6

        # U1 regulation retains all phase balance equations; its extra Q unknown
        # and voltage constraint replace the three fixed phase magnitudes.
        bus_types: IntVec = self.nc.bus_data.bus_types.copy()
        bus_types[self.positive_sequence.bus_idx] = BusMode.PQ_tpe.value
        vd, pq, pv, pqv, p, no_slack = compile_types(
            Pbus=S0.real,
            types=bus_types
        )

        self.vd = expand_slice_indices_3ph(vd, self.bus_lookup)
        self.pq = expand_slice_indices_3ph(pq, self.bus_lookup)
        # A physical synchronous slack prescribes complex U1, retaining ABC unknowns.
        self.pq = np.r_[self.pq, self.positive_sequence.slack_phases.ravel()]
        self.pv = expand_slice_indices_3ph(pv, self.bus_lookup)
        self.pqv = expand_slice_indices_3ph(pqv, self.bus_lookup)
        self.p = expand_slice_indices_3ph(p, self.bus_lookup)
        self.no_slack = expand_slice_indices_3ph(no_slack, self.bus_lookup)

        self.idx_dVa = np.r_[self.pv, self.pq, self.pqv, self.p]
        self.idx_dVm = np.r_[self.pq, self.p]
        self.idx_dP = self.idx_dVa
        self.idx_dQ = np.r_[self.pq, self.pqv]
        nbus: int = len(self.V)
        self.lookup_p: IntVec = make_lookup(size=nbus, indices=self.idx_dP)
        self.lookup_q: IntVec = make_lookup(size=nbus, indices=self.idx_dQ)
        self.lookup_angle: IntVec = make_lookup(size=nbus, indices=self.idx_dVa)
        self.lookup_magnitude: IntVec = make_lookup(size=nbus, indices=self.idx_dVm)

        # ybus: csc_matrix = admittances[0]
        # yf: csc_matrix = admittances[1]
        # yt: csc_matrix = admittances[2]
        # mask: BoolVec = admittances[4]
        # full_lookup: IntVec = admittances[5]

        # self.Ybus, self.Yf, self.Yt, self.Yshunt_bus, self.mask, self.bus_lookup, self.branch_lookup = compute_ybus(nc)

        self.common_mode: CommonModeControl = CommonModeControl(
            nc=nc,
            ybus=self.Ybus_full,
            yf=self.Yf_full,
            yt=self.Yt_full,
            mask=self.bus_lookup_full >= 0,
            full_lookup=self.bus_lookup_full,
            lookup=self.bus_lookup,
            idx_p=self.idx_dP,
            idx_q=self.idx_dQ,
            positive=self.positive_sequence,
            reduced_ybus=self.Ybus
        )
        # Passive islands can be fully reconstructed without a Newton step.
        if self.size() == 0:
            self.Scalc = compute_power(self.Ybus, self.V)
            self._error = self.passive_current_error(self.V)
            self._converged = self._error < self.options.tolerance
        else:
            pass

    def x2var(self, x: Vec) -> None:
        """
        Convert X to decision variables
        :param x: solution vector
        """
        a = len(self.idx_dVa)
        b = a + len(self.idx_dVm)
        c = b + len(self.positive_sequence.q)

        # update the vectors
        self.Va[self.idx_dVa] = x[0:a]
        self.Vm[self.idx_dVm] = x[a:b]
        self.positive_sequence.q[:] = x[b:c]
        self.facts.x2var(x[c:])

    def var2x(self) -> Vec:
        """
        Convert the internal decision variables into the vector
        :return: Vector
        """
        return np.r_[
            self.Va[self.idx_dVa],
            self.Vm[self.idx_dVm],
            self.positive_sequence.q,
            self.facts.var2x()
        ]

    def update_bus_types(self, pq: IntVec, pv: IntVec, pqv: IntVec, p: IntVec) -> None:
        """

        :param pq:
        :param pv:
        :param pqv:
        :param p:
        :return:
        """
        self.pq = pq
        self.pv = pv
        self.pqv = pqv
        self.p = p

        self.idx_dVa = np.r_[self.pv, self.pq, self.pqv, self.p]
        self.idx_dVm = np.r_[self.pq, self.p]
        self.idx_dP = self.idx_dVa
        self.idx_dQ = np.r_[self.pq, self.pqv]
        nbus: int = len(self.V)
        self.lookup_p = make_lookup(size=nbus, indices=self.idx_dP)
        self.lookup_q = make_lookup(size=nbus, indices=self.idx_dQ)
        self.lookup_angle = make_lookup(size=nbus, indices=self.idx_dVa)
        self.lookup_magnitude = make_lookup(size=nbus, indices=self.idx_dVm)

        self.common_mode: CommonModeControl = CommonModeControl(
            nc=self.nc,
            ybus=self.Ybus_full,
            yf=self.Yf_full,
            yt=self.Yt_full,
            mask=self.bus_lookup_full >= 0,
            full_lookup=self.bus_lookup_full,
            lookup=self.bus_lookup,
            idx_p=self.idx_dP,
            idx_q=self.idx_dQ,
            positive=self.positive_sequence,
            reduced_ybus=self.Ybus
        )

    def size(self) -> int:
        """
        Size of the jacobian matrix
        :return:
        """
        return len(self.idx_dVa) + len(self.idx_dVm) + len(self.positive_sequence.q) + self.facts.size()

    def set_converter_injections(self, ac_buses: IntVec, power_injection: CxVec) -> None:
        """Set phase-balanced converter injections for this AC subnetwork.

        The coupled formulation supplies total AC-side power injections in
        system per unit, opposite to the converter terminal-power convention.
        Mapping is local to this AC numerical circuit.

        :param ac_buses: Local AC bus index for each connected converter.
        :param power_injection: Complex power injected by each converter in system pu.
        :return: None.
        :raises ValueError: If indices, phases, or injection values are invalid.
        """
        if ac_buses.ndim != 1 or power_injection.shape != ac_buses.shape:
            raise ValueError("Converter buses and power must have matching vector shapes")
        else:
            pass
        if np.any(ac_buses < 0) or np.any(ac_buses >= self.nc.nbus) or np.any(~np.isfinite(power_injection)):
            raise ValueError("Invalid converter AC bus or power")
        else:
            pass
        phases: np.ndarray = self.bus_lookup[4 * ac_buses[:, None] + np.arange(1, 4)]
        if np.any(phases < 0):
            raise ValueError("Converter AC terminal requires three retained phases")
        else:
            pass
        self.converter_ac_buses = ac_buses.copy()
        self.converter_ac_power = power_injection.copy()

    def add_converter_voltage_derivatives(self, voltage: CxVec, d_va: np.ndarray, d_vm: np.ndarray) -> None:
        """Add vectorized converter injection derivatives to local bus blocks.

        :param voltage: Retained conductor voltages in per unit.
        :param d_va: Local injection angle derivatives, modified in place.
        :param d_vm: Local injection magnitude derivatives, modified in place.
        :return: None.
        """
        if len(self.converter_ac_buses) > 0:
            phases: np.ndarray = self.bus_lookup[4 * self.converter_ac_buses[:, None] + np.arange(1, 4)]
            phase_voltage: np.ndarray = voltage[phases]
            rotation: CxVec = np.exp(-2j * np.pi / 3.0 * np.arange(3))
            voltage_positive: CxVec = phase_voltage @ rotation.conj() / 3.0
            if np.any(np.abs(voltage_positive) == 0.0) or np.any(np.abs(phase_voltage) == 0.0):
                raise ValueError("Converter AC phase and positive-sequence voltages must be nonzero")
            else:
                pass
            base: np.ndarray = (-np.conj(self.converter_ac_power / voltage_positive ** 2)[:, None, None]
                                * rotation[None, :, None] * rotation[None, None, :] / 3.0)
            angle: np.ndarray = base * np.conj(1j * phase_voltage)[:, None, :]
            magnitude: np.ndarray = base * np.conj(phase_voltage / np.abs(phase_voltage))[:, None, :]
            rows: np.ndarray = np.arange(1, 4)[None, :, None]
            columns: np.ndarray = np.arange(1, 4)[None, None, :]
            np.add.at(d_va, (self.converter_ac_buses[:, None, None], rows, columns), angle)
            np.add.at(d_vm, (self.converter_ac_buses[:, None, None], rows, columns), magnitude)
        else:
            pass

    def converter_power_jacobian(self, voltage: CxVec) -> csc_matrix:
        """Differentiate AC residual rows with respect to converter P and Q.

        Columns are all active-power injections followed by all reactive-power
        injections in converter order. Apply the same ideal-source projections
        and voltage-reference row replacements as the main AC residual.

        :param voltage: Retained phase voltages in per unit.
        :return: Sparse CSC AC-residual derivative with respect to converter power.
        :raises ValueError: If a converter terminal voltage is invalid.
        """
        n: int = len(self.converter_ac_buses)
        n_conductors: int = len(voltage)
        phases: np.ndarray = self.bus_lookup[4 * self.converter_ac_buses[:, None] + np.arange(1, 4)]
        phase_voltage: np.ndarray = voltage[phases]
        rotation: CxVec = np.exp(-2j * np.pi / 3.0 * np.arange(3))
        voltage_positive: CxVec = phase_voltage @ rotation.conj() / 3.0
        if np.any(~np.isfinite(phase_voltage)) or np.any(np.abs(phase_voltage) == 0.0) or np.any(np.abs(voltage_positive) == 0.0):
            raise ValueError("Converter AC phase and positive-sequence voltages must be nonzero and finite")
        else:
            pass
        unit: CxVec = voltage / np.abs(voltage)
        d_p: np.ndarray = -np.conj(1.0 / voltage_positive)[:, None] * rotation[None, :] / unit[phases]
        d_q: np.ndarray = -1j * d_p
        columns: IntVec = np.repeat(np.arange(n), 3)
        raw: csc_matrix = csc_matrix((np.concatenate((d_p.ravel(), d_q.ravel())),
                                      (np.tile(phases.ravel(), 2), np.concatenate((columns, columns + n)))),
                                     shape=(n_conductors, 2 * n))
        groups: np.ndarray = self.common_mode.source_phases
        weights: np.ndarray = self.common_mode.source_weights
        if len(groups) > 0:
            local_unit: np.ndarray = unit[groups]
            projector: np.ndarray = (weights[:, :, None] * weights[:, None, :].conj()
                                     * local_unit[:, None, :] / local_unit[:, :, None] / 3.0)
            row: np.ndarray = np.broadcast_to(groups[:, :, None], projector.shape)
            column: np.ndarray = np.broadcast_to(groups[:, None, :], projector.shape)
            projection: csc_matrix = csc_matrix((projector.ravel(), (row.ravel(), column.ravel())),
                                                 shape=(n_conductors, n_conductors))
            raw = raw - projection @ raw
        else:
            pass
        result: csc_matrix = vstack((raw[self.idx_dP, :].real, raw[self.idx_dQ, :].imag,
                                     csc_matrix((len(self.positive_sequence.q) + self.facts.size(), 2 * n))),
                                    format='csc')
        keep: Vec = np.ones(result.shape[0])
        keep[self.common_mode.constraint_real_rows] = 0.0
        keep[self.common_mode.constraint_imag_rows] = 0.0
        return (diags(keep, format='csc') @ result).tocsc()

    def generator_currents(self, voltage: CxVec, q: Vec) -> CxVec:
        """Combine legacy injections and U1 sources with their passive sequence responses.

        :param voltage: Retained phase voltages in pu.
        :param q: U1 regulator reactive powers in system pu.
        :return: Generator currents in MW / pu voltage.
        """
        currents: CxVec = compute_generators(
            bus_idx=self.nc.generator_data.bus_idx[self.regular_generator_idx],
            bus_lookup=self.bus_lookup,
            V=voltage,
            P=self.nc.generator_data.p[self.regular_generator_idx],
            Q=self.nc.generator_data.q[self.regular_generator_idx],
            control_mode_int=self.nc.generator_data.control_mode_int[self.regular_generator_idx]
        )
        # Asynchronous machines replace the fixed PQ injection, including on a
        # bus shared with a voltage regulator. Their reactive power is not a setpoint.
        gen: int
        for gen in self.asynchronous_generator_idx:
            phases: IntVec = self.bus_lookup[4 * self.nc.generator_data.bus_idx[gen] + np.array((1, 2, 3))]
            if np.any(phases < 0):
                raise ValueError('Asynchronous generator requires all three phases: '
                                 + str(self.nc.generator_data.names[gen]))
            else:
                pass
            y0: complex = 0j
            connection: int = self.nc.generator_data.conn[gen]
            if connection == ShuntConnectionType.GroundedStar.idx():
                z0: complex = complex(self.nc.generator_data.r0[gen], self.nc.generator_data.x0[gen])
                if not np.isfinite(z0) or abs(z0) < 1e-12:
                    raise ValueError('Asynchronous generator Z0 must be finite and nonzero for Yg: '
                                     + str(self.nc.generator_data.names[gen]) + '. Check R0/X0 and grounding data.')
                else:
                    # R0/X0 use the system base; the equivalent uses the machine base.
                    y0 = self.nc.Sbase / (self.nc.generator_data.snom[gen] * z0)
            elif connection in (ShuntConnectionType.Delta.idx(), ShuntConnectionType.FloatingStar.idx()):
                pass
            else:
                raise ValueError('Asynchronous generator with an explicit neutral is not supported in ABC: '
                                 + str(self.nc.generator_data.names[gen]))
            try:
                currents[phases] += asynchronous_gen_currents(
                    voltage=voltage[phases], Rs=self.nc.generator_data.Rs[gen],
                    Xs=self.nc.generator_data.Xs[gen], Xm=self.nc.generator_data.Xm[gen],
                    Rr=self.nc.generator_data.Rr[gen], Xr=self.nc.generator_data.Xr[gen],
                    P=self.nc.generator_data.p[gen], Sr=self.nc.generator_data.snom[gen], y0=y0)
            except ValueError as error:
                raise ValueError(str(self.nc.generator_data.names[gen]) + ': ' + str(error)) from error
        self.positive_sequence.add_currents(currents, voltage, q)
        if len(self.converter_ac_buses) > 0:
            converter_currents: CxVec = np.zeros_like(currents)
            add_converter_phase_currents(converter_currents, self.bus_lookup, self.converter_ac_buses,
                                         voltage, self.converter_ac_power)
            currents += converter_currents * (self.nc.Sbase / 3.0)
        else:
            pass
        return currents

    def compute_f(self, x: Vec) -> Vec:
        """
        Compute the function residual
        :param x: Solution vector
        :return: f
        """

        a = len(self.idx_dVa)
        b = a + len(self.idx_dVm)
        c = b + len(self.positive_sequence.q)

        # copy the sliceable vectors
        Va = self.Va.copy()
        Vm = self.Vm.copy()

        # update the vectors
        Va[self.idx_dVa] = x[0:a]
        Vm[self.idx_dVm] = x[a:b]

        V = polar_to_rect(Vm, Va)

        # compute the function residual
        # Assumes the internal vars were updated already with self.x2var()

        Igen = self.generator_currents(V, x[b:c]) + self.facts.currents(V, x[c:]) * (self.nc.Sbase / 3.0)

        (Ipower,
         Y_power_linear,
         floating_power) = compute_power_loads(
            bus_idx=self.power_bus_idx,
            bus_lookup=self.bus_lookup,
            V=V,
            Sstar=self.power_star,
            Sfloating=self.power_floating,
            Sdelta=self.power_delta
        )
        if len(self.exp_bus_idx) > 0:
            Ipower = Ipower + compute_exponential_loads(
                bus_idx=self.exp_bus_idx,
                bus_lookup=self.bus_lookup,
                V=V,
                Sstar=self.exp_star,
                Sdelta=self.exp_delta,
                alpha=self.exp_alpha,
                beta=self.exp_beta,
            )
        else:
            pass

        (Icurrent,
         Y_current_linear,
         floating_current) = compute_current_loads(
            bus_idx=self.power_bus_idx,
            bus_lookup=self.bus_lookup,
            V=V,
            Istar=self.current_star,
            Idelta=self.current_delta,
            Ifloating=self.current_floating
        )

        Ibus = (Igen + Ipower + Icurrent) / (self.nc.Sbase / 3) / (V / np.abs(V))
        Icalc = compute_current(self.Ybus, V) / (V / np.abs(V))

        dI = (Icalc - Ibus)  # compute the mismatch
        self.common_mode.remove_ideal_current(V, dI)
        _f = np.r_[
            dI[self.idx_dP].real,
            dI[self.idx_dQ].imag,
            self.positive_sequence.residual(V, x[b:c]),
            self.facts.residual(V, x[c:])
        ]

        self.common_mode.apply(V, _f)
        return _f

    def check_error(self, x: Vec) -> Tuple[float, Vec]:
        """
        Check error of the solution without affecting the problem
        :param x: Solution vector
        :return: error
        """
        a = len(self.idx_dVa)
        b = a + len(self.idx_dVm)
        c = b + len(self.positive_sequence.q)

        # update the vectors
        Va = self.Va.copy()
        Vm = self.Vm.copy()
        Va[self.idx_dVa] = x[0:a]
        Vm[self.idx_dVm] = x[a:b]

        # compute the complex voltage
        V = polar_to_rect(Vm, Va)

        # compute the function residual
        # Assumes the internal vars were updated already with self.x2var()

        Igen = self.generator_currents(V, x[b:c]) + self.facts.currents(V, x[c:]) * (self.nc.Sbase / 3.0)

        (Ipower,
         Y_power_linear,
         floating_power) = compute_power_loads(bus_idx=self.power_bus_idx,
                                                       bus_lookup=self.bus_lookup,
                                                       V=V,
                                                       Sstar=self.power_star,
                                                       Sfloating=self.power_floating,
                                                       Sdelta=self.power_delta)
        if len(self.exp_bus_idx) > 0:
            Ipower = Ipower + compute_exponential_loads(
                bus_idx=self.exp_bus_idx,
                bus_lookup=self.bus_lookup,
                V=V,
                Sstar=self.exp_star,
                Sdelta=self.exp_delta,
                alpha=self.exp_alpha,
                beta=self.exp_beta,
            )
        else:
            pass

        (Icurrent,
         Y_current_linear,
         floating_current) = compute_current_loads(bus_idx=self.power_bus_idx,
                                                           bus_lookup=self.bus_lookup,
                                                           V=V,
                                                           Istar=self.current_star,
                                                           Idelta=self.current_delta,
                                                           Ifloating=self.current_floating)

        Ibus = (Igen + Ipower + Icurrent) / (self.nc.Sbase / 3) / (V / np.abs(V))
        Icalc = compute_current(self.Ybus, V) / (V / np.abs(V))

        # print('\nIbus =', abs(Ibus))
        # print('Icalc =', abs(Icalc))

        dI = (Icalc - Ibus)  # compute the mismatch
        self.common_mode.remove_ideal_current(V, dI)
        _f = np.r_[
            dI[self.idx_dP].real,
            dI[self.idx_dQ].imag,
            self.positive_sequence.residual(V, x[b:c]),
            self.facts.residual(V, x[c:])
        ]

        # compute the error
        original_error: float = compute_fx_error(_f)
        self.common_mode.apply(V, _f)
        return max(original_error, compute_fx_error(_f), self.passive_current_error(V)), x

    def reconstruct_voltage(self, voltage: CxVec) -> CxVec:
        """Recover passive voltages with compensated sums of the existing lift coefficients.

        :param voltage: Retained solver voltages in pu.
        :return: Full voltages, including the original passive conductors.
        """
        if self.voltage_lift is None:
            return voltage
        full: CxVec = np.empty(self.voltage_lift.shape[0], dtype=complex)
        for row in range(len(full)):
            start, end = self.voltage_lift.indptr[row:row + 2]
            terms: CxVec = self.voltage_lift.data[start:end] * voltage[self.voltage_lift.indices[start:end]]
            full[row] = (complex(fsum(terms.real), fsum(terms.imag)) if np.all(np.isfinite(terms))
                         else np.sum(terms))
        return full

    def passive_current_error(self, voltage: CxVec) -> float:
        """Check original eliminated KCL after voltage reconstruction, including roundoff.

        :param voltage: Retained solver voltages in pu.
        :return: Largest eliminated current residual in pu.
        """
        if self.voltage_lift is None:
            return 0.0
        return float(np.max(np.abs(self.passive_admittance @ self.reconstruct_voltage(voltage))))

    def update(self, x: Vec, update_controls: bool = False) -> Tuple[float, bool, Vec, Vec]:
        """
        Update step
        :param x: Solution vector
        :param update_controls:
        :return: error, converged?, x
        """
        # set the problem state
        self.x2var(x)

        # compute the complex voltage
        self.V = polar_to_rect(self.Vm, self.Va)

        # compute the function residual
        # Assumes the internal vars were updated already with self.x2var()

        Igen = self.generator_currents(self.V, self.positive_sequence.q) + self.facts.currents(self.V) * (self.nc.Sbase / 3.0)

        (Ipower,
         Y_power_linear,
         self.Un_floating_power) = compute_power_loads(bus_idx=self.power_bus_idx,
                                                       bus_lookup=self.bus_lookup,
                                                       V=self.V,
                                                       Sstar=self.power_star,
                                                       Sfloating=self.power_floating,
                                                       Sdelta=self.power_delta)
        if len(self.exp_bus_idx) > 0:
            Ipower = Ipower + compute_exponential_loads(
                bus_idx=self.exp_bus_idx,
                bus_lookup=self.bus_lookup,
                V=self.V,
                Sstar=self.exp_star,
                Sdelta=self.exp_delta,
                alpha=self.exp_alpha,
                beta=self.exp_beta,
            )
        else:
            pass

        (Icurrent,
         Y_current_linear,
         self.Un_floating_current) = compute_current_loads(bus_idx=self.power_bus_idx,
                                                           bus_lookup=self.bus_lookup,
                                                           V=self.V,
                                                           Istar=self.current_star,
                                                           Idelta=self.current_delta,
                                                           Ifloating=self.current_floating)

        Ibus = (Igen + Ipower + Icurrent) / (self.nc.Sbase / 3) / (self.V / np.abs(self.V))
        Icalc = compute_current(self.Ybus, self.V) / (self.V / np.abs(self.V))
        self.Scalc = compute_power(self.Ybus, self.V)

        dI = (Icalc - Ibus)  # compute the mismatch
        self.common_mode.remove_ideal_current(self.V, dI)
        self._f = np.r_[
            dI[self.idx_dP].real,
            dI[self.idx_dQ].imag,
            self.positive_sequence.residual(self.V, self.positive_sequence.q),
            self.facts.residual(self.V)
        ]

        # Keep every original KCL/control equation in the convergence check. A reference
        # must never hide an incompatible injection in the replaced equation.
        original_error: float = compute_fx_error(self._f)
        self.common_mode.apply(self.V, self._f)
        self._error = max(original_error, compute_fx_error(self._f), self.passive_current_error(self.V))

        # review reactive power limits
        # it is only worth checking Q limits with a low error
        # since with higher errors, the Q values may be far from realistic
        # finally, the Q control only makes sense if there are pv nodes
        if update_controls and self._error < self._controls_tol:
            if self.options.control_Q:
                any_change = self.positive_sequence.enforce_limits()
            else:
                any_change = False
            if self.facts.enforce_limits(self.V):
                any_change = True
            else:
                pass

            # PositiveSequenceControl limits the equipment-Q unknown directly.
            # Keep phase load KCL intact; a second balanced-net-Q transition
            # would overwrite S0 without changing these current-injection laws.

            # update Slack control
            if self.options.distributed_slack:
                ok, delta = compute_slack_distribution(Scalc=self.Scalc,
                                                       vd=self.vd,
                                                       bus_installed_power=expand3ph(self.nc.bus_data.installed_power)[
                                                           self.mask])
                if ok:
                    any_change = True
                    # Update the objective power to reflect the slack distribution
                    self.S0 += delta

            if any_change:
                # recompute the error based on the new Scalc and S0
                self._f = self.fx()

                # compute the error
                self._error, _ = self.check_error(x)

        # converged?
        self._converged = self._error < self.options.tolerance

        return self._error, self._converged, x, self.f

    def fx(self) -> Vec:
        """
        # Scalc = V · (Y x V - I)^*
        # Sbus = S0 + I0*Vm + Y0*Vm^2
        :return:
        """

        # NOTE: Assumes the internal vars were updated already with self.x2var()

        Igen = self.generator_currents(self.V, self.positive_sequence.q) + self.facts.currents(self.V) * (self.nc.Sbase / 3.0)

        Ipower, Y_power_linear, self.Un_floating_power = compute_power_loads(bus_idx=self.power_bus_idx,
                                                                             bus_lookup=self.bus_lookup,
                                                                             V=self.V,
                                                                             Sstar=self.power_star,
                                                                             Sfloating=self.power_floating,
                                                                             Sdelta=self.power_delta)
        if len(self.exp_bus_idx) > 0:
            Ipower = Ipower + compute_exponential_loads(
                bus_idx=self.exp_bus_idx,
                bus_lookup=self.bus_lookup,
                V=self.V,
                Sstar=self.exp_star,
                Sdelta=self.exp_delta,
                alpha=self.exp_alpha,
                beta=self.exp_beta,
            )
        else:
            pass

        Icurrent, Y_current_linear, self.Un_floating_current = compute_current_loads(bus_idx=self.power_bus_idx,
                                                                                     bus_lookup=self.bus_lookup,
                                                                                     V=self.V,
                                                                                     Istar=self.current_star,
                                                                                     Idelta=self.current_delta,
                                                                                     Ifloating=self.current_floating)

        Ibus = (Igen + Ipower + Icurrent) / (self.nc.Sbase / 3) / (self.V / np.abs(self.V))
        Icalc = compute_current(self.Ybus, self.V) / (self.V / np.abs(self.V))

        dI = Icalc - Ibus
        self.common_mode.remove_ideal_current(self.V, dI)
        self._f = np.r_[dI[self.idx_dP].real, dI[self.idx_dQ].imag,
                        self.positive_sequence.residual(self.V, self.positive_sequence.q),
                        self.facts.residual(self.V)]

        self.common_mode.apply(self.V, self._f)
        return self._f

    def Jacobian(self, autodiff: bool = False) -> CscTuple:
        """Build the Jacobian of ``fx`` in the current solver coordinates.

        Evaluate injections exactly as ``fx`` does, collect analytical source
        derivatives, and let the CSC kernel add local load derivatives and
        differentiate the rotated current balance. Append reactive-control
        columns and U1 or limited-Q rows, then replace common-mode rows.

        Rows are real KCL, imaginary KCL, and control equations; columns are
        voltage angles, voltage magnitudes, and reactive-control coordinates.

        :param autodiff: Use the finite-difference comparison path.
        :return: Current-equation Jacobian in solver coordinate order.
        """
        if self.Ybus.format != 'csc':
            self.Ybus = self.Ybus.tocsc()
        else:
            pass

        if autodiff:
            return calc_autodiff_jacobian(func=self.compute_f, x=self.var2x(), h=1e-8)
        else:
            pass

        Igen: CxVec = (self.generator_currents(
            voltage=self.V,
            q=self.positive_sequence.q) + self.facts.currents(self.V) * (self.nc.Sbase / 3.0))

        Ipower, _, _ = compute_power_loads(
            bus_idx=self.power_bus_idx,
            bus_lookup=self.bus_lookup,
            V=self.V,
            Sstar=self.power_star,
            Sfloating=self.power_floating,
            Sdelta=self.power_delta)
        if len(self.exp_bus_idx) > 0:
            Ipower = Ipower + compute_exponential_loads(
                bus_idx=self.exp_bus_idx,
                bus_lookup=self.bus_lookup,
                V=self.V,
                Sstar=self.exp_star,
                Sdelta=self.exp_delta,
                alpha=self.exp_alpha,
                beta=self.exp_beta,
            )
        else:
            pass

        Icurrent, _, _ = compute_current_loads(
            bus_idx=self.power_bus_idx,
            bus_lookup=self.bus_lookup,
            V=self.V,
            Istar=self.current_star,
            Idelta=self.current_delta,
            Ifloating=self.current_floating)

        source_dVa, source_dVm, source_dq = self.positive_sequence.current_derivative_blocks(
            voltage=self.V,
            q=self.positive_sequence.q,
            bus_lookup=self.bus_lookup)
        if len(self.exp_bus_idx) > 0:
            exp_dVa, exp_dVm = exponential_load_derivative_blocks(
                nbus=self.nc.nbus,
                bus_idx=self.exp_bus_idx,
                bus_lookup=self.bus_lookup,
                V=self.V,
                Sstar=self.exp_star,
                Sdelta=self.exp_delta,
                alpha=self.exp_alpha,
                beta=self.exp_beta,
                scale=3.0 / self.nc.Sbase,
            )
            source_dVa += exp_dVa
            source_dVm += exp_dVm
        else:
            pass
        self.add_converter_voltage_derivatives(self.V, source_dVa, source_dVm)

        jacobian: CscTuple = create_J_Ibus_csc(
            Yx=self.Ybus.data,
            Yp=self.Ybus.indptr,
            Yi=self.Ybus.indices,
            V=self.V,
            idx_dtheta=self.idx_dVa,
            idx_dVm=self.idx_dVm,
            idx_dP=self.idx_dP,
            idx_dQ=self.idx_dQ,
            lookup_p=self.lookup_p,
            lookup_q=self.lookup_q,
            lookup_angle=self.lookup_angle,
            lookup_magnitude=self.lookup_magnitude,
            Igen=Igen,
            Ipower=Ipower,
            Icurrent=Icurrent,
            bus_lookup=self.bus_lookup,
            load_bus_idx=self.power_bus_idx,
            Sstar=self.power_star,
            Sfloating=self.power_floating,
            Sdelta=self.power_delta,
            Istar=self.current_star,
            Idelta=self.current_delta,
            Ifloating=self.current_floating,
            source_dVa=source_dVa,
            source_dVm=source_dVm,
            source_dq=source_dq,
            control_phases=self.positive_sequence.phases,
            control_rotation=self.positive_sequence.rotation,
            control_limited=self.positive_sequence.limited,
            regular_generator_idx=self.regular_generator_idx,
            asynchronous_generator_idx=self.asynchronous_generator_idx,
            generator_bus_idx=self.nc.generator_data.bus_idx,
            generator_conn=self.nc.generator_data.conn,
            generator_p=self.nc.generator_data.p,
            generator_q=self.nc.generator_data.q,
            generator_control_mode=self.nc.generator_data.control_mode_int,
            generator_r0=self.nc.generator_data.r0,
            generator_x0=self.nc.generator_data.x0,
            generator_rs=self.nc.generator_data.Rs,
            generator_xs=self.nc.generator_data.Xs,
            generator_xm=self.nc.generator_data.Xm,
            generator_rr=self.nc.generator_data.Rr,
            generator_xr=self.nc.generator_data.Xr,
            generator_snom=self.nc.generator_data.snom,
            system_base=self.nc.Sbase)

        if self.facts.has_devices():
            lookup_q_off: IntVec = np.where(self.lookup_q >= 0, self.lookup_q + len(self.idx_dP), -1)
            lookup_mag_off: IntVec = np.where(self.lookup_magnitude >= 0,
                                              self.lookup_magnitude + len(self.idx_dVa), -1)
            j_sp: csc_matrix = mat_to_scipy(jacobian)
            j_sp = j_sp + self.facts.kcl_voltage_jacobian(
                self.V, j_sp.shape[0], j_sp.shape[1],
                self.lookup_p, lookup_q_off, self.lookup_angle, lookup_mag_off)
            jacobian = scipy_to_mat(j_sp)
        else:
            pass

        mismatch: CxVec = (self.Ybus @ self.V - (Igen + Ipower + Icurrent) * (3.0 / self.nc.Sbase)) / (
            self.V / np.abs(self.V))
        jacobian = self.common_mode.project_jacobian(
            jacobian=jacobian, voltage=self.V, mismatch=mismatch,
            lookup_p=self.lookup_p, lookup_q=self.lookup_q, lookup_angle=self.lookup_angle)
        if len(self.common_mode.constraint_real_rows) > 0:
            jacobian = apply_common_mode_jacobian(
                Jx=jacobian[4], Jp=jacobian[3], Ji=jacobian[2],
                nrows=jacobian[0], ncols=jacobian[1],
                voltage=self.V, idx_dVa=self.idx_dVa, idx_dVm=self.idx_dVm,
                constraints_x=self.common_mode.constraints.data,
                constraints_p=self.common_mode.constraints.indptr,
                constraints_i=self.common_mode.constraints.indices,
                real_rows=self.common_mode.constraint_real_rows,
                imag_rows=self.common_mode.constraint_imag_rows)
        else:
            pass

        if self.facts.size() > 0:
            j_sp = mat_to_scipy(jacobian)
            j_sp = self.facts.augment_jacobian(
                j_sp, self.V, self.lookup_p, lookup_q_off, self.lookup_angle, lookup_mag_off)
            jacobian = scipy_to_mat(j_sp)
        else:
            pass

        # Kernels differentiate the physical radius abs(V). Newton retains
        # signed Vm coordinates, especially for a neutral starting near zero.
        # dV/dVm reverses when Vm is negative; apply that exact coordinate
        # change to the complete column, including controls and references.
        n_angle: int = len(self.idx_dVa)
        magnitude: int
        for magnitude in range(len(self.idx_dVm)):
            if self.Vm[self.idx_dVm[magnitude]] < 0.0:
                column: int = n_angle + magnitude
                jacobian[4][jacobian[3][column]:jacobian[3][column + 1]] *= -1.0
            else:
                pass
        return jacobian

    def get_x_names(self) -> List[str]:
        """
        Names matching x
        :return:
        """
        cols = [f'dVa {i}' for i in self.idx_dVa]
        cols += [f'dVm {i}' for i in self.idx_dVm]
        cols += [f'Q U1 bus {i}' for i in self.positive_sequence.bus_idx]

        return cols

    def get_fx_names(self) -> List[str]:
        """
        Names matching fx
        :return:
        """
        rows = [f'dP {i}' for i in self.idx_dP]
        rows += [f'dQ {i}' for i in self.idx_dQ]
        rows += [f'U1 or Q limit bus {i}' for i in self.positive_sequence.bus_idx]

        return rows

    def get_solution(self, elapsed: float, iterations: int) -> NumericPowerFlowResults:
        """
        Get the problem solution
        :param elapsed: Elapsed seconds
        :param iterations: Iteration number
        :return: NumericPowerFlowResults
        """
        voltage: CxVec = self.V
        floating: CxVec = self.Un_floating_current + self.Un_floating_power
        if self.voltage_lift is not None:
            voltage = self.reconstruct_voltage(self.V)
            floating = np.zeros(len(voltage), dtype=complex)
            floating[self.retained] = self.Un_floating_current + self.Un_floating_power
        else:
            pass
        # Compute the Branches power and the slack buses power
        Sf, St, If, It, Vbranch, loading, losses, Sbus, V_expanded = power_flow_post_process_nonlinear_3ph(
            Sbus=self.Scalc,
            V=voltage,
            Vn_floating=floating,
            F=expand_indices_3ph(self.nc.passive_branch_data.F),
            T=expand_indices_3ph(self.nc.passive_branch_data.T),
            pv=self.retained[self.pv],
            vd=self.retained[self.vd],
            Ybus=self.Ybus_full,
            Yf=self.Yf_full,
            Yt=self.Yt_full,
            Yshunt_bus=self.Yshunt_bus_full,
            branch_rates=expand3ph(self.nc.passive_branch_data.rates),
            Sbase=self.nc.Sbase,
            bus_lookup=self.bus_lookup_full,
            branch_lookup=self.branch_lookup
        )

        if self.facts.has_devices():
            self.facts.update_branch_results(
                self.V, self.nc.Sbase, expand3ph(self.nc.passive_branch_data.rates),
                Sf, St, If, It, losses, loading)
        else:
            pass

        # Preserve unambiguous individual PV generator Q for downstream studies.
        generator_q_total: Vec = np.full(self.nc.ngen, np.nan)
        for group_index, bus in enumerate(self.positive_sequence.bus_idx):
            members: IntVec = np.flatnonzero(self.nc.generator_data.active
                                             & (self.nc.generator_data.bus_idx == bus)
                                             & (self.nc.generator_data.tpe_int != GeneratorType.Asynchronous.idx())
                                             & (self.nc.generator_data.control_mode_int == GeneratorControlMode.V.idx()))
            if len(members) == 1:
                generator_q_total[members[0]] = (self.positive_sequence.generator_offset[group_index]
                                                 + self.positive_sequence.generator_share[group_index]
                                                 * self.positive_sequence.q[group_index]) * self.nc.Sbase
            else:
                pass

        return NumericPowerFlowResults(
            V=V_expanded,
            Scalc=Sbus * (self.nc.Sbase / 3),
            m=expand3ph(self.nc.active_branch_data.tap_module),
            tau=expand3ph(self.nc.active_branch_data.tap_angle),
            Sf=Sf,
            St=St,
            If=If,
            It=It,
            loading=loading,
            losses=losses,
            Pfp_vsc=np.zeros(self.nc.nconv, dtype=float),
            Pfn_vsc=np.zeros(self.nc.nconv, dtype=float),
            St_vsc=np.zeros(3 * self.nc.nconv, dtype=complex),
            If_vsc=np.zeros(self.nc.nconv, dtype=float),
            It_vsc=np.zeros(3 * self.nc.nconv, dtype=complex),
            losses_vsc=np.zeros(self.nc.nconv, dtype=float),
            loading_vsc=np.zeros(self.nc.nconv, dtype=float),
            Sf_hvdc=np.zeros(3 * self.nc.nhvdc, dtype=complex),
            St_hvdc=np.zeros(3 * self.nc.nhvdc, dtype=complex),
            losses_hvdc=np.zeros(self.nc.nhvdc, dtype=complex),
            loading_hvdc=np.zeros(self.nc.nhvdc, dtype=complex),
            norm_f=self.error,
            converged=self.converged,
            iterations=iterations,
            elapsed=elapsed,
            generator_q_total=generator_q_total
        )


class CoupledVscAcDc3Ph:
    """Couple three-phase AC KCL to signed DC KCL and VSC power balance.

    This coupled formulation supports fixed Q or AC-voltage control and
    fixed AC active power, DC power, or pole-to-return DC voltage. Its fixed DC
    coordinates must represent physical fixed-voltage buses. Other controls,
    LCCs, dynamic control switching and the public driver remain separate work.
    """

    __slots__ = ("ac", "dc", "ac_buses", "dc_free", "voltage_dc", "power_dc", "current_dc",
                 "reactive_ac", "loss_constant", "loss_linear", "loss_quadratic", "voltage_control",
                 "control_target", "converter_current", "active_ac", "ac_voltage_control", "reactive_target",
                 "dc_power_control", "q_droop", "q_droop_slope", "q_droop_vset",
                 "q_droop_vmin", "q_droop_vmax", "pdc_droop", "pdc_droop_slope",
                 "pdc_droop_vset", "pdc_droop_vmin", "pdc_droop_vmax", "pdc_droop_pmin", "pdc_droop_pmax",
                 "imax_active", "imax_reactive", "imax", "limit_eligible")

    def __init__(self, ac: PfFullAcDc3Ph, dc: DcCurrentBalance3Ph, ac_buses: IntVec,
                 dc_free: IntVec, voltage_dc: Vec, power_dc: Vec, current_dc: Vec,
                 reactive_ac: Vec, loss_constant: Vec, loss_linear: Vec, loss_quadratic: Vec,
                 voltage_control: BoolVec, control_target: Vec, converter_current: Vec,
                 active_ac: Vec, ac_voltage_control: BoolVec | None = None,
                 reactive_target: Vec | None = None, dc_power_control: BoolVec | None = None,
                 q_droop: BoolVec | None = None, q_droop_slope: Vec | None = None,
                 q_droop_vset: Vec | None = None, q_droop_vmin: Vec | None = None,
                 q_droop_vmax: Vec | None = None, pdc_droop: BoolVec | None = None,
                 pdc_droop_slope: Vec | None = None, pdc_droop_vset: Vec | None = None,
                 pdc_droop_vmin: Vec | None = None, pdc_droop_vmax: Vec | None = None,
                 pdc_droop_pmin: Vec | None = None, pdc_droop_pmax: Vec | None = None,
                 imax_active: BoolVec | None = None, imax_reactive: BoolVec | None = None,
                 imax: Vec | None = None, limit_eligible: BoolVec | None = None) -> None:
        """Initialize a coupled AC/DC system with explicitly chosen controls.

        :param ac: Three-phase formulation for the AC subnetwork.
        :param dc: DC current-balance block for the full coupled island.
        :param ac_buses: AC-subnetwork bus index for each DC block converter.
        :param dc_free: DC voltage coordinates whose KCL rows are enforced.
        :param voltage_dc: Initial signed DC voltages; fixed entries remain fixed.
        :param power_dc: DC constant-power bus injections in pu.
        :param current_dc: DC fixed-current bus injections in pu.
        :param reactive_ac: Initial converter AC terminal reactive powers in pu.
        :param loss_constant: Constant converter loss coefficients in pu.
        :param loss_linear: Linear converter loss coefficients in pu.
        :param loss_quadratic: Quadratic converter loss coefficients in pu.
        :param voltage_control: True selects DC pole voltage, false AC active power.
        :param control_target: Setpoint corresponding to each control.
        :param converter_current: Initial converter positive-pole currents in pu.
        :param active_ac: Initial converter AC terminal active powers in pu.
        :param ac_voltage_control: True selects AC voltage, false selects reactive power.
        :param reactive_target: AC voltage or reactive-power setpoint; defaults to initial Q.
        :param dc_power_control: Select pole-to-return DC power instead of AC P or DC voltage.
        :raises ValueError: If indices or dimensions do not match the two networks.
        """
        n: int = len(dc.converter_indices)
        n_dc: int = len(dc.bus_indices)
        vectors: Tuple[Vec, ...] = (reactive_ac, loss_constant, loss_linear, loss_quadratic,
                                     control_target, converter_current, active_ac)
        if (ac_buses.shape != (n,) or voltage_control.shape != (n,)
                or any(item.shape != (n,) for item in vectors)
                or voltage_dc.shape != (n_dc,) or power_dc.shape != (n_dc,) or current_dc.shape != (n_dc,)
                or dc_free.ndim != 1 or np.any(dc_free < 0) or np.any(dc_free >= n_dc)
                or len(np.unique(dc_free)) != len(dc_free)):
            raise ValueError("Invalid dimensions or DC voltage coordinates for coupled VSC formulation")
        else:
            pass
        if dc_power_control is None:
            dc_power_control = np.zeros(n, dtype=bool)
        else:
            pass
        if dc_power_control.shape != (n,) or np.any(dc_power_control & voltage_control):
            raise ValueError("DC power and DC voltage controls must be mutually exclusive")
        else:
            pass
        if pdc_droop is None:
            pdc_droop = np.zeros(n, dtype=bool)
        else:
            pass
        if pdc_droop_slope is None:
            pdc_droop_slope = np.zeros(n)
        else:
            pass
        if pdc_droop_vset is None:
            pdc_droop_vset = np.ones(n)
        else:
            pass
        if pdc_droop_vmin is None:
            pdc_droop_vmin = np.zeros(n)
        else:
            pass
        if pdc_droop_vmax is None:
            pdc_droop_vmax = np.full(n, np.inf)
        else:
            pass
        if pdc_droop_pmin is None:
            pdc_droop_pmin = np.full(n, -np.inf)
        else:
            pass
        if pdc_droop_pmax is None:
            pdc_droop_pmax = np.full(n, np.inf)
        else:
            pass
        droop_vectors: Tuple[Vec, ...] = (pdc_droop_slope, pdc_droop_vset, pdc_droop_vmin,
                                         pdc_droop_vmax, pdc_droop_pmin, pdc_droop_pmax)
        if (pdc_droop.shape != (n,) or any(item.shape != (n,) for item in droop_vectors)
                or np.any(pdc_droop & ~dc_power_control) or np.any(pdc_droop_vmin > pdc_droop_vmax)
                or np.any(pdc_droop_pmin > pdc_droop_pmax)):
            raise ValueError("Invalid VSC DC-power droop controls")
        else:
            pass
        self.pdc_droop: BoolVec = pdc_droop.copy()
        self.pdc_droop_slope: Vec = pdc_droop_slope.copy()
        self.pdc_droop_vset: Vec = pdc_droop_vset.copy()
        self.pdc_droop_vmin: Vec = pdc_droop_vmin.copy()
        self.pdc_droop_vmax: Vec = pdc_droop_vmax.copy()
        self.pdc_droop_pmin: Vec = pdc_droop_pmin.copy()
        self.pdc_droop_pmax: Vec = pdc_droop_pmax.copy()
        self.dc_power_control: BoolVec = dc_power_control.copy()
        if ac_voltage_control is None:
            ac_voltage_control = np.zeros(n, dtype=bool)
        else:
            pass
        if reactive_target is None:
            reactive_target = reactive_ac.copy()
        else:
            pass
        if ac_voltage_control.shape != (n,) or reactive_target.shape != (n,):
            raise ValueError("Invalid VSC AC control vectors")
        else:
            pass
        if q_droop is None:
            q_droop = np.zeros(n, dtype=bool)
        else:
            pass
        if q_droop_slope is None:
            q_droop_slope = np.zeros(n)
        else:
            pass
        if q_droop_vset is None:
            q_droop_vset = np.ones(n)
        else:
            pass
        if q_droop_vmin is None:
            q_droop_vmin = np.zeros(n)
        else:
            pass
        if q_droop_vmax is None:
            q_droop_vmax = np.full(n, np.inf)
        else:
            pass
        if (q_droop.shape != (n,) or q_droop_slope.shape != (n,) or q_droop_vset.shape != (n,)
                or q_droop_vmin.shape != (n,) or q_droop_vmax.shape != (n,)
                or np.any(q_droop & ac_voltage_control) or np.any(q_droop_vmin > q_droop_vmax)):
            raise ValueError("Invalid VSC reactive droop controls")
        else:
            pass
        self.q_droop: BoolVec = q_droop.copy()
        self.q_droop_slope: Vec = q_droop_slope.copy()
        self.q_droop_vset: Vec = q_droop_vset.copy()
        self.q_droop_vmin: Vec = q_droop_vmin.copy()
        self.q_droop_vmax: Vec = q_droop_vmax.copy()
        if imax_active is None:
            imax_active = np.zeros(n, dtype=bool)
        else:
            pass
        if imax_reactive is None:
            imax_reactive = np.zeros(n, dtype=bool)
        else:
            pass
        if imax is None:
            imax = np.ones(n)
        else:
            pass
        if (imax_active.shape != (n,) or imax_reactive.shape != (n,) or imax.shape != (n,)
                or np.any(imax_active & imax_reactive) or np.any(imax_active & (dc_power_control | voltage_control))
                or np.any(imax_reactive & (ac_voltage_control | q_droop))
                or np.any((imax_active | imax_reactive) & ((imax <= 0.0) | ~np.isfinite(imax)))):
            raise ValueError("Invalid VSC current-limit controls")
        else:
            pass
        if limit_eligible is None:
            limit_eligible = np.ones(n, dtype=bool)
        else:
            pass
        if limit_eligible.shape != (n,):
            raise ValueError("Invalid VSC current-limit eligibility vector")
        else:
            pass
        self.limit_eligible: BoolVec = limit_eligible.copy()
        self.imax_active: BoolVec = imax_active.copy()
        self.imax_reactive: BoolVec = imax_reactive.copy()
        self.imax: Vec = imax.copy()
        self.ac_voltage_control: BoolVec = ac_voltage_control.copy()
        self.reactive_target: Vec = reactive_target.copy()
        self.ac: PfFullAcDc3Ph = ac
        self.dc: DcCurrentBalance3Ph = dc
        self.ac_buses: IntVec = ac_buses.copy()
        self.dc_free: IntVec = dc_free.copy()
        self.voltage_dc: Vec = voltage_dc.copy()
        self.power_dc: Vec = power_dc.copy()
        self.current_dc: Vec = current_dc.copy()
        self.reactive_ac: Vec = reactive_ac.copy()
        self.loss_constant: Vec = loss_constant.copy()
        self.loss_linear: Vec = loss_linear.copy()
        self.loss_quadratic: Vec = loss_quadratic.copy()
        self.voltage_control: BoolVec = voltage_control.copy()
        self.control_target: Vec = control_target.copy()
        self.converter_current: Vec = converter_current.copy()
        self.active_ac: Vec = active_ac.copy()
        self.ac.set_converter_injections(self.ac_buses, -self.active_ac - 1j * self.reactive_ac)

    def enforce_current_limits(self) -> bool:
        """Latch VSC current limits, replacing the lowest-priority control.

        The switching priority matches the balanced formulation for supported
        controls: AC voltage, active power, then reactive power. An already
        limited converter remains limited for this power-flow run.

        :return: Whether any station changed control mode.
        """
        phases: np.ndarray = self.ac.bus_lookup[4 * self.ac_buses[:, None] + np.arange(1, 4)]
        rotation: CxVec = np.exp(-2j * np.pi / 3.0 * np.arange(3))
        voltage: Vec = np.abs(self.ac.V[phases] @ rotation.conj() / 3.0)
        current: Vec = np.hypot(self.active_ac, self.reactive_ac) / voltage
        violated: BoolVec = (self.limit_eligible & ~self.imax_active & ~self.imax_reactive
                              & (current > self.imax * (1.0 + 1e-10)))
        # AC-voltage control is sacrificed first; active-power controls next.
        replace_ac_voltage: BoolVec = violated & self.ac_voltage_control
        replace_active: BoolVec = violated & ~replace_ac_voltage & ~self.voltage_control
        replace_reactive: BoolVec = violated & ~replace_ac_voltage & ~replace_active
        self.imax_reactive |= replace_ac_voltage | replace_reactive
        self.imax_active |= replace_active
        self.ac_voltage_control[replace_ac_voltage] = False
        self.q_droop[replace_reactive] = False
        self.dc_power_control[replace_active] = False
        self.pdc_droop[replace_active] = False
        return bool(np.any(violated))

    def var2x(self) -> Vec:
        """Pack AC coordinates, free DC voltages, converter currents, P and Q.

        :return: Coupled Newton vector.
        """
        return np.concatenate((self.ac.var2x(), self.voltage_dc[self.dc_free],
                               self.converter_current, self.active_ac, self.reactive_ac))

    def update(self, x: Vec) -> Vec:
        """Evaluate the coupled residual and update its AC/DC state.

        :param x: Coupled Newton vector.
        :return: AC, selected DC KCL, VSC loss and control residuals.
        :raises ValueError: If the Newton vector has an invalid shape.
        """
        n_ac: int = self.ac.size()
        n_dc: int = len(self.dc_free)
        n: int = len(self.converter_current)
        if x.shape != (n_ac + n_dc + 3 * n,):
            raise ValueError("Coupled VSC Newton vector has incorrect length")
        else:
            pass
        self.voltage_dc[self.dc_free] = x[n_ac:n_ac + n_dc]
        self.converter_current[:] = x[n_ac + n_dc:n_ac + n_dc + n]
        self.active_ac[:] = x[n_ac + n_dc + n:n_ac + n_dc + 2 * n]
        self.reactive_ac[:] = x[n_ac + n_dc + 2 * n:]
        self.ac.set_converter_injections(self.ac_buses, -self.active_ac - 1j * self.reactive_ac)
        _, _, _, ac_residual = self.ac.update(x[:n_ac], update_controls=False)
        dc_residual: Vec = self.dc.residual(self.voltage_dc, self.power_dc, self.current_dc,
                                            self.converter_current)
        phases: np.ndarray = self.ac.bus_lookup[4 * self.ac_buses[:, None] + np.arange(1, 4)]
        rotation: CxVec = np.exp(-2j * np.pi / 3.0 * np.arange(3))
        voltage_ac: Vec = np.abs(self.ac.V[phases] @ rotation.conj() / 3.0)
        voltage_pole: Vec = np.asarray(self.dc.converter_incidence.T @ self.voltage_dc).ravel()
        balance, _ = vsc_power_balance(voltage_ac, voltage_pole, np.zeros(n), self.converter_current,
                                      self.active_ac, self.reactive_ac, self.loss_constant,
                                      self.loss_linear, self.loss_quadratic)
        controlled_power: Vec = np.where(self.dc_power_control, voltage_pole * self.converter_current, self.active_ac)
        pole_sign: Vec = np.where(self.voltage_dc[self.dc.positive_terminals] > 0.0, 1.0, -1.0)
        droop_voltage: Vec = np.clip(pole_sign * voltage_pole, self.pdc_droop_vmin, self.pdc_droop_vmax)
        droop_power: Vec = np.clip(self.control_target + self.pdc_droop_slope
                                   * (droop_voltage - self.pdc_droop_vset),
                                   self.pdc_droop_pmin, self.pdc_droop_pmax)
        active_target: Vec = np.where(self.pdc_droop, droop_power, self.control_target)
        controls: Vec = np.where(self.voltage_control, voltage_pole, controlled_power) - active_target
        droop_target: Vec = (self.reactive_target + self.q_droop_slope
                             * (np.clip(voltage_ac, self.q_droop_vmin, self.q_droop_vmax) - self.q_droop_vset))
        reactive_target: Vec = np.where(self.q_droop, droop_target, self.reactive_target)
        reactive_controls: Vec = np.where(self.ac_voltage_control, voltage_ac, self.reactive_ac) - reactive_target
        current_limit: Vec = (self.active_ac ** 2 + self.reactive_ac ** 2) / voltage_ac ** 2 - self.imax ** 2
        controls = np.where(self.imax_active, current_limit, controls)
        reactive_controls = np.where(self.imax_reactive, current_limit, reactive_controls)
        return np.concatenate((ac_residual, dc_residual[self.dc_free], balance, controls, reactive_controls))

    def jacobian(self, x: Vec) -> csc_matrix:
        """Assemble the coupled sparse analytical Newton Jacobian.

        :param x: Coupled Newton vector at which to evaluate the derivative.
        :return: CSC Jacobian in the same row and column order as update/var2x.
        """
        self.update(x)
        n_ac: int = self.ac.size()
        n_dc: int = len(self.dc_free)
        n: int = len(self.converter_current)
        phases: np.ndarray = self.ac.bus_lookup[4 * self.ac_buses[:, None] + np.arange(1, 4)]
        phase_voltage: np.ndarray = self.ac.V[phases]
        rotation: CxVec = np.exp(-2j * np.pi / 3.0 * np.arange(3))
        u1: CxVec = phase_voltage @ rotation.conj() / 3.0
        vm: Vec = np.abs(u1)
        pole_voltage: Vec = np.asarray(self.dc.converter_incidence.T @ self.voltage_dc).ravel()
        _, local = vsc_power_balance(vm, pole_voltage, np.zeros(n), self.converter_current,
                                     self.active_ac, self.reactive_ac, self.loss_constant,
                                     self.loss_linear, self.loss_quadratic)
        # Positive-sequence magnitude derivatives with respect to AC polar coordinates.
        projection: np.ndarray = u1.conj()[:, None] / vm[:, None] * rotation.conj()[None, :] / 3.0
        d_angle: np.ndarray = (projection * (1j * phase_voltage)).real
        signed_magnitude: np.ndarray = self.ac.Vm[phases]
        d_magnitude: np.ndarray = (projection * phase_voltage / signed_magnitude).real
        angle_columns: np.ndarray = self.ac.lookup_angle[phases]
        magnitude_columns: np.ndarray = self.ac.lookup_magnitude[phases]
        magnitude_columns = np.where(magnitude_columns >= 0, magnitude_columns + len(self.ac.idx_dVa), -1)
        row: np.ndarray = np.broadcast_to(np.arange(n)[:, None], phases.shape)
        columns: np.ndarray = np.concatenate((angle_columns.ravel(), magnitude_columns.ravel()))
        rows: np.ndarray = np.tile(row.ravel(), 2)
        voltage_values: np.ndarray = np.concatenate((d_angle.ravel(), d_magnitude.ravel()))
        valid: np.ndarray = columns >= 0
        u1_jacobian: csc_matrix = csc_matrix((voltage_values[valid], (rows[valid], columns[valid])),
                                             shape=(n, n_ac))
        ac_balance: csc_matrix = diags(local[:, 0], format="csc") @ u1_jacobian
        incidence: csc_matrix = self.dc.converter_incidence
        converter_columns: csc_matrix = -self.ac.converter_power_jacobian(self.ac.V)
        ac_power: csc_matrix = converter_columns[:, :n]
        ac_reactive: csc_matrix = converter_columns[:, n:]
        dc_voltage: csc_matrix = self.dc.voltage_jacobian(self.voltage_dc, self.power_dc)[self.dc_free, :][:, self.dc_free]
        balance_voltage: csc_matrix = diags(-self.converter_current, format='csc') @ incidence.T[:, self.dc_free]
        pole_sign: Vec = np.where(self.voltage_dc[self.dc.positive_terminals] > 0.0, 1.0, -1.0)
        measured: Vec = pole_sign * pole_voltage
        droop_voltage: Vec = np.clip(measured, self.pdc_droop_vmin, self.pdc_droop_vmax)
        raw_droop: Vec = self.control_target + self.pdc_droop_slope * (droop_voltage - self.pdc_droop_vset)
        in_voltage_range: BoolVec = (measured > self.pdc_droop_vmin) & (measured < self.pdc_droop_vmax)
        in_power_range: BoolVec = (raw_droop > self.pdc_droop_pmin) & (raw_droop < self.pdc_droop_pmax)
        control_voltage_scale: Vec = (self.voltage_control.astype(float) + self.dc_power_control * self.converter_current
                                      - self.pdc_droop * self.pdc_droop_slope * pole_sign
                                      * in_voltage_range * in_power_range)
        control_voltage: csc_matrix = diags(control_voltage_scale, format='csc') @ incidence.T[:, self.dc_free]
        current_sq: Vec = (self.active_ac ** 2 + self.reactive_ac ** 2) / vm ** 2
        current_voltage: Vec = -2.0 * current_sq / vm
        active_voltage: Vec = self.imax_active * current_voltage
        reactive_voltage: Vec = (self.imax_reactive * current_voltage
                                 + self.ac_voltage_control.astype(float) - self.q_droop * self.q_droop_slope
                                 * ((vm > self.q_droop_vmin) & (vm < self.q_droop_vmax)))
        active_p: Vec = (self.imax_active * 2.0 * self.active_ac / vm ** 2
                         + (~self.imax_active & ~self.voltage_control & ~self.dc_power_control))
        active_q: Vec = self.imax_active * 2.0 * self.reactive_ac / vm ** 2
        reactive_p: Vec = self.imax_reactive * 2.0 * self.active_ac / vm ** 2
        reactive_q: Vec = (self.imax_reactive * 2.0 * self.reactive_ac / vm ** 2
                            + (~self.imax_reactive & ~self.ac_voltage_control))
        return bmat([
            [mat_to_scipy(self.ac.Jacobian()), None, None, ac_power, ac_reactive],
            [None, dc_voltage, incidence[self.dc_free, :], None, None],
            [ac_balance, balance_voltage, diags(local[:, 3]), diags(local[:, 4]), diags(local[:, 5])],
            [diags(active_voltage) @ u1_jacobian, control_voltage,
             diags(self.dc_power_control * pole_voltage), diags(active_p), diags(active_q)],
            [diags(reactive_voltage) @ u1_jacobian, None, None, diags(reactive_p), diags(reactive_q)],
        ], format='csc')


class CoupledLccAcDc3Ph:
    """Add LCC bridge equations to a coupled VSC/AC/DC Newton system.

    This class supports independent local LCC controls. Margin transfer,
    droop and limit switching must be added before public driver integration.
    """

    __slots__ = ("base", "nc", "indices", "station_indices", "station_to_row", "positive", "negative",
                 "has_return", "positive_base", "return_base", "ac_base", "direction", "ratio", "tap",
                 "reactance", "resistance", "bridges", "control", "setpoint", "alpha", "overlap",
                 "group_members", "group_ptr", "control_group_ptr", "group_inverter",
                 "control_full", "setpoint_full", "tap_full", "original_control", "original_order",
                 "margin_source", "tap_previous", "tap_direction", "tap_locked",
                 "s0", "i0", "y0", "shunt")

    def __init__(self, base: CoupledVscAcDc3Ph, nc: NumericalCircuit) -> None:
        """Extract LCC data using the DC block's converter ordering.

        :param base: Coupled equations containing the same active converters.
        :param nc: Original compiled mixed AC/DC numerical circuit.
        :raises ValueError: If an LCC requests an unsupported control.
        """
        self.base: CoupledVscAcDc3Ph = base
        self.nc: NumericalCircuit = nc
        data = nc.converter_data
        active: IntVec = base.dc.converter_indices
        self.indices: IntVec = np.flatnonzero(data.lcc_mode[active] != 0)
        self.station_indices: IntVec = active[self.indices]
        idx: IntVec = self.station_indices
        self.station_to_row: IntVec = np.full(data.nelm, -1, dtype=int)
        self.station_to_row[idx] = np.arange(len(idx))
        self.positive: IntVec = base.dc.bus_lookup[data.F[idx]]
        returns: IntVec = data.F_dcn[idx]
        self.has_return: BoolVec = returns >= 0
        self.negative: IntVec = np.zeros(len(idx), dtype=int)
        self.negative[self.has_return] = base.dc.bus_lookup[returns[self.has_return]]
        self.positive_base: Vec = nc.bus_data.Vnom[data.F[idx]]
        self.return_base: Vec = np.zeros(len(idx))
        self.return_base[self.has_return] = nc.bus_data.Vnom[returns[self.has_return]]
        self.ac_base: Vec = nc.bus_data.Vnom[data.T[idx]]
        self.direction: Vec = (data.lcc_mode[idx] * data.lcc_pole[idx]).astype(float)
        self.ratio: Vec = data.lcc_ratio[idx].copy()
        self.tap: Vec = data.lcc_tap[idx].copy()
        self.reactance: Vec = data.lcc_reactance[idx].copy()
        self.resistance: Vec = data.lcc_resistance[idx].copy()
        self.bridges: Vec = data.lcc_bridges[idx].copy()
        self.control: IntVec = data.lcc_control[idx].copy()
        self.setpoint: Vec = data.lcc_setpoint[idx].copy()
        allowed: IntVec = np.array([LccControlType.DcVoltage.idx(), LccControlType.DcCurrent.idx(),
                                    LccControlType.DcPower.idx(), LccControlType.FiringAngle.idx(),
                                    LccControlType.ExtinctionAngle.idx()])
        if np.any(~np.isin(self.control, allowed)):
            raise ValueError("Unsupported LCC control in coupled three-phase formulation")
        else:
            pass
        self.alpha: Vec = np.where(data.lcc_mode[idx] > 0, np.deg2rad(15.0), np.deg2rad(165.0))
        self.overlap: Vec = np.full(len(idx), np.deg2rad(10.0))
        self.control_full: IntVec = data.lcc_control.copy()
        self.setpoint_full: Vec = data.lcc_setpoint.copy()
        self.tap_full: Vec = data.lcc_tap.copy()
        self.original_control: IntVec = data.lcc_control.copy()
        self.original_order: Vec = data.lcc_setpoint.copy()
        self.margin_source: IntVec = np.full(data.nelm, -1, dtype=int)
        self.tap_previous: Vec = self.tap.copy()
        self.tap_direction: IntVec = np.zeros(len(idx), dtype=int)
        self.tap_locked: BoolVec = np.zeros(len(idx), dtype=bool)
        self.s0: CxVec = nc.get_power_injections_pu()
        self.i0: CxVec = nc.get_current_injections_pu()
        self.y0: CxVec = nc.get_admittance_injections_pu()
        self.shunt: CxVec = nc.get_Yshunt_bus_pu()
        # Build LCC control-group and pole-group pointer arrays for margin transfer and order redistribution.
        grouped: IntVec = idx[data.lcc_control_group[idx] >= 0]
        order: IntVec = np.lexsort((data.lcc_pole[grouped], data.lcc_control_group[grouped]))
        self.group_members: IntVec = grouped[order]
        if len(grouped) > 0:
            group_ids: IntVec = data.lcc_control_group[self.group_members]
            group_poles: IntVec = data.lcc_pole[self.group_members]
            boundaries: IntVec = np.where((group_ids[1:] != group_ids[:-1]) | (group_poles[1:] != group_poles[:-1]))[0] + 1
            self.group_ptr: IntVec = np.r_[0, boundaries, len(grouped)]
            control_boundaries: IntVec = np.where(group_ids[1:] != group_ids[:-1])[0] + 1
            self.control_group_ptr: IntVec = np.r_[0, control_boundaries, len(grouped)]
            starts: IntVec = self.group_ptr[:-1]
            sizes: IntVec = np.diff(self.group_ptr)
            group_index: IntVec = np.repeat(np.arange(len(starts)), sizes)
            first_members: IntVec = self.group_members[starts]
            positive_buses: IntVec = data.F[first_members]
            negative_buses: IntVec = data.F_dcn[first_members]
            matching: BoolVec = ((data.F[self.group_members] == positive_buses[group_index])
                                 & (data.F_dcn[self.group_members] == negative_buses[group_index]))
            shared: BoolVec = np.logical_and.reduceat(matching, starts)
            inverter_mask: BoolVec = ((data.lcc_mode[self.group_members] < 0)
                                      & (data.lcc_control[self.group_members] == LccControlType.DcVoltage.idx()))
            inverter_count: IntVec = np.add.reduceat(inverter_mask.astype(int), starts)
            inverter_indices: IntVec = np.maximum.reduceat(np.where(inverter_mask, self.group_members, -1), starts)
            active_converters: IntVec = np.where(data.active != 0)[0]
            active_returns: IntVec = data.F_dcn[active_converters]
            distinct_returns: BoolVec = (active_returns >= 0) & (active_returns != data.F[active_converters])
            converter_degree: IntVec = (np.bincount(data.F[active_converters], minlength=nc.nbus)
                                        + np.bincount(active_returns[distinct_returns], minlength=nc.nbus))
            active_branches: IntVec = np.where(nc.passive_branch_data.active != 0)[0]
            branch_degree: IntVec = (np.bincount(nc.passive_branch_data.F[active_branches], minlength=nc.nbus)
                                     + np.bincount(nc.passive_branch_data.T[active_branches], minlength=nc.nbus))
            return_index: IntVec = np.maximum(negative_buses, 0)
            isolated: BoolVec = ((converter_degree[positive_buses] == sizes) & (branch_degree[positive_buses] == 0)
                                 & ((negative_buses < 0) | ((converter_degree[return_index] == sizes)
                                                            & (branch_degree[return_index] == 0))))
            self.group_inverter: IntVec = np.where((sizes > 2) & shared & isolated & (inverter_count == 1),
                                                   inverter_indices, -1)
        else:
            self.group_ptr = np.array([0], dtype=int)
            self.control_group_ptr = np.array([0], dtype=int)
            self.group_inverter = np.zeros(0, dtype=int)
        # LCC resistive losses use bridge resistance, not VSC loss coefficients.
        base.limit_eligible[self.indices] = False
        base.loss_constant[self.indices] = 0.0
        base.loss_linear[self.indices] = 0.0
        base.loss_quadratic[self.indices] = 0.0

    def var2x(self) -> Vec:
        """Pack coupled variables followed by LCC firing and overlap angles.

        :return: Coupled Newton vector.
        """
        return np.concatenate((self.base.var2x(), self.alpha, self.overlap))

    def bridge(self) -> Tuple[np.ndarray, np.ndarray]:
        """Evaluate each station's bridge residuals and local derivatives.

        :return: Three equation groups and derivatives per station.
        """
        idx: IntVec = self.indices
        phases: np.ndarray = self.base.ac.bus_lookup[4 * self.base.ac_buses[idx, None] + np.arange(1, 4)]
        rotation: CxVec = np.exp(-2j * np.pi / 3.0 * np.arange(3))
        voltage_ac: Vec = np.abs(self.base.ac.V[phases] @ rotation.conj() / 3.0)
        voltage_return: Vec = np.zeros(len(idx))
        voltage_return[self.has_return] = self.base.voltage_dc[self.negative[self.has_return]]
        return lcc_bridge_equations(
            voltage_ac, self.base.voltage_dc[self.positive], voltage_return, self.positive_base,
            self.return_base, self.ac_base, self.base.converter_current[idx], self.base.reactive_ac[idx],
            self.alpha, self.overlap, self.direction, self.ratio, self.tap, self.reactance,
            self.resistance, self.bridges, self.nc.Sbase)

    def control_equations(self) -> Tuple[Vec, np.ndarray]:
        """Evaluate selected local or transferred-margin LCC controls and their derivatives.

        :return: Control residuals and seven-column derivatives in bridge order.
        """
        n: int = len(self.indices)
        sources: IntVec = self.margin_source[self.station_indices]
        is_remote: BoolVec = sources >= 0
        safe_sources: IntVec = np.maximum(sources, 0)
        source_rows: IntVec = np.where(is_remote, self.station_to_row[safe_sources], np.arange(n))
        vp: Vec = self.base.voltage_dc[self.positive[source_rows]]
        vn: Vec = np.zeros(n)
        source_has_return: BoolVec = self.has_return[source_rows]
        vn[source_has_return] = self.base.voltage_dc[self.negative[source_rows[source_has_return]]]
        source_pbase: Vec = self.positive_base[source_rows]
        source_rbase: Vec = self.return_base[source_rows]
        source_dir: Vec = self.direction[source_rows]
        voltage: Vec = vp - vn * source_rbase / source_pbase
        current: Vec = self.base.converter_current[self.indices[source_rows]]
        effective_control: IntVec = np.where(is_remote, self.original_control[safe_sources], self.control)
        effective_target: Vec = np.where(
            is_remote,
            self.original_order[safe_sources] * (1.0 - self.nc.converter_data.lcc_margin[safe_sources]),
            self.setpoint)
        control: Vec = np.zeros(n)
        jac: np.ndarray = np.zeros((n, 7))
        mask: BoolVec = effective_control == LccControlType.DcVoltage.idx()
        control[mask] = voltage[mask] - effective_target[mask] / source_pbase[mask]
        jac[mask, 1] = 1.0
        jac[mask, 2] = -source_rbase[mask] / source_pbase[mask]
        mask = effective_control == LccControlType.DcCurrent.idx()
        control[mask] = (-source_dir[mask] * current[mask]
                         - effective_target[mask] * source_pbase[mask] / self.nc.Sbase)
        jac[mask, 3] = -source_dir[mask]
        mask = effective_control == LccControlType.DcPower.idx()
        control[mask] = -voltage[mask] * current[mask] - effective_target[mask] / self.nc.Sbase
        jac[mask, 1] = -current[mask]
        jac[mask, 2] = current[mask] * source_rbase[mask] / source_pbase[mask]
        jac[mask, 3] = -voltage[mask]
        mask = effective_control == LccControlType.FiringAngle.idx()
        control[mask] = self.alpha[mask] - np.deg2rad(effective_target[mask])
        jac[mask, 5] = 1.0
        mask = effective_control == LccControlType.ExtinctionAngle.idx()
        control[mask] = np.pi - self.alpha[mask] - self.overlap[mask] - np.deg2rad(effective_target[mask])
        jac[mask, 5] = -1.0
        jac[mask, 6] = -1.0
        return control, jac

    def enforce_controls(self, logger: Logger) -> bool:
        """Apply LCC undervoltage switching, angle/tap limits, order redistribution and margin transfer.

        :param logger: Diagnostic logger for tap adjustments and margin transfers.
        :return: Whether any LCC control, setpoint, tap or margin source changed.
        """
        data = self.nc.converter_data
        idx: IntVec = self.station_indices
        k: int = len(idx)
        if k == 0:
            return False
        else:
            pass
        # Build scalar equivalent voltage/current arrays matching discrete_controls contracts.
        vm_eq: Vec = np.ones(self.nc.nbus)
        va_eq: Vec = np.zeros(self.nc.nbus)
        dc_buses: IntVec = self.base.dc.bus_indices
        vdc: Vec = self.base.voltage_dc
        vm_eq[dc_buses] = np.abs(vdc)
        va_eq[dc_buses] = np.where(vdc < 0.0, np.pi, 0.0)
        phases: np.ndarray = self.base.ac.bus_lookup[4 * self.base.ac_buses[self.indices, None] + np.arange(1, 4)]
        rotation: CxVec = np.exp(-2j * np.pi / 3.0 * np.arange(3))
        vm_eq[data.T[idx]] = np.abs(self.base.ac.V[phases] @ rotation.conj() / 3.0)
        current_eq: Vec = np.zeros(self.nc.nconv)
        current_eq[self.base.dc.converter_indices] = self.base.converter_current

        # 1. Coordinated DC undervoltage switching (DcPower -> DcCurrent) within each control group.
        changed_uv: BoolVec = switch_lcc_power_orders(
            self.group_members, self.control_group_ptr, data.lcc_mode, self.control_full,
            self.setpoint_full, data.lcc_switch_voltage, data.lcc_scheduled_voltage,
            data.F, data.F_dcn, self.nc.bus_data.Vnom, vm_eq, va_eq,
            LccControlType.DcPower.idx(), LccControlType.DcCurrent.idx())
        if np.any(changed_uv):
            for index in idx:
                if (self.original_control[index] == LccControlType.DcPower.idx()
                        and self.control_full[index] == LccControlType.DcCurrent.idx()):
                    self.original_order[index] = (abs(self.original_order[index])
                                                  / data.lcc_scheduled_voltage[index])
                    self.original_control[index] = LccControlType.DcCurrent.idx()
                else:
                    pass
            self.control[:] = self.control_full[idx]
            self.setpoint[:] = self.setpoint_full[idx]
            return True
        else:
            pass

        # 2. Transformer tap adjustment before releasing an LCC control at an angle limit.
        any_change: bool = False
        for row, index in enumerate(idx):
            angle: float = (self.alpha[row] if data.lcc_mode[index] > 0
                            else np.pi - self.alpha[row] - self.overlap[row])
            lower: float = data.lcc_angle_min[index]
            upper: float = data.lcc_angle_max[index]
            if angle < lower - 1e-7:
                bound: float = lower
                tap_direction: int = -1
            elif angle > upper + 1e-7:
                bound = upper
                tap_direction = 1
            else:
                bound = angle
                tap_direction = 0
            if tap_direction != 0:
                angle_control: int = (LccControlType.FiringAngle.idx() if data.lcc_mode[index] > 0
                                      else LccControlType.ExtinctionAngle.idx())
                current_control: int = int(self.control_full[index])
                tap: float = float(self.tap_full[index])
                next_tap: float = min(data.lcc_tap_max[index],
                                      max(data.lcc_tap_min[index], tap + tap_direction * data.lcc_tap_step[index]))
                reversed_step: bool = (self.tap_direction[row] != 0
                                       and tap_direction != self.tap_direction[row])
                if reversed_step and not self.tap_locked[row]:
                    self.tap_locked[row] = True
                    if tap_direction < 0:
                        self.tap_full[index] = self.tap_previous[row]
                        any_change = True
                    else:
                        pass
                elif (current_control != angle_control and not self.tap_locked[row]
                      and abs(next_tap - tap) > 1e-10):
                    self.tap_previous[row] = tap
                    self.tap_direction[row] = tap_direction
                    self.tap_full[index] = next_tap
                    any_change = True
                    logger.add_info("LCC transformer tap adjusted for angle limit",
                                    device=data.names[index], value=next_tap)
                elif tap_direction > 0 and current_control != angle_control:
                    # PSS/E ANGMX is a nominal tap-control target, not a hard valve limit.
                    pass
                elif current_control != angle_control or abs(np.deg2rad(self.setpoint_full[index]) - bound) > 1e-7:
                    self.control_full[index] = angle_control
                    self.setpoint_full[index] = np.rad2deg(bound)
                    self.margin_source[index] = -1
                    any_change = True
                    logger.add_warning("LCC control released at angle limit", device=data.names[index],
                                       value=self.setpoint_full[index])
                else:
                    pass
            else:
                pass
        if any_change:
            self.tap[:] = self.tap_full[idx]
            self.control[:] = self.control_full[idx]
            self.setpoint[:] = self.setpoint_full[idx]
            return True
        else:
            pass

        # 3. Shared-bus margin exchange on isolated multi-converter DC buses.
        blocked_groups: BoolVec = np.zeros(len(self.group_ptr) - 1, dtype=bool)
        changed_shared: BoolVec = select_shared_bus_lcc_margin(
            self.group_members, self.group_ptr, self.group_inverter, data.lcc_mode, data.lcc_pole,
            self.control_full, self.margin_source, data.lcc_margin, data.lcc_ratio, self.tap_full,
            data.lcc_reactance, data.lcc_resistance, data.lcc_bridges, data.lcc_angle_min,
            data.F, data.F_dcn, data.T, self.nc.bus_data.Vnom, self.nc.Sbase,
            vm_eq, va_eq, current_eq, self.original_control, self.original_order,
            self.s0, self.i0, self.y0, self.shunt, blocked_groups,
            LccControlType.FiringAngle.idx(), LccControlType.DcCurrent.idx(),
            LccControlType.DcPower.idx(), LccControlType.DcVoltage.idx())
        for index in np.flatnonzero(changed_shared):
            logger.add_info("LCC inverter regulates rectifier margin",
                            device=data.names[index], value=data.names[self.margin_source[index]])
        for group_index in np.flatnonzero(blocked_groups):
            first_member: int = self.group_members[self.group_ptr[group_index]]
            logger.add_warning("LCC rectifier margins cannot be met simultaneously",
                               device=data.names[first_member])
        if np.any(changed_shared):
            return True
        else:
            pass

        # 4. Feasible rectifier order redistribution within a pole group.
        changed_redist: bool = redistribute_lcc_orders(
            self.group_members, self.group_ptr, data.lcc_mode, data.lcc_pole, self.control_full,
            self.setpoint_full, data.lcc_margin, data.lcc_participation, data.F, data.F_dcn,
            self.nc.bus_data.Vnom, self.nc.Sbase, vm_eq, va_eq, current_eq,
            self.original_control, self.original_order, LccControlType.FiringAngle.idx(),
            LccControlType.DcPower.idx(), LccControlType.DcCurrent.idx())
        if changed_redist:
            self.setpoint[:] = self.setpoint_full[idx]
            return True
        else:
            pass

        # 5. Remote rectifier margin transfer for exhausted rectifiers.
        changed_remote: BoolVec = select_lcc_margin_source(
            self.group_members, self.group_ptr, data.lcc_mode, data.lcc_pole, self.control_full,
            self.original_control, self.original_order, data.lcc_margin, data.F, data.F_dcn,
            self.nc.bus_data.Vnom, self.nc.Sbase, vm_eq, va_eq, current_eq, self.margin_source,
            blocked_groups, LccControlType.FiringAngle.idx(), LccControlType.DcCurrent.idx(),
            LccControlType.DcPower.idx(), LccControlType.DcVoltage.idx())
        for index in np.flatnonzero(changed_remote):
            logger.add_info("LCC inverter regulates rectifier margin",
                            device=data.names[index], value=data.names[self.margin_source[index]])
        return bool(np.any(changed_remote))

    def update(self, x: Vec) -> Vec:
        """Evaluate mixed VSC/LCC equations with independent local controls.

        :param x: Coupled vector including firing and overlap angles.
        :return: Coupled residual including the two extra LCC bridge rows.
        """
        k: int = len(self.indices)
        n_base: int = len(self.base.var2x())
        if x.shape != (n_base + 2 * k,):
            raise ValueError("Mixed converter Newton vector has incorrect length")
        else:
            pass
        self.alpha[:] = x[n_base:n_base + k]
        self.overlap[:] = x[n_base + k:]
        residual: Vec = self.base.update(x[:n_base])
        bridge, _ = self.bridge()
        control, _ = self.control_equations()
        n_ac: int = self.base.ac.size()
        n_dc: int = len(self.base.dc_free)
        n: int = len(self.base.converter_current)
        # Replace generic VSC control and Q rows with the LCC's physical equations.
        residual[n_ac + n_dc + n + self.indices] = control
        residual[n_ac + n_dc + 2 * n + self.indices] = bridge[:, 2]
        # LCC resistive loss is proportional to squared valve current.
        loss: Vec = (2.0 * self.bridges * self.resistance * self.nc.Sbase / self.positive_base ** 2
                     * self.base.converter_current[self.indices] ** 2)
        residual[n_ac + n_dc + self.indices] += loss
        return np.concatenate((residual, bridge[:, 0], bridge[:, 1]))

    def jacobian(self, x: Vec) -> csc_matrix:
        """Assemble the mixed converter Jacobian with analytical LCC blocks.

        :param x: Coupled vector including firing and overlap angles.
        :return: Sparse CSC derivative matching the mixed residual.
        """
        self.update(x)
        base: CoupledVscAcDc3Ph = self.base
        k: int = len(self.indices)
        n: int = len(base.converter_current)
        n_ac: int = base.ac.size()
        n_dc: int = len(base.dc_free)
        n_base: int = len(base.var2x())
        n_total: int = n_base + 2 * k
        _, local = self.bridge()
        _, control = self.control_equations()
        phases: np.ndarray = base.ac.bus_lookup[4 * base.ac_buses[self.indices, None] + np.arange(1, 4)]
        phase_voltage: np.ndarray = base.ac.V[phases]
        rotation: CxVec = np.exp(-2j * np.pi / 3.0 * np.arange(3))
        u1: CxVec = phase_voltage @ rotation.conj() / 3.0
        projection: np.ndarray = u1.conj()[:, None] / np.abs(u1)[:, None] * rotation.conj()[None, :] / 3.0
        angle_change: np.ndarray = (projection * 1j * phase_voltage).real
        magnitude_change: np.ndarray = (projection * phase_voltage / base.ac.Vm[phases]).real
        angle_columns: np.ndarray = base.ac.lookup_angle[phases]
        magnitude_columns: np.ndarray = base.ac.lookup_magnitude[phases]
        magnitude_columns = np.where(magnitude_columns >= 0, magnitude_columns + len(base.ac.idx_dVa), -1)
        rows: np.ndarray = np.tile(np.broadcast_to(np.arange(k)[:, None], phases.shape).ravel(), 2)
        cols: np.ndarray = np.concatenate((angle_columns.ravel(), magnitude_columns.ravel()))
        values: np.ndarray = np.concatenate((angle_change.ravel(), magnitude_change.ravel()))
        valid: BoolVec = cols >= 0
        u: csc_matrix = csc_matrix((values[valid], (rows[valid], cols[valid])), shape=(k, n_total))
        dc_lookup: IntVec = np.full(len(base.voltage_dc), -1, dtype=int)
        dc_lookup[base.dc_free] = n_ac + np.arange(n_dc)
        vp_columns: IntVec = dc_lookup[self.positive]
        vn_columns: IntVec = dc_lookup[self.negative]
        station: IntVec = np.arange(k)
        keep_p: BoolVec = vp_columns >= 0
        keep_n: BoolVec = self.has_return & (vn_columns >= 0)
        vp: csc_matrix = csc_matrix((np.ones(np.count_nonzero(keep_p)), (station[keep_p], vp_columns[keep_p])),
                                     shape=(k, n_total))
        vn: csc_matrix = csc_matrix((np.ones(np.count_nonzero(keep_n)), (station[keep_n], vn_columns[keep_n])),
                                     shape=(k, n_total))
        current: csc_matrix = csc_matrix((np.ones(k), (station, n_ac + n_dc + self.indices)), shape=(k, n_total))
        reactive: csc_matrix = csc_matrix((np.ones(k), (station, n_ac + n_dc + 2 * n + self.indices)),
                                          shape=(k, n_total))
        alpha: csc_matrix = csc_matrix((np.ones(k), (station, n_base + station)), shape=(k, n_total))
        overlap: csc_matrix = csc_matrix((np.ones(k), (station, n_base + k + station)), shape=(k, n_total))
        # Build remote-source mappings for the control equation (equation 3) when margin is transferred.
        sources: IntVec = self.margin_source[self.station_indices]
        source_rows: IntVec = np.where(sources >= 0, self.station_to_row[np.maximum(sources, 0)], station)
        ctrl_vp_cols: IntVec = vp_columns[source_rows]
        ctrl_vn_cols: IntVec = vn_columns[source_rows]
        ctrl_keep_p: BoolVec = ctrl_vp_cols >= 0
        ctrl_keep_n: BoolVec = self.has_return[source_rows] & (ctrl_vn_cols >= 0)
        vp_ctrl: csc_matrix = csc_matrix(
            (np.ones(np.count_nonzero(ctrl_keep_p)), (station[ctrl_keep_p], ctrl_vp_cols[ctrl_keep_p])),
            shape=(k, n_total))
        vn_ctrl: csc_matrix = csc_matrix(
            (np.ones(np.count_nonzero(ctrl_keep_n)), (station[ctrl_keep_n], ctrl_vn_cols[ctrl_keep_n])),
            shape=(k, n_total))
        current_ctrl: csc_matrix = csc_matrix(
            (np.ones(k), (station, n_ac + n_dc + self.indices[source_rows])), shape=(k, n_total))
        # Each local derivative is diagonal in station order; sparse maps
        # scatter it into the shared AC and DC coordinates without device loops.
        deriv: np.ndarray = np.concatenate((local, control[:, None, :]), axis=1)
        blocks: list[csc_matrix] = list()
        for equation in range(4):
            d: np.ndarray = deriv[:, equation, :]
            vp_map: csc_matrix = vp_ctrl if equation == 3 else vp
            vn_map: csc_matrix = vn_ctrl if equation == 3 else vn
            curr_map: csc_matrix = current_ctrl if equation == 3 else current
            blocks.append((diags(d[:, 0]) @ u + diags(d[:, 1]) @ vp_map + diags(d[:, 2]) @ vn_map
                           + diags(d[:, 3]) @ curr_map + diags(d[:, 4]) @ reactive
                           + diags(d[:, 5]) @ alpha + diags(d[:, 6]) @ overlap).tocsc())
        local_jacobian: csc_matrix = vstack(blocks, format='csc')
        base_jacobian: csc_matrix = bmat([[base.jacobian(x[:n_base]), csc_matrix((n_base, 2 * k))],
                                           [csc_matrix((2 * k, n_base)), csc_matrix((2 * k, 2 * k))]], format='csc')
        reactive_rows: IntVec = n_ac + n_dc + 2 * n + self.indices
        control_rows: IntVec = n_ac + n_dc + n + self.indices
        keep: Vec = np.ones(n_total)
        keep[reactive_rows] = 0.0
        keep[control_rows] = 0.0
        target_rows: IntVec = np.concatenate((n_base + station, n_base + k + station,
                                               reactive_rows, control_rows))
        insert: csc_matrix = csc_matrix((np.ones(4 * k), (target_rows, np.arange(4 * k))),
                                         shape=(n_total, 4 * k))
        loss_derivative: Vec = (4.0 * self.bridges * self.resistance * self.nc.Sbase
                                / self.positive_base ** 2 * base.converter_current[self.indices])
        loss_rows: IntVec = n_ac + n_dc + self.indices
        loss: csc_matrix = csc_matrix((loss_derivative, (loss_rows, n_ac + n_dc + self.indices)),
                                       shape=(n_total, n_total))
        return (diags(keep, format='csc') @ base_jacobian + insert @ local_jacobian + loss).tocsc()


def compile_coupled_acdc_3ph(nc: NumericalCircuit, options: PowerFlowOptions, logger: Logger,
                            voltage_guess: CxVec | None = None,
                            bus_power: CxVec | None = None) -> CoupledVscAcDc3Ph | CoupledLccAcDc3Ph:
    """Prepare supported VSC/LCC coupled equations from one mixed circuit.

    Device and bus arrays preserve the original compiled ordering. Unsupported
    converter modes and remote controls are rejected until implemented rather
    than silently changed to a different operating model.

    :param nc: Compiled mixed AC/DC circuit with three-phase data.
    :param options: Power-flow settings.
    :param logger: Diagnostic logger.
    :param voltage_guess: Optional positive-sequence AC and signed DC voltage seeds.
    :param bus_power: Optional aggregate bus constant-power injections in system pu.
    :return: Coupled formulation with compiled topology and controls.
    :raises ValueError: If the circuit requires an unsupported converter control.
    """
    if np.any(nc.hvdc_data.active):
        raise ValueError("Legacy HVDC links are not yet supported in coupled three-phase power flow")
    else:
        pass
    dc: DcCurrentBalance3Ph = DcCurrentBalance3Ph(nc)
    indices: IntVec = dc.converter_indices
    data = nc.converter_data
    n: int = len(indices)
    if n == 0:
        raise ValueError("The coupled AC/DC formulation needs active converters")
    else:
        pass
    ac_buses: IntVec = np.flatnonzero(~nc.bus_data.is_dc & (nc.bus_data.active != 0))
    ac_lookup: IntVec = np.full(nc.nbus, -1, dtype=int)
    ac_lookup[ac_buses] = np.arange(len(ac_buses))
    converter_ac: IntVec = ac_lookup[data.T[indices]]
    if np.any(converter_ac < 0):
        raise ValueError("Converter AC terminal is not an active AC bus")
    else:
        pass
    if voltage_guess is not None and (voltage_guess.shape != (nc.nbus,) or np.any(~np.isfinite(voltage_guess))):
        raise ValueError("Invalid coupled AC/DC voltage guess")
    else:
        pass
    if bus_power is not None and (bus_power.shape != (nc.nbus,) or np.any(~np.isfinite(bus_power))):
        raise ValueError("Invalid coupled AC/DC bus power override")
    else:
        pass
    ac_nc: NumericalCircuit = nc.get_island(ac_buses, logger)
    qmax, qmin = ac_nc.get_reactive_power_limits()
    ac_voltage: CxVec = ac_nc.bus_data.Vbus if voltage_guess is None else voltage_guess[ac_buses]
    actual_power: CxVec = nc.get_power_injections_pu()
    selected_power: CxVec = actual_power if bus_power is None else bus_power
    additional_power: CxVec = selected_power[ac_buses] - actual_power[ac_buses]
    protected_buses: IntVec = np.union1d(converter_ac, np.flatnonzero(additional_power))
    ac: PfFullAcDc3Ph = PfFullAcDc3Ph(
        V0=expandVoltage3ph(ac_voltage), S0=expand3ph(selected_power[ac_buses]),
        Qmin=qmin, Qmax=qmax, nc=ac_nc, options=options, logger=logger, converter_buses=protected_buses,
        additional_Sbus=additional_power)
    c1: IntVec = data.control1_int[indices]
    c2: IntVec = data.control2_int[indices]
    v1: Vec = data.control1_val[indices]
    v2: Vec = data.control2_val[indices]
    is_vsc: BoolVec = data.lcc_mode[indices] == 0
    ac_q: BoolVec = (c1 == ConverterControlType.Qac.idx()) | (c2 == ConverterControlType.Qac.idx())
    ac_v: BoolVec = (c1 == ConverterControlType.Vm_ac.idx()) | (c2 == ConverterControlType.Vm_ac.idx())
    ac_droop: BoolVec = (c1 == ConverterControlType.Q_droop.idx()) | (c2 == ConverterControlType.Q_droop.idx())
    dc_v: BoolVec = (c1 == ConverterControlType.Vm_dc.idx()) | (c2 == ConverterControlType.Vm_dc.idx())
    dc_p: BoolVec = (c1 == ConverterControlType.Pdc.idx()) | (c2 == ConverterControlType.Pdc.idx())
    dc_droop: BoolVec = (c1 == ConverterControlType.Pdc_droop.idx()) | (c2 == ConverterControlType.Pdc_droop.idx())
    is_imax: BoolVec = (c1 == ConverterControlType.Imax.idx()) | (c2 == ConverterControlType.Imax.idx())
    ac_p: BoolVec = (c1 == ConverterControlType.Pac.idx()) | (c2 == ConverterControlType.Pac.idx())
    has_reactive: BoolVec = ac_q | ac_v | ac_droop
    has_active: BoolVec = dc_v | dc_p | dc_droop | ac_p
    imax_active: BoolVec = is_imax & has_reactive & ~has_active
    imax_reactive: BoolVec = is_imax & has_active & ~has_reactive
    if (np.any(is_vsc & ((ac_q.astype(int) + ac_v.astype(int) + ac_droop.astype(int)
                          + imax_reactive.astype(int)) != 1))
            or np.any(is_vsc & ((dc_v.astype(int) + dc_p.astype(int) + dc_droop.astype(int)
                                  + ac_p.astype(int) + imax_active.astype(int)) != 1))):
        raise ValueError("Unsupported VSC control combination for coupled three-phase power flow")
    else:
        pass
    ac_control: IntVec = np.where(ac_q, ConverterControlType.Qac.idx(),
                                   np.where(ac_v, ConverterControlType.Vm_ac.idx(), ConverterControlType.Q_droop.idx()))
    active_control: IntVec = np.where(dc_v, ConverterControlType.Vm_dc.idx(),
                                      np.where(dc_p, ConverterControlType.Pdc.idx(),
                                               np.where(dc_droop, ConverterControlType.Pdc_droop.idx(), ConverterControlType.Pac.idx())))
    ac_target: Vec = np.where(c1 == ac_control, v1, v2)
    active_target: Vec = np.where(c1 == active_control, v1, v2)
    ac_target = np.where(ac_q, ac_target / nc.Sbase, ac_target)
    active_target = np.where(dc_v | dc_droop, active_target, active_target / nc.Sbase)
    # Only local controls have their measured bus or converter at their own terminal.
    c1_bus: IntVec = data.control1_bus_idx[indices]
    c2_bus: IntVec = data.control2_bus_idx[indices]
    bus1_expected: IntVec = np.where(c1 == ConverterControlType.Vm_dc.idx(), data.F[indices], data.T[indices])
    bus2_expected: IntVec = np.where(c2 == ConverterControlType.Vm_dc.idx(), data.F[indices], data.T[indices])
    if (np.any(is_vsc & (c1_bus >= 0) & (c1_bus != bus1_expected))
            or np.any(is_vsc & (c2_bus >= 0) & (c2_bus != bus2_expected))
            or np.any(is_vsc & (data.control1_branch_idx[indices] >= 0)
                      & (data.control1_branch_idx[indices] != indices))
            or np.any(is_vsc & (data.control2_branch_idx[indices] >= 0)
                      & (data.control2_branch_idx[indices] != indices))
            or np.any(is_vsc & (data.ysvs[indices] != 0.0))):
        raise ValueError("Remote or susceptance-based VSC controls are not yet supported")
    else:
        pass
    dc_buses: IntVec = dc.bus_indices
    power: CxVec = selected_power[dc_buses]
    fixed_current: CxVec = nc.get_current_injections_pu()[dc_buses]
    admittance: CxVec = nc.get_admittance_injections_pu()[dc_buses]
    if np.any(power.imag != 0.0) or np.any(fixed_current.imag != 0.0) or np.any(admittance.imag != 0.0):
        raise ValueError("Reactive power, current, or admittance is not supported on DC buses")
    else:
        pass
    dc.conductance = (dc.conductance - diags(admittance.real, format='csc')).tocsc()
    voltage_dc: Vec = (nc.bus_data.Vbus[dc_buses].real.copy() if voltage_guess is None
                       else voltage_guess[dc_buses].real.copy())
    if not options.use_stored_guess and voltage_guess is None:
        voltage_dc[:] = 1.0
        lcc: IntVec = indices[~is_vsc]
        negative: IntVec = dc.bus_lookup[data.F[lcc[data.lcc_pole[lcc] < 0]]]
        positive: IntVec = dc.bus_lookup[data.F[lcc[data.lcc_pole[lcc] > 0]]]
        if np.intersect1d(negative, positive).size:
            raise ValueError("LCC stations specify incompatible polarities at one DC bus")
        else:
            pass
        voltage_dc[negative] = -1.0
        grounded: BoolVec = nc.bus_data.is_grounded[dc_buses]
        voltage_dc[grounded] = 0.0
    else:
        pass
    dc_free: IntVec = np.flatnonzero(~nc.bus_data.is_grounded[dc_buses])
    initial_current: Vec = np.full(n, -0.1)
    initial_current[~is_vsc] = -0.1 * data.lcc_mode[indices[~is_vsc]] * data.lcc_pole[indices[~is_vsc]]
    positive_voltage: Vec = np.asarray(dc.converter_incidence.T @ voltage_dc).ravel()
    active_initial: Vec = -positive_voltage * initial_current
    reactive_initial: Vec = np.where((ac_q | ac_droop) & is_vsc, ac_target, 0.1)
    droop_first: BoolVec = c1 == ConverterControlType.Q_droop.idx()
    droop_percent: Vec = np.where(droop_first, data.control1_val_droop[indices], data.control2_val_droop[indices])
    if np.any(is_vsc & ac_droop & ((droop_percent == 0.0) | ~np.isfinite(droop_percent))):
        raise ValueError("VSC reactive droop must be finite and nonzero")
    else:
        pass
    droop_slope: Vec = np.zeros(n)
    np.divide(data.rates[indices] * 100.0, droop_percent * nc.Sbase, out=droop_slope,
              where=ac_droop & is_vsc)
    droop_vset: Vec = np.where(droop_first, data.control1_droop_val[indices], data.control2_droop_val[indices])
    droop_vmin: Vec = np.where(droop_first, data.control1_droop_val_min[indices], data.control2_droop_val_min[indices])
    droop_vmax: Vec = np.where(droop_first, data.control1_droop_val_max[indices], data.control2_droop_val_max[indices])
    pdc_first: BoolVec = c1 == ConverterControlType.Pdc_droop.idx()
    pdc_percent: Vec = np.where(pdc_first, data.control1_val_droop[indices], data.control2_val_droop[indices])
    if np.any(is_vsc & dc_droop & ((pdc_percent == 0.0) | ~np.isfinite(pdc_percent))):
        raise ValueError("VSC DC-power droop must be finite and nonzero")
    else:
        pass
    pdc_slope: Vec = np.zeros(n)
    np.divide(data.rates[indices] * 100.0, pdc_percent * nc.Sbase, out=pdc_slope,
              where=dc_droop & is_vsc)
    pdc_vset: Vec = np.where(pdc_first, data.control1_droop_val[indices], data.control2_droop_val[indices])
    pdc_vmin: Vec = np.where(pdc_first, data.control1_droop_val_min[indices], data.control2_droop_val_min[indices])
    pdc_vmax: Vec = np.where(pdc_first, data.control1_droop_val_max[indices], data.control2_droop_val_max[indices])
    pdc_pmin: Vec = np.where(pdc_first, data.control1_val_min[indices], data.control2_val_min[indices]) / nc.Sbase
    pdc_pmax: Vec = np.where(pdc_first, data.control1_val_max[indices], data.control2_val_max[indices]) / nc.Sbase
    base: CoupledVscAcDc3Ph = CoupledVscAcDc3Ph(
        ac=ac, dc=dc, ac_buses=converter_ac, dc_free=dc_free, voltage_dc=voltage_dc,
        power_dc=power.real, current_dc=fixed_current.real, reactive_ac=reactive_initial,
        loss_constant=data.alpha1[indices], loss_linear=data.alpha2[indices], loss_quadratic=data.alpha3[indices],
        voltage_control=dc_v & is_vsc, dc_power_control=(dc_p | dc_droop) & is_vsc, control_target=active_target,
        converter_current=initial_current, active_ac=active_initial, ac_voltage_control=ac_v & is_vsc,
        reactive_target=ac_target, q_droop=ac_droop & is_vsc, q_droop_slope=droop_slope,
        q_droop_vset=droop_vset, q_droop_vmin=droop_vmin, q_droop_vmax=droop_vmax,
        pdc_droop=dc_droop & is_vsc, pdc_droop_slope=pdc_slope, pdc_droop_vset=pdc_vset,
        pdc_droop_vmin=pdc_vmin, pdc_droop_vmax=pdc_vmax, pdc_droop_pmin=pdc_pmin, pdc_droop_pmax=pdc_pmax,
        imax_active=imax_active & is_vsc, imax_reactive=imax_reactive & is_vsc,
        imax=data.rates[indices] / nc.Sbase, limit_eligible=is_vsc)
    if np.any(~is_vsc):
        return CoupledLccAcDc3Ph(base, nc)
    else:
        return base


def solve_coupled_acdc_3ph(problem: CoupledVscAcDc3Ph | CoupledLccAcDc3Ph,
                           options: PowerFlowOptions, logger: Logger) -> Tuple[bool, float, int]:
    """Solve coupled AC/DC equations with sparse Newton and backtracking.

    This numerical entry point does not yet update converter active limits or
    perform LCC margin transfer. The caller must enforce supported modes and
    report those operating states before publishing a full driver result.

    :param problem: Compiled mixed converter system.
    :param options: Newton tolerance and iteration settings.
    :param logger: Diagnostic logger.
    :return: Convergence flag, maximum residual and accepted step count.
    """
    if isinstance(problem, CoupledLccAcDc3Ph):
        base: CoupledVscAcDc3Ph = problem.base
    else:
        base = problem
    x: Vec = problem.var2x()
    residual: Vec = problem.update(x)
    error: float = max(float(np.max(np.abs(residual), initial=0.0)), base.ac.error)
    iteration: int = 0
    converged: bool = False
    while iteration <= options.max_iter:
        if np.isfinite(error) and error <= max(options.tolerance, options.controls_start_tolerance):
            q_changed: bool = options.control_Q and base.ac.positive_sequence.enforce_limits()
            facts_changed: bool = base.ac.facts.enforce_limits(base.ac.V)
            current_changed: bool = options.limit_i_vsc and base.enforce_current_limits()
            lcc_changed: bool = isinstance(problem, CoupledLccAcDc3Ph) and problem.enforce_controls(logger)
            if q_changed or facts_changed or current_changed or lcc_changed:
                # Control changes replace equations without changing the vector layout.
                residual = problem.update(x)
                error = max(float(np.max(np.abs(residual), initial=0.0)), base.ac.error)
            elif error <= options.tolerance:
                converged = True
                break
            else:
                pass
        else:
            pass
        if iteration >= options.max_iter:
            break
        else:
            pass
        try:
            step: Vec = np.asarray(spsolve(problem.jacobian(x), -residual))
        except (RuntimeError, ValueError) as failure:
            logger.add_error("Coupled AC/DC Newton Jacobian failed", value=str(failure))
            break
        if np.any(~np.isfinite(step)):
            logger.add_error("Coupled AC/DC Newton step is not finite")
            break
        else:
            pass
        scale: float = min(1.0, options.trust_radius)
        accepted: bool = False
        while scale >= 1e-8 and not accepted:
            trial: Vec = x + scale * step
            try:
                trial_residual: Vec = problem.update(trial)
                trial_error: float = max(float(np.max(np.abs(trial_residual), initial=0.0)), base.ac.error)
            except (ValueError, FloatingPointError):
                trial_error = np.inf
                trial_residual = residual
            if np.isfinite(trial_error) and trial_error < error:
                x = trial
                residual = trial_residual
                error = trial_error
                accepted = True
            else:
                scale *= 0.5
        if accepted:
            iteration += 1
        else:
            # Rejected trial evaluations mutate the formulation state; restore
            # the last accepted iterate before returning it to the caller.
            problem.update(x)
            logger.add_error("Coupled AC/DC Newton line search failed", value=error)
            break
    return converged, error, iteration
