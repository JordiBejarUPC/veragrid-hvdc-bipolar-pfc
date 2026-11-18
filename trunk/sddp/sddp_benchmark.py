# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Reproducible wall-clock and numerical benchmark for experimental SDDP drivers.

Run from the VeraGrid repository root:

    .venv/bin/python -m trunk.sddp.sddp_benchmark --repetitions 3

The default case is the client-facing SDDP demo.  The benchmark reloads it for
every repetition so no implementation can benefit from a mutated circuit.  A
candidate must be registered here only after it is a complete implementation;
its result fingerprint is checked against the first baseline repetition.
"""
from __future__ import annotations

import argparse
import json
from enum import Enum
from pathlib import Path
from time import perf_counter
from typing import Callable, List, Tuple, Union

import numpy as np

from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.IO.file_open import FileOpen
from VeraGridEngine.Simulations.Sddp.sddp_driver import SddpDriver, SddpHm3Driver
from VeraGridEngine.Simulations.Sddp.sddp_options import SddpOptions
from VeraGridEngine.basic_structures import IntVec
from trunk.sddp.sddp_implementation_baseline import create_driver as create_baseline_driver


class SddpImplementation(Enum):
    """SDDP implementations that are complete enough for an apples-to-apples run."""

    Baseline = "baseline"
    HighsCached = "highs-cached"
    HighsCachedHm3 = "highs-cached-hm3"


class SddpBenchmarkRecord:
    """Store one benchmark repetition and its numerical correctness fingerprint."""

    __slots__ = (
        "implementation",
        "repetition",
        "load_seconds",
        "run_seconds",
        "iterations",
        "final_lower_bound",
        "final_upper_bound",
        "cut_count",
        "converged_time_steps",
        "modeled_time_steps",
    )

    def __init__(
        self,
        implementation: SddpImplementation,
        repetition: int,
        load_seconds: float,
        run_seconds: float,
        iterations: int,
        final_lower_bound: float,
        final_upper_bound: float,
        cut_count: int,
        converged_time_steps: int,
        modeled_time_steps: int,
    ) -> None:
        """Initialize one completed benchmark result.

        :param implementation: Executed driver implementation.
        :param repetition: One-based repetition number.
        :param load_seconds: Fresh-demo loading duration in seconds.
        :param run_seconds: SDDP driver duration in seconds.
        :param iterations: Number of completed forward/backward iterations.
        :param final_lower_bound: Last reported SDDP lower bound.
        :param final_upper_bound: Last reported SDDP upper bound.
        :param cut_count: Total retained unconditional Benders-cut count.
        :param converged_time_steps: Number of acceptable final-policy time steps.
        :param modeled_time_steps: Total number of benchmark time steps.
        :return: None.
        """
        self.implementation: SddpImplementation = implementation
        self.repetition: int = repetition
        self.load_seconds: float = load_seconds
        self.run_seconds: float = run_seconds
        self.iterations: int = iterations
        self.final_lower_bound: float = final_lower_bound
        self.final_upper_bound: float = final_upper_bound
        self.cut_count: int = cut_count
        self.converged_time_steps: int = converged_time_steps
        self.modeled_time_steps: int = modeled_time_steps

    def to_dict(self) -> dict[str, Union[str, int, float]]:
        """Return a JSON-compatible representation of this result.

        :return: Flat metrics dictionary suitable for persistent benchmark evidence.
        """
        values: dict[str, Union[str, int, float]] = dict()
        values["implementation"] = self.implementation.value
        values["repetition"] = self.repetition
        values["load_seconds"] = self.load_seconds
        values["run_seconds"] = self.run_seconds
        values["iterations"] = self.iterations
        values["final_lower_bound"] = self.final_lower_bound
        values["final_upper_bound"] = self.final_upper_bound
        values["cut_count"] = self.cut_count
        values["converged_time_steps"] = self.converged_time_steps
        values["modeled_time_steps"] = self.modeled_time_steps
        return values


def record_from_dict(values: dict[str, Union[str, int, float]]) -> SddpBenchmarkRecord:
    """Reconstruct one benchmark record previously persisted by this harness.

    :param values: JSON-decoded benchmark metrics dictionary.
    :return: Typed benchmark record.
    """
    implementation: SddpImplementation = SddpImplementation(str(values["implementation"]))
    record: SddpBenchmarkRecord = SddpBenchmarkRecord(
        implementation=implementation,
        repetition=int(values["repetition"]),
        load_seconds=float(values["load_seconds"]),
        run_seconds=float(values["run_seconds"]),
        iterations=int(values["iterations"]),
        final_lower_bound=float(values["final_lower_bound"]),
        final_upper_bound=float(values["final_upper_bound"]),
        cut_count=int(values["cut_count"]),
        converged_time_steps=int(values["converged_time_steps"]),
        modeled_time_steps=int(values["modeled_time_steps"]),
    )
    return record


DriverFactory = Callable[[MultiCircuit, SddpOptions, Union[IntVec, None]], SddpDriver]


def get_implementation_factory(implementation: SddpImplementation) -> DriverFactory:
    """Return the driver constructor associated with one explicit benchmark variant.

    :param implementation: Completed SDDP implementation selected at the command line.
    :return: Constructor for the selected driver implementation.
    """
    if implementation == SddpImplementation.Baseline:
        factory: DriverFactory = create_baseline_driver
    elif implementation == SddpImplementation.HighsCached:
        factory = SddpDriver
    elif implementation == SddpImplementation.HighsCachedHm3:
        factory = SddpHm3Driver
    else:
        raise ValueError(f"Unsupported SDDP implementation: {implementation}")
    return factory


def create_options(iterations: int, forward_samples: int, random_seed: int) -> SddpOptions:
    """Create identical, deterministic SDDP settings for every implementation run.

    :param iterations: Maximum number of SDDP forward/backward iterations.
    :param forward_samples: Number of forward Monte Carlo paths per iteration.
    :param random_seed: Common random seed for all compared implementations.
    :return: Benchmark SDDP options.
    """
    options: SddpOptions = SddpOptions(
        max_iterations=iterations,
        n_forward_samples=forward_samples,
        random_seed=random_seed,
    )
    return options


def get_last_bound(bounds: np.ndarray) -> float:
    """Extract a finite terminal bound while handling an unexpectedly empty run.

    :param bounds: One-dimensional SDDP bound history.
    :return: Last bound, or NaN when no iteration completed.
    """
    bound: float
    if bounds.size > 0:
        bound = float(bounds[-1])
    else:
        bound = float("nan")
    return bound


def run_repetition(
    implementation: SddpImplementation,
    repetition: int,
    grid_path: Path,
    iterations: int,
    forward_samples: int,
    random_seed: int,
) -> SddpBenchmarkRecord:
    """Load the demo and execute exactly one isolated SDDP benchmark repetition.

    :param implementation: Driver implementation to execute.
    :param repetition: One-based repetition number.
    :param grid_path: Immutable client-facing SDDP demonstration file.
    :param iterations: Maximum SDDP iterations for this run.
    :param forward_samples: Forward paths per iteration.
    :param random_seed: Shared SDDP random seed.
    :return: Completed runtime and numerical-fingerprint record.
    """
    load_started: float = perf_counter()
    loader: FileOpen = FileOpen(file_name=str(grid_path))
    grid: MultiCircuit = loader.open()
    load_seconds: float = perf_counter() - load_started

    # Rebuild options too: drivers may retain mutable cuts in their result containers.
    options: SddpOptions = create_options(
        iterations=iterations,
        forward_samples=forward_samples,
        random_seed=random_seed,
    )
    factory: DriverFactory = get_implementation_factory(implementation=implementation)
    driver: SddpDriver = factory(grid, options, None)

    run_started: float = perf_counter()
    driver.run()
    run_seconds: float = perf_counter() - run_started

    cut_count: int = sum(len(stage_cuts) for stage_cuts in driver.results.stage_cuts)
    modeled_time_steps: int = len(driver.time_indices) if driver.time_indices is not None else 0
    converged_time_steps: int = int(np.count_nonzero(driver.results.converged))
    record: SddpBenchmarkRecord = SddpBenchmarkRecord(
        implementation=implementation,
        repetition=repetition,
        load_seconds=load_seconds,
        run_seconds=run_seconds,
        iterations=int(driver.results.lower_bounds.size),
        final_lower_bound=get_last_bound(driver.results.lower_bounds),
        final_upper_bound=get_last_bound(driver.results.upper_bounds),
        cut_count=cut_count,
        converged_time_steps=converged_time_steps,
        modeled_time_steps=modeled_time_steps,
    )
    return record


def validate_repetitions(
    reference: SddpBenchmarkRecord,
    candidate: SddpBenchmarkRecord,
) -> None:
    """Assert that deterministic repetitions retain the same result fingerprint.

    :param reference: First completed repetition used as the numerical reference.
    :param candidate: Later repetition that must reproduce the reference result.
    :return: None.
    """
    same_iterations: bool = candidate.iterations == reference.iterations
    same_cuts: bool = candidate.cut_count == reference.cut_count
    same_bounds: bool = bool(
        np.isclose(candidate.final_lower_bound, reference.final_lower_bound, rtol=1e-9, atol=1e-7)
        and np.isclose(candidate.final_upper_bound, reference.final_upper_bound, rtol=1e-9, atol=1e-7)
    )
    same_convergence: bool = (
        candidate.converged_time_steps == reference.converged_time_steps
        and candidate.modeled_time_steps == reference.modeled_time_steps
    )
    if same_iterations and same_cuts and same_bounds and same_convergence:
        pass
    else:
        raise RuntimeError(
            "SDDP benchmark repetitions produced different numerical fingerprints; "
            "do not compare their timings."
        )


def load_reference_record(reference_path: Path) -> SddpBenchmarkRecord:
    """Load the first successful baseline record for a cross-implementation check.

    :param reference_path: JSON evidence written by a baseline benchmark run.
    :return: Baseline record used as the numerical comparison reference.
    """
    with reference_path.open("r", encoding="utf-8") as stream:
        loaded_values = json.load(stream)
    if isinstance(loaded_values, list) and len(loaded_values) > 0:
        first_value = loaded_values[0]
        if isinstance(first_value, dict):
            reference: SddpBenchmarkRecord = record_from_dict(first_value)
        else:
            raise RuntimeError("SDDP benchmark reference JSON must contain metric dictionaries.")
    else:
        raise RuntimeError("SDDP benchmark reference JSON contains no completed repetitions.")
    return reference


def validate_against_reference(
    reference: SddpBenchmarkRecord,
    candidate: SddpBenchmarkRecord,
) -> None:
    """Reject a faster candidate whose final numerical fingerprint diverges materially.

    :param reference: Saved baseline result using identical study settings.
    :param candidate: Completed experimental implementation result.
    :return: None.
    """
    same_discrete_fingerprint: bool = (
        candidate.iterations == reference.iterations
        and candidate.cut_count == reference.cut_count
        and candidate.converged_time_steps == reference.converged_time_steps
        and candidate.modeled_time_steps == reference.modeled_time_steps
    )
    close_bounds: bool = bool(
        np.isclose(candidate.final_lower_bound, reference.final_lower_bound, rtol=2e-6, atol=1e-7)
        and np.isclose(candidate.final_upper_bound, reference.final_upper_bound, rtol=2e-6, atol=1e-7)
    )
    if same_discrete_fingerprint and close_bounds:
        pass
    else:
        raise RuntimeError(
            "SDDP implementation differs from the supplied baseline beyond the accepted "
            "two-parts-per-million terminal-bound tolerance."
        )


def write_records(output_path: Path, records: List[SddpBenchmarkRecord]) -> None:
    """Persist benchmark evidence as one JSON array after all repetitions succeed.

    :param output_path: Destination JSON file.
    :param records: Completed benchmark repetitions.
    :return: None.
    """
    serialized: List[dict[str, Union[str, int, float]]] = list()
    record: SddpBenchmarkRecord
    for record in records:
        serialized.append(record.to_dict())

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as stream:
        json.dump(serialized, stream, indent=2)


def parse_arguments() -> argparse.Namespace:
    """Parse the deliberately small set of inputs needed for comparable SDDP runs.

    :return: Validated command-line argument namespace.
    """
    repository_root: Path = Path(__file__).resolve().parents[2]
    default_grid: Path = Path(
        "/home/santi/Git/eRoots/VeraGridDemos/Client facing demos/SDDP/SDDP_demo.veragrid"
    )
    default_output: Path = repository_root / "trunk" / "sddp" / "results" / "baseline.json"
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--implementation", choices=[item.value for item in SddpImplementation], default="baseline")
    parser.add_argument("--grid", type=Path, default=default_grid)
    parser.add_argument("--iterations", type=int, default=20)
    parser.add_argument("--forward-samples", type=int, default=5)
    parser.add_argument("--random-seed", type=int, default=42)
    parser.add_argument("--repetitions", type=int, default=3)
    parser.add_argument("--output", type=Path, default=default_output)
    parser.add_argument("--reference", type=Path, default=None)
    arguments: argparse.Namespace = parser.parse_args()
    if arguments.iterations < 1 or arguments.forward_samples < 1 or arguments.repetitions < 1:
        parser.error("--iterations, --forward-samples, and --repetitions must be positive")
    elif not arguments.grid.is_file():
        parser.error(f"--grid does not exist: {arguments.grid}")
    elif arguments.reference is not None and not arguments.reference.is_file():
        parser.error(f"--reference does not exist: {arguments.reference}")
    else:
        pass
    return arguments


def main() -> None:
    """Execute repeatable baseline measurements and persist their comparison evidence.

    :return: None.
    """
    arguments: argparse.Namespace = parse_arguments()
    implementation: SddpImplementation = SddpImplementation(arguments.implementation)
    records: List[SddpBenchmarkRecord] = list()
    reference: Union[SddpBenchmarkRecord, None] = None
    baseline_reference: Union[SddpBenchmarkRecord, None] = None
    if arguments.reference is not None:
        baseline_reference = load_reference_record(reference_path=arguments.reference)
    else:
        pass
    repetition: int
    for repetition in range(1, arguments.repetitions + 1):
        record: SddpBenchmarkRecord = run_repetition(
            implementation=implementation,
            repetition=repetition,
            grid_path=arguments.grid,
            iterations=arguments.iterations,
            forward_samples=arguments.forward_samples,
            random_seed=arguments.random_seed,
        )
        if reference is None:
            reference = record
        else:
            validate_repetitions(reference=reference, candidate=record)
        if baseline_reference is not None:
            validate_against_reference(reference=baseline_reference, candidate=record)
        else:
            pass
        records.append(record)
        print(
            f"{implementation.value} {repetition}/{arguments.repetitions}: "
            f"run={record.run_seconds:.3f}s, iterations={record.iterations}, "
            f"cuts={record.cut_count}, LB={record.final_lower_bound:.6g}, "
            f"UB={record.final_upper_bound:.6g}",
            flush=True,
        )

    write_records(output_path=arguments.output, records=records)
    run_times: np.ndarray = np.asarray([record.run_seconds for record in records], dtype=float)
    print(
        f"median={float(np.median(run_times)):.3f}s, "
        f"minimum={float(np.min(run_times)):.3f}s, output={arguments.output}",
        flush=True,
    )


if __name__ == "__main__":
    main()
