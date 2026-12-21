# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

"""Measure persistent BlockStringCache reuse on the four-machine Kundur RMS case."""

from __future__ import annotations

from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from time import perf_counter

import numpy as np

import VeraGridEngine.api as vg
from VeraGridEngine.Devices.Events.rms_events_group import RmsEventsGroup
from VeraGridEngine.IO.file_open import FileOpen
from VeraGridEngine.Simulations.Rms.numerical.back_euler_fx import BackEulerImplicitIntegration
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae import RmsProblemDae
from VeraGridEngine.Simulations.Rms.rms_options import RmsOptions
from VeraGridEngine.enumerations import DynamicIntegrationMethod
from VeraGridEngine.enumerations import RmsInitializationMethod
from VeraGridEngine.enumerations import RmsProblemTypes
from VeraGridEngine.enumerations import SparseSolver


class RmsTiming:
    """Timed Kundur compilation and integration output."""

    __slots__ = ("compile_seconds", "integration_seconds", "values")

    def __init__(self, compile_seconds: float, integration_seconds: float, values: np.ndarray) -> None:
        """
        Store the benchmark measurements and complete trajectory.

        :param compile_seconds: RMS problem initialization and source-compilation time.
        :param integration_seconds: Time spent advancing the non-linear simulation.
        :param values: Complete state and algebraic trajectory.
        """
        self.compile_seconds: float = compile_seconds
        self.integration_seconds: float = integration_seconds
        self.values: np.ndarray = values


def get_kundur_case_path() -> Path:
    """Return the committed four-machine Kundur RMS benchmark fixture.

    :return: Absolute path to the RMS-ready Kundur grid.
    """
    case_path: Path = Path(__file__).resolve().parents[2] / "src" / "tests" / "data" / "dynamics_andes" / "kundur.veragrid"
    if case_path.is_file():
        return case_path
    else:
        raise FileNotFoundError("The committed Kundur RMS benchmark fixture is missing: " + str(case_path))


def build_power_flow_options() -> vg.PowerFlowOptions:
    """Build the deterministic Kundur snapshot power-flow configuration.

    :return: Options used to initialize every independently loaded Kundur case.
    """
    return vg.PowerFlowOptions(
        solver_type=vg.SolverType.NR,
        retry_with_other_methods=False,
        verbose=0,
        initialize_with_existing_solution=True,
        tolerance=1.0e-6,
        max_iter=25,
        control_q=False,
        control_taps_modules=True,
        control_taps_phase=True,
        control_remote_voltage=True,
        orthogonalize_controls=True,
        apply_temperature_correction=True,
        branch_impedance_tolerance_mode=vg.BranchImpedanceMode.Specified,
        distributed_slack=False,
        ignore_single_node_islands=False,
        trust_radius=1.0,
        backtracking_parameter=0.05,
        use_stored_guess=False,
        initialize_angles=False,
        generate_report=False,
    )


def build_rms_options(use_block_string_cache: bool, cache_path: Path) -> RmsOptions:
    """Build the fixed-step Kundur options with an explicit cache selection.

    :param use_block_string_cache: Whether this run may consume and populate cached RHS source.
    :param cache_path: SQLite cache path shared only by the cold and warm cases.
    :return: RMS options for the selected cache mode.
    """
    return RmsOptions(
        time_step=1.0e-3,
        simulation_time=0.5,
        tolerance=1.0e-6,
        integration_method=DynamicIntegrationMethod.DaeBackEuler,
        initialization_method=RmsInitializationMethod.Explicit,
        problem_type=RmsProblemTypes.PowerBalance,
        use_init_values=False,
        max_iter=1000,
        verbose=0,
        sparse_solver=SparseSolver.SuperLU,
        use_block_string_cache=use_block_string_cache,
        block_string_cache_path=str(cache_path),
    )


def perturb_first_machine_speed(problem: RmsProblemDae) -> None:
    """Apply the standard Kundur initial speed disturbance after initialization.

    :param problem: Fully initialized Kundur RMS problem.
    :return: None.
    """
    state_index: int
    initial_values: np.ndarray = problem.get_x0()
    for state_index in range(len(problem.state_vars)):
        state_variable = problem.state_vars[state_index]
        if state_variable.name == "omega":
            problem.init_guess[state_variable.uid] = float(initial_values[state_index]) + 1.0e-4
            return
        else:
            pass
    raise AssertionError("The Kundur RMS case must contain an omega state.")


