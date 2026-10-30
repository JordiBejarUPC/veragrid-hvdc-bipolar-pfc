"""Benchmark Numba CLU against SciPy SuperLU on Matrix Market systems.

Run ``python -m trunk.linear_algebra.clu_benchmarks`` for every supplied matrix,
or append matrix names such as ``1138_bus ACTIVSg2000`` for a smaller run.
Each timing excludes Matrix Market loading and Numba compilation.
"""

from pathlib import Path
from time import perf_counter
import sys

import numpy as np
import pandas as pd
import scipy.io
import scipy.sparse as sp
import scipy.sparse.linalg as spla

from VeraGridEngine.Utils.Sparse.clu import (Numeric, Options, Statistics, Status, Symbolic,
                                             Workspace, _FactoredMatrix, analyze, factorize,
                                             solve, status_name)


def prepare_matrix(path: Path) -> sp.csc_matrix:
    """Build the stabilized real CSC system used by the native CLU benchmark.

    :param path: Matrix Market input path.
    :return: Square, diagonally stabilized CSC matrix.
    """
    with path.open("r", encoding="ascii") as stream:
        header: list[str] = stream.readline().lower().split()
    loaded: sp.spmatrix | np.ndarray = scipy.io.mmread(path)
    matrix: sp.csc_matrix = sp.csc_matrix(loaded)
    if header[3] == "pattern":
        coordinates: sp.coo_matrix = matrix.tocoo()
        coordinates.data = np.where(coordinates.row == coordinates.col, 0.0, 0.05)
        matrix = coordinates.tocsc()
        matrix.eliminate_zeros()
    else:
        pass
    if np.iscomplexobj(matrix.data):
        identity: sp.csc_matrix = sp.eye(2, format="csc")
        rotation: sp.csc_matrix = sp.csc_matrix(np.array([[0.0, -1.0], [1.0, 0.0]]))
        matrix = (sp.kron(matrix.real, identity, format="csc")
                  + sp.kron(matrix.imag, rotation, format="csc")).tocsc()
    else:
        matrix = sp.csc_matrix(matrix, dtype=np.float64)
    if matrix.shape[0] != matrix.shape[1]:
        matrix = (matrix @ matrix.T if matrix.shape[0] < matrix.shape[1]
                  else matrix.T @ matrix).tocsc()
    else:
        pass
    diagonal: np.ndarray = matrix.diagonal()
    off_diagonal: sp.csc_matrix = (matrix - sp.diags(diagonal, format="csc")).tocsc()
    off_diagonal.eliminate_zeros()
    row_sums: np.ndarray = np.asarray(abs(off_diagonal).sum(axis=1)).reshape(-1)
    magnitudes: np.ndarray = abs(diagonal) + row_sums + 1.0
    stabilized: sp.csc_matrix = (off_diagonal + sp.diags(
        np.where(diagonal < 0.0, -magnitudes, magnitudes), format="csc")).tocsc()
    stabilized.sum_duplicates()
    stabilized.sort_indices()
    return stabilized


def symmetric_pattern(path: Path, matrix: sp.csc_matrix) -> bool:
    """Select the native benchmark's structural-symmetry option.

    :param path: Matrix Market input path.
    :param matrix: Prepared CSC matrix.
    :return: Whether CLU can use symmetric-pattern analysis.
    """
    with path.open("r", encoding="ascii") as stream:
        header: list[str] = stream.readline().lower().split()
    if header[4] == "symmetric":
        return True
    elif matrix.shape[0] >= 4000:
        pattern: sp.csc_matrix = matrix.copy()
        pattern.data[:] = 1.0
        return (pattern != pattern.T).nnz == 0
    else:
        return False


def relative_error(actual: np.ndarray, reference: np.ndarray) -> float:
    """Measure solution disagreement without dividing by zero.

    :param actual: Candidate solution.
    :param reference: SuperLU solution.
    :return: Relative Euclidean error.
    """
    return float(np.linalg.norm(actual - reference) /
                 max(np.linalg.norm(reference), np.finfo(np.float64).eps))


