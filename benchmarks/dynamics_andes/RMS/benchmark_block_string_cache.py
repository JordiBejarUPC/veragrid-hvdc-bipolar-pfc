# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

"""Benchmark RHS and Jacobian source-cache reuse on every RMS fixture."""

from __future__ import annotations

from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from time import perf_counter

import VeraGridEngine.api as gce
from VeraGridEngine.Devices.Events.rms_events_group import RmsEventsGroup
from VeraGridEngine.IO.file_open import FileOpen
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae import RmsProblemDae
from VeraGridEngine.Simulations.Rms.rms_options import RmsOptions
from VeraGridEngine.enumerations import DynamicIntegrationMethod
from VeraGridEngine.enumerations import RmsInitializationMethod
from VeraGridEngine.enumerations import RmsProblemTypes
from VeraGridEngine.enumerations import SparseSolver

class CacheTiming:
    """Phase timings for one RMS construction and its persisted source count."""

    __slots__ = ("load_seconds", "power_flow_seconds", "initialization_seconds", "compilation_seconds", "source_count")

    def __init__(self,
                 load_seconds: float,
                 power_flow_seconds: float,
                 initialization_seconds: float,
                 compilation_seconds: float,
                 source_count: int) -> None:
        """
        Store one measured construction result.

        :param load_seconds: Fixture deserialization duration.
        :param power_flow_seconds: Snapshot power-flow duration.
        :param initialization_seconds: RMS problem initialization before deferred compilation.
        :param compilation_seconds: Deferred RHS and Jacobian compilation duration.
        :param source_count: Number of generated strings in the SQLite cache.
        """
        self.load_seconds: float = load_seconds
        self.power_flow_seconds: float = power_flow_seconds
        self.initialization_seconds: float = initialization_seconds
        self.compilation_seconds: float = compilation_seconds
        self.source_count: int = source_count

    def get_total_seconds(self) -> float:
        """Return the full benchmark preparation duration.

        :return: Fixture loading, power flow, initialization, and compilation time.
        """
        return (
            self.load_seconds
            + self.power_flow_seconds
            + self.initialization_seconds
            + self.compilation_seconds
        )


def get_case_names() -> tuple[str, ...]:
    """Return the committed RMS benchmark cases in increasing practical size.

    :return: RMS fixture names accepted by ``load_benchmark_grid``.
    """
    return "Kundur", "IEEE14", "IEEE39", "NPCC140", "WECC179"


def load_rms_fixture(case_name: str) -> gce.MultiCircuit:
    """Load one committed RMS fixture without requiring package execution.

    :param case_name: Case label used by the fixture file name.
    :return: Fresh RMS-ready circuit.
    """
    fixture_path: Path = (
        Path(__file__).resolve().parents[3]
        / "src" / "tests" / "data" / "dynamics_andes" / (case_name.lower() + ".veragrid")
    )
    if fixture_path.is_file():
        return FileOpen(file_name=str(fixture_path)).open()
    else:
        raise FileNotFoundError("Missing committed RMS fixture: " + str(fixture_path))


def build_power_flow_options() -> gce.PowerFlowOptions:
    """Build a deterministic power-flow setup suitable for the RMS fixtures.

    :return: Snapshot power-flow options used before each RMS construction.
    """
    return gce.PowerFlowOptions(
        solver_type=gce.SolverType.NR,
        retry_with_other_methods=False,
        verbose=0,
        initialize_with_existing_solution=True,
        tolerance=1.0e-8,
        max_iter=50,
        control_q=False,
        control_taps_modules=False,
        control_taps_phase=False,
        control_remote_voltage=False,
        orthogonalize_controls=True,
        apply_temperature_correction=False,
        branch_impedance_tolerance_mode=gce.BranchImpedanceMode.Specified,
        distributed_slack=False,
        ignore_single_node_islands=False,
        trust_radius=1.0,
        backtracking_parameter=0.05,
        use_stored_guess=False,
        initialize_angles=False,
        generate_report=False,
    )


