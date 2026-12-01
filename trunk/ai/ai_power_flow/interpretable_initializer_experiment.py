"""Compare interpretable voltage initializers on development and held-out grids.

Run this file with VeraGrid's Python environment. It never writes grid data or
uses solved voltages to construct an initial guess.
"""

from pathlib import Path
from time import perf_counter

import numpy as np
import torch
from scipy.sparse import csc_matrix
from scipy.sparse.csgraph import connected_components
from scipy.sparse.linalg import spsolve
import VeraGridEngine.api as vg
from VeraGridEngine.DataStructures.numerical_circuit import NumericalCircuit
from VeraGridEngine.Simulations.PowerFlow.NumericalMethods.common_functions import compute_power, compute_zip_power
from VeraGridEngine.Simulations.PowerFlow.power_flow_options import PowerFlowOptions
from VeraGridEngine.Simulations.PowerFlow.power_flow_results import PowerFlowResults
from VeraGridEngine.Simulations.PowerFlow.power_flow_worker import multi_island_pf_nc
from VeraGridEngine.Topology.simulation_indices import SimulationIndices
from VeraGridEngine.enumerations import SolverType
from trunk.ai.ai_power_flow.general_purpose_power_flow_gnn import (
    GeneralPurposeTypedGNNSolver, GraphSpec, MultiGridDataset, StatelessAcPowerFlowPhysics,
    map_veragrid_bus_types, train_general_purpose_solver, validate_clean_room_compatibility,
)


class Measurement:
    """Measurements from one initializer and one Newton solve."""

    __slots__ = ("initial_mismatch", "initial_voltage", "converged", "iterations", "newton_seconds", "total_seconds", "voltage")

    def __init__(self, initial_mismatch: float, initial_voltage: np.ndarray, result: PowerFlowResults,
                 newton_seconds: float, total_seconds: float) -> None:
        """Store solver outcomes and comparable wall-clock timings.

        :param initial_mismatch: Initial AC residual infinity norm in per unit.
        :param initial_voltage: Initial voltage before the Newton solve.
        :param result: VeraGrid Newton result.
        :param newton_seconds: Time spent in the Newton call.
        :param total_seconds: Initializer and Newton time, excluding compilation.
        """
        self.initial_mismatch: float = initial_mismatch
        self.initial_voltage: np.ndarray = initial_voltage.copy()
        self.converged: bool = bool(result.converged)
        self.iterations: int = int(result.iterations)
        self.newton_seconds: float = newton_seconds
        self.total_seconds: float = total_seconds
        self.voltage: np.ndarray = result.voltage.copy()


def ac_mismatch(nc: NumericalCircuit, voltage: np.ndarray) -> float:
    """Evaluate the ordinary PQ/PV AC equations at a candidate voltage.

    :param nc: Compiled connected AC circuit with PQ, PV and slack buses.
    :param voltage: Initial complex voltage in bus order.
    :return: Infinity norm of specified P and Q equation residuals, in per unit.
    """
    indices: SimulationIndices = nc.get_simulation_indices()
    power: np.ndarray = compute_power(nc.get_admittance_matrices().Ybus, voltage)
    specified: np.ndarray = compute_zip_power(nc.get_power_injections_pu(), nc.get_current_injections_pu(),
                                              nc.get_admittance_injections_pu(), np.abs(voltage))
    mismatch: np.ndarray = power - specified
    residual: np.ndarray = np.concatenate((mismatch[indices.no_slack].real, mismatch[indices.pq].imag))
    return float(np.max(np.abs(residual))) if residual.size else 0.0