def report(name: str, case: str, method: str, seconds: float,
           matrix: sp.csc_matrix, rhs: np.ndarray, actual: np.ndarray,
           reference: np.ndarray, records: list[tuple],
           converged: bool = True) -> None:
    """Print one timed method with its final-system accuracy.

    :param name: Matrix name.
    :param case: Change scenario.
    :param method: Solver path.
    :param seconds: Average seconds per operation.
    :param matrix: Final changed matrix.
    :param rhs: Fixed right-hand side.
    :param actual: Method's final solution.
    :param reference: SuperLU's final solution.
    :param records: Collected benchmark rows for the final tables.
    :param converged: Whether every repeated update met the correction tolerance.
    :return: Nothing.
    """
    residual: float = float(np.linalg.norm(matrix @ actual - rhs) /
                            max(np.linalg.norm(rhs), np.finfo(np.float64).eps))
    error: float = relative_error(actual, reference)
    if not converged:
        status: str = "not_converged"
    elif residual > 1e-8 or error > 1e-8:
        status = "check"
    else:
        status = "ok"
    records.append((name, case, method, seconds, residual, error, status))
    print(f"{name},{case},{method},{seconds:.9g},{residual:.3e},{error:.3e},{status}", flush=True)


def benchmark_initial(name: str, matrix: sp.csc_matrix,
                      symmetric: bool, rhs: np.ndarray, records: list[tuple]) -> None:
    """Time fresh CLU analysis, factorization, solve, and SuperLU.

    :param name: Matrix name.
    :param matrix: Prepared CSC system.
    :param symmetric: Structural-symmetry setting.
    :param rhs: Fixed right-hand side.
    :param records: Collected benchmark rows for the final tables.
    :return: Nothing.
    """
    # Compile the numeric kernels before measuring a first-use solve.
    _FactoredMatrix(matrix, symmetric_pattern=symmetric).solve(rhs)
    warm_options: Options = Options(symmetric_pattern=symmetric)
    warm_symbolic: Symbolic = Symbolic()
    warm_statistics: Statistics = Statistics()
    warm_numeric: Numeric = Numeric()
    warm_workspace: Workspace = Workspace(matrix.shape[0])
    warm_output: np.ndarray = np.empty(matrix.shape[0], dtype=np.float64)
    if (analyze(matrix, warm_options, warm_symbolic, warm_statistics) is not Status.SUCCESS
            or factorize(matrix, warm_symbolic, warm_options, warm_numeric) is not Status.SUCCESS
            or solve(warm_numeric, rhs, warm_output, warm_workspace) is not Status.SUCCESS):
        raise RuntimeError("CLU warmup failed")
    else:
        pass
    start: float = perf_counter()
    superlu_factors: spla.SuperLU = spla.splu(matrix.copy())
    superlu_factor_seconds: float = perf_counter() - start
    start = perf_counter()
    reference: np.ndarray = superlu_factors.solve(rhs)
    superlu_solve_seconds: float = perf_counter() - start
    options: Options = Options(symmetric_pattern=symmetric)
    symbolic: Symbolic = Symbolic()
    statistics: Statistics = Statistics()
    numeric: Numeric = Numeric()
    workspace: Workspace = Workspace(matrix.shape[0])
    start = perf_counter()
    analysis_status: Status = analyze(matrix, options, symbolic, statistics)
    analysis_seconds: float = perf_counter() - start
    if analysis_status is not Status.SUCCESS:
        raise RuntimeError(f"analysis failed: {status_name(analysis_status)}")
    else:
        pass
    start = perf_counter()
    factor_status: Status = factorize(matrix, symbolic, options, numeric)
    factor_seconds: float = perf_counter() - start
    if factor_status is not Status.SUCCESS:
        raise RuntimeError(f"factorization failed: {status_name(factor_status)}")
    else:
        pass
    actual: np.ndarray = np.empty(matrix.shape[0], dtype=np.float64)
    start = perf_counter()
    solve_status: Status = solve(numeric, rhs, actual, workspace)
    solve_seconds: float = perf_counter() - start
    if solve_status is not Status.SUCCESS:
        raise RuntimeError(f"solve failed: {status_name(solve_status)}")
    else:
        pass
    report(name, "initial", "clu_total", analysis_seconds + factor_seconds + solve_seconds,
           matrix, rhs, actual, reference, records)
    report(name, "initial", "clu_analysis", analysis_seconds, matrix, rhs, actual, reference, records)
    report(name, "initial", "clu_factor", factor_seconds, matrix, rhs, actual, reference, records)
    report(name, "initial", "clu_solve", solve_seconds, matrix, rhs, actual, reference, records)
    report(name, "initial", "superlu_total", superlu_factor_seconds + superlu_solve_seconds,
           matrix, rhs, reference, reference, records)


