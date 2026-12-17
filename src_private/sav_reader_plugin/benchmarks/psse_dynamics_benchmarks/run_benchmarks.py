"""Benchmark SAV+DYR and RAW+DYR import, power flow, and RMS simulation."""

from __future__ import annotations

import json
from pathlib import Path
import time

import VeraGridEngine.api as gce
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.IO.raw.psse_circuit import PsseCircuit
from VeraGridEngine.IO.raw.psse_conversion_report import PsseConversionStatus
from VeraGridEngine.IO.raw.raw_parser_writer import read_raw
from VeraGridEngine.IO.raw.raw_to_veragrid import psse_to_veragrid
from VeraGridEngine.IO.raw.versioned.base.dyr import RawDyr
from VeraGridEngine.Simulations.Rms.rms_driver import RmsSimulationDriver
from VeraGridEngine.Templates.Rms.buses.bus_rms_template import initialize_bus_rms
from VeraGridEngine.Templates.Rms.buses.shunt_template import get_shunt_template
from VeraGridEngine.Templates.Rms.line.line_rms_template import get_line_rms_template
from VeraGridEngine.Templates.Rms.load_characteristics.load_rms_template import get_load_rms_template
from VeraGridEngine.Templates.Rms.transformers.transformer_rms_template import get_transformer2w_rms
from VeraGridEngine.Utils.Symbolic.templates_common_functions import set_rms_model
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.enumerations import RmsInitializationMethod, RmsProblemTypes

from sav_reader_plugin.dyr_models.dyr_parser import read_dyr_plugin
from sav_reader_plugin.dyr_models.dyr_to_veragrid import apply_plugin_dyr
from sav_reader_plugin.pipeline import sav_and_dyr_to_veragrid


class BenchmarkCase:
    """Describe one SAV+DYR or RAW+DYR benchmark case."""

    __slots__ = ("name", "kind", "version", "network_path", "dyr_path")

    def __init__(
            self,
            name: str,
            kind: str,
            version: int,
            network_path: Path,
            dyr_path: Path,
    ) -> None:
        """Initialize benchmark case descriptor.

        :param name: Human-readable case identifier.
        :param kind: ``SAV+DYR`` or ``RAW+DYR``.
        :param version: PSS/E major version.
        :param network_path: Path to ``.sav`` or ``.raw``.
        :param dyr_path: Path to ``.dyr``.
        :return: None.
        """
        self.name: str = name
        self.kind: str = kind
        self.version: int = version
        self.network_path: Path = network_path
        self.dyr_path: Path = dyr_path


def populate_default_rms_models(grid: MultiCircuit) -> None:
    """Attach default RMS templates to passive network devices without models.

    :param grid: Target VeraGrid circuit.
    :return: None.
    """
    for bus in grid.buses:
        if bus.rms_model.empty():
            initialize_bus_rms(bus, vf=grid.var_factory)
        else:
            pass
    for line in grid.lines:
        if line.rms_model.empty():
            set_rms_model(line, get_line_rms_template(grid.var_factory).block, grid.var_factory)
        else:
            pass
    for tx in grid.transformers2w:
        if tx.rms_model.empty():
            set_rms_model(tx, get_transformer2w_rms(grid.var_factory).block, grid.var_factory)
        else:
            pass
    for load in grid.loads:
        if load.rms_model.empty():
            set_rms_model(load, get_load_rms_template(grid.var_factory).block, grid.var_factory)
        else:
            pass
    for shunt in grid.shunts:
        if shunt.rms_model.empty():
            shunt.rms_template = get_shunt_template(grid.var_factory, phasor=False)
        else:
            pass


def run_one_case(case: BenchmarkCase) -> dict[str, object]:
    """Execute import, power flow, and short RMS simulation for one benchmark case.

    :param case: Benchmark case descriptor.
    :return: Structured timing and accuracy dictionary.
    """
    logger: Logger = Logger()
    t0: float = time.perf_counter()
    circuit: PsseCircuit
    grid: MultiCircuit
    if case.kind == "SAV+DYR":
        circuit, grid = sav_and_dyr_to_veragrid(
            case.network_path,
            case.dyr_path,
            logger=logger,
            dyr_version=case.version,
        )
    else:
        raw_circuit: PsseCircuit = read_raw(str(case.network_path))
        grid = psse_to_veragrid(raw_circuit, logger=logger)
        dyr_doc: RawDyr = read_dyr_plugin(case.dyr_path, version=case.version)
        logger += dyr_doc.logger
        apply_plugin_dyr(raw_circuit, grid, [dyr_doc], logger)
        circuit = raw_circuit
    t_import: float = time.perf_counter() - t0

    entries = circuit.conversion_report.entries if circuit.conversion_report is not None else ()
    dyr_total: int = len(entries)
    dyr_converted: int = sum(1 for e in entries if e.status == PsseConversionStatus.CONVERTED)

    t1: float = time.perf_counter()
    pf_res = gce.power_flow(grid, gce.PowerFlowOptions(), scn_idx=0)
    t_pf: float = time.perf_counter() - t1

    rms_init: bool = False
    rms_conv: bool = False
    rms_time: float = 0.0
    rms_error: str = ""
    if pf_res.converged:
        populate_default_rms_models(grid)
        grid.add_rms_events_group(gce.RmsEventsGroup(name="steady_state"))
        t2: float = time.perf_counter()
        try:
            driver: RmsSimulationDriver = RmsSimulationDriver(
                grid,
                gce.RmsOptions(
                    time_step=0.005,
                    simulation_time=0.05,
                    initialization_method=RmsInitializationMethod.Explicit,
                    problem_type=RmsProblemTypes.PowerBalanceVectorized,
                    verbose=0,
                ),
                pf_results=pf_res,
            )
            driver.run()
            rms_time = time.perf_counter() - t2
            if len(driver.results.well_initialized) > 0:
                rms_init = bool(driver.results.well_initialized[0])
                rms_conv = bool(driver.results.converged[0])
            else:
                pass
            if driver.logger.error_count() > 0:
                rms_error = f"{driver.logger.error_count()} logger errors"
            else:
                pass
        except Exception as exc:
            rms_time = time.perf_counter() - t2
            rms_error = f"{type(exc).__name__}: {exc}"
    else:
        rms_error = "Power flow did not converge"

    return {
        "name": case.name,
        "kind": case.kind,
        "buses": len(grid.buses),
        "generators": len(grid.generators),
        "dyr_converted": dyr_converted,
        "dyr_total": dyr_total,
        "import_s": round(t_import, 3),
        "pf_converged": bool(pf_res.converged),
        "pf_s": round(t_pf, 3),
        "rms_initialized": rms_init,
        "rms_converged": rms_conv,
        "rms_s": round(rms_time, 3),
        "rms_error": rms_error,
    }


