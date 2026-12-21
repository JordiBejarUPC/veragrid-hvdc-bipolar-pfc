"""Generate summary charts and per-case RMS trajectory plots for psse_dynamics_benchmarks."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import VeraGridEngine.api as gce
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.IO.raw.psse_circuit import PsseCircuit
from VeraGridEngine.IO.raw.raw_parser_writer import read_raw
from VeraGridEngine.IO.raw.raw_to_veragrid import psse_to_veragrid
from VeraGridEngine.IO.raw.versioned.base.dyr import RawDyr
from VeraGridEngine.Simulations.Rms.rms_driver import RmsSimulationDriver
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.enumerations import RmsInitializationMethod, RmsProblemTypes

from run_benchmarks import BenchmarkCase, populate_default_rms_models
from sav_reader_plugin.dyr_models.dyr_parser import read_dyr_plugin
from sav_reader_plugin.dyr_models.dyr_to_veragrid import apply_plugin_dyr
from sav_reader_plugin.pipeline import sav_and_dyr_to_veragrid


def plot_summary(results_path: Path, plots_dir: Path) -> None:
    """Plot benchmark timing and DYR conversion summary charts.

    :param results_path: Path to ``results.json``.
    :param plots_dir: Output directory for PNG figures.
    :return: None.
    """
    results: list[dict[str, object]] = json.loads(results_path.read_text(encoding="utf-8"))
    names: list[str] = [str(r["name"]) for r in results]
    import_s: list[float] = [float(r["import_s"]) for r in results]
    pf_s: list[float] = [float(r["pf_s"]) for r in results]
    rms_s: list[float] = [float(r["rms_s"]) for r in results]

    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    x: np.ndarray = np.arange(len(names))
    axes[0].bar(x - 0.2, import_s, width=0.4, label="Import (s)")
    axes[0].bar(x + 0.2, pf_s, width=0.4, label="Power Flow (s)")
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(names, rotation=45, ha="right", fontsize=8)
    axes[0].set_ylabel("Seconds")
    axes[0].set_title("Import & Power Flow Timings")
    axes[0].legend()
    axes[0].grid(True, alpha=0.3)

    axes[1].bar(x, rms_s, color="tab:green")
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(names, rotation=45, ha="right", fontsize=8)
    axes[1].set_ylabel("Seconds")
    axes[1].set_title("RMS Simulation Timings (0.05 s)")
    axes[1].grid(True, alpha=0.3)

    fig.tight_layout()
    fig.savefig(plots_dir / "summary_timings.png", dpi=150)
    plt.close(fig)


def plot_case_trajectories(case: BenchmarkCase, plots_dir: Path) -> None:
    """Run one fast case and plot bus voltage magnitudes and generator speeds.

    :param case: Benchmark case descriptor.
    :param plots_dir: Output directory for PNG figures.
    :return: None.
    """
    logger: Logger = Logger()
    grid: MultiCircuit
    if case.kind == "SAV+DYR":
        _, grid = sav_and_dyr_to_veragrid(case.network_path, case.dyr_path, logger=logger, dyr_version=case.version)
    else:
        raw_circuit: PsseCircuit = read_raw(str(case.network_path))
        grid = psse_to_veragrid(raw_circuit, logger=logger)
        dyr_doc: RawDyr = read_dyr_plugin(case.dyr_path, version=case.version)
        apply_plugin_dyr(raw_circuit, grid, [dyr_doc], logger)

    pf_res = gce.power_flow(grid, gce.PowerFlowOptions(), scn_idx=0)
    if not pf_res.converged:
        return
    else:
        pass
    populate_default_rms_models(grid)
    grid.add_rms_events_group(gce.RmsEventsGroup(name="steady_state"))
    driver: RmsSimulationDriver = RmsSimulationDriver(
        grid,
        gce.RmsOptions(
            time_step=0.005,
            simulation_time=0.2,
            initialization_method=RmsInitializationMethod.Explicit,
            problem_type=RmsProblemTypes.PowerBalanceVectorized,
            verbose=0,
        ),
        pf_results=pf_res,
    )
    driver.run()

    t_vals: np.ndarray = np.arange(driver.results.values.shape[0]) * 0.005
    names: list[str] = [str(n) for n in driver.results.variable_array]
    vm_idx: list[int] = [i for i, n in enumerate(names) if n.startswith("Vm")][:6]
    om_idx: list[int] = [i for i, n in enumerate(names) if n.startswith("omega")][:6]

    fig, axes = plt.subplots(2, 1, figsize=(10, 6), sharex=True)
    for idx in vm_idx:
        axes[0].plot(t_vals, driver.results.values[:, idx, 0], label=names[idx])
    axes[0].set_ylabel("Bus Voltage (pu)")
    axes[0].set_title(f"{case.name} ({case.kind}) - RMS Response")
    axes[0].grid(True, alpha=0.3)
    if vm_idx:
        axes[0].legend(fontsize=7, ncol=2)
    else:
        pass

    for idx in om_idx:
        axes[1].plot(t_vals, driver.results.values[:, idx, 0], label=names[idx])
    axes[1].set_xlabel("Time (s)")
    axes[1].set_ylabel("Rotor Speed (pu)")
    axes[1].grid(True, alpha=0.3)
    if om_idx:
        axes[1].legend(fontsize=7, ncol=2)
    else:
        pass

    fig.tight_layout()
    fig.savefig(plots_dir / f"{case.name}.png", dpi=150)
    plt.close(fig)


def main() -> None:
    """Generate summary and per-case plots from local benchmark cases and results.

    :return: None.
    """
    bench_dir: Path = Path(__file__).resolve().parent
    plots_dir: Path = bench_dir / "plots"
    plots_dir.mkdir(exist_ok=True)
    results_path: Path = bench_dir / "results.json"
    if results_path.is_file():
        plot_summary(results_path, plots_dir)
    else:
        pass

    cases_root: Path = bench_dir / "cases"
    fast_cases: list[BenchmarkCase] = [
        BenchmarkCase("savnw_v33_sav", "SAV+DYR", 33, cases_root / "v33/savnw.sav", cases_root / "v33/savnw.dyr"),
        BenchmarkCase("savnw_v33_raw", "RAW+DYR", 33, cases_root / "v33/savnw.raw", cases_root / "v33/savnw.dyr"),
        BenchmarkCase("savnw_v35_sav", "SAV+DYR", 35, cases_root / "v35/savnw.sav", cases_root / "v35/savnw.dyr"),
        BenchmarkCase("savnw_v35_raw", "RAW+DYR", 35, cases_root / "v35/savnw.raw", cases_root / "v35/savnw.dyr"),
        BenchmarkCase("activsg25k_reduced", "RAW+DYR", 33, cases_root / "activsg25k/reduced.raw", cases_root / "activsg25k/reduced.dyr"),
        BenchmarkCase("activsg70k_reduced", "RAW+DYR", 33, cases_root / "activsg70k/reduced.raw", cases_root / "activsg70k/reduced.dyr"),
        BenchmarkCase("n44_v33_sav", "SAV+DYR", 33, cases_root / "n44/N44_BC.sav", cases_root / "n44/N44_BC.dyr"),
        BenchmarkCase("n44_v33_raw", "RAW+DYR", 33, cases_root / "n44/N44_BC.raw", cases_root / "n44/N44_BC.dyr"),
        BenchmarkCase("activsg500_v33_raw", "RAW+DYR", 33, cases_root / "activsg500/ACTIVSg500.RAW", cases_root / "activsg500/ACTIVSg500_dynamics.dyr"),
    ]
    for case in fast_cases:
        if case.network_path.is_file() and case.dyr_path.is_file():
            plot_case_trajectories(case, plots_dir)
        else:
            pass
    print("Saved plots to", plots_dir)


if __name__ == "__main__":
    main()
else:
    pass