def benchmark_row_changes(name: str, matrix: sp.csc_matrix,
                          symmetric: bool, rhs: np.ndarray, repeats: int,
                          records: list[tuple]) -> None:
    """Compare same-pattern replay, new SuperLU, and a rank-one row solve.

    :param name: Matrix name.
    :param matrix: Prepared CSC system.
    :param symmetric: Structural-symmetry setting.
    :param rhs: Fixed right-hand side.
    :param repeats: Number of progressively changed row values.
    :param records: Collected benchmark rows for the final tables.
    :return: Nothing.
    """
    row: int = matrix.shape[0] // 2
    positions: np.ndarray = np.flatnonzero(matrix.indices == row)
    columns: np.ndarray = np.searchsorted(matrix.indptr[1:], positions, side="right")
    original: np.ndarray = matrix.data[positions].copy()
    changed: sp.csc_matrix = matrix.copy()
    factors: _FactoredMatrix = _FactoredMatrix(matrix, symmetric_pattern=symmetric)
    workspace: Workspace = Workspace(matrix.shape[0])
    # A row change is e_row times a sparse row vector; two old solves are reusable.
    original_solution: np.ndarray = factors.solve(rhs, workspace)
    unit_row: np.ndarray = np.zeros(matrix.shape[0], dtype=np.float64)
    unit_row[row] = 1.0
    response: np.ndarray = factors.solve(unit_row, workspace)
    factors.refactor(matrix, workspace)
    actual: np.ndarray = np.empty(matrix.shape[0], dtype=np.float64)
    start: float = perf_counter()
    for step in range(repeats):
        changed.data[positions] = original * (1.0 + 1e-4 * (step + 1))
        factors.refactor(changed, workspace)
        actual = factors.solve(rhs, workspace)
    replay_seconds: float = (perf_counter() - start) / repeats
    reference: np.ndarray = np.empty(matrix.shape[0], dtype=np.float64)
    start = perf_counter()
    for step in range(repeats):
        changed.data[positions] = original * (1.0 + 1e-4 * (step + 1))
        reference = spla.splu(changed).solve(rhs)
    superlu_seconds: float = (perf_counter() - start) / repeats
    rank_one: np.ndarray = np.empty(matrix.shape[0], dtype=np.float64)
    start = perf_counter()
    for step in range(repeats):
        changed.data[positions] = original * (1.0 + 1e-4 * (step + 1))
        delta: np.ndarray = changed.data[positions] - original
        denominator: float = 1.0 + float(delta @ response[columns])
        if abs(denominator) <= np.finfo(np.float64).eps:
            raise np.linalg.LinAlgError("rank-one update denominator vanished")
        else:
            rank_one = original_solution - response * (float(delta @ original_solution[columns]) / denominator)
    rank_one_seconds: float = (perf_counter() - start) / repeats
    report(name, "row_values", "clu_refactor_solve", replay_seconds, changed, rhs, actual, reference, records)
    report(name, "row_values", "superlu_factor_solve", superlu_seconds, changed, rhs, reference, reference, records)
    report(name, "row_values", "rank_one_solve", rank_one_seconds, changed, rhs, rank_one, reference, records)


