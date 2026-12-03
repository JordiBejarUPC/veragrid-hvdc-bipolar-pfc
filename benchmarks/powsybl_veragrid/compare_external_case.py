"""Compare default AC load flows on an external IIDM without copying the case."""

import argparse
import json
from pathlib import Path
import time

import numpy as np
import VeraGridEngine.api as vg
from benchmarks.powsybl_veragrid.run_powsybl_veragrid_benchmark import _run_powsybl_case


def main() -> None:
    """Run both engines even if one of them does not converge.

    :return: None.
    """
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path, help="IIDM file to load in both engines")
    parser.add_argument("--powsybl-python", required=True, help="Python interpreter containing pypowsybl")
    args: argparse.Namespace = parser.parse_args()
    case: Path = args.case.resolve()
    if not case.is_file():
        parser.error(f"Case does not exist: {case}")
    else:
        pass

    # Run PowSyBl first so its result is available even if VeraGrid fails.
    powsybl: dict = _run_powsybl_case(args.powsybl_python, case, use_stored_guess=True,
                                      aligned_controls=True)
    print(json.dumps({"engine": "powsybl", "converged": powsybl["converged"],
                      "load_ms": powsybl["load_ms"], "power_flow_ms": powsybl["pf_ms"],
                      "buses": powsybl["n_buses"], "lines": powsybl["n_lines"],
                      "generators": powsybl["n_generators"], "loads": powsybl["n_loads"]}), flush=True)
    start: float = time.perf_counter()
    grid: vg.MultiCircuit = vg.open_file(str(case))
    import_time: float = time.perf_counter() - start
    start = time.perf_counter()
    options: vg.PowerFlowOptions = vg.PowerFlowOptions(
        use_stored_guess=True, solver_type=vg.SolverType.LM, max_iter=100,
        retry_with_other_methods=False, control_q=False, distributed_slack=False,
        control_taps_modules=False, control_taps_phase=False)
    driver: vg.PowerFlowDriver = vg.PowerFlowDriver(grid, options=options)
    driver.run()
    result: vg.PowerFlowResults = driver.results
    power_flow_time: float = time.perf_counter() - start
    print(json.dumps({"engine": "veragrid", "converged": bool(result.converged),
                      "load_ms": import_time * 1000.0, "power_flow_ms": power_flow_time * 1000.0,
                      "reported_error": float(result.error), "buses": len(grid.buses),
                      "logged_errors": driver.logger.error_count(),
                      "snapshot_signature_present": bool(result.snapshot_signature[0]),
                      "lines": len(grid.lines), "generators": len(grid.generators),
                      "loads": len(grid.loads)}), flush=True)
    # Compare only finite, connected line ends with identical original IIDM IDs.
    differences: list[tuple[float, str]] = list()
    line_flows: dict = powsybl["line_flows"]
    for idx, branch in enumerate(grid.get_branches()):
        other: list | None = line_flows.get(branch.code, None)
        if (result.converged and powsybl["converged"] and branch.active and other is not None
                and other[2] and other[3] and np.isfinite(result.Sf[idx])
                and np.isfinite(other[0]) and np.isfinite(other[1])):
            differences.append((float(abs(result.Sf[idx] - complex(other[0], other[1]))), branch.code))
        else:
            pass
    differences.sort(reverse=True)
    if differences:
        values: np.ndarray = np.asarray([item[0] for item in differences])
        print(json.dumps({"matched_connected_lines": len(differences),
                          "median_difference_mva": float(np.median(values)),
                          "p95_difference_mva": float(np.percentile(values, 95)),
                          "largest_difference_mva": differences[0][0],
                          "largest_difference_line": differences[0][1]}), flush=True)
    else:
        print(json.dumps({"matched_connected_lines": 0}), flush=True)


if __name__ == "__main__":
    main()
else:
    pass