def main() -> None:
    """Run all SAV+DYR and RAW+DYR benchmarks and write JSON/Markdown reports.

    :return: None.
    """
    cases_root: Path = Path(__file__).resolve().parent / "cases"

    candidates: list[BenchmarkCase] = [
        BenchmarkCase("savnw_v33_sav", "SAV+DYR", 33, cases_root / "v33/savnw.sav", cases_root / "v33/savnw.dyr"),
        BenchmarkCase("savnw_v33_raw", "RAW+DYR", 33, cases_root / "v33/savnw.raw", cases_root / "v33/savnw.dyr"),
        BenchmarkCase("savnw_v35_sav", "SAV+DYR", 35, cases_root / "v35/savnw.sav", cases_root / "v35/savnw.dyr"),
        BenchmarkCase("savnw_v35_raw", "RAW+DYR", 35, cases_root / "v35/savnw.raw", cases_root / "v35/savnw.dyr"),
        BenchmarkCase("bench_v33_sav", "SAV+DYR", 33, cases_root / "v33/bench.sav", cases_root / "v33/bench.dyr"),
        BenchmarkCase("bench_v33_raw", "RAW+DYR", 33, cases_root / "v33/bench.raw", cases_root / "v33/bench.dyr"),
        BenchmarkCase("bench_v35_sav", "SAV+DYR", 35, cases_root / "v35/bench.sav", cases_root / "v35/bench.dyr"),
        BenchmarkCase("bench_v35_raw", "RAW+DYR", 35, cases_root / "v35/bench.raw", cases_root / "v35/bench.dyr"),
        BenchmarkCase("activsg25k_reduced", "RAW+DYR", 33, cases_root / "activsg25k/reduced.raw", cases_root / "activsg25k/reduced.dyr"),
        BenchmarkCase("activsg70k_reduced", "RAW+DYR", 33, cases_root / "activsg70k/reduced.raw", cases_root / "activsg70k/reduced.dyr"),
        BenchmarkCase("n44_v33_sav", "SAV+DYR", 33, cases_root / "n44/N44_BC.sav", cases_root / "n44/N44_BC.dyr"),
        BenchmarkCase("n44_v33_raw", "RAW+DYR", 33, cases_root / "n44/N44_BC.raw", cases_root / "n44/N44_BC.dyr"),
        BenchmarkCase("activsg500_v33_raw", "RAW+DYR", 33, cases_root / "activsg500/ACTIVSg500.RAW", cases_root / "activsg500/ACTIVSg500_dynamics.dyr"),
    ]

    results: list[dict[str, object]] = list()
    for case in candidates:
        if case.network_path.is_file() and case.dyr_path.is_file():
            print(f"Running {case.name} ({case.kind})...", flush=True)
            res: dict[str, object] = run_one_case(case)
            results.append(res)
            print(f"  -> {res}", flush=True)
        else:
            print(f"Skipping missing case: {case.name}", flush=True)

    out_dir: Path = Path(__file__).resolve().parent
    (out_dir / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")

    md_lines: list[str] = [
        "# PSSe Dynamics Benchmarks",
        "",
        "| Case | Kind | Buses | Gens | DYR Converted | Import (s) | PF Conv | PF (s) | RMS Init | RMS Conv | RMS (s) | Notes |",
        "|---|---|---:|---:|---:|---:|:---:|---:|:---:|:---:|---:|---|",
    ]
    for r in results:
        dyr_str: str = f"{r['dyr_converted']}/{r['dyr_total']}"
        md_lines.append(
            f"| {r['name']} | {r['kind']} | {r['buses']} | {r['generators']} | {dyr_str} | "
            f"{r['import_s']} | {r['pf_converged']} | {r['pf_s']} | {r['rms_initialized']} | "
            f"{r['rms_converged']} | {r['rms_s']} | {r['rms_error']} |"
        )
    (out_dir / "RESULTS.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
else:
    pass
