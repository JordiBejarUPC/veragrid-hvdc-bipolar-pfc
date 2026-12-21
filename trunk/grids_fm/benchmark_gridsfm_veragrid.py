"""Compare VeraGrid power-flow runtime with GridSFM and GridFM inference.

Edit the explicit paths and run settings in ``main()``. No command-line
arguments or module-level configuration values are used. GridSFM predicts OPF;
the selected GridFM checkpoint predicts power flow. Model timings include their
input conversion, while the VeraGrid PF timing excludes grid loading and compilation.
"""

from __future__ import annotations

import time
from argparse import Namespace
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import torch
import VeraGridEngine.api as gce
from gridsfm import GridTransformerBackbone, load_from_hf, load_model
from huggingface_hub import hf_hub_download
from gridfm_graphkit.cli import _load_config, _normalize_loaded_state_dict_keys
from gridfm_graphkit.datasets.normalizers import HeteroDataMVANormalizer
from gridfm_graphkit.datasets.globals import VM_H, VA_H, VM_OUT, VA_OUT
from gridfm_graphkit.datasets.task_transforms import PowerFlowTransforms
from gridfm_graphkit.io.param_handler import NestedNamespace, get_task
from torch_geometric.data import Batch

from VeraGridEngine.DataStructures.numerical_circuit import NumericalCircuit
from VeraGridEngine.enumerations import SolverType
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowDriver
from VeraGridEngine.Simulations.PowerFlow.power_flow_options import PowerFlowOptions
from VeraGridEngine.Simulations.PowerFlow.NumericalMethods.common_functions import compute_zip_power
from microsoft_gridsfm import predict as gridsfm_predict
from lfenergy_gridfm import build_graphkit_graph


def load_gridfm() -> tuple[torch.nn.Module, NestedNamespace, HeteroDataMVANormalizer]:
    """Load the published GENCO case500 power-flow checkpoint and its preprocessing.

    :return: Trained task, configuration, and fitted normalizer.
    """
    revision: str = "f5eb20ee798b9847b723c91874af85d32a96a468"
    directory: str = "case500_goc/tiny/seed0/"
    config_path: str = hf_hub_download("gridfm/genco-pf-datakit", directory + "case500_goc_tiny_seed0.yaml", revision=revision)
    model_path: str = hf_hub_download("gridfm/genco-pf-datakit", directory + "best_model_state_dict.pt", revision=revision)
    stats_path: str = hf_hub_download("gridfm/genco-pf-datakit", directory + "normalizer_stats.pt", revision=revision)
    args: NestedNamespace = _load_config(Namespace(config=config_path, config_conversion="auto_inline"))
    normalizer: HeteroDataMVANormalizer = HeteroDataMVANormalizer(args)
    normalizer.fit_from_dict(torch.load(stats_path, map_location="cpu", weights_only=True)["case500_goc"])
    task: torch.nn.Module = get_task(args, [normalizer])
    state: dict[str, torch.Tensor] = torch.load(model_path, map_location="cpu", weights_only=True)
    task.load_state_dict(_normalize_loaded_state_dict_keys(state))
    task.eval()
    return task, args, normalizer


def run_gridfm(nc: NumericalCircuit, task: torch.nn.Module, args: NestedNamespace,
               normalizer: HeteroDataMVANormalizer) -> tuple[np.ndarray, float]:
    """Time GraphKit graph construction, preprocessing, inference, and output scaling.

    :param nc: Compiled network.
    :param task: Trained GridFM task.
    :param args: Checkpoint configuration.
    :param normalizer: Checkpoint normalizer.
    :return: Complex bus voltages and elapsed wall-clock seconds.
    """
    if abs(nc.Sbase - normalizer.baseMVA_orig) > 1e-6:
        raise ValueError("GridFM checkpoint and circuit must use the same base MVA")
    else:
        pass
    start: float = time.perf_counter()
    graph = build_graphkit_graph(nc)
    normalizer.transform(graph)
    graph = PowerFlowTransforms(args)(graph)
    batch: Batch = Batch.from_data_list([graph])
    with torch.inference_mode():
        output: dict[str, torch.Tensor] = task(batch)
        normalizer.inverse_output(output, batch)
        voltage_magnitude: torch.Tensor = torch.where(batch.mask_dict["bus"][:, VM_H],
                                                       output["bus"][:, VM_OUT], batch.y_dict["bus"][:, VM_H])
        voltage_angle: torch.Tensor = torch.where(batch.mask_dict["bus"][:, VA_H],
                                                   output["bus"][:, VA_OUT], batch.y_dict["bus"][:, VA_H])
        voltage: np.ndarray = voltage_magnitude.cpu().numpy() * np.exp(1j * voltage_angle.cpu().numpy())
    return voltage, time.perf_counter() - start


