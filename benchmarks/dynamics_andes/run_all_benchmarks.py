# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Run all ``dynamics_andes`` RMS and small-signal benchmarks and export consolidated CSV tables."""

from __future__ import annotations

import argparse
import csv
import os
from pathlib import Path
import subprocess
import sys
import time
from typing import Any

import pandas as pd


BENCHMARKS_ROOT: Path = Path(__file__).resolve().parent
REPO_ROOT: Path = BENCHMARKS_ROOT.parent.parent
DEFAULT_CASES: tuple[str, ...] = ("Kundur", "IEEE14", "IEEE39", "NPCC140", "WECC179")


def _benchmark_scripts(suite: str, cases: tuple[str, ...]) -> list[tuple[str, str, Path]]:
    """Return ordered ``(suite, case, script_path)`` entries for the requested benchmarks.

    :param suite: Benchmark suite filter (``all``, ``rms``, or ``small_signal``).
    :param cases: Ordered case names to include.
    :return: List of benchmark script descriptors.
    """
    scripts: list[tuple[str, str, Path]] = list()
    if suite in ("all", "rms"):
        for case_name in cases:
            scripts.append((
                "rms",
                case_name,
                BENCHMARKS_ROOT / "RMS" / case_name / f"run_{case_name}_rms.py",
            ))
    else:
        pass
    if suite in ("all", "small_signal"):
        for case_name in cases:
            scripts.append((
                "small_signal",
                case_name,
                BENCHMARKS_ROOT / "small_signal" / case_name / f"run_{case_name}_small_signal.py",
            ))
    else:
        pass
    return scripts


def _run_andes_case_generator(suite: str, case_name: str, force: bool) -> dict[str, Any] | None:
    """Ensure ANDES reference outputs exist for ``(suite, case_name)`` before VeraGrid comparison.

    :param suite: Suite identifier (``rms`` or ``small_signal``).
    :param case_name: Case name (e.g. ``Kundur``).
    :param force: Re-run ANDES generator even if reference outputs already exist.
    :return: Execution status record if the generator ran, else ``None``.
    """
    if suite == "rms":
        base_meta: Path = BENCHMARKS_ROOT / "RMS" / case_name / "results" / "ANDES" / "base" / "metadata.csv"
        event_meta: Path = BENCHMARKS_ROOT / "RMS" / case_name / "results" / "ANDES" / "event" / "metadata.csv"
        already_present: bool = all(
            (metadata_path.parent / filename).is_file()
            for metadata_path in (base_meta, event_meta)
            for filename in ("metadata.csv", "state_trajectory.csv", "timings.csv", "timing_statistics.csv")
        )
        module_name: str = "benchmarks.dynamics_andes.RMS.generate_andes_rms_results"
    else:
        ssa_dir: Path = BENCHMARKS_ROOT / "small_signal" / case_name / "results" / "ANDES"
        already_present = ssa_dir.exists() and any(ssa_dir.glob("Eigenvalues_results_Andes_*.csv"))
        module_name = "benchmarks.dynamics_andes.small_signal.generate_andes_small_signal_results"

    if already_present and not force:
        return None
    else:
        pass

    env: dict[str, str] = dict(os.environ)
    src_dir: str = str(REPO_ROOT / "src")
    repo_dir: str = str(REPO_ROOT)
    existing_pythonpath: str = env.get("PYTHONPATH", "")
    path_parts: list[str] = [src_dir, repo_dir]
    if existing_pythonpath:
        path_parts.append(existing_pythonpath)
    else:
        pass
    env["PYTHONPATH"] = os.pathsep.join(path_parts)

    code: str = f"import {module_name} as gen; gen.SYSTEM = {case_name!r}; gen.main()"
    print(f"\n=== Generating ANDES baseline [{suite}] {case_name} ===")
    start_s: float = time.perf_counter()
    completed: subprocess.CompletedProcess[str] = subprocess.run(
        [sys.executable, "-c", code],
        cwd=str(REPO_ROOT),
        env=env,
        check=False,
    )
    elapsed_s: float = time.perf_counter() - start_s
    status: str = "ok" if completed.returncode == 0 else "failed"
    print(f"=== Finished ANDES baseline [{suite}] {case_name}: status={status} elapsed={elapsed_s:.2f}s ===")
    return {
        "suite": f"andes_{suite}",
        "case": case_name,
        "script": module_name,
        "status": status,
        "elapsed_s": round(elapsed_s, 6),
        "returncode": int(completed.returncode),
    }