def candidate_voltage(nc: NumericalCircuit, damping: float, initial_voltage: np.ndarray | None = None) -> np.ndarray:
    """Apply a damped Q-to-voltage correction to VeraGrid's linear PF guess.

    :param nc: Compiled connected AC circuit.
    :param damping: Fixed correction multiplier selected on development grids.
    :param initial_voltage: Optional explicit starting voltage for the linear solve.
    :return: Complex bus-voltage guess; slack and PV magnitudes are unchanged.
    """
    # Reuse the same linear power flow VeraGrid uses for angle initialization.
    linear_options: PowerFlowOptions = PowerFlowOptions(solver_type=SolverType.Linear,
                                                        retry_with_other_methods=False)
    linear_result: PowerFlowResults = multi_island_pf_nc(nc=nc, options=linear_options, V_guess=initial_voltage)
    if not linear_result.converged or not np.all(np.isfinite(linear_result.voltage)):
        raise ValueError("Linear power flow failed to produce a finite initial guess")
    else:
        pass
    voltage: np.ndarray = linear_result.voltage.copy()
    indices: SimulationIndices = nc.get_simulation_indices()
    if damping != 0.0 and indices.pq.size:
        # The fast-decoupled approximation relates reactive mismatch to PQ voltage changes.
        admittance: csc_matrix = nc.get_admittance_matrices().Ybus
        specified: np.ndarray = compute_zip_power(nc.get_power_injections_pu(), nc.get_current_injections_pu(),
                                                  nc.get_admittance_injections_pu(), np.abs(voltage))
        mismatch: np.ndarray = specified.imag - compute_power(admittance, voltage).imag
        reduced: csc_matrix = (-admittance.imag)[indices.pq, :][:, indices.pq]
        delta: np.ndarray = np.asarray(spsolve(reduced, mismatch[indices.pq] / np.abs(voltage[indices.pq])))
        if not np.all(np.isfinite(delta)):
            raise ValueError("Reactive correction produced non-finite values")
        else:
            pass
        magnitude: np.ndarray = np.abs(voltage)
        # Bound the heuristic step so difficult cases cannot start at negative magnitudes.
        magnitude[indices.pq] = np.clip(magnitude[indices.pq] + damping * delta, 0.8, 1.2)
        voltage = magnitude * np.exp(1j * np.angle(voltage))
    else:
        pass
    return voltage


def measure(nc: NumericalCircuit, damping: float | None,
            model: GeneralPurposeTypedGNNSolver | None = None) -> Measurement:
    """Measure an initializer and a Newton solve on the same compiled circuit.

    :param nc: Compiled snapshot; network compilation is outside the timing.
    :param damping: None for VeraGrid's original guess, zero for linear PF.
    :param model: Trained VeraGrid GNN, or None for a numerical initializer.
    :return: Residual, convergence, iteration count, timings and final voltage.
    """
    start: float = perf_counter()
    if model is not None:
        guess: np.ndarray = predict_gnn(nc, model)
    else:
        if damping is None:
            guess = nc.bus_data.Vbus.copy()
        else:
            guess = candidate_voltage(nc, damping)
    initializer_seconds: float = perf_counter() - start
    initial: float = ac_mismatch(nc, guess)
    options: PowerFlowOptions = PowerFlowOptions(solver_type=SolverType.NR, retry_with_other_methods=False,
                                                  control_q=False, control_taps_modules=False,
                                                  control_taps_phase=False, control_remote_voltage=False)
    # Supplying the guess explicitly keeps PV setpoints in the compiled circuit intact.
    solve_start: float = perf_counter()
    result: PowerFlowResults = multi_island_pf_nc(nc=nc, options=options, V_guess=guess)
    stop: float = perf_counter()
    return Measurement(initial_mismatch=initial, initial_voltage=guess, result=result, newton_seconds=stop - solve_start,
                       total_seconds=initializer_seconds + stop - solve_start)


def make_scenario(path: Path, scale: float, outage: int) -> NumericalCircuit:
    """Load one grid, scale demands, apply one line outage and compile it.

    :param path: Input grid file.
    :param scale: Multiplicative active and reactive load factor.
    :param outage: Line index, or -1 for no outage.
    :return: Compiled numerical circuit.
    """
    circuit: vg.MultiCircuit = vg.open_file(str(path))
    for load in circuit.get_loads():
        load.P *= scale
        load.Q *= scale
    if outage >= 0:
        if not circuit.get_lines()[outage].active:
            raise ValueError(f"Line already inactive: {path.name}, outage={outage}")
        else:
            pass
        circuit.get_lines()[outage].active = False
    else:
        pass
    nc: NumericalCircuit = vg.compile_numerical_circuit_at(circuit)
    indices: SimulationIndices = nc.get_simulation_indices()
    active: np.ndarray = np.flatnonzero(nc.passive_branch_data.active)
    # Only connected classical AC cases are within this experiment's residual definition.
    endpoints: np.ndarray = np.concatenate((nc.passive_branch_data.F[active], nc.passive_branch_data.T[active]))
    reverse: np.ndarray = np.concatenate((nc.passive_branch_data.T[active], nc.passive_branch_data.F[active]))
    topology: csc_matrix = csc_matrix((np.ones(endpoints.size), (endpoints, reverse)), shape=(nc.nbus, nc.nbus))
    components: int = int(connected_components(topology, directed=False, return_labels=False))
    if (components != 1 or indices.vd.size != 1 or indices.p.size or indices.pqv.size
            or nc.nhvdc or nc.nconv or np.any(nc.bus_data.is_dc) or np.any(nc.passive_branch_data.dc[active])):
        raise ValueError(f"Scenario outside connected classical AC scope: {path.name}, outage={outage}")
    else:
        pass
    # The full-circuit admittance builder includes inactive branches; the solver
    # first slices active islands, so use that same electrical network here.
    islands: list[NumericalCircuit] = nc.split_into_islands(ignore_single_node_islands=False)
    if len(islands) != 1 or not np.array_equal(islands[0].bus_data.original_idx, np.arange(nc.nbus)):
        raise ValueError(f"Unsupported island ordering: {path.name}, outage={outage}")
    else:
        pass
    return islands[0]