def power_mismatch(nc: NumericalCircuit, voltage: np.ndarray, injections: np.ndarray) -> float:
    """Return the largest specified power-flow equation mismatch in p.u.

    :param nc: Compiled circuit.
    :param voltage: Complex bus voltages in numerical-circuit order.
    :param injections: Specified constant-power injections in p.u.
    :return: Infinity norm of active non-slack and reactive PQ mismatches.
    """
    indices = nc.get_simulation_indices(Sbus=injections)
    specified: np.ndarray = compute_zip_power(injections, nc.get_current_injections_pu(),
                                               nc.get_admittance_injections_pu(), np.abs(voltage))
    calculated: np.ndarray = voltage * np.conj(nc.get_admittance_matrices().Ybus @ voltage)
    difference: np.ndarray = calculated - specified
    active_error: float = float(np.max(np.abs(difference.real[indices.no_slack]), initial=0.0))
    reactive_error: float = float(np.max(np.abs(difference.imag[indices.pq]), initial=0.0))
    return max(active_error, reactive_error)


def run_veragrid_power_flow(
    grid_path: Path,
    solver_type: SolverType,
) -> tuple[Any, float, float, bool]:
    """Warm up and time the selected VeraGrid power-flow solver.

    :param grid_path: Exact path to the Matpower grid file.
    :param solver_type: Power-flow solver to benchmark.
    :return: Measured PF results, warm-up seconds, measured seconds, convergence.
    """
    options: PowerFlowOptions = PowerFlowOptions(solver_type=solver_type,
                                                 retry_with_other_methods=solver_type != SolverType.Linear)
    warmup_grid = gce.open_file(str(grid_path))
    warmup_driver = PowerFlowDriver(grid=warmup_grid, options=options)
    warmup_start = time.perf_counter()
    warmup_driver.run()
    warmup_seconds = time.perf_counter() - warmup_start

    measured_grid = gce.open_file(str(grid_path))
    measured_driver = PowerFlowDriver(grid=measured_grid, options=options)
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