def benchmark_small_changes(name: str, matrix: sp.csc_matrix,
                            symmetric: bool, rhs: np.ndarray, repeats: int,
                            records: list[tuple]) -> None:
    """Compare replay, SuperLU, and old-factor residual corrections.

    :param name: Matrix name.
    :param matrix: Prepared CSC system.
    :param symmetric: Structural-symmetry setting.
    :param rhs: Fixed right-hand side.
    :param repeats: Number of progressively changed value sets.
    :param records: Collected benchmark rows for the final tables.
    :return: Nothing.
    """
    changed: sp.csc_matrix = matrix.copy()
    original: np.ndarray = matrix.data.copy()
    # Vary entries independently so the correction is tested beyond uniform scaling.
    perturbation: np.ndarray = original * ((np.arange(original.size) % 17 - 8) / 8.0)
    replay_factors: _FactoredMatrix = _FactoredMatrix(matrix, symmetric_pattern=symmetric)
    old_factors: _FactoredMatrix = _FactoredMatrix(matrix, symmetric_pattern=symmetric)
    workspace: Workspace = Workspace(matrix.shape[0])
    old_workspace: Workspace = Workspace(matrix.shape[0])
    original_solution: np.ndarray = old_factors.solve(rhs, old_workspace)
    replay_factors.refactor(matrix, workspace)
    warm_residual: np.ndarray = rhs - matrix @ original_solution
    old_factors.solve(warm_residual, old_workspace)
    actual: np.ndarray = np.empty(matrix.shape[0], dtype=np.float64)
    start: float = perf_counter()
    for step in range(repeats):
        changed.data[:] = original + perturbation * (1e-4 * (step + 1))
        replay_factors.refactor(changed, workspace)
        actual = replay_factors.solve(rhs, workspace)
    replay_seconds: float = (perf_counter() - start) / repeats
    reference: np.ndarray = np.empty(matrix.shape[0], dtype=np.float64)
    start = perf_counter()
    for step in range(repeats):
        changed.data[:] = original + perturbation * (1e-4 * (step + 1))
        reference = spla.splu(changed).solve(rhs)
    superlu_seconds: float = (perf_counter() - start) / repeats
    corrected: np.ndarray = np.empty(matrix.shape[0], dtype=np.float64)
    converged: bool = True
    rhs_norm: float = max(float(np.linalg.norm(rhs)), np.finfo(np.float64).eps)
    start = perf_counter()
    for step in range(repeats):
        changed.data[:] = original + perturbation * (1e-4 * (step + 1))
        corrected = original_solution.copy()
        for iteration in range(6):
            residual: np.ndarray = rhs - changed @ corrected
            if np.linalg.norm(residual) / rhs_norm <= 1e-10:
                break
            else:
                corrected += old_factors.solve(residual, old_workspace)
        residual = rhs - changed @ corrected
        if np.linalg.norm(residual) / rhs_norm > 1e-10:
            converged = False
        else:
            pass
    correction_seconds: float = (perf_counter() - start) / repeats
    report(name, "all_values", "clu_refactor_solve", replay_seconds, changed, rhs, actual, reference, records)
    report(name, "all_values", "superlu_factor_solve", superlu_seconds, changed, rhs, reference, reference, records)
    report(name, "all_values", "old_clu_correction", correction_seconds,
           changed, rhs, corrected, reference, records, converged)