def graph_from_circuit(nc: NumericalCircuit) -> GraphSpec:
    """Build the existing VeraGrid GNN's graph from an active island.

    :param nc: Compiled active island in original bus order.
    :return: CPU graph in the solver's native schema.
    """
    # The existing GNN physics explicitly rejects features it cannot represent.
    validate_clean_room_compatibility(nc)
    if np.any(nc.passive_branch_data.vector_group_number != 0):
        raise ValueError("The GNN graph does not encode transformer vector-group shifts")
    else:
        pass
    branch = nc.passive_branch_data
    shunt: np.ndarray = nc.get_Yshunt_bus_pu()
    graph: GraphSpec = GraphSpec(
        from_bus=torch.tensor(branch.F, dtype=torch.long), to_bus=torch.tensor(branch.T, dtype=torch.long),
        r=torch.tensor(branch.R, dtype=torch.float32), x=torch.tensor(branch.X, dtype=torch.float32),
        b=torch.tensor(branch.B, dtype=torch.float32),
        tap=torch.tensor(nc.active_branch_data.tap_module, dtype=torch.float32),
        shift=torch.tensor(nc.active_branch_data.tap_angle, dtype=torch.float32),
        g_shunt_bus=torch.tensor(shunt.real, dtype=torch.float32),
        b_shunt_bus=torch.tensor(shunt.imag, dtype=torch.float32),
        bus_type=torch.tensor(map_veragrid_bus_types(nc.bus_data.bus_types), dtype=torch.long),
        n_bus=nc.nbus, n_branch=nc.nbr)
    graph.validate()
    return graph


def make_gnn_dataset(nc: NumericalCircuit, solved_voltage: np.ndarray, name: str) -> MultiGridDataset:
    """Package one snapshot for the existing GNN without solved input injections.

    :param nc: Compiled active island.
    :param solved_voltage: Reference target, never used as an input feature.
    :param name: Scenario label.
    :return: One-snapshot training or inference dataset.
    """
    # ZIP injections are known from the circuit and evaluated at the initial voltage.
    guess: np.ndarray = nc.bus_data.Vbus.copy()
    injection: np.ndarray = compute_zip_power(nc.get_power_injections_pu(), nc.get_current_injections_pu(),
                                               nc.get_admittance_injections_pu(), np.abs(guess))
    indices: SimulationIndices = nc.get_simulation_indices()
    reference: np.ndarray = np.zeros(nc.nbus, dtype=complex)
    reference[indices.vd] = guess[indices.vd]
    dataset: MultiGridDataset = MultiGridDataset(
        name=name, graph=graph_from_circuit(nc),
        vr_true=torch.tensor(solved_voltage.real[None, :], dtype=torch.float32),
        vi_true=torch.tensor(solved_voltage.imag[None, :], dtype=torch.float32),
        vref=torch.tensor(reference[None, :], dtype=torch.complex64),
        vr_init=torch.tensor(guess.real[None, :], dtype=torch.float32),
        vi_init=torch.tensor(guess.imag[None, :], dtype=torch.float32),
        pinj=torch.tensor(injection.real[None, :], dtype=torch.float32),
        qinj=torch.tensor(injection.imag[None, :], dtype=torch.float32),
        branch_active=torch.ones((1, nc.nbr), dtype=torch.float32),
        time_array=np.zeros(1), unix_time=torch.zeros(1, dtype=torch.int64),
        time_features=torch.zeros((1, 4), dtype=torch.float32), n_time=1)
    return dataset