def _run_benchmark_script(
    suite: str,
    case_name: str,
    script_path: Path,
) -> dict[str, Any]:
    """Execute one benchmark script in an isolated subprocess with repo ``PYTHONPATH``.

    :param suite: Suite identifier (``rms`` or ``small_signal``).
    :param case_name: Case name (e.g. ``Kundur``).
    :param script_path: Absolute path to the benchmark entry script.
    :return: Execution status record dictionary.
    """
    if not script_path.exists():
        return {
            "suite": suite,
            "case": case_name,
            "script": str(script_path.relative_to(REPO_ROOT)),
            "status": "missing",
            "elapsed_s": 0.0,
            "returncode": -1,
        }
    else:
        pass

    env: dict[str, str] = dict(os.environ)
    src_dir: str = str(REPO_ROOT / "src")
    repo_dir: str = str(REPO_ROOT)
    existing_pythonpath: str = env.get("PYTHONPATH", "")
    path_parts: list[str] = [src_dir, repo_dir]
    if existing_pythonpath:
        path_parts.append(existing_pythonpath)
    else:
        pass
    env["PYTHONPATH"] = os.pathsep.join(path_parts)

    print(f"\n=== Running [{suite}] {case_name}: {script_path.name} ===")
    start_s: float = time.perf_counter()
    completed: subprocess.CompletedProcess[str] = subprocess.run(
        [sys.executable, str(script_path)],
        cwd=str(REPO_ROOT),
        env=env,
        check=False,
    )
    elapsed_s: float = time.perf_counter() - start_s
    status: str = "ok" if completed.returncode == 0 else "failed"
    print(f"=== Finished [{suite}] {case_name}: status={status} elapsed={elapsed_s:.2f}s ===")

    return {
        "suite": suite,
        "case": case_name,
        "script": str(script_path.relative_to(REPO_ROOT)),
        "status": status,
        "elapsed_s": round(elapsed_s, 6),
        "returncode": int(completed.returncode),
    }


def _read_timing_statistics(stats_path: Path) -> pd.DataFrame | None:
    """Load one ``timing_statistics.csv`` table if present.

    :param stats_path: Path to ``timing_statistics.csv``.
    :return: Loaded dataframe, or ``None`` if the file does not exist.
    """
    if not stats_path.exists():
        return None
    else:
        return pd.read_csv(stats_path)


def _extract_phase_mean_std(
    frame: pd.DataFrame | None,
    phase_names: tuple[str, ...],
) -> tuple[float | None, float | None]:
    """Extract ``(mean, std)`` for the first matching phase name in ``frame``.

    :param frame: Timing statistics dataframe.
    :param phase_names: Candidate phase names in priority order.
    :return: Tuple ``(mean_s, std_s)`` or ``(None, None)``.
    """
    if frame is None or "phase" not in frame.columns:
        return None, None
    else:
        pass
    for phase_name in phase_names:
        matches: pd.DataFrame = frame.loc[frame["phase"] == phase_name]
        if not matches.empty:
            row: pd.Series = matches.iloc[0]
            mean_val: float | None = float(row["mean_seconds"]) if "mean_seconds" in row and pd.notna(row["mean_seconds"]) else None
            std_val: float | None = (
                float(row["standard_deviation_seconds"])
                if "standard_deviation_seconds" in row and pd.notna(row["standard_deviation_seconds"])
                else None
            )
            return mean_val, std_val
        else:
            pass
    return None, None


