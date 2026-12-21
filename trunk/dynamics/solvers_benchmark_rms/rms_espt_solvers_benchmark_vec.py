# SPDX-License-Identifier: MPL-2.0
"""Run the imported ESPT grid's vectorized RMS events directly, without the GUI.

Run this file from PyCharm or Python. The default trajectory is 30 seconds at
1 ms. Results are stored beside this script in a timestamped ``espt_results``
directory. ``values.npy`` is mapped to disk to retain the complete trajectory
without requiring its approximately 8.5 GiB history to remain in RAM.
The source grid and the engine are not modified. There is no execution timeout.
"""

import argparse
import csv
import sys
from datetime import datetime
from pathlib import Path
from time import perf_counter
from typing import Any, TextIO
import cProfile as profile

import numpy as np
from numba.core.event import TimingListener, install_listener
from scipy.sparse import csc_matrix

# Resolve the checkout when launched directly, including outside the project root.
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src"))

from VeraGridEngine.Devices.Branches.line import Line
from VeraGridEngine.Devices.Events.rms_events_group import RmsEventsGroup
from VeraGridEngine.Devices.Substation.bus import Bus
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.IO.file_open import FileOpen
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowDriver
from VeraGridEngine.Simulations.PowerFlow.power_flow_options import PowerFlowOptions
from VeraGridEngine.Simulations.Rms.numerical.back_euler_fx import BackEulerImplicitIntegration
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae_full_vectorized_numba_comp import (
    RmsProblemDaeFullVec,
)
from VeraGridEngine.Simulations.Rms.rms_options import RmsOptions
from VeraGridEngine.Simulations.driver_template import DummySignal
from VeraGridEngine.Utils.Symbolic.symbolic import Var
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.enumerations import (
    BranchImpedanceMode, DynamicIntegrationMethod, RmsInitializationMethod,
    RmsProblemTypes, SolverType,
)


class BenchmarkProgress(DummySignal):
    """Report integration progress without importing Qt or retaining samples."""

    __slots__ = ("last_percentage", "started")

    def __init__(self) -> None:
        """Initialize the progress threshold and elapsed-time clock.

        :return: None.
        """
        super().__init__(float)
        self.last_percentage: int = -10
        self.started: float = perf_counter()

    def emit(self, val: str | float = "") -> None:
        """Print at most one progress record per ten percentage points.

        :param val: Progress percentage supplied by the problem.
        :return: None.
        """
        percentage: int = int(float(val))
        if percentage >= self.last_percentage + 10:
            self.last_percentage = percentage
            print(f"RMS progress: {percentage}% elapsed={perf_counter() - self.started:.1f}s", flush=True)
        else:
            pass


def activate_espt_static_connection(grid: MultiCircuit) -> None:
    """Align the known disconnected static elements with their conducting RMS model.

    :param grid: Imported network, modified only in memory before power flow.
    :return: None.
    """
    # Persisted identities avoid changing another element with a similar name.
    bus: Bus | None = next(
        (item for item in grid.buses if item.idtag == "3be95cbc877e489fb5b778cbf4c39e9b"), None,
    )
    line: Line | None = next(
        (item for item in grid.lines if item.idtag == "f2f1ac23731c4c5fb80be685f1430c3e"), None,
    )
    assert bus is not None, "Missing bus: Artificial Bus (220.0 kV) 748"
    assert line is not None, "Missing line: TORDESILLAS-OTERO (STATUS?)"
    assert line.bus_from is bus or line.bus_to is bus, "The selected line must connect to the selected bus"
    bus.active = True
    line.active = True
    print(f"Static override: bus={bus.name} active={bus.active}", flush=True)
    print(f"Static override: line={line.name} active={line.active}", flush=True)


def run_espt_rms(model_path: Path | None = None, output_directory: Path | None = None,
                 simulation_time: float = 30.0) -> tuple[np.ndarray, np.ndarray, bool, bool]:
    """Run the benchmark while observing actual Numba compilation events.

    :param model_path: Grid archive, or None for the default ESPT file.
    :param output_directory: Fresh result directory, or None for a timestamp.
    :param simulation_time: Requested integration duration in seconds.
    :return: Time, disk-backed trajectory and initialization/convergence flags.
    """
    # Numba's listener counts nested compilations once and ignores cache hits.
    # Install before import/PF, then subtract their cumulative time in the run.
    compilation_timer: TimingListener = TimingListener()
    with install_listener("numba:compile", compilation_timer):
        return _run_espt_rms(compilation_timer, model_path, output_directory, simulation_time)