def predict_gnn(nc: NumericalCircuit, model: GeneralPurposeTypedGNNSolver) -> np.ndarray:
    """Predict a snapshot with the existing VeraGrid GNN.

    :param nc: Compiled active island.
    :param model: Trained CPU model.
    :return: Complex guess with prescribed slack and PV voltages restored.
    """
    dataset: MultiGridDataset = make_gnn_dataset(nc, np.zeros(nc.nbus, dtype=complex), "inference")
    with torch.no_grad():
        vr, vi = model(graph=dataset.graph, pinj_tn=dataset.pinj, qinj_tn=dataset.qinj,
                       branch_active_tm=dataset.branch_active, vref_tn=dataset.vref,
                       vr_init_tn=dataset.vr_init, vi_init_tn=dataset.vi_init,
                       time_features_tk=dataset.time_features)
    voltage: np.ndarray = vr[0].numpy().astype(float) + 1j * vi[0].numpy().astype(float)
    indices: SimulationIndices = nc.get_simulation_indices()
    # Newton must solve the same PV setpoints and reference as the other methods.
    voltage[indices.pv] = np.abs(nc.bus_data.Vbus[indices.pv]) * np.exp(1j * np.angle(voltage[indices.pv]))
    voltage[indices.vd] = nc.bus_data.Vbus[indices.vd]
    if not np.all(np.isfinite(voltage)):
        raise ValueError("GNN produced non-finite voltages")
    else:
        pass
    return voltage


