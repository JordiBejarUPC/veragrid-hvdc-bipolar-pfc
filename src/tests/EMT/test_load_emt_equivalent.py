# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Static Load governance of its constant-impedance EMT equivalent.

A Load set to a constant-impedance equivalent derives its EMT block from its
own P/Q, PF voltage and connection when the EMT problem is built, like the
built-in EMT load of PowerFactory ElmLod. These tests drive the public
workflow: native grid, balanced or three-phase PF, EMT problem, DAE
trapezoidal run and native save/reopen.

NeutralStar is not exercised here: an EMT bus only carries a neutral when a
four-wire branch is connected to it (``get_bus_mask``), and no single-source
fixture can drive or ground that neutral, so it needs a four-wire network case.
"""

import zipfile
from pathlib import Path

import numpy as np
import pytest

import VeraGridEngine.api as gce
from VeraGridEngine.basic_structures import LogEntry, Logger
from VeraGridEngine.Devices.Dynamic.emt_template import EmtModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Devices.Events.emt_events_group import EmtEventsGroup
from VeraGridEngine.IO.file_open import FileOpen
from VeraGridEngine.IO.file_save import FileSave
from VeraGridEngine.Simulations.EMT.emt_options import EmtOptions
from VeraGridEngine.Simulations.EMT.emt_solver_factory import build_emt_solver
from VeraGridEngine.Simulations.EMT.problems.emt_problem_dae import EmtProblemDae, EmtTopologyError
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowDriver, PowerFlowOptions
from VeraGridEngine.Simulations.PowerFlow3ph.power_flow_driver_3ph import PowerFlowDriver3Ph
from VeraGridEngine.Templates.Emt.buses.bus_emt_template import get_bus_emt_template
from VeraGridEngine.Templates.Emt.line.pi_line_emt_template import get_pi_line_emt_template
from VeraGridEngine.Templates.Emt.load_characteristics.load_exponential_emt_template import get_exponential_load_emt
from VeraGridEngine.Templates.Emt.load_characteristics.load_RLC_emt_template import get_shunt_rlc_combo_emt_template
from VeraGridEngine.Templates.Emt.load_characteristics.load_zip_emt_template import get_load_ZIP_emt_template
from VeraGridEngine.Templates.Emt.synchronous_machines.thevenin_equivalent_emt_generator_template import (
    get_generator_thevenin_rl_emt_template_with_ref,
)
from VeraGridEngine.Templates.device_template_materialization import (
    RlcComboBlockTemplateDefinition,
    initialize_template_builder_from_block,
)
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Var
from VeraGridEngine.Utils.Symbolic.templates_common_functions import set_emt_model
from VeraGridEngine.enumerations import (
    BlockType,
    DynamicIntegrationMethod,
    EmtInitializationMethod,
    EmtInitializationStatus,
    EmtSolverTypes,
    EmtImpedanceEquivalent,
    RlcTopology,
    ShuntConnectionType,
    TheveninSourceVoltageMode,
    VarPowerFlowReferenceType,
)
from tests.EMT.test_emt_initialization_workflow import evaluate_algebraic_residual_inf
from tests.symbolic_block_roundtrip import roundtrip_block

FREQUENCY_HZ: float = 60.0
OMEGA: float = 2.0 * np.pi * FREQUENCY_HZ
SYSTEM_BASE_MVA: float = 100.0
LOAD_P_MW: float = 60.0
SAMPLES_PER_CYCLE: int = 128
STEP_S: float = 1.0 / (FREQUENCY_HZ * SAMPLES_PER_CYCLE)
HORIZON_S: float = 1.0 / FREQUENCY_HZ
SOLVER_TOLERANCE: float = 1.0e-8
ROTATION: np.ndarray = np.exp(2j * np.pi * np.array((0.0, -1.0, 1.0)) / 3.0)
PHASES: tuple[str, str, str] = ("A", "B", "C")
FIXED_MESSAGE: str = "EMT constant-impedance Load equivalent fixed at initialization from the PF operating point"
PHASE_MESSAGE: str = "EMT constant-impedance Load phase element"
BALANCED_SEED_MESSAGE: str = ("Unbalanced constant-impedance Load seeded by a balanced PF; "
                              "use a three-phase PF for a periodic EMT start")
CURRENT_KEYS: tuple[VarPowerFlowReferenceType, ...] = (
    VarPowerFlowReferenceType.i_A, VarPowerFlowReferenceType.i_B, VarPowerFlowReferenceType.i_C)
VOLTAGE_KEYS: tuple[VarPowerFlowReferenceType, ...] = (
    VarPowerFlowReferenceType.v_A, VarPowerFlowReferenceType.v_B, VarPowerFlowReferenceType.v_C)


class LoadRun:
    """Observed EMT run of one Load case.

    :ivar times: Simulation time grid in s.
    :ivar currents: Load injected ABC currents in pu, one column per phase.
    :ivar voltages: Bus ABC voltages in pu, one column per phase.
    :ivar phase_voltages: Solved PF ABC bus voltage phasors in pu.
    :ivar problem: Assembled EMT problem.
    """
    __slots__ = ("times", "currents", "voltages", "phase_voltages", "problem")

    def __init__(self, times: np.ndarray, currents: np.ndarray, voltages: np.ndarray,
                 phase_voltages: np.ndarray, problem: EmtProblemDae) -> None:
        """
        Store one run.

        :param times: Simulation time grid in s.
        :param currents: Load injected ABC currents in pu.
        :param voltages: Bus ABC voltages in pu.
        :param phase_voltages: Solved PF ABC voltage phasors in pu.
        :param problem: Assembled EMT problem.
        :return: None.
        """
        self.times: np.ndarray = times
        self.currents: np.ndarray = currents
        self.voltages: np.ndarray = voltages
        self.phase_voltages: np.ndarray = phase_voltages
        self.problem: EmtProblemDae = problem


def build_load_case(phase_p_mw: tuple[float, float, float], phase_q_mvar: tuple[float, float, float],
                    connection: ShuntConnectionType, equivalent: EmtImpedanceEquivalent,
                    three_phase: bool = False) -> gce.MultiCircuit:
    """Build one source bus feeding one static Load.

    The source owns a persisted Thevenin template. With a three-phase PF the
    source reconstructs each internal phase voltage, so an unbalanced operating
    point is periodic. The Load owns no EMT template.

    :param phase_p_mw: Load active power of phases A, B and C in MW.
    :param phase_q_mvar: Load reactive power of phases A, B and C in MVAr.
    :param connection: Load connection.
    :param equivalent: Load EMT equivalent selection.
    :param three_phase: Prepare the source for a three-phase PF seed.
    :return: Native grid.
    """
    grid: gce.MultiCircuit = gce.MultiCircuit(name="Load EMT equivalent", Sbase=SYSTEM_BASE_MVA, fbase=FREQUENCY_HZ)
    bus: gce.Bus = grid.add_bus(gce.Bus(name="Bus", Vnom=230.0, is_slack=True))
    generator: gce.Generator = grid.add_generator(bus, gce.Generator(
        name="Source", vset=1.02, Snom=500.0, r1=0.01, x1=0.25, r0=0.01, x0=0.25, r2=0.01, x2=0.25,
        freq=FREQUENCY_HZ))
    load: gce.Load = grid.add_load(bus, gce.Load(
        name="Load", P=sum(phase_p_mw), Q=sum(phase_q_mvar),
        P1=phase_p_mw[0], P2=phase_p_mw[1], P3=phase_p_mw[2],
        Q1=phase_q_mvar[0], Q2=phase_q_mvar[1], Q3=phase_q_mvar[2]))
    load.conn = connection
    load.emt_equivalent = equivalent
    mode: TheveninSourceVoltageMode = TheveninSourceVoltageMode.Phase if three_phase else TheveninSourceVoltageMode.Balanced
    source_template: EmtModelTemplate = get_generator_thevenin_rl_emt_template_with_ref(
        grid.var_factory, source_voltage_mode=mode)
    grid.add_emt_model(source_template)
    generator.emt_template = source_template
    return grid


def balanced_load_case(reactive_mvar: float, connection: ShuntConnectionType, equivalent: EmtImpedanceEquivalent,
                       active_mw: float = LOAD_P_MW) -> gce.MultiCircuit:
    """Build a balanced Load case.

    :param reactive_mvar: Total Load reactive power in MVAr.
    :param connection: Load connection.
    :param equivalent: Load EMT equivalent selection.
    :param active_mw: Total Load active power in MW.
    :return: Native grid.
    """
    return build_load_case((active_mw / 3.0, active_mw / 3.0, active_mw / 3.0),
                           (reactive_mvar / 3.0, reactive_mvar / 3.0, reactive_mvar / 3.0),
                           connection, equivalent)


def solve_power_flow(grid: gce.MultiCircuit, three_phase: bool) -> tuple[object, np.ndarray]:
    """Solve the PF and return its results and the ABC phasors of bus 0.

    :param grid: Native grid.
    :param three_phase: Use the three-phase PF.
    :return: PF results and ABC voltage phasors in pu.
    """
    options: PowerFlowOptions = PowerFlowOptions(
        solver_type=gce.SolverType.NR, retry_with_other_methods=False, tolerance=1e-12, max_iter=50,
        control_q=False)
    phase_voltages: np.ndarray
    if three_phase:
        driver3: PowerFlowDriver3Ph = PowerFlowDriver3Ph(grid, options)
        driver3.run()
        assert bool(driver3.results.converged)
        phase_voltages = np.array((driver3.results.voltage_A[0], driver3.results.voltage_B[0],
                                   driver3.results.voltage_C[0]), dtype=complex)
        return driver3.results, phase_voltages
    else:
        driver: PowerFlowDriver = PowerFlowDriver(grid, options)
        driver.run()
        assert bool(driver.results.converged)
        phase_voltages = complex(driver.results.voltage[0]) * ROTATION
        return driver.results, phase_voltages


def build_problem(grid: gce.MultiCircuit, three_phase: bool) -> tuple[EmtProblemDae, np.ndarray, EmtOptions]:
    """Solve the PF and build the explicitly initialized EMT problem.

    :param grid: Native grid.
    :param three_phase: Use the three-phase PF seed.
    :return: Problem, PF ABC voltage phasors and EMT options.
    """
    results: object
    phase_voltages: np.ndarray
    results, phase_voltages = solve_power_flow(grid, three_phase)
    options: EmtOptions = EmtOptions(
        time_step=STEP_S, simulation_time=HORIZON_S, tolerance=SOLVER_TOLERANCE,
        solver_type=EmtSolverTypes.StructuralCompiled,
        integration_method=DynamicIntegrationMethod.DaeTrapezoidal,
        initialization_method=EmtInitializationMethod.Explicit, verbose=0)
    problem: EmtProblemDae
    if three_phase:
        problem = EmtProblemDae(grid=grid, options=options, pf_results_3ph=results, logger=Logger())
    else:
        problem = EmtProblemDae(grid=grid, options=options, pf_results=results, logger=Logger())
    return problem, phase_voltages, options


def run_load_case(grid: gce.MultiCircuit, three_phase: bool = False) -> LoadRun:
    """Solve PF, build and initialize EMT, and integrate one cycle.

    :param grid: Native grid with exactly one bus and one Load.
    :param three_phase: Use the three-phase PF seed.
    :return: Observed run.
    """
    problem: EmtProblemDae
    phase_voltages: np.ndarray
    options: EmtOptions
    problem, phase_voltages, options = build_problem(grid, three_phase)
    assert problem.initialization_report is not None
    assert problem.initialization_report.status == EmtInitializationStatus.RESOLVED
    # The equivalent starts on its periodic orbit: no algebraic correction at t=0.
    assert evaluate_algebraic_residual_inf(problem) < SOLVER_TOLERANCE
    load: gce.Load = grid.loads[0]
    bus: gce.Bus = grid.buses[0]
    load_model: Block = problem.get_device_emt_model(load)
    current_indices: list[int] = list(problem.get_var_idx(load_model.external_mapping[key]) for key in CURRENT_KEYS)
    voltage_indices: list[int] = list(problem.get_var_idx(bus.emt_model.external_mapping[key]) for key in VOLTAGE_KEYS)
    problem.set_events_group(emt_events_group=EmtEventsGroup())
    solver = build_emt_solver(options=options, problem=problem, t0=0.0, t_end=HORIZON_S, h=STEP_S,
                              method=DynamicIntegrationMethod.DaeTrapezoidal)
    times: np.ndarray
    values: np.ndarray
    derivatives: np.ndarray
    initialized: bool
    converged: bool
    times, values, derivatives, initialized, converged = solver.simulate(boundary_updater=problem)
    assert initialized and converged and np.all(np.isfinite(values))
    return LoadRun(times=times, currents=values[:, current_indices], voltages=values[:, voltage_indices],
                   phase_voltages=phase_voltages, problem=problem)


def phase_powers_pu(phase_p_mw: tuple[float, float, float], phase_q_mvar: tuple[float, float, float]) -> np.ndarray:
    """Return the per-phase complex powers on the system base.

    :param phase_p_mw: Active powers in MW.
    :param phase_q_mvar: Reactive powers in MVAr.
    :return: Complex powers of phases A, B and C in pu.
    """
    return (np.array(phase_p_mw) + 1j * np.array(phase_q_mvar)) / SYSTEM_BASE_MVA


def expected_consumption_phasors(phase_voltages: np.ndarray, powers: np.ndarray,
                                 connection: ShuntConnectionType) -> np.ndarray:
    """Return the analytic 60 Hz ABC consumption currents of a constant-impedance Load.

    Each star phase, or each delta branch ``A->AB``, has
    ``Z = |V|^2 / (3 conj(S_phase))`` (ParaEMT/ElmLod convention on the phase
    current base), hence ``I = 3 conj(S_phase) / conj(V)``.

    :param phase_voltages: PF ABC voltage phasors in pu.
    :param powers: Per-phase complex powers in pu.
    :param connection: Load connection.
    :return: Consumption current phasors of phases A, B and C in pu.
    """
    if connection == ShuntConnectionType.Delta:
        branch_voltages: np.ndarray = phase_voltages - np.roll(phase_voltages, -1)
        branch_currents: np.ndarray = 3.0 * np.conj(powers) / np.conj(branch_voltages)
        consumption: np.ndarray = branch_currents - np.roll(branch_currents, 1)
    else:
        consumption = 3.0 * np.conj(powers) / np.conj(phase_voltages)
    return consumption


def model_component_values(problem: EmtProblemDae, model: Block, label: str) -> tuple[float, float | None, float | None]:
    """Read the runtime R and optional L and C of one equivalent branch.

    :param problem: Initialized EMT problem.
    :param model: Load EMT model.
    :param label: Branch label, ``A`` for star or ``AB`` for delta.
    :return: ``(R, L, C)`` with ``None`` for an absent component.
    """
    values: dict[str, float] = dict()
    owner: Block
    variable: Var
    for owner in model.get_all_blocks():
        for variable in owner.event_dict:
            if variable.name in (f"R_{label}", f"L_{label}", f"C_{label}"):
                values[variable.name[0]] = float(problem.event_params_values[problem.uid2idx_event_params[variable.uid]])
            else:
                pass
    return values["R"], values.get("L", None), values.get("C", None)


def branch_admittance(resistance: float, inductance: float | None, capacitance: float | None,
                      topology: RlcTopology, angular_frequency: float) -> complex:
    """Return the admittance of one R/L/C branch at one frequency.

    :param resistance: Resistance in pu.
    :param inductance: Inductance in pu/(rad/s), or ``None`` when absent.
    :param capacitance: Capacitance in pu*s, or ``None`` when absent.
    :param topology: Component arrangement.
    :param angular_frequency: Angular frequency in rad/s.
    :return: Complex admittance in pu.
    """
    if topology == RlcTopology.Series:
        impedance: complex = complex(resistance, 0.0)
        if inductance is None:
            pass
        else:
            impedance = impedance + 1j * angular_frequency * inductance
        if capacitance is None:
            pass
        else:
            impedance = impedance - 1j / (angular_frequency * capacitance)
        admittance: complex = 1.0 / impedance
    else:
        admittance = complex(1.0 / resistance, 0.0)
        if inductance is None:
            pass
        else:
            admittance = admittance - 1j / (angular_frequency * inductance)
        if capacitance is None:
            pass
        else:
            admittance = admittance + 1j * angular_frequency * capacitance
    return admittance


def analytic_admittance(branch_voltage_squared: float, power: complex, topology: RlcTopology,
                        harmonic: float) -> complex:
    """Return the independent P/Q-derived equivalent admittance at one harmonic.

    :param branch_voltage_squared: Squared PF branch voltage magnitude in pu.
    :param power: Phase complex power in pu.
    :param topology: Equivalent arrangement.
    :param harmonic: Frequency multiple of 60 Hz.
    :return: Complex admittance in pu.
    """
    fundamental: complex = 3.0 * np.conj(power) / branch_voltage_squared
    if topology == RlcTopology.Series:
        impedance: complex = 1.0 / fundamental
        if impedance.imag > 0.0:
            scaled: complex = complex(impedance.real, impedance.imag * harmonic)
        else:
            scaled = complex(impedance.real, impedance.imag / harmonic)
        admittance: complex = 1.0 / scaled
    else:
        if fundamental.imag < 0.0:
            admittance = complex(fundamental.real, fundamental.imag / harmonic)
        else:
            admittance = complex(fundamental.real, fundamental.imag * harmonic)
    return admittance


def topology_of(equivalent: EmtImpedanceEquivalent) -> RlcTopology:
    """Return the arrangement selected by one Load equivalent.

    :param equivalent: Constant-impedance selection.
    :return: Matching arrangement.
    """
    if equivalent == EmtImpedanceEquivalent.ConstantZSeries:
        return RlcTopology.Series
    else:
        return RlcTopology.Parallel


def assert_logged_elements(run: LoadRun, load: gce.Load, kinds: tuple[str, str, str]) -> None:
    """Require the fixed-at-initialization entry once and one element entry per phase.

    :param run: Observed run.
    :param load: Load under test.
    :param kinds: Expected element kind of phases A, B and C.
    :return: None.
    """
    fixed_count: int = 0
    entry: LogEntry
    for entry in run.problem.logger.entries:
        if entry.msg == FIXED_MESSAGE and entry.device == load.name:
            fixed_count += 1
            assert entry.device_property == "emt_equivalent"
            assert entry.value == load.emt_equivalent.name
        else:
            pass
    assert fixed_count == 1
    index: int
    for index in range(3):
        assert any(entry.msg == PHASE_MESSAGE and entry.device == load.name
                   and entry.device_property == f"phase {PHASES[index]}" and entry.value == kinds[index]
                   for entry in run.problem.logger.entries)


def assert_steady_currents(run: LoadRun, consumption: np.ndarray) -> None:
    """Require the analytic sinusoidal currents from t=0 over one cycle.

    :param run: Observed run.
    :param consumption: Expected consumption phasors of phases A, B and C.
    :return: None.
    """
    expected_currents: np.ndarray = np.sqrt(2.0) * np.imag(
        -consumption[None, :] * np.exp(1j * OMEGA * run.times[:, None]))
    peak: float = float(np.max(np.abs(expected_currents)))
    np.testing.assert_allclose(run.currents[0], expected_currents[0], rtol=0.0, atol=1.0e-6 * peak)
    assert float(np.max(np.abs(run.currents - expected_currents))) < 2.0e-3 * peak


@pytest.mark.parametrize("reactive_mvar,kind", ((25.0, "R-L"), (-25.0, "R-C"), (0.0, "R")))
@pytest.mark.parametrize("connection", (ShuntConnectionType.GroundedStar, ShuntConnectionType.FloatingStar,
                                        ShuntConnectionType.Delta))
@pytest.mark.parametrize("equivalent", (EmtImpedanceEquivalent.ConstantZParallel, EmtImpedanceEquivalent.ConstantZSeries))
def test_load_governs_constant_impedance_emt_equivalent(reactive_mvar: float, kind: str,
                                                        connection: ShuntConnectionType,
                                                        equivalent: EmtImpedanceEquivalent) -> None:
    """Check sizing, periodic startup and the 60/120 Hz behavior of the derived equivalent.

    :param reactive_mvar: Total Load reactive power in MVAr.
    :param kind: Expected equivalent per the Q sign rule.
    :param connection: Load connection.
    :param equivalent: Series or parallel equivalent.
    :return: None.
    """
    grid: gce.MultiCircuit = balanced_load_case(reactive_mvar, connection, equivalent)
    load: gce.Load = grid.loads[0]
    assert load.emt_template is None
    run: LoadRun = run_load_case(grid)
    topology: RlcTopology = topology_of(equivalent)
    assert_logged_elements(run, load, (kind, kind, kind))
    # The Load-governed block is not an editable direct-value combo.
    assert run.problem.get_device_emt_model(load).modal_template_kind is None
    assert run.problem.get_device_emt_model(load).modal_template_config is None

    # Runtime components reproduce the P/Q-derived admittance at 60 Hz and keep
    # their own topology at 120 Hz, where series and parallel differ.
    power: complex = complex(LOAD_P_MW, reactive_mvar) / 3.0 / SYSTEM_BASE_MVA
    voltage_squared: float = abs(run.phase_voltages[0]) ** 2 * (3.0 if connection == ShuntConnectionType.Delta else 1.0)
    label: str
    for label in (("AB", "BC", "CA") if connection == ShuntConnectionType.Delta else PHASES):
        resistance: float
        inductance: float | None
        capacitance: float | None
        resistance, inductance, capacitance = model_component_values(
            run.problem, run.problem.get_device_emt_model(load), label
        )
        harmonic: float
        for harmonic in (1.0, 2.0):
            modeled: complex = branch_admittance(resistance, inductance, capacitance, topology, harmonic * OMEGA)
            expected: complex = analytic_admittance(voltage_squared, power, topology, harmonic)
            assert abs(modeled - expected) <= 1.0e-6 * abs(expected)
        other: RlcTopology = RlcTopology.Parallel if topology == RlcTopology.Series else RlcTopology.Series
        at_120: complex = analytic_admittance(voltage_squared, power, topology, 2.0)
        other_at_120: complex = analytic_admittance(voltage_squared, power, other, 2.0)
        if reactive_mvar == 0.0:
            assert abs(at_120 - other_at_120) <= 1.0e-12 * abs(at_120)
        else:
            assert abs(at_120 - other_at_120) > 0.05 * abs(at_120)

    # Steady ABC currents follow the analytic sinusoid from t=0 onward.
    powers: np.ndarray = np.full(3, power)
    assert_steady_currents(run, expected_consumption_phasors(run.phase_voltages, powers, connection))
    expected_voltages: np.ndarray = np.sqrt(2.0) * np.imag(
        run.phase_voltages[None, :] * np.exp(1j * OMEGA * run.times[:, None]))
    assert float(np.max(np.abs(run.voltages - expected_voltages))) < 2.0e-3 * np.sqrt(2.0) * abs(run.phase_voltages[0])


@pytest.mark.parametrize("equivalent", (EmtImpedanceEquivalent.ConstantZParallel, EmtImpedanceEquivalent.ConstantZSeries))
def test_mixed_sign_phases_use_per_phase_elements(equivalent: EmtImpedanceEquivalent) -> None:
    """Give each phase its own element kind and start on the unbalanced PF3 orbit.

    Phase A consumes Q>0 (R-L), phase B Q<0 (R-C) and phase C Q=0 (R).

    :param equivalent: Series or parallel equivalent.
    :return: None.
    """
    phase_p: tuple[float, float, float] = (20.0, 20.0, 20.0)
    phase_q: tuple[float, float, float] = (20.0, -20.0, 0.0)
    grid: gce.MultiCircuit = build_load_case(phase_p, phase_q, ShuntConnectionType.GroundedStar, equivalent,
                                             three_phase=True)
    load: gce.Load = grid.loads[0]
    run: LoadRun = run_load_case(grid, three_phase=True)
    topology: RlcTopology = topology_of(equivalent)
    assert_logged_elements(run, load, ("R-L", "R-C", "R"))
    assert not any(entry.msg == BALANCED_SEED_MESSAGE for entry in run.problem.logger.entries)

    # Only the elements a phase needs exist, and each phase reproduces its own
    # P/Q at its own PF3 voltage.
    powers: np.ndarray = phase_powers_pu(phase_p, phase_q)
    present: tuple[tuple[bool, bool], ...] = ((True, False), (False, True), (False, False))
    index: int
    for index in range(3):
        resistance: float
        inductance: float | None
        capacitance: float | None
        resistance, inductance, capacitance = model_component_values(
            run.problem, run.problem.get_device_emt_model(load), PHASES[index]
        )
        assert (inductance is not None, capacitance is not None) == present[index]
        modeled: complex = branch_admittance(resistance, inductance, capacitance, topology, OMEGA)
        expected: complex = 3.0 * np.conj(powers[index]) / abs(run.phase_voltages[index]) ** 2
        assert abs(modeled - expected) <= 1.0e-6 * abs(expected)
    assert_steady_currents(run, expected_consumption_phasors(run.phase_voltages, powers,
                                                             ShuntConnectionType.GroundedStar))


@pytest.mark.parametrize("equivalent", (EmtImpedanceEquivalent.ConstantZParallel, EmtImpedanceEquivalent.ConstantZSeries))
def test_floating_star_mixed_q_starts_from_pf3_neutral(equivalent: EmtImpedanceEquivalent) -> None:
    """Match the periodic ABC currents of a floating star with unequal branch admittances.

    :param equivalent: Series or parallel equivalent.
    :return: None.
    """
    phase_p: tuple[float, float, float] = (20.0, 20.0, 20.0)
    phase_q: tuple[float, float, float] = (20.0, -20.0, 0.0)
    grid: gce.MultiCircuit = build_load_case(phase_p, phase_q, ShuntConnectionType.FloatingStar, equivalent,
                                             three_phase=True)
    results: object
    phase_voltages: np.ndarray
    results, phase_voltages = solve_power_flow(grid, three_phase=True)
    neutral: complex = complex(results.load_Vn[0])
    assert abs(neutral - complex(np.mean(phase_voltages))) > 0.1

    # The PF3 neutral gives the branch drops that reproduce prescribed power and KCL.
    powers: np.ndarray = phase_powers_pu(phase_p, phase_q)
    consumption: np.ndarray = expected_consumption_phasors(
        phase_voltages - neutral, powers, ShuntConnectionType.FloatingStar)
    assert abs(np.sum(consumption)) < SOLVER_TOLERANCE
    run: LoadRun = run_load_case(grid, three_phase=True)
    assert_steady_currents(run, consumption)
    assert float(np.max(np.abs(np.sum(run.currents, axis=1)))) < SOLVER_TOLERANCE


def test_balanced_pf_seed_of_unbalanced_load_is_logged() -> None:
    """Warn that a balanced PF cannot seed an unbalanced constant-impedance Load.

    :return: None.
    """
    grid: gce.MultiCircuit = build_load_case((20.0, 20.0, 20.0), (20.0, -20.0, 0.0),
                                             ShuntConnectionType.GroundedStar, EmtImpedanceEquivalent.ConstantZSeries)
    problem: EmtProblemDae
    phase_voltages: np.ndarray
    options: EmtOptions
    problem, phase_voltages, options = build_problem(grid, three_phase=False)
    assert any(entry.msg == BALANCED_SEED_MESSAGE and entry.device == grid.loads[0].name
               for entry in problem.logger.entries)


@pytest.mark.parametrize("equivalent", (EmtImpedanceEquivalent.ConstantZParallel, EmtImpedanceEquivalent.ConstantZSeries))
def test_zero_power_load_equivalent_is_open(equivalent: EmtImpedanceEquivalent) -> None:
    """Handle a zero-power Load as an open circuit instead of raising.

    :param equivalent: Series or parallel equivalent.
    :return: None.
    """
    grid: gce.MultiCircuit = balanced_load_case(0.0, ShuntConnectionType.GroundedStar, equivalent, active_mw=0.0)
    run: LoadRun = run_load_case(grid)
    assert_logged_elements(run, grid.loads[0], ("R", "R", "R"))
    assert float(np.max(np.abs(run.currents))) < 1.0e-9


def test_delta_load_with_one_phase_is_rejected() -> None:
    """Reject an invalid delta without initializing EMT at a different load demand.

    :return: None.
    """
    grid: gce.MultiCircuit = balanced_load_case(25.0, ShuntConnectionType.Delta, EmtImpedanceEquivalent.ConstantZSeries)
    load: gce.Load = grid.loads[0]
    load.phB = False
    load.phC = False
    with pytest.raises(EmtTopologyError) as error:
        build_problem(grid, three_phase=False)
    assert str(error.value) == (
        f"EMT constant-impedance delta Load '{load.name}' requires at least two active phases; found 1."
    )
    assert load.emt_model.empty()


def test_saved_after_run_keeps_only_selection(tmp_path: Path) -> None:
    """Persist only the Load selection: the derived block is rebuilt, never saved.

    :param tmp_path: Native archive directory.
    :return: None.
    """
    original: gce.MultiCircuit = balanced_load_case(25.0, ShuntConnectionType.GroundedStar,
                                                    EmtImpedanceEquivalent.ConstantZSeries)
    first: LoadRun = run_load_case(original)
    assert not first.problem.get_device_emt_model(original.loads[0]).empty()
    assert original.loads[0].emt_model.empty()
    path: Path = tmp_path / "load-emt-equivalent.veragrid"
    assert not FileSave(circuit=original, file_name=str(path)).save().has_errors()
    archive: zipfile.ZipFile
    with zipfile.ZipFile(path) as archive:
        member: str
        for member in archive.namelist():
            assert b"constant_z_emt" not in archive.read(member), member
    loaded: gce.MultiCircuit | None = FileOpen(str(path)).open()
    assert loaded is not None
    assert loaded.loads[0].emt_equivalent == EmtImpedanceEquivalent.ConstantZSeries
    assert loaded.loads[0].conn == ShuntConnectionType.GroundedStar
    assert loaded.loads[0].emt_template is None
    assert loaded.loads[0].emt_model.empty()
    second: LoadRun = run_load_case(loaded)
    np.testing.assert_allclose(second.times, first.times, rtol=0.0, atol=1.0e-15)
    np.testing.assert_allclose(second.currents, first.currents, rtol=0.0, atol=1.0e-10)


def factory_counts(grid: gce.MultiCircuit) -> tuple[int, int, int]:
    """Count the circuit factory variables, derivative variables and saved connections.

    :param grid: Native grid.
    :return: Counts of variables, derivative variables and connections.
    """
    connections: int = 0
    records: list
    for records in grid.var_factory.get_connections_dict().values():
        connections += len(records)
    return (len(grid.var_factory.get_vars_dict()), len(grid.var_factory.get_diff_var_dict()), connections)


def test_repeated_builds_do_not_grow_circuit_factory() -> None:
    """Rebuild the equivalent without adding circuit variables or bus connections.

    :return: None.
    """
    grid: gce.MultiCircuit = balanced_load_case(-25.0, ShuntConnectionType.GroundedStar,
                                                EmtImpedanceEquivalent.ConstantZParallel)
    before: tuple[int, int, int] = factory_counts(grid)
    first: LoadRun = run_load_case(grid)
    after_first: tuple[int, int, int] = factory_counts(grid)
    second: LoadRun = run_load_case(grid)
    after_second: tuple[int, int, int] = factory_counts(grid)
    assert before == after_first == after_second
    np.testing.assert_allclose(second.currents, first.currents, rtol=0.0, atol=1.0e-10)


@pytest.mark.parametrize("from_template", (True, False))
def test_switching_back_to_template_preserves_model(from_template: bool) -> None:
    """Keep the assigned template or user model intact across a derived equivalent.

    :param from_template: Assign the model through a template, otherwise as a user model.
    :return: None.
    """
    grid: gce.MultiCircuit = balanced_load_case(25.0, ShuntConnectionType.GroundedStar, EmtImpedanceEquivalent.Template)
    load: gce.Load = grid.loads[0]
    assert gce.Load().emt_equivalent == EmtImpedanceEquivalent.Template
    legacy: EmtModelTemplate = get_shunt_rlc_combo_emt_template(
        grid.var_factory, include_r=True, include_l=True, include_c=False)
    if from_template:
        grid.add_emt_model(legacy)
        load.emt_template = legacy
    else:
        set_emt_model(device=load, model=legacy.block, var_factory=grid.var_factory)
    model: Block = load.emt_model
    before: dict = model.to_dict()
    run: LoadRun = run_load_case(grid)
    assert load.emt_model is model and model.to_dict() == before
    assert not any(entry.msg == FIXED_MESSAGE for entry in run.problem.logger.entries)
    # The default parallel R-L shunt draws the PF power at 60 Hz.
    powers: np.ndarray = np.full(3, complex(LOAD_P_MW, 25.0) / 3.0 / SYSTEM_BASE_MVA)
    consumption: np.ndarray = expected_consumption_phasors(run.phase_voltages, powers, ShuntConnectionType.GroundedStar)
    expected_currents: np.ndarray = np.sqrt(2.0) * np.imag(
        -consumption[None, :] * np.exp(1j * OMEGA * run.times[:, None]))
    assert float(np.max(np.abs(run.currents - expected_currents))) < 2.0e-3 * float(np.max(np.abs(expected_currents)))
    # A derived equivalent is used for the run but never replaces the model.
    load.emt_equivalent = EmtImpedanceEquivalent.ConstantZSeries
    derived: LoadRun = run_load_case(grid)
    assert derived.problem.initialization_report is not None
    assert derived.problem.get_device_emt_model(load) is not model
    assert load.emt_model is model
    assert load.get_snapshot_value(load.registered_properties["emt_model"]) is model
    assert model.to_dict() == before
    load.emt_equivalent = EmtImpedanceEquivalent.Template
    assert load.emt_model is model and model.to_dict() == before
    if from_template:
        assert load.emt_template is legacy
    else:
        assert load.emt_template is None
    restored: LoadRun = run_load_case(grid)
    np.testing.assert_allclose(restored.currents, run.currents, rtol=0.0, atol=1.0e-10)


@pytest.mark.parametrize("topology", (RlcTopology.Parallel, RlcTopology.Series))
def test_rlc_combo_topology_recovers_after_block_roundtrip(topology: RlcTopology) -> None:
    """Recover the combo topology from a persisted block, as the dynamic editor does.

    :param topology: Authored topology.
    :return: None.
    """
    builder: RlcComboBlockTemplateDefinition = RlcComboBlockTemplateDefinition(VarFactory())
    assert builder.get_value("topology") == RlcTopology.Parallel
    builder.params_dict["topology"].value = topology
    template: EmtModelTemplate = builder.eval()
    restored: Block = roundtrip_block(template.block)
    recovered: RlcComboBlockTemplateDefinition = RlcComboBlockTemplateDefinition(VarFactory())
    initialize_template_builder_from_block(builder=recovered, block=restored, block_type=BlockType.RLC_COMBO_EMT)
    assert recovered.get_value("topology") == topology
    if topology == RlcTopology.Parallel:
        # The default keeps the existing combo declaration without new metadata.
        assert template.block.modal_template_config is None
    else:
        assert template.block.modal_template_kind == "rlc_combo_emt"
        assert template.block.modal_template_config == dict((("topology", "Series"),))


