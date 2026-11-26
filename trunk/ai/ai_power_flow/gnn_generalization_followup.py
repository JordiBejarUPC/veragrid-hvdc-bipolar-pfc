"""Test broader GNN training and a transparent AC-mismatch correction guard."""

from pathlib import Path
from enum import Enum
from time import perf_counter

import numpy as np
import torch

from VeraGridEngine.DataStructures.numerical_circuit import NumericalCircuit
from VeraGridEngine.Simulations.PowerFlow.power_flow_options import PowerFlowOptions
from VeraGridEngine.Simulations.PowerFlow.power_flow_results import PowerFlowResults
from VeraGridEngine.Simulations.PowerFlow.power_flow_worker import multi_island_pf_nc
from VeraGridEngine.enumerations import SolverType
from trunk.ai.ai_power_flow.general_purpose_power_flow_gnn import GeneralPurposeTypedGNNSolver, MultiGridDataset
from trunk.ai.ai_power_flow.gnn_generalization_experiment import (
    Initializer, Scenario, branch_power, create_scenario, dataset_with_guess, guarded_voltage,
    predict, report, train_model,
)
from trunk.ai.ai_power_flow.interpretable_initializer_experiment import candidate_voltage


class Method(Enum):
    """Methods compared for branch flows and wall-clock cost."""

    LINEAR = 0
    PHYSICS_START = 1
    GUARDED_GNN = 2
    AC_FLAT = 3
    AC_LINEAR = 4


def run_method(scenario: Scenario, model: GeneralPurposeTypedGNNSolver | None, method: Method,
               linear_options: PowerFlowOptions, ac_options: PowerFlowOptions,
               ac_linear_options: PowerFlowOptions) -> tuple[np.ndarray, np.ndarray, bool]:
    """Compute branch flows, including each method's required preprocessing.

    :param scenario: Compiled active-island snapshot.
    :param model: Trained model for the guarded GNN method.
    :param method: Method to run.
    :param linear_options: Linear solver options.
    :param ac_options: Nonlinear solver options.
    :param ac_linear_options: Nonlinear options with linear angle initialization.
    :return: From and to terminal branch powers in MVA and solver success.
    """
    nc: NumericalCircuit = scenario.nc
    flat: np.ndarray = scenario.flat.vr_init[0].numpy() + 1j * scenario.flat.vi_init[0].numpy()
    if method in (Method.LINEAR, Method.AC_FLAT, Method.AC_LINEAR):
        if method == Method.LINEAR:
            options: PowerFlowOptions = linear_options
        elif method == Method.AC_FLAT:
            options = ac_options
        else:
            options = ac_linear_options
        result: PowerFlowResults = multi_island_pf_nc(nc=nc, options=options, V_guess=flat)
        converged: bool = bool(result.converged)
        sf: np.ndarray = result.Sf.copy()
        st: np.ndarray = result.St.copy()
    else:
        converged = True
        # The complete cost includes the linear solve, reactive correction and flow recovery.
        start: np.ndarray = candidate_voltage(nc, 1.0, initial_voltage=flat)
        if method == Method.GUARDED_GNN:
            if model is None:
                raise ValueError("Guarded GNN requires a trained model")
            else:
                pass
            dataset: MultiGridDataset = dataset_with_guess(nc, np.zeros(nc.nbus, dtype=complex), start, scenario.name)
            with torch.no_grad():
                vr: torch.Tensor
                vi: torch.Tensor
                vr, vi = predict(model, dataset)
            predicted: np.ndarray = vr[0].numpy() + 1j * vi[0].numpy()
            voltage: np.ndarray
            voltage, _ = guarded_voltage(nc, start, predicted)
        else:
            voltage = start
        sf, st = branch_power(nc, voltage)
        sf = sf * nc.Sbase
        st = st * nc.Sbase
    return sf, st, converged


def benchmark(scenarios: list[Scenario], model: GeneralPurposeTypedGNNSolver, label: str) -> None:
    """Measure paired flow errors and warmed wall times for all methods.

    :param scenarios: Held-out scenarios sharing a reporting group.
    :param model: Trained GNN.
    :param label: Group identifier.
    :return: None.
    """
    linear_options: PowerFlowOptions = PowerFlowOptions(solver_type=SolverType.Linear, retry_with_other_methods=False)
    ac_options: PowerFlowOptions = PowerFlowOptions(solver_type=SolverType.NR, retry_with_other_methods=False,
                                                   control_q=False, control_taps_modules=False,
                                                   control_taps_phase=False, control_remote_voltage=False)
    ac_linear_options: PowerFlowOptions = PowerFlowOptions(solver_type=SolverType.NR, retry_with_other_methods=False,
                                                          control_q=False, control_taps_modules=False,
                                                          control_taps_phase=False, control_remote_voltage=False,
                                                          initialize_angles=True)
    methods: tuple[Method, ...] = (Method.LINEAR, Method.PHYSICS_START, Method.GUARDED_GNN,
                                   Method.AC_FLAT, Method.AC_LINEAR)
    timings: np.ndarray = np.empty((len(scenarios) * 3, len(methods)))
    p_errors: list[list[np.ndarray]] = [list() for method in methods]
    q_errors: list[list[np.ndarray]] = [list() for method in methods]
    converged: np.ndarray = np.zeros((len(scenarios), len(methods)), dtype=bool)
    # Warm all paths once per group to exclude one-time Numba and model setup.
    for method in methods:
        run_method(scenarios[0], model, method, linear_options, ac_options, ac_linear_options)
    for row, scenario in enumerate(scenarios):
        target_sf: np.ndarray = scenario.target_sf[0].numpy() * scenario.nc.Sbase
        target_st: np.ndarray = scenario.target_st[0].numpy() * scenario.nc.Sbase
        for repeat in range(3):
            for position in range(len(methods)):
                index: int = (position + row + repeat) % len(methods)
                start_time: float = perf_counter()
                sf: np.ndarray
                st: np.ndarray
                succeeded: bool
                sf, st, succeeded = run_method(scenario, model, methods[index], linear_options, ac_options,
                                               ac_linear_options)
                timings[row * 3 + repeat, index] = perf_counter() - start_time
                if repeat == 0:
                    converged[row, index] = succeeded
                    if succeeded:
                        p_errors[index].append(np.abs(np.concatenate((sf.real - target_sf.real, st.real - target_st.real))))
                        q_errors[index].append(np.abs(np.concatenate((sf.imag - target_sf.imag, st.imag - target_st.imag))))
                        if methods[index] in (Method.AC_FLAT, Method.AC_LINEAR):
                            np.testing.assert_allclose(sf, target_sf, atol=0.01, rtol=1e-5)
                            np.testing.assert_allclose(st, target_st, atol=0.01, rtol=1e-5)
                        else:
                            pass
                    else:
                        pass
                else:
                    pass
    for index, method in enumerate(methods):
        if p_errors[index]:
            p_mean: float = float(np.mean(np.concatenate(p_errors[index])))
            q_mean: float = float(np.mean(np.concatenate(q_errors[index])))
        else:
            p_mean = float("nan")
            q_mean = float("nan")
        print(f"BENCH {label} {method.name} success={np.count_nonzero(converged[:, index])}/{len(scenarios)} "
              f"P_mae_MW={p_mean:.6g} Q_mae_Mvar={q_mean:.6g} "
              f"median_ms={1000 * np.median(timings[:, index]):.4f}", flush=True)