def main() -> None:
    """Select a correction on development cases and evaluate on separate grids."""
    folder: Path = Path(__file__).resolve().parent / "files"
    development: tuple[str, ...] = ("case14.matpower", "case_ieee30.matpower")
    held_out: tuple[str, ...] = ("IEEE39_1W.gridcal", "case89pegase.matpower")
    damping_values: np.ndarray = np.array([0.0, 0.5, 1.0])
    development_scores: np.ndarray = np.zeros(damping_values.size)
    development_count: int = 0
    datasets: list[MultiGridDataset] = list()

    # Candidate selection sees only the development circuits and their initial residuals.
    for name in development:
        for scale in (0.8, 1.0, 1.2):
            for outage in (-1, 0, 1):
                nc: NumericalCircuit = make_scenario(folder / name, scale, outage)
                for idx, damping in enumerate(damping_values):
                    development_scores[idx] += ac_mismatch(nc, candidate_voltage(nc, float(damping)))
                reference: Measurement = measure(nc, None)
                if not reference.converged:
                    raise ValueError(f"Development reference did not converge: {name}, outage={outage}")
                else:
                    pass
                datasets.append(make_gnn_dataset(nc, reference.voltage, f"{name}:{scale}:{outage}"))
                development_count += 1
    development_scores /= development_count
    selected: float = float(damping_values[int(np.argmin(development_scores))])
    print(f"Development initial mismatch means: {development_scores}; selected damping={selected:g}")

    # Train the actual VeraGrid model only on solved development snapshots.
    torch.manual_seed(0)
    torch.set_num_threads(1)
    model: GeneralPurposeTypedGNNSolver = GeneralPurposeTypedGNNSolver(embed_dim=16, msg_hidden=32,
                                                                       tgn_layers=2, msg_steps=1)
    physics: StatelessAcPowerFlowPhysics = StatelessAcPowerFlowPhysics()
    train_general_purpose_solver(solver=model, physics=physics, datasets=datasets, window=1, steps=100,
                                 graphs_per_step=2, lr=0.001, w_v=1.0, w_pf=0.0,
                                 w_branch_p=0.0, w_branch_q=0.0, verbose_every=50, seed=0)
    model.eval()

    # Check the correction respects the meaning of voltage-controlled buses.
    check_nc: NumericalCircuit = make_scenario(folder / development[0], 1.0, 0)
    check_indices: SimulationIndices = check_nc.get_simulation_indices()
    linear_voltage: np.ndarray = candidate_voltage(check_nc, 0.0)
    corrected_voltage: np.ndarray = candidate_voltage(check_nc, selected)
    np.testing.assert_allclose(np.angle(corrected_voltage), np.angle(linear_voltage), atol=1e-12)
    np.testing.assert_allclose(np.abs(corrected_voltage[check_indices.vd]),
                               np.abs(linear_voltage[check_indices.vd]), atol=1e-12)
    np.testing.assert_allclose(np.abs(corrected_voltage[check_indices.pv]),
                               np.abs(linear_voltage[check_indices.pv]), atol=1e-12)
    check_result: Measurement = measure(check_nc, selected)
    if not check_result.converged or ac_mismatch(check_nc, check_result.voltage) > 1e-5:
        raise AssertionError("Corrected Newton solve failed the AC residual self-check")
    else:
        pass

    # Compile each held-out scenario before timing, and compare identical solver settings.
    warmup: NumericalCircuit = make_scenario(folder / held_out[0], 0.9, -1)
    for damping in (None, 0.0, selected):
        warmup_result: Measurement = measure(warmup, damping)
        if not warmup_result.converged:
            raise ValueError("Warm-up power flow did not converge")
        else:
            pass
    if not measure(warmup, None, model).converged:
        raise ValueError("GNN warm-up power flow did not converge")
    else:
        pass
    all_measurements: list[list[Measurement]] = [list(), list(), list(), list()]
    gnn_magnitude_errors: list[float] = list()
    gnn_angle_errors: list[float] = list()
    scenario_number: int = 0
    for name in held_out:
        for scale in (0.9, 1.1):
            for outage in (-1, 2, 3):
                nc = make_scenario(folder / name, scale, outage)
                # Rotate method order to avoid consistently favoring one cache state.
                measurements: list[Measurement | None] = [None, None, None, None]
                methods: tuple[float | None, ...] = (None, 0.0, selected, None)
                for position in range(4):
                    method_index: int = (position + scenario_number) % 4
                    if method_index == 3:
                        measurements[method_index] = measure(nc, None, model)
                    else:
                        measurements[method_index] = measure(nc, methods[method_index])
                scenario_number += 1
                if any(item is None for item in measurements):
                    raise RuntimeError("Incomplete initializer measurements")
                else:
                    pass
                for idx, measurement in enumerate(measurements):
                    if measurement is not None:
                        all_measurements[idx].append(measurement)
                    else:
                        raise RuntimeError("Missing initializer measurement")
                measured: list[Measurement] = [item for item in measurements if item is not None]
                if measured[0].converged:
                    # Compare every converged method even if another method fails.
                    for item in measured[1:]:
                        if item.converged:
                            np.testing.assert_allclose(measured[0].voltage, item.voltage, atol=1e-5, rtol=1e-5)
                        else:
                            pass
                    gnn_magnitude_errors.append(float(np.mean(np.abs(np.abs(measured[3].initial_voltage)
                                                                        - np.abs(measured[0].voltage)))))
                    gnn_angle_errors.append(float(np.mean(np.abs(np.angle(measured[3].initial_voltage
                                                                           / measured[0].voltage)))))
                else:
                    pass
                print(f"{name} load={scale:.1f} outage={outage}: "
                      f"mismatch {[round(item.initial_mismatch, 5) for item in measured]}, "
                      f"iterations {[item.iterations for item in measured]}, "
                      f"converged {[item.converged for item in measured]}")

    for idx, label in enumerate(("compiled", "linear", "corrected", "veragrid_gnn")):
        rows: list[Measurement] = all_measurements[idx]
        print(f"{label}: converged={sum(item.converged for item in rows)}/{len(rows)}, "
              f"mean initial mismatch={np.mean([item.initial_mismatch for item in rows]):.6g}, "
              f"mean iterations={np.mean([item.iterations for item in rows]):.3f}, "
              f"median Newton ms={1000 * np.median([item.newton_seconds for item in rows]):.3f}, "
              f"median total ms={1000 * np.median([item.total_seconds for item in rows]):.3f}")
    if gnn_magnitude_errors:
        print(f"GNN mean per-scenario voltage magnitude MAE={np.mean(gnn_magnitude_errors):.6g} p.u.; "
              f"angle MAE={np.mean(gnn_angle_errors):.6g} rad")
    else:
        print("GNN voltage errors unavailable: no compiled-reference solve converged")


if __name__ == "__main__":
    main()
