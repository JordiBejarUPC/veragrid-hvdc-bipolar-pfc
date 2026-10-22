import time
import numpy as np
import pandas as pd
import scipy.sparse as sp
from VeraGridEngine.enumerations import SparseSolver
from VeraGridEngine.Utils.NumericalMethods.sparse_solve import (
    clu_linsolver, get_sparse_type, get_linear_solver, get_available_sparse_solvers,
)

import rust_solvers as rs

# Additionally we need to install:
# pip install cvxopt cvxoptklu pypardiso
# The Rust solvers need the shim built once:
#   cd ../../lu_pyshim && cargo build --release

if __name__ == '__main__':
    # Jacobian and right hand side for the Spain grid

    J = sp.load_npz("J_for_benchmark_Grid_for_loads.npz")
    F = np.load("F_for_benchmark_Grid_for_loads.npz")["F"]

    # J = sp.load_npz("J_for_benchmark_ieee14_RMS.npz")
    # F = np.load("F_for_benchmark_ieee14_RMS.npz")["F"]

    # J = sp.load_npz("J_for_benchmark_RMS.npz")
    # F = np.load("F_for_benchmark_RMS.npz")["F"]
    # J = sp.load_npz("J.npz")
    # F = np.load("F.npz")['F']
    n, m = J.shape

    solver_types = [SparseSolver.UMFPACK,
                    SparseSolver.KLU,
                    SparseSolver.SuperLU,
                    SparseSolver.ILU,
                    # SparseSolver.GMRES,
                    SparseSolver.Pardiso,
                    SparseSolver.CLU,
                    ]

    repetitions = 10

    # (label, matrix, callable). The VeraGrid rows keep their original
    # get_sparse_type / get_linear_solver wiring. The Rust rows prepare their
    # own CSC copy in __init__, which is the same hoist out of the timed loop
    # that `get_sparse_type(st)(J)` is for the VeraGrid rows.
    cases = list()
    for st in solver_types:
        if st in get_available_sparse_solvers():
            if st == SparseSolver.CLU:
                # Separate fresh analysis from repeated solves with resident serial CLU factors.
                cases.append(("CLU serial (cold)", get_sparse_type(st)(J), clu_linsolver))
                cases.append(("CLU serial (retained)", get_sparse_type(st)(J), get_linear_solver(st)))
            else:
                cases.append((str(st), get_sparse_type(st)(J), get_linear_solver(st)))
        else:
            print(f"Skipping {st}: backend unavailable")

    cases += [(w.label, J, w) for w in (
        rs.KluRsFull(J),                  # analyze+factor+solve, like spsolve
        # rs.KluRsReuse(J),                 # refactor+solve, Newton inner loop
        rs.CktLuFull(J, threads=1),
        rs.CktLuReuse(J, threads=1),
        rs.CktLuFull(J, threads=4),
        rs.CktLuReuse(J, threads=4),
    )]

    norm_F = np.linalg.norm(F)
    print(f"J: {J.shape}, nnz={J.nnz}, repetitions={repetitions}\n")

    reference_x: np.ndarray | None = None
    reference_norm: float = 0.0
    comparison_rtol: float = 1e-8
    comparison_atol: float = 1e-10
    results: list[dict[str, object]] = list()

    for label, J2, solver in cases:
        np.random.seed(0)

        dt: float = 0.0
        first_x: np.ndarray | None = None
        x: np.ndarray | None = None
        repeat_error: float = 0.0
        try:
            # Warm library startup and initialize resident factors outside the timer.
            solver(J2, F)
            for r in range(repetitions):
                # Normalize solver-specific shapes so every backend is compared as
                # the same one-dimensional solution vector.
                start: float = time.perf_counter()
                raw_solution: np.ndarray = solver(J2, F)
                dt += time.perf_counter() - start
                x = np.asarray(raw_solution, dtype=np.float64).reshape(-1)
                if first_x is None:
                    first_x = x.copy()
                else:
                    repeat_error = np.linalg.norm(x - first_x) / max(
                        np.linalg.norm(first_x), np.finfo(np.float64).eps)
        except Exception as error:
            # Native backend failures must remain visible without ending the comparison.
            print(f"{label} FAILED: {error}", flush=True)
        else:

            if x is None or first_x is None:
                raise RuntimeError(f"{label} did not return a solution")

            if reference_x is None:
                reference_x = x.copy()
                reference_norm = np.linalg.norm(reference_x)
            else:
                pass

            relative_error = np.linalg.norm(x - reference_x) / max(
                reference_norm, np.finfo(np.float64).eps)
            same_result = np.allclose(
                x, reference_x, rtol=comparison_rtol, atol=comparison_atol)

            # Timings are meaningless without this: a solver can be fast and wrong.
            resid = np.linalg.norm(J @ x - F) / norm_F

            results.append({
                "solver": label,
                "total_s": dt,
                "average_s": dt / repetitions,
                "rel_resid": resid,
                "rel_error": relative_error,
                "repeat_error": repeat_error,
                "same": same_result,
            })

    results_table = pd.DataFrame(results)
    print(results_table.to_string(index=False, float_format="{:.3e}".format),
          flush=True)

    print("\nMarkdown:\n"
          "| solver | total_s | average_s | rel_resid | rel_error | repeat_error | same |\n"
          "| --- | ---: | ---: | ---: | ---: | ---: | --- |", flush=True)
    for result in results:
        print(f"| {result['solver']} | {result['total_s']:.3e} "
              f"| {result['average_s']:.3e} | {result['rel_resid']:.3e} "
              f"| {result['rel_error']:.3e} | {result['repeat_error']:.3e} "
              f"| {result['same']} |", flush=True)