def _run_espt_rms(compilation_timer: TimingListener, model_path: Path | None,
                  output_directory: Path | None,
                  simulation_time: float) -> tuple[np.ndarray, np.ndarray, bool, bool]:
    """Import ESPT, solve power flow and integrate its existing active event group.

    :param compilation_timer: Numba event timer installed around this run.
    :param model_path: Grid archive; None selects the ESPT file in ``dynamics``.
    :param output_directory: Fresh result directory; None generates a timestamp.
    :param simulation_time: Integration duration in seconds, default 30.
    :return: Time, disk-backed trajectory, initialization and convergence flags.
    """

    pr: profile.Profile = profile.Profile()
    pr.disable()
    assert np.isfinite(simulation_time) and simulation_time > 0.0, "Duration must be finite and positive"
    script_directory: Path = Path(__file__).resolve().parent
    if model_path is None:
        model_path = script_directory.parent / "espt_PDBF_2025_h7403_gemelo_dinamico_eRoots_v2.veragrid"
    else:
        model_path = model_path.resolve()
    assert model_path.is_file(), f"Grid archive not found: {model_path}"
    if output_directory is None:
        output_directory = script_directory / "espt_results" / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    else:
        output_directory = output_directory.resolve()
    # Refuse to overwrite a preceding trajectory, including incomplete runs.
    output_directory.mkdir(parents=True, exist_ok=False)
    print(f"Results: {output_directory}", flush=True)
    started: float = perf_counter()
    loader: FileOpen = FileOpen(file_name=str(model_path))
    grid: MultiCircuit | None = loader.open()
    assert grid is not None, "Grid import failed"
    print(f"Imported buses={len(grid.buses)} elapsed={perf_counter() - started:.1f}s", flush=True)
    activate_espt_static_connection(grid)

    # Match the requested GUI diagnostic operating point before building RMS.
    pf_options: PowerFlowOptions = PowerFlowOptions(
        solver_type=SolverType.NR, retry_with_other_methods=False, verbose=0,
        initialize_with_existing_solution=True, tolerance=1e-6, max_iter=25,
        control_q=False, control_taps_modules=True, control_taps_phase=True,
        control_remote_voltage=True, orthogonalize_controls=True,
        apply_temperature_correction=True,
        branch_impedance_tolerance_mode=BranchImpedanceMode.Specified,
        distributed_slack=False, ignore_single_node_islands=False, trust_radius=1.0,
        backtracking_parameter=0.05, use_stored_guess=False, initialize_angles=False,
        generate_report=False,
    )
    power_flow: PowerFlowDriver = PowerFlowDriver(grid=grid, options=pf_options)
    power_flow.run()
    assert power_flow.results.converged, "Power flow did not converge"
    print(f"Power flow converged elapsed={perf_counter() - started:.1f}s", flush=True)
    # Exclude any compilation incurred by import and power flow from RMS totals.
    compilation_baseline: float = compilation_timer.duration if compilation_timer.done else 0.0
    options: RmsOptions = RmsOptions(
        integration_method=DynamicIntegrationMethod.DaeBackEuler,
        initialization_method=RmsInitializationMethod.Explicit,
        problem_type=RmsProblemTypes.PowerBalanceFullVectorized,
        tolerance=1e-6, time_step=0.001, simulation_time=simulation_time,
        max_iter=1000, verbose=0,
    )
    active_groups: list[RmsEventsGroup] = list(group for group in grid.rms_events_groups if group.active)
    assert len(active_groups) == 1, "This ESPT benchmark expects exactly one active event group"
    group: RmsEventsGroup = active_groups[0]
    logger: Logger = Logger()
    problem: RmsProblemDaeFullVec = RmsProblemDaeFullVec(
        grid=grid, options=options, pf_results=power_flow.results, logger=logger,
        progress_signal=BenchmarkProgress(),
    )
    print(f"Problem built elapsed={perf_counter() - started:.1f}s", flush=True)
    # Preserve the imported fault and clearing events instead of creating a new group.
    problem.set_events_group(rms_events_group=group)
    problem.reset_boundary_update_state(0.0)
    print(f"Events prepared: {group.name} elapsed={perf_counter() - started:.1f}s", flush=True)
    solver: BackEulerImplicitIntegration = BackEulerImplicitIntegration(
        problem=problem, t0=0.0, t_end=options.simulation_time, h=options.time_step,
        max_iter=options.max_iter, tolerance=options.tolerance,
    )
    # Replace only the solver's public history buffer; its equations and stepping
    # remain unchanged. Returned trajectory views keep the mapped storage alive.
    history: np.memmap = np.lib.format.open_memmap(
        output_directory / "values.npy", mode="w+", dtype=solver.y.dtype, shape=solver.y.shape,
    )
    solver.y = history
    variables: list[Var] = problem.state_and_algebraic_vars
    stream: TextIO
    column: int
    variable: Var
    with (output_directory / "variables.csv").open("w", newline="", encoding="utf-8") as stream:
        writer: Any = csv.writer(stream)
        writer.writerow(("column", "uid", "name"))
        for column, variable in enumerate(variables):
            writer.writerow((column, str(variable.uid), variable.name))
    # Evaluate exactly the final Newton matrix used by this solver. This also
    # captures lazy compilation before the timed integration; no dense copy is made.
    initial_values: np.ndarray = problem.get_x0()
    initial_derivatives: np.ndarray = np.zeros(problem.get_diff_var_number(), dtype=float)
    jacobian: csc_matrix = problem.evaluate_newton_matrix_numba(
        initial_values, initial_derivatives, options.time_step,
    )
    jacobian_rows: int = int(jacobian.shape[0])
    jacobian_columns: int = int(jacobian.shape[1])
    jacobian_nnz: int = int(jacobian.nnz)
    jacobian_storage_bytes: int = int(jacobian.data.nbytes + jacobian.indices.nbytes + jacobian.indptr.nbytes)
    print(f"Final Newton Jacobian (CSC): {jacobian_rows} x {jacobian_columns}; "
          f"stored nnz={jacobian_nnz} (including explicit zeros); "
          f"storage={jacobian_storage_bytes / 2**20:.3f} MiB; "
          f"dense equivalent={jacobian_rows * jacobian_columns * jacobian.dtype.itemsize / 2**30:.3f} GiB",
          flush=True)
    preparation_compile_seconds: float = (
        (compilation_timer.duration if compilation_timer.done else 0.0) - compilation_baseline
        + problem.get_category_ad_backend().get_worker_compile_seconds()
    )
    print(f"Numba RMS compilation before integration: {preparation_compile_seconds:.6f}s "
          "(actual compilation events; cache loading excluded)", flush=True)
    print(f"Simulating {simulation_time:g}s; history={history.nbytes / 2**30:.2f} GiB on disk", flush=True)
    result: tuple[np.ndarray, np.ndarray, bool, bool]
    try:
        pr.enable()
        print("start simulating")
        result = solver.simulate()
        print("end simulationg")
        pr.disable()
        pr.dump_stats(output_directory / "profile_espt_vec_v2.pstat")
    finally:
        # Retain accepted rows and diagnostic messages even if integration raises.
        history.flush()
        logger.to_df().to_csv(output_directory / "logger.csv", index=False)
        numba_compile_seconds: float = (
            (compilation_timer.duration if compilation_timer.done else 0.0) - compilation_baseline
            + problem.get_category_ad_backend().get_worker_compile_seconds()
        )
        integration_compile_seconds: float = numba_compile_seconds - preparation_compile_seconds
        print(f"Numba RMS compilation total: {numba_compile_seconds:.6f}s; "
              f"before integration={preparation_compile_seconds:.6f}s; "
              f"during integration={integration_compile_seconds:.6f}s", flush=True)
        # Persist metrics even when the numerical integration raises an exception.
        (output_directory / "compilation_and_jacobian.txt").write_text(
            f"numba_compile_seconds={numba_compile_seconds:.6f}\n"
            f"preparation_compile_seconds={preparation_compile_seconds:.6f}\n"
            f"integration_compile_seconds={integration_compile_seconds:.6f}\n"
            f"jacobian_shape={jacobian_rows},{jacobian_columns}\n"
            f"jacobian_stored_nnz={jacobian_nnz}\n"
            f"jacobian_csc_bytes={jacobian_storage_bytes}\n",
            encoding="utf-8",
        )
    time_values: np.ndarray = result[0]
    values: np.ndarray = result[1]
    np.save(output_directory / "time.npy", time_values)
    (output_directory / "summary.txt").write_text(
        f"event_group={group.name}\nrequested_time={simulation_time}\n"
        f"last_time={time_values[-1]}\naccepted_samples={time_values.size}\n"
        f"well_initialized={result[2]}\nconverged={result[3]}\n"
        f"elapsed_seconds={perf_counter() - started:.6f}\n"
        f"numba_compile_seconds={numba_compile_seconds:.6f}\n"
        f"jacobian_shape={jacobian_rows},{jacobian_columns}\n"
        f"jacobian_stored_nnz={jacobian_nnz}\n"
        f"jacobian_csc_bytes={jacobian_storage_bytes}\n",
        encoding="utf-8",
    )
    assert result[2], "RMS initialization did not converge; inspect logger.csv"
    assert result[3], "RMS integration did not converge; inspect logger.csv"
    assert np.isclose(time_values[-1], simulation_time, rtol=0.0, atol=1e-10), "Integration ended early"
    assert time_values.size == solver.steps + 1, "Incomplete integration trajectory"
    # Bound validation memory instead of allocating a full-history Boolean array.
    first_row: int
    for first_row in range(0, values.shape[0], 256):
        assert np.isfinite(values[first_row:first_row + 256]).all(), "Non-finite RMS trajectory"
    print(f"RMS success: t={time_values[-1]:g}s samples={time_values.size} "
          f"elapsed={perf_counter() - started:.1f}s", flush=True)
    return result


def main() -> None:
    """Expose the default 30-second benchmark and optional diagnostic paths.

    :return: None.
    """
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, default=None)
    parser.add_argument("--output-dir", type=Path, default=None)
    parser.add_argument("--simulation-time", type=float, default=30.0)
    arguments: argparse.Namespace = parser.parse_args()
    run_espt_rms(arguments.model, arguments.output_dir, arguments.simulation_time)


if __name__ == "__main__":
    main()
else:
    pass