def display_tables(records: list[tuple]) -> None:
    """Display compact pandas timing comparisons after all matrices finish.

    :param records: Benchmark rows in CSV column order.
    :return: Nothing.
    """
    if len(records) == 0:
        return
    else:
        pass
    frame: pd.DataFrame = pd.DataFrame.from_records(
        records, columns=("matrix", "case", "method", "seconds", "residual", "error", "status"))
    initial: pd.DataFrame = frame.loc[frame["case"] == "initial"].pivot(
        index="matrix", columns="method", values="seconds")
    initial = initial.reindex(columns=("clu_analysis", "clu_factor", "clu_solve", "clu_total", "superlu_total")) * 1000.0
    initial.columns = ("CLU analysis ms", "CLU factor ms", "CLU solve ms", "CLU total ms", "SuperLU total ms")
    initial["SuperLU / CLU"] = initial["SuperLU total ms"] / initial["CLU total ms"]
    row: pd.DataFrame = frame.loc[frame["case"] == "row_values"].pivot(
        index="matrix", columns="method", values="seconds")
    row = row.reindex(columns=("clu_refactor_solve", "superlu_factor_solve", "rank_one_solve")) * 1000.0
    row.columns = ("CLU refactor ms", "SuperLU factor ms", "Rank-one solve ms")
    row["SuperLU / CLU"] = row["SuperLU factor ms"] / row["CLU refactor ms"]
    row["CLU / rank-one"] = row["CLU refactor ms"] / row["Rank-one solve ms"]
    whole: pd.DataFrame = frame.loc[frame["case"] == "all_values"].pivot(
        index="matrix", columns="method", values="seconds")
    whole = whole.reindex(columns=("clu_refactor_solve", "superlu_factor_solve", "old_clu_correction")) * 1000.0
    whole.columns = ("CLU refactor ms", "SuperLU factor ms", "Old-CLU correction ms")
    whole["SuperLU / CLU"] = whole["SuperLU factor ms"] / whole["CLU refactor ms"]
    whole["CLU / correction"] = whole["CLU refactor ms"] / whole["Old-CLU correction ms"]
    statuses: pd.DataFrame = frame.loc[frame["case"] == "all_values"].pivot(
        index="matrix", columns="method", values="status")
    whole["Correction status"] = statuses.reindex(columns=("old_clu_correction",))["old_clu_correction"]
    print("\nInitial factorization and solve\n", initial.round(3).to_string(), file=sys.stderr)
    print("\nSingle-row value changes, average per update\n", row.round(3).to_string(), file=sys.stderr)
    print("\nSmall changes to all values, average per update\n", whole.round(3).to_string(), file=sys.stderr)


def main(paths: list[Path], repeats: int = 5) -> None:
    """Run each scenario for selected Matrix Market matrices.

    :param paths: Matrix Market paths to benchmark.
    :param repeats: Number of value-update solves per matrix.
    :return: Nothing.
    """
    if repeats < 1:
        raise ValueError("repeats must be positive")
    else:
        pass
    records: list[tuple] = list()
    print("matrix,case,method,seconds_per_operation,relative_residual,relative_error,status", flush=True)
    for path in paths:
        try:
            matrix: sp.csc_matrix = prepare_matrix(path)
            symmetric: bool = symmetric_pattern(path, matrix)
            rhs: np.ndarray = matrix @ np.ones(matrix.shape[0], dtype=np.float64)
            benchmark_initial(path.stem, matrix, symmetric, rhs, records)
            benchmark_row_changes(path.stem, matrix, symmetric, rhs, repeats, records)
            benchmark_small_changes(path.stem, matrix, symmetric, rhs, repeats, records)
        except (ValueError, RuntimeError, np.linalg.LinAlgError) as error:
            print(f"{path.stem},failed,,,,,{error}", flush=True)
    display_tables(records)


def cli() -> None:
    """Select Matrix Market files from command-line names.

    :return: Nothing.
    """
    directory: Path = Path(__file__).with_name("matrix_market")
    selected: list[Path] = [directory / f"{name.removesuffix('.mtx')}.mtx" for name in sys.argv[1:]]
    if len(selected) == 0:
        selected = [path for path in sorted(directory.glob("*.mtx"))
                    if not path.stem.endswith("_b") and not path.stem.endswith("_guess")]
    else:
        pass
    main(selected)


if __name__ == "__main__":
    cli()