def _safe_ratio(numerator: float | None, denominator: float | None) -> float | None:
    """Compute ``numerator / denominator`` safely when both are positive finite numbers.

    :param numerator: Numerator seconds (typically ANDES).
    :param denominator: Denominator seconds (typically VeraGrid).
    :return: Speedup ratio or ``None``.
    """
    if numerator is None or denominator is None or denominator <= 0.0:
        return None
    else:
        return float(numerator / denominator)


def _export_rms_csv_tables(cases: tuple[str, ...], output_dir: Path) -> tuple[Path, Path]:
    """Aggregate RMS benchmark statistics into long and summary CSV tables.

    :param cases: Ordered case names.
    :param output_dir: Directory where consolidated CSV tables are written.
    :return: Paths to ``(rms_benchmark_results.csv, rms_benchmark_summary.csv)``.
    """
    long_rows: list[dict[str, Any]] = list()
    summary_rows: list[dict[str, Any]] = list()

    for case_name in cases:
        case_results_root: Path = BENCHMARKS_ROOT / "RMS" / case_name / "results"
        for scenario_name in ("base", "event"):
            vg_stats: pd.DataFrame | None = _read_timing_statistics(
                case_results_root / "VeraGrid" / scenario_name / "timing_statistics.csv"
            )
            andes_stats: pd.DataFrame | None = _read_timing_statistics(
                case_results_root / "ANDES" / scenario_name / "timing_statistics.csv"
            )

            for engine_label, stats_frame in (("VeraGrid", vg_stats), ("ANDES", andes_stats)):
                if stats_frame is None:
                    continue
                else:
                    pass
                for _, row in stats_frame.iterrows():
                    long_rows.append({
                        "case": case_name,
                        "scenario": scenario_name,
                        "engine": engine_label,
                        "phase": row.get("phase", ""),
                        "samples": int(row["sample_count"]) if "sample_count" in row and pd.notna(row["sample_count"]) else 0,
                        "mean_s": row.get("mean_seconds", None),
                        "std_s": row.get("standard_deviation_seconds", None),
                        "median_s": row.get("median_seconds", None),
                        "min_s": row.get("minimum_seconds", None),
                        "max_s": row.get("maximum_seconds", None),
                    })

            if vg_stats is None and andes_stats is None:
                continue
            else:
                pass

            vg_init, _ = _extract_phase_mean_std(
                vg_stats,
                ("dynamic_problem_preparation_s", "dynamic_initialization_and_symbolic_numeric_s"),
            )
            vg_sim, _ = _extract_phase_mean_std(
                vg_stats,
                ("rms_integration_s", "dynamic_simulation_total_s"),
            )
            vg_total, vg_total_std = _extract_phase_mean_std(
                vg_stats,
                ("process_wall_total_s", "dynamic_results_total_s"),
            )
            andes_sim, _ = _extract_phase_mean_std(
                andes_stats,
                ("rms_integration_s", "dynamic_simulation_total_s"),
            )
            andes_total, andes_total_std = _extract_phase_mean_std(
                andes_stats,
                ("process_wall_total_s", "dynamic_results_total_s"),
            )
            summary_rows.append({
                "case": case_name,
                "scenario": scenario_name,
                "veragrid_init_s": vg_init,
                "veragrid_sim_s": vg_sim,
                "veragrid_total_s": vg_total,
                "veragrid_total_std_s": vg_total_std,
                "andes_sim_s": andes_sim,
                "andes_total_s": andes_total,
                "andes_total_std_s": andes_total_std,
                "speedup_sim_andes_over_vg": _safe_ratio(andes_sim, vg_sim),
                "speedup_total_andes_over_vg": _safe_ratio(andes_total, vg_total),
            })

    results_path: Path = output_dir / "rms_benchmark_results.csv"
    summary_path: Path = output_dir / "rms_benchmark_summary.csv"
    pd.DataFrame(long_rows).to_csv(results_path, index=False)
    pd.DataFrame(summary_rows).to_csv(summary_path, index=False)
    return results_path, summary_path