def build_rms_options(use_block_string_cache: bool, cache_path: Path) -> RmsOptions:
    """Build source-cache benchmark options without executing time integration.

    :param use_block_string_cache: Whether generated source may be cached.
    :param cache_path: Per-case SQLite cache database.
    :return: Scalar RMS DAE options.
    """
    return RmsOptions(
        time_step=1.0e-3,
        simulation_time=1.0e-3,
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


def get_cache_entry_count(cache_path: Path) -> int:
    """Read the number of persisted generated source strings.

    :param cache_path: SQLite database populated by one cold construction.
    :return: Number of cached strings.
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


def time_problem_construction(case_name: str, use_block_string_cache: bool, cache_path: Path) -> CacheTiming:
    """Build one fresh fixture and time scalar RMS source compilation.

    Power flow and initialization remain separately measured because they do
    not consume symbolic source cache entries but determine the real workflow
    speedup experienced by a simulation user.

    :param case_name: Name of the committed RMS fixture.
    :param use_block_string_cache: Whether the source cache is enabled.
    :param cache_path: SQLite database used by this fixture's cold/warm pair.
    :return: RMS construction timing and persisted source count.
    """
    load_start: float = perf_counter()
    grid: gce.MultiCircuit = load_rms_fixture(case_name=case_name)
    load_seconds: float = perf_counter() - load_start
    # Numerical power-flow kernels are process-global. Warm them before timing
    # each mode so a one-time JIT cost is not reported as a source-cache gain.
    gce.power_flow(grid=grid, scn_idx=0, options=build_power_flow_options())
    power_flow_start: float = perf_counter()
    power_flow_results = gce.power_flow(grid=grid, scn_idx=0, options=build_power_flow_options())
    power_flow_seconds: float = perf_counter() - power_flow_start
    if bool(power_flow_results.converged):
        pass
    else:
        raise RuntimeError(case_name + " power flow did not converge.")

    options: RmsOptions = build_rms_options(
        use_block_string_cache=use_block_string_cache,
        cache_path=cache_path,
    )
    initialization_start: float = perf_counter()
    problem: RmsProblemDae = RmsProblemDae(grid=grid, options=options, pf_results=power_flow_results)
    initialization_seconds: float = perf_counter() - initialization_start
    # Compilation is deferred until a selected event group establishes its runtime parameters.
    compilation_start: float = perf_counter()
    problem.set_events_group(rms_events_group=RmsEventsGroup(name="cache benchmark"))
    compilation_seconds: float = perf_counter() - compilation_start
    if use_block_string_cache:
        problem.flush_block_string_cache()
        source_count: int = get_cache_entry_count(cache_path=cache_path)
    else:
        source_count = 0
    return CacheTiming(
        load_seconds=load_seconds,
        power_flow_seconds=power_flow_seconds,
        initialization_seconds=initialization_seconds,
        compilation_seconds=compilation_seconds,
        source_count=source_count,
    )


def print_case_timing(case_name: str, uncached: CacheTiming, cold: CacheTiming, warm: CacheTiming) -> None:
    """Print one concise per-fixture source-cache comparison.

    :param case_name: Fixture whose timings are displayed.
    :param uncached: Reference construction without a source cache.
    :param cold: Cache-populating construction.
    :param warm: Construction reusing the cold cache.
    :return: None.
    """
    load_speedup: float = uncached.load_seconds / warm.load_seconds
    power_flow_speedup: float = uncached.power_flow_seconds / warm.power_flow_seconds
    initialization_speedup: float = uncached.initialization_seconds / warm.initialization_seconds
    compilation_speedup: float = uncached.compilation_seconds / warm.compilation_seconds
    total_speedup: float = uncached.get_total_seconds() / warm.get_total_seconds()
    print(
        f"{case_name:7s} load={uncached.load_seconds:.3f}/{warm.load_seconds:.3f}s ({load_speedup:.2f}x) "
        f"pf={uncached.power_flow_seconds:.3f}/{warm.power_flow_seconds:.3f}s ({power_flow_speedup:.2f}x) "
        f"init={uncached.initialization_seconds:.3f}/{warm.initialization_seconds:.3f}s ({initialization_speedup:.2f}x) "
        f"compile={uncached.compilation_seconds:.3f}/{warm.compilation_seconds:.3f}s ({compilation_speedup:.2f}x) "
        f"overall={uncached.get_total_seconds():.3f}/{warm.get_total_seconds():.3f}s ({total_speedup:.2f}x) "
        f"cold={cold.get_total_seconds():.3f}s strings={warm.source_count}"
    )


def main() -> None:
    """Measure isolated uncached, cold, and warm source construction for all fixtures.

    :return: None.
    """
    with TemporaryDirectory(prefix="veragrid_rms_source_cache_") as temporary_directory:
        case_name: str
        for case_name in get_case_names():
            cache_path: Path = Path(temporary_directory) / (case_name.lower() + ".sqlite")
            uncached: CacheTiming = time_problem_construction(
                case_name=case_name,
                use_block_string_cache=False,
                cache_path=cache_path,
            )
            cold: CacheTiming = time_problem_construction(
                case_name=case_name,
                use_block_string_cache=True,
                cache_path=cache_path,
            )
            warm: CacheTiming = time_problem_construction(
                case_name=case_name,
                use_block_string_cache=True,
                cache_path=cache_path,
            )
            if warm.source_count > 0:
                pass
            else:
                raise AssertionError(case_name + " did not persist generated RMS source.")
            print_case_timing(case_name=case_name, uncached=uncached, cold=cold, warm=warm)


if __name__ == "__main__":
    main()
else:
    pass