def run_one_matpower_case(
    grid_path: Path,
    model: GridTransformerBackbone,
    gridfm_task: torch.nn.Module,
    gridfm_args: NestedNamespace,
    gridfm_normalizer: HeteroDataMVANormalizer,
) -> dict[str, Any]:
    """Time VeraGrid power flow, GridSFM OPF, and GridFM power flow.

    :param grid_path: Exact Matpower case path.
    :param model: Already-loaded GridSFM-Open model.
    :param gridfm_task: Trained GridFM power-flow task.
    :param gridfm_args: GridFM checkpoint configuration.
    :param gridfm_normalizer: GridFM checkpoint normalizer.
    :return: Timings and power-flow convergence.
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
    pf_results, row["veragrid_pf_warmup_seconds"], row["veragrid_pf_seconds"], \
        row["veragrid_pf_converged"] = run_veragrid_power_flow(grid_path, SolverType.NR)
    row["veragrid_mismatch_pu"] = float(pf_results.error)
    linear_results, row["linear_pf_warmup_seconds"], row["linear_pf_seconds"], \
        row["linear_pf_converged"] = run_veragrid_power_flow(grid_path, SolverType.Linear)
    # Compare the linear solution against the same nonlinear AC equations as the AI predictions.
    bus_positions: np.ndarray = pd.Index(linear_results.bus_names).get_indexer(numerical_circuit.bus_data.names)
    if np.any(bus_positions < 0):
        raise ValueError("Linear power-flow results do not contain all circuit buses")
    else:
        row["linear_ac_mismatch_pu"] = power_mismatch(numerical_circuit, linear_results.voltage[bus_positions],
                                                        numerical_circuit.get_power_injections_pu())

    # Stage 3: GridSFM predicts an OPF operating point from the compiled circuit.
    gridsfm_prediction, row["gridsfm_seconds"] = run_gridsfm(numerical_circuit, model)
    gridfm_voltage, row["gridfm_pf_seconds"] = run_gridfm(numerical_circuit, gridfm_task, gridfm_args, gridfm_normalizer)
    specified_injections: np.ndarray = numerical_circuit.get_power_injections_pu()
    gridsfm_injections: np.ndarray = specified_injections.copy()
    active_generators: np.ndarray = np.flatnonzero(numerical_circuit.generator_data.active)
    generator_data = numerical_circuit.generator_data
    np.add.at(gridsfm_injections, generator_data.bus_idx[active_generators],
              (gridsfm_prediction["Pg_mw"].numpy() - generator_data.p[active_generators]
               + 1j * (gridsfm_prediction["Qg_mvar"].numpy() - generator_data.q[active_generators]))
              / numerical_circuit.Sbase)
    gridsfm_voltage: np.ndarray = gridsfm_prediction["V"].numpy() * np.exp(1j * gridsfm_prediction["theta"].numpy())
    row["gridsfm_mismatch_pu"] = power_mismatch(numerical_circuit, gridsfm_voltage, gridsfm_injections)
    row["gridfm_mismatch_pu"] = power_mismatch(numerical_circuit, gridfm_voltage, specified_injections)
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

    # Timestamped files preserve results from earlier benchmark runs.
    csv_output_path: Path = Path(__file__).resolve().parent / f"gridsfm_benchmark_{datetime.now():%Y%m%d_%H%M%S_%f}.csv"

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
    model_load_start = time.perf_counter()
    gridfm_task, gridfm_args, gridfm_normalizer = load_gridfm()
    print(f"GridFM checkpoint load: {time.perf_counter() - model_load_start:.3f} s (cpu)", flush=True)
    print("GridFM: case500_goc tiny power-flow model; benchmark grids differ from its training grid.", flush=True)
    print("Case | Buses | AC PF/s | AC mismatch/pu | Linear PF/s | Linear AC mismatch/pu | "
          "GridSFM/s | GridSFM mismatch/pu | GridFM/s | GridFM mismatch/pu", flush=True)

    benchmark_rows: list[dict[str, Any]] = list()
    for grid_path in matpower_cases:
        try:
            result_row = run_one_matpower_case(
                grid_path=grid_path,
                model=gridsfm_model,
                gridfm_task=gridfm_task,
                gridfm_args=gridfm_args,
                gridfm_normalizer=gridfm_normalizer,
            )
        except Exception as error:
            result_row = {"grid": str(grid_path), "status": "error", "error": str(error)}
        benchmark_rows.append(result_row)
        if result_row["status"] in ("ok", "veragrid_base_pf_nonconverged"):
            print(
                f"{grid_path.name} | {result_row['buses']} | "
                f"{result_row['veragrid_pf_seconds']:.3f} | "
                f"{result_row['veragrid_mismatch_pu']:.3g} | "
                f"{result_row['linear_pf_seconds']:.3f} | "
                f"{result_row['linear_ac_mismatch_pu']:.3g} | "
                f"{result_row['gridsfm_seconds']:.3f} | "
                f"{result_row['gridsfm_mismatch_pu']:.3g} | "
                f"{result_row['gridfm_pf_seconds']:.3f} | "
                f"{result_row['gridfm_mismatch_pu']:.3g}"
            , flush=True)
        else:
            print(f"{grid_path.name} | ERROR | {result_row.get('error', 'unknown error')}", flush=True)

    results: pd.DataFrame = pd.DataFrame(benchmark_rows)
    display_results: pd.DataFrame = results.reindex(columns=[
        "grid", "buses", "veragrid_pf_seconds", "veragrid_mismatch_pu",
        "linear_pf_seconds", "linear_ac_mismatch_pu",
        "gridsfm_seconds", "gridsfm_mismatch_pu", "gridfm_pf_seconds", "gridfm_mismatch_pu",
        "veragrid_pf_converged", "status", "error",
    ]).dropna(axis=1, how="all")
    display_results["grid"] = [Path(grid).name for grid in results["grid"]]
    print("\nBenchmark results:\n", display_results.set_index("grid").to_string(float_format="{:.4g}".format),
          sep="", flush=True)
    results.to_csv(csv_output_path, index=False)
    print(f"Saved {len(results)} rows to {csv_output_path}", flush=True)


if __name__ == "__main__":
    main()