def main() -> None:
    """Train on four grids and test unseen outages and separate unseen grids."""
    torch.set_num_threads(1)
    folder: Path = Path(__file__).resolve().parent / "files"
    test_folder: Path = Path(__file__).resolve().parents[3] / "src/tests/data/grids"
    training_paths: tuple[Path, ...] = (folder / "case14.matpower", folder / "case24_ieee_rts.matpower",
                                       folder / "case_ieee30.matpower", folder / "IEEE39_1W.gridcal")
    unseen_paths: tuple[Path, ...] = (test_folder / "IEEE57.gridcal",
                                     test_folder / "IEEE118-1_3_1-3_5_1.gridcal")
    train: list[Scenario] = list()
    validation: list[Scenario] = list()
    seen_outages: list[Scenario] = list()
    unseen: list[list[Scenario]] = [list(), list()]
    previous_grid: list[Scenario] = list()

    # Test outage identities and unseen grid files are excluded from optimization and model selection.
    for path in training_paths:
        for scale in (0.8, 1.0, 1.2):
            for outage in (-1, 0, 1, 5, 6):
                train.append(create_scenario(path, scale, outage))
        for scale in (0.9, 1.1):
            for outage in (-1, 0, 1):
                validation.append(create_scenario(path, scale, outage))
        for scale in (0.85, 1.15):
            for outage in (2, 3):
                seen_outages.append(create_scenario(path, scale, outage))
    for index, path in enumerate(unseen_paths):
        for scale in (0.85, 1.15):
            for outage in (-1, 2, 3):
                unseen[index].append(create_scenario(path, scale, outage))
    # PEGASE 89 was inspected in the first experiment, so it is only a repeat check.
    for scale in (0.85, 1.15):
        for outage in (-1, 2, 3):
            previous_grid.append(create_scenario(folder / "case89pegase.matpower", scale, outage))
    print(f"Training={len(train)}, validation={len(validation)}, unseen outages={len(seen_outages)}, "
          f"new unseen grids={[len(rows) for rows in unseen]}, previous PEGASE={len(previous_grid)}", flush=True)

    # Measure the unmodified physics calculation before training any model.
    report(None, seen_outages, Initializer.PHYSICS, "unseen_outages")
    for index, path in enumerate(unseen_paths):
        report(None, unseen[index], Initializer.PHYSICS, path.name)
    report(None, previous_grid, Initializer.PHYSICS, "previous_PEGASE89")

    # Two seeds reveal whether the observed change depends on one initialization.
    for seed in (0, 1):
        print(f"Training seed={seed}", flush=True)
        model: GeneralPurposeTypedGNNSolver = train_model(train, validation, Initializer.PHYSICS,
                                                          steps=1200, seed=seed)
        report(model, seen_outages, Initializer.PHYSICS, f"seed{seed}_unseen_outages")
        report(model, seen_outages, Initializer.PHYSICS, f"seed{seed}_unseen_outages", guarded=True)
        for index, path in enumerate(unseen_paths):
            report(model, unseen[index], Initializer.PHYSICS, f"seed{seed}_{path.name}")
            report(model, unseen[index], Initializer.PHYSICS, f"seed{seed}_{path.name}", guarded=True)
        report(model, previous_grid, Initializer.PHYSICS, f"seed{seed}_previous_PEGASE89")
        report(model, previous_grid, Initializer.PHYSICS, f"seed{seed}_previous_PEGASE89", guarded=True)
        # Compare actual linear-PF outputs, guarded GNN flows and full AC on the same snapshots.
        benchmark(seen_outages, model, f"seed{seed}_unseen_outages")
        for index, path in enumerate(unseen_paths):
            benchmark(unseen[index], model, f"seed{seed}_{path.name}")
        benchmark(previous_grid, model, f"seed{seed}_previous_PEGASE89")


if __name__ == "__main__":
    main()
