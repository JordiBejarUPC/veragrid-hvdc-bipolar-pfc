"""Run VeraGrid PF, run GridSFM, then compare and validate its OPF prediction.

Edit the explicit paths and run settings in ``main()``. No command-line
arguments or module-level configuration values are used. Each case runs VeraGrid
base-case PF, GridSFM inference, then a VeraGrid PF using GridSFM predicted Pg.
The latter checks whether the predicted dispatch yields a solvable AC state.
"""

from __future__ import annotations

import csv
import time
from pathlib import Path
from typing import Any

import numpy as np
import torch
import VeraGridEngine.api as gce
from gridsfm import GridTransformerBackbone, load_from_hf, load_model

from VeraGridEngine.DataStructures.numerical_circuit import NumericalCircuit
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowDriver
from VeraGridEngine.Simulations.PowerFlow.power_flow_options import PowerFlowOptions
from microsoft_gridsfm import predict as gridsfm_predict


def align_named_values(
    model_names: np.ndarray,
    model_values: np.ndarray,
    veragrid_names: np.ndarray,
    veragrid_values: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Pair GridSFM and VeraGrid arrays by device name.

    :param model_names: Device names in NumericalCircuit/GridSFM order.
    :param model_values: GridSFM prediction values.
    :param veragrid_names: Device names in VeraGrid result order.
    :param veragrid_values: VeraGrid reference values.
    :return: Model and reference arrays in VeraGrid result order.
    """
    model_index: dict[str, int] = dict()
    for index, name in enumerate(model_names):
        model_index[str(name)] = index
    model_indices: list[int] = list()
    veragrid_indices: list[int] = list()
    for index, name in enumerate(veragrid_names):
        model_position = model_index.get(str(name), None)
        if model_position is not None:
            model_indices.append(model_position)
            veragrid_indices.append(index)
    return model_values[model_indices], veragrid_values[veragrid_indices]


def absolute_error_summary(
    model_values: np.ndarray,
    veragrid_values: np.ndarray,
) -> tuple[float, float]:
    """Return mean and maximum absolute errors for two aligned vectors.

    :param model_values: GridSFM vector.
    :param veragrid_values: VeraGrid vector in matching order.
    :return: Mean absolute error and maximum absolute error.
    """
    if model_values.size == 0:
        return float("nan"), float("nan")
    else:
        absolute_errors = np.abs(model_values - veragrid_values)
        return float(np.mean(absolute_errors)), float(np.max(absolute_errors))


def run_veragrid_power_flow(
    grid_path: Path,
) -> tuple[Any, float, float, bool]:
    """Warm up and run VeraGrid's ordinary AC power-flow calculation.

    :param grid_path: Exact path to the Matpower grid file.
    :return: Measured PF results, warm-up seconds, measured seconds, convergence.
    """
    warmup_grid = gce.open_file(str(grid_path))
    warmup_driver = PowerFlowDriver(grid=warmup_grid, options=PowerFlowOptions())
    warmup_start = time.perf_counter()
    warmup_driver.run()
    warmup_seconds = time.perf_counter() - warmup_start

    measured_grid = gce.open_file(str(grid_path))
    measured_driver = PowerFlowDriver(grid=measured_grid, options=PowerFlowOptions())
    measured_start = time.perf_counter()
    measured_driver.run()
    measured_seconds = time.perf_counter() - measured_start
    return measured_driver.results, warmup_seconds, measured_seconds, bool(measured_driver.results.converged)


def run_gridsfm(
    numerical_circuit: NumericalCircuit,
    model: GridTransformerBackbone,
) -> tuple[dict[str, Any], float]:
    """Run the GridSFM bridge on one already-compiled NumericalCircuit.

    :param numerical_circuit: Compiled VeraGrid electrical network.
    :param model: Already-loaded GridSFM-Open model.
    :return: Prediction dictionary and total conversion/inference seconds.
    """
    inference_start = time.perf_counter()
    prediction = gridsfm_predict(numerical_circuit, model=model)
    inference_seconds = time.perf_counter() - inference_start
    return prediction, inference_seconds


def compare_opf_prediction_to_base_pf(
    numerical_circuit: NumericalCircuit,
    gridsfm_prediction: dict[str, Any],
    veragrid_pf_results: Any,
) -> dict[str, Any]:
    """Compare predicted OPF outputs with VeraGrid base-case PF outputs.

    These are different operating points, so the error metrics are descriptive,
    not an OPF accuracy score. The predicted dispatch is checked by a separate PF.
    """
    metrics: dict[str, Any] = {"gridsfm_feasibility": gridsfm_prediction["feas"]}

    voltage_model, voltage_veragrid = align_named_values(
        numerical_circuit.bus_data.names,
        gridsfm_prediction["V"].numpy(),
        veragrid_pf_results.bus_names,
        np.abs(veragrid_pf_results.voltage),
    )
    metrics["bus_voltage_pairs"] = int(voltage_model.size)
    metrics["bus_voltage_mae_pu"], metrics["bus_voltage_max_ae_pu"] = absolute_error_summary(
        voltage_model, voltage_veragrid
    )

    active_generator_indices = np.flatnonzero(numerical_circuit.generator_data.active)
    generator_names = numerical_circuit.generator_data.names[active_generator_indices]
    generator_model_values = gridsfm_prediction["Pg_mw"].numpy()
    generator_model, generator_veragrid = align_named_values(
        generator_names,
        generator_model_values,
        veragrid_pf_results.gen_names,
        veragrid_pf_results.gen_p,
    )
    metrics["generator_pairs"] = int(generator_model.size)
    metrics["generator_p_mae_mw"], metrics["generator_p_max_ae_mw"] = absolute_error_summary(
        generator_model, generator_veragrid
    )

    active_branch_indices = np.flatnonzero(numerical_circuit.passive_branch_data.active)
    branch_names = numerical_circuit.passive_branch_data.names[active_branch_indices]
    gridsfm_from_flows = gridsfm_prediction["Pij_mw_by_veragrid_branch"][active_branch_indices]
    gridsfm_to_flows = gridsfm_prediction["Pji_mw_by_veragrid_branch"][active_branch_indices]
    from_model, from_veragrid = align_named_values(
        branch_names, gridsfm_from_flows,
        veragrid_pf_results.branch_names, veragrid_pf_results.Sf.real,
    )
    to_model, to_veragrid = align_named_values(
        branch_names, gridsfm_to_flows,
        veragrid_pf_results.branch_names, veragrid_pf_results.St.real,
    )
    metrics["branch_pairs"] = int(from_model.size)
    metrics["branch_from_p_mae_mw"], metrics["branch_from_p_max_ae_mw"] = absolute_error_summary(
        from_model, from_veragrid
    )
    metrics["branch_to_p_mae_mw"], metrics["branch_to_p_max_ae_mw"] = absolute_error_summary(
        to_model, to_veragrid
    )

    active_cost_quadratic = numerical_circuit.generator_data.cost_2[active_generator_indices]
    active_cost_linear = numerical_circuit.generator_data.cost_1[active_generator_indices]
    active_cost_constant = numerical_circuit.generator_data.cost_0[active_generator_indices]
    metrics["gridsfm_generation_cost"] = float(np.sum(
        active_cost_quadratic * generator_model_values ** 2
        + active_cost_linear * generator_model_values
        + active_cost_constant
    ))

    return metrics


def run_one_matpower_case(
    grid_path: Path,
    model: GridTransformerBackbone,
) -> dict[str, Any]:
    """Run base-case PF, GridSFM, dispatch PF, then compare outputs.

    :param grid_path: Exact Matpower case path.
    :param model: Already-loaded GridSFM-Open model.
    :return: Timings, convergence flags, and comparison metrics.
    """
    row: dict[str, Any] = {"grid": str(grid_path), "status": "error"}

    # Stage 1: VeraGrid loads and compiles the numerical circuit.
    load_start = time.perf_counter()
    source_circuit = gce.open_file(str(grid_path))
    row["load_seconds"] = time.perf_counter() - load_start
    compile_start = time.perf_counter()
    numerical_circuit: NumericalCircuit = gce.compile_numerical_circuit_at(source_circuit)
    row["compile_seconds"] = time.perf_counter() - compile_start
    row["buses"] = numerical_circuit.nbus
    row["branches"] = numerical_circuit.nbr

    # Stage 2: Solve the source Matpower operating point with VeraGrid PF.
    base_pf_results, row["veragrid_pf_warmup_seconds"], row["veragrid_pf_seconds"], \
        row["veragrid_pf_converged"] = run_veragrid_power_flow(grid_path)

    # Stage 3: GridSFM predicts an OPF operating point from the compiled circuit.
    gridsfm_prediction, row["gridsfm_seconds"] = run_gridsfm(numerical_circuit, model)

    # Stage 4: Apply predicted Pg by the original full generator-array order.
    dispatch_grid = gce.open_file(str(grid_path))
    active_generator_indices = np.flatnonzero(numerical_circuit.generator_data.active)
    predicted_dispatch_mw = gridsfm_prediction["Pg_mw"].numpy()
    dispatch_generators = dispatch_grid.get_generators()
    if len(dispatch_generators) != len(numerical_circuit.generator_data.active):
        raise ValueError("Generator count changed between circuit compilation and PF load")
    if predicted_dispatch_mw.size != active_generator_indices.size:
        raise ValueError(
            f"GridSFM returned {predicted_dispatch_mw.size} generator values for "
            f"{active_generator_indices.size} active generators"
        )
    for prediction_index, circuit_index in enumerate(active_generator_indices):
        dispatch_generators[int(circuit_index)].P = float(predicted_dispatch_mw[prediction_index])
    dispatch_pf_driver = PowerFlowDriver(grid=dispatch_grid, options=PowerFlowOptions(distributed_slack=True))
    dispatch_pf_start = time.perf_counter()
    dispatch_pf_driver.run()
    row["gridsfm_dispatch_pf_seconds"] = time.perf_counter() - dispatch_pf_start
    row["gridsfm_dispatch_pf_converged"] = bool(dispatch_pf_driver.results.converged)

    # Stage 5: These errors compare different dispatch points; feasibility is
    # measured by the separate dispatch PF convergence result above.
    row.update(compare_opf_prediction_to_base_pf(numerical_circuit, gridsfm_prediction, base_pf_results))
    row["status"] = "ok" if row["veragrid_pf_converged"] else "veragrid_base_pf_nonconverged"
    return row


def main() -> None:
    """Run VeraGrid and GridSFM on ten explicit Matpower cases."""
    repository_root: Path = Path(__file__).resolve().parents[2]
    matpower_root: Path = repository_root / "Grids_and_profiles" / "grids"

    # These ten local Matpower cases are all 500 buses or larger and are AC
    # networks supported by the bridge. The NEM 2000-bus file is omitted
    # because it contains HVDC, which this GridSFM input adapter rejects.
    matpower_cases: tuple[Path, ...] = (
        matpower_root / "case_ACTIVSg500.matpower",
        matpower_root / "case1888rte.matpower",
        matpower_root / "case_ACTIVSg2000.matpower",
        matpower_root / "case2868rte.matpower",
        matpower_root / "case3012wp.matpower",
        matpower_root / "case_ACTIVSg10k.matpower",
        matpower_root / "case6495rte.matpower",
        matpower_root / "case6515rte.matpower",
        matpower_root / "case8387pegase.matpower",
        matpower_root / "case9241pegase.matpower",
    )

    # None loads the published microsoft/GridSFM_Open checkpoint from the
    # Hugging Face Hub/cache. Set an exact path here to use a local .pt file.
    gridsfm_checkpoint: Path | None = None

    # CPU is the portable setting for the Python 3.12 macOS environment.
    # Change to "mps" only after confirming the installed PyTorch supports it.
    gridsfm_device: str = "cpu"

    # None prints the table only. Assign a full CSV path to save every row.
    csv_output_path: Path | None = None

    if gridsfm_device == "mps" and not torch.backends.mps.is_available():
        raise RuntimeError("gridsfm_device='mps' but MPS is unavailable in the installed PyTorch.")
    elif gridsfm_device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("gridsfm_device='cuda' but CUDA is unavailable.")
    else:
        pass

    for grid_path in matpower_cases:
        if not grid_path.is_file():
            raise FileNotFoundError(f"Configured Matpower case does not exist: {grid_path}")
        else:
            pass

    # Load GridSFM once. Its one-time download/checkpoint startup is reported
    # separately from inference timings for all ten cases.
    model_load_start = time.perf_counter()
    if gridsfm_checkpoint is None:
        gridsfm_model = load_from_hf("microsoft/GridSFM_Open", device=gridsfm_device)
    else:
        gridsfm_model = load_model(str(gridsfm_checkpoint), device=gridsfm_device)
    model_load_seconds = time.perf_counter() - model_load_start
    print(f"GridSFM checkpoint load: {model_load_seconds:.3f} s ({gridsfm_device})", flush=True)
    print("Case | Buses | Base PF warm-up/s | Base PF/s | GridSFM/s | Dispatch PF/s | "
          "V vs base MAE/pu | Pg vs base MAE/MW | Pfrom vs base MAE/MW | "
          "SFM feasibility | Base PF | Dispatch PF", flush=True)

    benchmark_rows: list[dict[str, Any]] = list()
    for grid_path in matpower_cases:
        try:
            result_row = run_one_matpower_case(
                grid_path=grid_path,
                model=gridsfm_model,
            )
        except Exception as error:
            result_row = {"grid": str(grid_path), "status": "error", "error": str(error)}
        benchmark_rows.append(result_row)
        if result_row["status"] in ("ok", "veragrid_base_pf_nonconverged"):
            print(
                f"{grid_path.name} | {result_row['buses']} | "
                f"{result_row['veragrid_pf_warmup_seconds']:.3f} | "
                f"{result_row['veragrid_pf_seconds']:.3f} | "
                f"{result_row['gridsfm_seconds']:.3f} | "
                f"{result_row['gridsfm_dispatch_pf_seconds']:.3f} | "
                f"{result_row['bus_voltage_mae_pu']:.5g} | "
                f"{result_row['generator_p_mae_mw']:.4g} | "
                f"{result_row['branch_from_p_mae_mw']:.4g} | "
                f"{result_row['gridsfm_feasibility']:.3f} | "
                f"{result_row['veragrid_pf_converged']} | "
                f"{result_row['gridsfm_dispatch_pf_converged']}"
            , flush=True)
        else:
            print(f"{grid_path.name} | ERROR | {result_row.get('error', 'unknown error')}", flush=True)

    if csv_output_path is not None:
        fieldnames: list[str] = list(dict.fromkeys(key for row in benchmark_rows for key in row))
        with csv_output_path.open("w", newline="", encoding="utf-8") as output_file:
            writer = csv.DictWriter(output_file, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(benchmark_rows)
        print(f"Saved {len(benchmark_rows)} rows to {csv_output_path}", flush=True)
    else:
        pass


if __name__ == "__main__":
    main()