def _find_small_signal_stats_path(case_name: str, engine_label: str) -> Path:
    """Locate ``timing_statistics.csv`` for one small-signal case and engine.

    :param case_name: Case name (e.g. ``Kundur``).
    :param engine_label: ``VeraGrid`` or ``ANDES``.
    :return: Expected ``timing_statistics.csv`` path.
    """
    results_dir: Path = BENCHMARKS_ROOT / "small_signal" / case_name / "results"
    direct_path: Path = results_dir / engine_label / "timing_statistics.csv"
    if direct_path.exists():
        return direct_path
    else:
        pass
    matches: list[Path] = sorted(results_dir.glob(f"*{engine_label}*/timing_statistics.csv"))
    if matches:
        return matches[0]
    else:
        return direct_path


def _export_small_signal_csv_tables(cases: tuple[str, ...], output_dir: Path) -> tuple[Path, Path]:
    """Aggregate small-signal benchmark statistics into long and summary CSV tables.

    :param cases: Ordered case names.
    :param output_dir: Directory where consolidated CSV tables are written.
    :return: Paths to ``(small_signal_benchmark_results.csv, small_signal_benchmark_summary.csv)``.
    """
    long_rows: list[dict[str, Any]] = list()
    summary_rows: list[dict[str, Any]] = list()

    for case_name in cases:
        vg_stats: pd.DataFrame | None = _read_timing_statistics(
            _find_small_signal_stats_path(case_name, "VeraGrid")
        )
        andes_stats: pd.DataFrame | None = _read_timing_statistics(
            _find_small_signal_stats_path(case_name, "ANDES")
        )

        for engine_label, stats_frame in (("VeraGrid", vg_stats), ("ANDES", andes_stats)):
            if stats_frame is None:
                continue
            else:
                pass
            for _, row in stats_frame.iterrows():
                long_rows.append({
                    "case": case_name,
                    "engine": engine_label,
                    "phase": row.get("phase", ""),
                    "samples": int(row["sample_count"]) if "sample_count" in row and pd.notna(row["sample_count"]) else 0,
                    "mean_s": row.get("mean_seconds", None),
                    "std_s": row.get("standard_deviation_seconds", None),
                    "median_s": row.get("median_seconds", None),
                    "min_s": row.get("minimum_seconds", None),
                    "max_s": row.get("maximum_seconds", None),
                })

        if vg_stats is None and andes_stats is None:
            continue
        else:
            pass

        vg_ssa, vg_ssa_std = _extract_phase_mean_std(vg_stats, ("small_signal_total",))
        vg_total, vg_total_std = _extract_phase_mean_std(vg_stats, ("normal_workflow_total",))
        andes_ssa, andes_ssa_std = _extract_phase_mean_std(andes_stats, ("small_signal_total",))
        andes_total, andes_total_std = _extract_phase_mean_std(andes_stats, ("normal_workflow_total",))
        summary_rows.append({
            "case": case_name,
            "veragrid_small_signal_s": vg_ssa,
            "veragrid_small_signal_std_s": vg_ssa_std,
            "veragrid_workflow_total_s": vg_total,
            "veragrid_workflow_total_std_s": vg_total_std,
            "andes_small_signal_s": andes_ssa,
            "andes_small_signal_std_s": andes_ssa_std,
            "andes_workflow_total_s": andes_total,
            "andes_workflow_total_std_s": andes_total_std,
            "speedup_small_signal_andes_over_vg": _safe_ratio(andes_ssa, vg_ssa),
            "speedup_workflow_andes_over_vg": _safe_ratio(andes_total, vg_total),
        })

    results_path: Path = output_dir / "small_signal_benchmark_results.csv"
    summary_path: Path = output_dir / "small_signal_benchmark_summary.csv"
    pd.DataFrame(long_rows).to_csv(results_path, index=False)
    pd.DataFrame(summary_rows).to_csv(summary_path, index=False)
    return results_path, summary_path