def run_kundur_case(use_block_string_cache: bool, cache_path: Path) -> RmsTiming:
    """Load, initialize, perturb, and integrate one fresh Kundur RMS case.

    Freshly loading the grid makes source reuse across independent simulations
    explicit; the initial speed step provides a non-stationary trajectory.

    :param use_block_string_cache: Whether source generation uses the persistent cache.
    :param cache_path: SQLite source-cache path for this run.
    :return: Separate compilation and integration durations with the trajectory.
    """
    grid: vg.MultiCircuit = FileOpen(file_name=str(get_kundur_case_path())).open()
    power_flow_results = vg.power_flow(grid=grid, scn_idx=0, options=build_power_flow_options())
    if bool(power_flow_results.converged):
        pass
    else:
        raise RuntimeError("The Kundur power flow did not converge.")

    options: RmsOptions = build_rms_options(
        use_block_string_cache=use_block_string_cache,
        cache_path=cache_path,
    )
    compile_start: float = perf_counter()
    problem: RmsProblemDae = RmsProblemDae(grid=grid, options=options, pf_results=power_flow_results)
    problem.set_events_group(rms_events_group=RmsEventsGroup(name="kundur speed step"))
    problem.reset_boundary_update_state(0.0)
    perturb_first_machine_speed(problem=problem)
    compile_seconds: float = perf_counter() - compile_start

    solver: BackEulerImplicitIntegration = BackEulerImplicitIntegration(
        problem=problem,
        t0=0.0,
        t_end=options.simulation_time,
        h=options.time_step,
        max_iter=options.max_iter,
        tolerance=options.tolerance,
    )
    integration_start: float = perf_counter()
    simulation_output: tuple[np.ndarray, np.ndarray, bool, bool] = solver.simulate()
    integration_seconds: float = perf_counter() - integration_start
    converged: bool = bool(simulation_output[3])
    if converged:
        pass
    else:
        raise RuntimeError("The Kundur RMS integration did not converge.")
    return RmsTiming(
        compile_seconds=compile_seconds,
        integration_seconds=integration_seconds,
        values=np.asarray(simulation_output[1], dtype=float),
    )


def get_cache_entry_count(cache_path: Path) -> int:
    """Count generated source strings persisted by the cold compilation.

    :param cache_path: Isolated SQLite source cache.
    :return: Number of stored RHS source strings.
    """
    connection: sqlite3.Connection = sqlite3.connect(cache_path)
    try:
        row: tuple[int] | None = connection.execute("SELECT COUNT(*) FROM blocks").fetchone()
    finally:
        connection.close()
    if row is None:
        return 0
    else:
        return int(row[0])


def print_timing(label: str, timing: RmsTiming) -> None:
    """Print the timings relevant to cache reuse.

    :param label: Cache mode being measured.
    :param timing: Completed Kundur measurement.
    :return: None.
    """
    total_seconds: float = timing.compile_seconds + timing.integration_seconds
    print(
        f"{label:9s}: compile={timing.compile_seconds:.3f} s, "
        f"integration={timing.integration_seconds:.3f} s, total={total_seconds:.3f} s"
    )


def main() -> None:
    """Compare exact Kundur trajectories with cache disabled, cold, and warm.

    :return: None.
    """
    with TemporaryDirectory(prefix="veragrid_kundur_block_cache_") as temporary_directory:
        cache_path: Path = Path(temporary_directory) / "block_cache.sqlite"
        uncached: RmsTiming = run_kundur_case(use_block_string_cache=False, cache_path=cache_path)
        cold: RmsTiming = run_kundur_case(use_block_string_cache=True, cache_path=cache_path)
        cache_entry_count: int = get_cache_entry_count(cache_path=cache_path)
        warm: RmsTiming = run_kundur_case(use_block_string_cache=True, cache_path=cache_path)

    np.testing.assert_array_equal(cold.values, uncached.values)
    np.testing.assert_array_equal(warm.values, uncached.values)
    if cache_entry_count > 0:
        pass
    else:
        raise AssertionError("The cold Kundur run did not store any RHS source strings.")

    print_timing(label="uncached", timing=uncached)
    print_timing(label="cold cache", timing=cold)
    print_timing(label="warm cache", timing=warm)
    print(f"cached RHS source strings: {cache_entry_count}")
    print(f"warm compile speedup: {uncached.compile_seconds / warm.compile_seconds:.2f}x")


if __name__ == "__main__":
    main()
else:
    pass