def _write_run_status_csv(status_rows: list[dict[str, Any]], output_dir: Path) -> Path:
    """Write benchmark execution status records to CSV.

    :param status_rows: List of per-script run status dicts.
    :param output_dir: Destination directory for CSV outputs.
    :return: Written CSV path.
    """
    status_path: Path = output_dir / "benchmark_run_status.csv"
    fieldnames: list[str] = ["suite", "case", "script", "status", "elapsed_s", "returncode"]
    with status_path.open("w", encoding="utf-8", newline="") as handle:
        writer: csv.DictWriter[str] = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(status_rows)
    return status_path


def main() -> int:
    """Run requested ``dynamics_andes`` benchmarks and export consolidated CSV result tables.

    :return: Exit code (``0`` if all executed benchmarks succeeded, else ``1``).
    """
    parser: argparse.ArgumentParser = argparse.ArgumentParser(
        description="Run all dynamics_andes RMS/small-signal benchmarks and generate CSV summary tables."
    )
    parser.add_argument(
        "--suite",
        choices=("all", "rms", "small_signal"),
        default="all",
        help="Benchmark suite to run (default: all).",
    )
    parser.add_argument(
        "--cases",
        nargs="+",
        default=list(DEFAULT_CASES),
        help="Subset of benchmark cases to include (default: Kundur IEEE14 IEEE39 NPCC140 WECC179).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=BENCHMARKS_ROOT / "results",
        help="Directory for generated consolidated CSV tables.",
    )
    parser.add_argument(
        "--with-andes",
        action="store_true",
        help="Force re-running ANDES baseline generators even if outputs already exist.",
    )
    parser.add_argument(
        "--no-andes",
        action="store_true",
        help="Do not automatically generate missing ANDES baselines before VeraGrid benchmarks.",
    )
    parser.add_argument(
        "--skip-run",
        action="store_true",
        help="Skip executing benchmark scripts and only regenerate CSV tables from existing outputs.",
    )
    args: argparse.Namespace = parser.parse_args()

    selected_cases: tuple[str, ...] = tuple(args.cases)
    output_dir: Path = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    status_rows: list[dict[str, Any]] = list()
    if not args.skip_run:
        for suite_name, case_name, script_path in _benchmark_scripts(args.suite, selected_cases):
            if not args.no_andes:
                andes_status: dict[str, Any] | None = _run_andes_case_generator(
                    suite=suite_name,
                    case_name=case_name,
                    force=args.with_andes,
                )
                if andes_status is not None:
                    status_rows.append(andes_status)
                else:
                    pass
            else:
                pass
            status_rows.append(_run_benchmark_script(suite_name, case_name, script_path))
        _write_run_status_csv(status_rows, output_dir)
    else:
        pass

    if args.suite in ("all", "rms"):
        rms_results_csv, rms_summary_csv = _export_rms_csv_tables(selected_cases, output_dir)
        print(f"Wrote RMS results CSV: {rms_results_csv}")
        print(f"Wrote RMS summary CSV: {rms_summary_csv}")
    else:
        pass

    if args.suite in ("all", "small_signal"):
        ssa_results_csv, ssa_summary_csv = _export_small_signal_csv_tables(selected_cases, output_dir)
        print(f"Wrote Small-Signal results CSV: {ssa_results_csv}")
        print(f"Wrote Small-Signal summary CSV: {ssa_summary_csv}")
    else:
        pass

    failed_runs: list[dict[str, Any]] = [row for row in status_rows if row["status"] != "ok"]
    return 1 if failed_runs else 0


if __name__ == "__main__":
    raise SystemExit(main())
