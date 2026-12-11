# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Compare local OpenDSS examples with the native VeraGrid importer.

Run with ``.venv/bin/python benchmarks/opendss_comparison/benchmark.py``.
The script discovers circuit-defining DSS files, executes OpenDSS in temporary
copies of their directories, and writes one CSV row per candidate. A row is
not a pass/fail verdict: unsupported commands and model approximations are
reported, and reference failures and skipped large models remain visible.
"""

import argparse
import csv
import math
import multiprocessing
import os
import queue
from pathlib import Path
import re
import runpy
import shutil
import signal
import subprocess
import tempfile
import time

import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
import VeraGridEngine.api as vg
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.IO.opendss import native_opendss_to_veragrid, parse_opendss


class BenchmarkResult:
    """One case's coverage, timings, numerical errors and diagnostics."""

    __slots__ = ('case', 'status', 'objects', 'buses', 'lines', 'loads', 'warnings', 'errors',
                 'reference_seconds', 'import_seconds', 'power_flow_seconds', 'fault_seconds',
                 'compared_phases', 'reference_phases', 'max_voltage_error_pu', 'fault_bus', 'fault_3ph_ref_ka',
                 'fault_3ph_vg_ka', 'fault_lg_ref_ka', 'fault_lg_vg_ka', 'fault_ll_ref_ka',
                 'fault_ll_vg_ka', 'details', 'voltage_rows', 'fault_rows', 'fault_detail_rows')

    def __init__(self, case: str) -> None:
        """Initialize an unsuccessful case until all steps finish.

        :param case: Absolute path of the candidate master file.
        """
        self.case: str = case
        self.status: str = 'failed'
        self.objects: int = 0
        self.buses: int = 0
        self.lines: int = 0
        self.loads: int = 0
        self.warnings: int = 0
        self.errors: int = 0
        self.reference_seconds: float = 0.0
        self.import_seconds: float = 0.0
        self.power_flow_seconds: float = 0.0
        self.fault_seconds: float = 0.0
        self.compared_phases: int = 0
        self.reference_phases: int = 0
        self.max_voltage_error_pu: float | None = None
        self.fault_bus: str = ''
        self.fault_3ph_ref_ka: float | None = None
        self.fault_3ph_vg_ka: float | None = None
        self.fault_lg_ref_ka: float | None = None
        self.fault_lg_vg_ka: float | None = None
        self.fault_ll_ref_ka: float | None = None
        self.fault_ll_vg_ka: float | None = None
        self.details: str = ''
        self.voltage_rows: list[tuple[str, int, float, float | None]] = list()
        self.fault_rows: list[tuple[str, str, float, float | None]] = list()
        self.fault_detail_rows: list[tuple[str, str, str, str, float, float, float, float]] = list()

    def row(self) -> list[str | int | float | None]:
        """Return fields in the documented CSV order.

        :return: CSV row.
        """
        return [self.case, self.status, self.objects, self.buses, self.lines, self.loads,
                self.warnings, self.errors, self.reference_seconds, self.import_seconds,
                self.power_flow_seconds, self.fault_seconds, self.compared_phases, self.reference_phases,
                self.max_voltage_error_pu, self.fault_bus, self.fault_3ph_ref_ka,
                self.fault_3ph_vg_ka, self.fault_lg_ref_ka, self.fault_lg_vg_ka,
                self.fault_ll_ref_ka, self.fault_ll_vg_ka,
                relative_error(self.fault_3ph_vg_ka, self.fault_3ph_ref_ka),
                relative_error(self.fault_lg_vg_ka, self.fault_lg_ref_ka),
                relative_error(self.fault_ll_vg_ka, self.fault_ll_ref_ka), self.details]



def relative_error(actual: float | None, reference: float | None) -> float | None:
    """Compute an absolute relative error when both currents are usable.

    :param actual: VeraGrid current.
    :param reference: OpenDSS current.
    :return: Relative error, or None when unavailable.
    """
    if actual is not None and reference is not None and reference > 0:
        return abs(actual - reference) / reference
    else:
        return None

def discover(roots: list[Path]) -> list[Path]:
    """Find circuit scripts and master files that redirect to circuit definitions.

    :param roots: Example directories to inspect.
    :return: Sorted candidate master files.
    """
    candidates: list[Path] = list()
    pattern: str = r'(?im)^\s*new\s+(?:object\s*=\s*)?circuit\.'
    for root in roots:
        if root.is_dir():
            for path in root.rglob('*'):
                if path.is_file() and path.suffix.lower() == '.dss' and 'feature_benchmarks' not in path.parts:
                    contents: str = path.read_text(encoding='utf-8-sig', errors='replace')
                    # Remove block comments so examples in documentation are not candidates.
                    contents = re.sub(r'/\*.*?\*/', '', contents, flags=re.DOTALL)
                    if (re.search(pattern, contents)
                            or (path.stem.lower().startswith('master')
                                and re.search(r'(?im)^\s*(?:redirect|compile)\s+', contents))):
                        candidates.append(path)
                    else:
                        pass
                else:
                    pass
        else:
            print(f'Example directory not found: {root}', flush=True)
    return sorted(candidates)



def prepare_case_aliases(target: Path) -> None:
    """Restore case-insensitive redirect names in an isolated example copy.

    :param target: Temporary copy of the input directory.
    """
    pattern: str = r'(?im)^\s*(?:redirect|compile)\s+["\']?([^\s"\'()!]+)'
    for script in target.rglob('*'):
        if script.is_file() and script.suffix.lower() == '.dss':
            contents: str = script.read_text(encoding='utf-8-sig', errors='replace')
            for name in re.findall(pattern, contents):
                requested: Path = (script.parent / name.replace('\\', '/')).resolve()
                if target.resolve() in requested.parents and not requested.exists() and requested.parent.is_dir():
                    matches: list[Path] = [item for item in requested.parent.iterdir() if item.name.lower() == requested.name.lower()]
                    exact_suffix: list[Path] = [item for item in matches if item.suffix == requested.suffix]
                    if len(exact_suffix) == 1 and exact_suffix[0].is_file():
                        shutil.copyfile(exact_suffix[0], requested)
                    elif len(matches) == 1 and matches[0].is_file():
                        shutil.copyfile(matches[0], requested)
                    else:
                        pass
                else:
                    pass
        else:
            pass

def run_reference(master: Path, executable: Path, target: Path) -> tuple[Path, Path, float, int, str]:
    """Run OpenDSS in a temporary copy and export voltages and fault study.

    :param master: Candidate master script.
    :param executable: OpenDSS-C executable.
    :param target: Temporary case directory.
    :return: Voltage CSV, fault CSV, elapsed seconds, exit code and diagnostic.
    """
    shutil.copytree(master.parent, target, dirs_exist_ok=True)
    # Windows examples often differ only in filename capitalization.
    for item in target.iterdir():
        if item.is_file() and item.suffix.lower() == '.dss':
            alternate: Path = item.with_suffix('.dss' if item.suffix == '.DSS' else '.DSS')
            if not alternate.exists():
                shutil.copyfile(item, alternate)
            else:
                pass
        else:
            pass
    prepare_case_aliases(target)
    wrapper: Path = target / '__veragrid_benchmark.dss'
    wrapper.write_text(f'redirect "{master.name}"\nset mode=snapshot\nset controlmode=off\nsolve\n'
                       'export voltages __voltage.csv\nset mode=faultstudy\nsolve\n'
                       'export faultstudy __fault.csv\n', encoding='utf-8')
    start: float = time.perf_counter()
    process: subprocess.CompletedProcess[str] = subprocess.run([str(executable), 'compile __veragrid_benchmark.dss'],
        cwd=target, capture_output=True, text=True, timeout=60, check=False)
    elapsed: float = time.perf_counter() - start
    diagnostic: str = f'exit={process.returncode} ' + (process.stdout + ' ' + process.stderr).replace('\n', ' ')[-500:]
    return target / '__voltage.csv', target / '__fault.csv', elapsed, process.returncode, diagnostic


def read_voltage(path: Path) -> dict[tuple[str, int], float]:
    """Read reference phase voltage magnitudes by bus and phase.

    :param path: OpenDSS voltage export.
    :return: Per-unit voltage lookup.
    """
    values: dict[tuple[str, int], float] = dict()
    with path.open(newline='', encoding='utf-8-sig') as stream:
        for row in csv.DictReader(stream, skipinitialspace=True):
            bus: str = row['Bus'].strip().lower()
            for index in range(1, 4):
                phase: int = int(row[f'Node{index}'])
                if phase in (1, 2, 3):
                    values[(bus, phase)] = float(row[f'pu{index}'])
                else:
                    pass
    return values


def read_fault(path: Path) -> dict[str, tuple[float, float, float]]:
    """Read OpenDSS fault-study magnitudes in kA.

    :param path: OpenDSS fault-study export.
    :return: Three-phase, line-ground and line-line currents by bus.
    """
    values: dict[str, tuple[float, float, float]] = dict()
    with path.open(newline='', encoding='utf-8-sig') as stream:
        for row in csv.DictReader(stream, skipinitialspace=True):
            values[row['Bus'].strip().lower()] = (float(row['3-Phase']) / 1000,
                float(row['1-Phase']) / 1000, float(row['L-L']) / 1000)
    return values


def run_case(master: Path, executable: Path, max_objects: int) -> BenchmarkResult:
    """Compare one master and retain failures instead of hiding them.

    :param master: DSS entry point.
    :param executable: OpenDSS-C executable.
    :param max_objects: Limit for VeraGrid numerical studies.
    :return: Case result.
    """
    result: BenchmarkResult = BenchmarkResult(str(master))
    logger: Logger = Logger()
    try:
        start: float = time.perf_counter()
        parse_logger: Logger = Logger()
        model = parse_opendss(str(master), parse_logger)
        result.objects = len(model.objects)
        if result.objects > max_objects:
            result.status = 'skipped_size'
            result.details = f'{result.objects} objects exceeds limit {max_objects}'
        elif parse_logger.error_count() or not any(obj.class_name == 'circuit' for obj in model.objects.values()):
            result.status = 'parse_error'
            result.details = str(parse_logger)[:1000]
        else:
            grid = native_opendss_to_veragrid(str(master), logger)
            result.import_seconds = time.perf_counter() - start
            result.buses = len(grid.buses)
            result.lines = len(grid.lines)
            result.loads = len(grid.loads)
            result.warnings = logger.warning_count()
            result.errors = logger.error_count()
            if result.errors:
                result.status = 'import_error'
                result.details = ' | '.join(line.strip() for line in str(logger).splitlines() if 'Error:' in line)[:1000]
            else:
                with tempfile.TemporaryDirectory(prefix='veragrid-dss-') as temporary:
                    voltage_file, fault_file, result.reference_seconds, reference_code, diagnostic = run_reference(master, executable, Path(temporary) / 'case')
                    if reference_code != 0 or not voltage_file.is_file() or not fault_file.is_file():
                        result.status = 'reference_error'
                        result.details = diagnostic
                    else:
                        reference_voltages = read_voltage(voltage_file)
                        result.reference_phases = len(reference_voltages)
                        reference_faults = read_fault(fault_file)
                        start = time.perf_counter()
                        options: vg.PowerFlowOptions = vg.PowerFlowOptions(retry_with_other_methods=False)
                        power_flow = vg.power_flow3ph(grid=grid, options=options, scn_idx=0)
                        result.power_flow_seconds = time.perf_counter() - start
                        if not power_flow.converged:
                            result.status = 'power_flow_not_converged'
                        else:
                            phase_voltages = (power_flow.voltage_A, power_flow.voltage_B, power_flow.voltage_C)
                            indices: dict[str, int] = {bus.name.lower(): index for index, bus in enumerate(grid.buses)}
                            maximum: float = 0.0
                            for (name, phase), expected in reference_voltages.items():
                                index: int | None = indices.get(name, None)
                                actual: float | None = None
                                if index is not None and math.isfinite(expected):
                                    candidate: float = float(abs(phase_voltages[phase - 1][index]))
                                    if math.isfinite(candidate):
                                        actual = candidate
                                        maximum = max(maximum, abs(actual - expected))
                                        result.compared_phases += 1
                                    else:
                                        pass
                                else:
                                    pass
                                result.voltage_rows.append((name, phase, expected, actual))
                            if result.compared_phases:
                                result.max_voltage_error_pu = maximum
                            else:
                                pass
                            # Sample the first, middle and last common three-phase buses.
                            fault_candidates: list[str] = [name for name in reference_faults
                                if name in indices and all((name, phase) in reference_voltages for phase in (1, 2, 3))]
                            selected_fault_buses: list[str] = list()
                            if fault_candidates:
                                # Large feeders need fewer repeated phase-domain factorizations.
                                selected_indices: tuple[int, ...] = (len(fault_candidates) - 1,) if len(grid.buses) > 500 else (0, len(fault_candidates) // 2, len(fault_candidates) - 1)
                                for candidate_index in selected_indices:
                                    candidate_name: str = fault_candidates[candidate_index]
                                    if candidate_name not in selected_fault_buses:
                                        selected_fault_buses.append(candidate_name)
                                    else:
                                        pass
                                result.fault_bus = selected_fault_buses[-1]
                                result.fault_3ph_ref_ka, result.fault_lg_ref_ka, result.fault_ll_ref_ka = reference_faults[result.fault_bus]
                            else:
                                pass
                            if result.fault_bus:
                                result.status = 'compared'
                                missing: list[str] = [line.strip() for line in str(logger).splitlines() if any(term in line.lower() for term in ('skipped', 'unsupported opendss object', 'not mapped', 'unsupported property syntax', 'unknown linecode', 'not modeled', 'not preserved', 'approximated', 'may differ'))]
                                if missing or result.compared_phases < result.reference_phases:
                                    result.status = 'partial_import'
                                else:
                                    pass
                                if model.options.get('controlmode', '').lower() in ('off', '0'):
                                    result.details = 'Reference controls are disabled; imported taps remain fixed. '
                                else:
                                    result.details = 'Reference controls may change taps; native controls are not applied. '
                                result.details += 'OpenDSS fault study uses an admittance load solution; VeraGrid uses the three-phase power-flow solution and phase-domain faults.'
                                result.details += f' {result.warnings} import warnings; {len(missing)} unsupported/skipped findings.'
                                if missing:
                                    result.details += ' ' + ' | '.join(missing[:3])
                                else:
                                    pass
                                start = time.perf_counter()
                                # The current phase-domain solver allocates a dense fault matrix.
                                if len(grid.buses) > 300:
                                    result.status = 'phase_fault_size_limit'
                                    result.details += ' Phase-domain faults skipped above 300 buses (dense fault matrix).'
                                else:
                                    comparisons = [
                                        ('three-phase', vg.FaultType.LLLG, (vg.PhasesShortCircuit.abc,)),
                                        ('line-ground', vg.FaultType.LG, (vg.PhasesShortCircuit.a, vg.PhasesShortCircuit.b, vg.PhasesShortCircuit.c)),
                                        ('line-line', vg.FaultType.LL, (vg.PhasesShortCircuit.ab, vg.PhasesShortCircuit.bc, vg.PhasesShortCircuit.ca))]
                                    for bus_name in selected_fault_buses:
                                        bus_index: int = indices[bus_name]
                                        bus = grid.buses[bus_index]
                                        fault_values: list[float | None] = list()
                                        for fault_index, (fault_name, fault_type, phase_options) in enumerate(comparisons):
                                            # OpenDSS uses a bolted three-phase fault and 10,000 S for the other faults.
                                            resistance: float = (1e-8 if fault_type == vg.FaultType.LLLG else 0.0001) / (bus.Vnom ** 2 / grid.Sbase)
                                            currents: list[float] = list()
                                            for phases in phase_options:
                                                event = vg.ShortCircuitEvent(device=bus, fault_type=fault_type,
                                                    method=vg.MethodShortCircuit.phases, phases=phases,
                                                    r_fault=resistance, x_fault=0.0)
                                                grid.add_short_circuit_event(event)
                                                try:
                                                    study = vg.ShortCircuitDriver(grid, vg.ShortCircuitOptions(), options, None, power_flow)
                                                    study.run()
                                                    if study.logger.has_errors() or not study.results.fault_solved[0]:
                                                        result.status = 'partial_import_and_faults' if result.status in ('partial_import', 'partial_import_and_faults') else 'partial_faults'
                                                        result.details += f' {bus_name} {fault_type} {phases}: {str(study.logger)[:200]}'
                                                    else:
                                                        current: float = max(abs(study.results.ICurrentA[bus_index, 0]),
                                                                             abs(study.results.ICurrentB[bus_index, 0]),
                                                                             abs(study.results.ICurrentC[bus_index, 0]))
                                                        phase_currents: tuple[complex, ...] = (study.results.ICurrentA[bus_index, 0],
                                                            study.results.ICurrentB[bus_index, 0], study.results.ICurrentC[bus_index, 0])
                                                        phase_powers: tuple[complex, ...] = (study.results.SCpowerA[bus_index, 0],
                                                            study.results.SCpowerB[bus_index, 0], study.results.SCpowerC[bus_index, 0])
                                                        for phase_name, phase_current, phase_power in zip(('A', 'B', 'C'), phase_currents, phase_powers):
                                                            result.fault_detail_rows.append((bus_name, fault_name, phases.name, phase_name,
                                                                float(abs(phase_current)), float(np.angle(phase_current, deg=True)),
                                                                float(phase_power.real), float(phase_power.imag)))
                                                        if math.isfinite(current):
                                                            currents.append(current)
                                                        else:
                                                            result.status = 'partial_faults'
                                                except Exception as error:
                                                    result.status = 'partial_import_and_faults' if result.status in ('partial_import', 'partial_import_and_faults') else 'partial_faults'
                                                    result.details += f' {bus_name} {fault_type} {phases}: {error}'
                                                finally:
                                                    grid.delete_short_circuit_event(event)
                                            actual_fault: float | None = max(currents) if len(currents) == len(phase_options) else None
                                            fault_values.append(actual_fault)
                                            result.fault_rows.append((bus_name, fault_name, reference_faults[bus_name][fault_index], actual_fault))
                                        if bus_name == result.fault_bus:
                                            result.fault_3ph_vg_ka, result.fault_lg_vg_ka, result.fault_ll_vg_ka = fault_values
                                        else:
                                            pass
                                result.fault_seconds = time.perf_counter() - start
                            else:
                                result.status = 'no_common_fault_bus'
    except (Exception, SystemExit) as error:
        result.status = 'exception'
        result.details = f'{type(error).__name__}: {error}'[:1000]
    result.warnings = logger.warning_count()
    result.errors = logger.error_count()
    return result



def run_worker(master: Path, executable: Path, max_objects: int, output: multiprocessing.Queue) -> None:
    """Run one case in a separate process and return its result.

    :param master: DSS entry point.
    :param executable: OpenDSS-C executable.
    :param max_objects: Maximum number of parsed objects.
    :param output: Interprocess result queue.
    """
    os.setsid()
    result: BenchmarkResult = run_case(master, executable, max_objects)
    output.put((result.row(), result.voltage_rows, result.fault_rows, result.fault_detail_rows))


def run_isolated(master: Path, executable: Path, max_objects: int, timeout: float) -> BenchmarkResult:
    """Bound the time spent on a case, including numerical solver calls.

    :param master: DSS entry point.
    :param executable: OpenDSS-C executable.
    :param max_objects: Maximum number of parsed objects.
    :param timeout: Maximum wall time in seconds.
    :return: Case result, including a timeout or crash status if necessary.
    """
    context = multiprocessing.get_context('fork')
    output = context.Queue()
    process = context.Process(target=run_worker, args=(master, executable, max_objects, output))
    process.start()
    try:
        row, voltage_rows, fault_rows, fault_detail_rows = output.get(timeout=timeout)
        result: BenchmarkResult = BenchmarkResult(str(master))
        (result.case, result.status, result.objects, result.buses, result.lines, result.loads,
         result.warnings, result.errors, result.reference_seconds, result.import_seconds,
         result.power_flow_seconds, result.fault_seconds, result.compared_phases, result.reference_phases,
         result.max_voltage_error_pu, result.fault_bus, result.fault_3ph_ref_ka, result.fault_3ph_vg_ka,
         result.fault_lg_ref_ka, result.fault_lg_vg_ka, result.fault_ll_ref_ka, result.fault_ll_vg_ka,
         _error3, _error_lg, _error_ll, result.details) = row
        result.voltage_rows = voltage_rows
        result.fault_rows = fault_rows
        result.fault_detail_rows = fault_detail_rows
        process.join(1.0)
        if process.is_alive():
            os.killpg(process.pid, signal.SIGTERM)
            process.join()
        else:
            pass
    except queue.Empty:
        result = BenchmarkResult(str(master))
        if process.is_alive():
            os.killpg(process.pid, signal.SIGTERM)
            process.join()
            result.status = 'timed_out'
            result.details = f'Case exceeded {timeout:g} seconds'
        else:
            result.status = 'worker_error'
            result.details = f'Benchmark worker exited with code {process.exitcode}'
    except BaseException:
        if process.is_alive():
            os.killpg(process.pid, signal.SIGTERM)
            process.join()
        else:
            pass
        raise
    output.close()
    return result


def write_case_results(result: BenchmarkResult, directory: Path, master: Path) -> None:
    """Write per-case tables, plots and an explanatory report.

    :param result: Completed, partial or failed comparison.
    :param directory: Case output directory.
    :param master: OpenDSS entry file.
    """
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / 'power_flow.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream)
        writer.writerow(['bus', 'phase', 'opendss_pu', 'veragrid_pu', 'absolute_error_pu'])
        for name, phase, expected, actual in result.voltage_rows:
            writer.writerow([name, phase, expected, actual, abs(actual - expected) if actual is not None else None])
    with (directory / 'short_circuit.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream)
        writer.writerow(['fault_bus', 'fault_type', 'opendss_ka', 'veragrid_ka', 'relative_error'])
        for bus_name, name, expected, actual in result.fault_rows:
            writer.writerow([bus_name, name, expected, actual, relative_error(actual, expected)])
    with (directory / 'short_circuit_phases.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream)
        writer.writerow(['fault_bus', 'fault_type', 'faulted_phases', 'phase', 'current_ka', 'current_angle_deg',
                         'prefault_voltage_power_mw', 'prefault_voltage_power_mvar'])
        writer.writerows(result.fault_detail_rows)
    master_path: str = os.path.relpath(master.resolve(), directory.resolve())
    with (directory / 'report.md').open('w', encoding='utf-8') as stream:
        stream.write(f'# {result.case}\n\n[DSS entry file]({master_path}) · [Run this case](run.py)\n\nStatus: **{result.status}**\n\n')
        stream.write(f'Parsed objects: {result.objects}; imported buses: {result.buses}; '
                     f'lines: {result.lines}; loads: {result.loads}.\n\n')
        stream.write(f'Import warnings: {result.warnings}; errors: {result.errors}. '
                     f'Compared phases: {result.compared_phases}/{result.reference_phases}.\n\n')
        stream.write(f'Maximum absolute voltage error: {result.max_voltage_error_pu} pu. '
                     f'Summary fault bus: {result.fault_bus or "unavailable"}.\n\n')
        stream.write(f'Time (seconds): reference {result.reference_seconds:.3f}, import {result.import_seconds:.3f}, '
                     f'power flow {result.power_flow_seconds:.3f}, short circuit {result.fault_seconds:.3f}.\n\n')
        stream.write('[Summary](summary.csv) · [Power-flow table](power_flow.csv) · [Short-circuit table](short_circuit.csv) · [Phase currents and power](short_circuit_phases.csv)')
        if result.compared_phases:
            stream.write(' · [Power-flow plot](power_flow.png)')
        else:
            pass
        if any(row[3] is not None for row in result.fault_rows):
            stream.write(' · [Short-circuit plot](short_circuit.png)')
        else:
            pass
        stream.write('\n\n')
        stream.write('Fault comparisons sample up to three common three-phase buses. VeraGrid uses '
                     'its three-phase prefault solution and phase-domain faults; OpenDSS fault-study uses '
                     'an admittance-load solution. Single-phase and line-line currents are maxima over '
                     'phase choices. Requested fault resistances are 0.0001 ohm for those faults and 1e-8 ohm '
                     'for the three-phase approximation; the phase solver bounds impedances below 1e-8 pu.\n\n')
        stream.write('Phase currents and complex power are VeraGrid results; power uses prefault voltage. '
                     'The OpenDSS fault-study export supplies current magnitudes only, so it does not independently verify phase power.\n\n')
        stream.write(f'{result.details}\n')
    matched: list[tuple[str, int, float, float | None]] = [row for row in result.voltage_rows if row[3] is not None]
    voltage_plot: Path = directory / 'power_flow.png'
    if matched:
        figure: Figure = Figure(figsize=(10, 4), layout='tight')
        FigureCanvasAgg(figure)
        axis = figure.subplots()
        axis.plot([row[2] for row in matched], label='OpenDSS', linewidth=1)
        axis.plot([row[3] for row in matched], label='VeraGrid', linewidth=1)
        axis.set(xlabel='Matched bus-phase index (see power_flow.csv)', ylabel='Voltage magnitude (pu)', title='Power-flow voltage comparison')
        axis.legend()
        figure.savefig(voltage_plot, dpi=120)
    elif voltage_plot.exists():
        voltage_plot.unlink()
    else:
        pass
    available: list[tuple[str, str, float, float | None]] = [row for row in result.fault_rows if row[3] is not None]
    fault_plot: Path = directory / 'short_circuit.png'
    if available:
        figure = Figure(figsize=(7, 4), layout='tight')
        FigureCanvasAgg(figure)
        axis = figure.subplots()
        positions: np.ndarray = np.arange(len(available), dtype=float)
        axis.bar(positions - 0.18, [row[2] for row in available], 0.36, label='OpenDSS')
        axis.bar(positions + 0.18, [row[3] for row in available], 0.36, label='VeraGrid')
        magnitudes: list[float] = [value for row in available for value in (row[2], row[3]) if value is not None and value > 0]
        if magnitudes and max(magnitudes) / min(magnitudes) > 100:
            axis.set_yscale('log')
        else:
            pass
        axis.set_xticks(positions, [row[0] + ' ' + row[1] for row in available], rotation=30, ha='right')
        axis.set(ylabel='Fault current (kA)', title='Short-circuit current comparison')
        axis.legend()
        figure.savefig(fault_plot, dpi=120)
    elif fault_plot.exists():
        fault_plot.unlink()
    else:
        pass

    # Each small runner delegates to the same benchmark implementation.
    script_path: str = os.path.relpath(Path(__file__).resolve(), directory.resolve())
    runner: str = ('"""Run this OpenDSS comparison."""\n\n'
        'from pathlib import Path\nimport runpy\n\n\n'
        'def main() -> None:\n'
        '    """Run the case and update the local report and tables."""\n'
        '    directory: Path = Path(__file__).resolve().parent\n'
        f'    benchmark: Path = (directory / {script_path!r}).resolve()\n'
        f'    master: Path = (directory / {master_path!r}).resolve()\n'
        '    namespace: dict[str, object] = runpy.run_path(str(benchmark))\n'
        '    namespace["main"](["--case", str(master), "--output", str(directory / "summary.csv")])\n'
        '\n\nif __name__ == "__main__":\n    main()\n')
    (directory / 'run.py').write_text(runner, encoding='utf-8')

def main(argv: list[str] | None = None) -> None:
    """Discover examples, compare them, and write all outcomes to CSV.

    :param argv: Optional command-line arguments.
    """
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--examples', type=Path, action='append', help='Example root; may be supplied more than once')
    parser.add_argument('--case', type=Path, action='append', help='Run an explicit master file; may be supplied more than once')
    parser.add_argument('--opendss', type=Path, default=(Path(__file__).resolve().parent / '../../../../GitHub/OpenDSS-C/OpenDSSC').resolve())
    parser.add_argument('--output', type=Path, default=Path(__file__).with_name('results.csv'))
    parser.add_argument('--results-dir', type=Path, default=Path(__file__).with_name('data'))
    parser.add_argument('--max-objects', type=int, default=12000, help='Skip native simulation above this object count')
    parser.add_argument('--timeout', type=float, default=20.0, help='Maximum wall time per case in seconds')
    args = parser.parse_args(argv)
    base: Path = Path(__file__).resolve().parent / 'data'
    roots: list[Path] = args.examples if args.examples else [base]
    cases: list[Path] = args.case if args.case else discover(roots)
    executable: Path = args.opendss.resolve()
    if not executable.is_file():
        raise FileNotFoundError(f'OpenDSS executable not found: {args.opendss}')
    else:
        pass
    header: list[str] = ['case', 'status', 'objects', 'buses', 'lines', 'loads', 'warnings', 'errors',
        'reference_seconds', 'import_seconds', 'power_flow_seconds', 'fault_seconds', 'compared_phases', 'reference_phases',
        'max_voltage_error_pu', 'fault_bus', 'fault_3ph_ref_ka', 'fault_3ph_vg_ka', 'fault_lg_ref_ka',
        'fault_lg_vg_ka', 'fault_ll_ref_ka', 'fault_ll_vg_ka', 'fault_3ph_relative_error',
        'fault_lg_relative_error', 'fault_ll_relative_error', 'details']
    with args.output.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        for index, case in enumerate(cases, 1):
            print(f'[{index}/{len(cases)}] {os.path.relpath(case.resolve(), Path(__file__).resolve().parent)}', flush=True)
            result: BenchmarkResult = run_isolated(case, executable, args.max_objects, args.timeout)
            benchmark_dir: Path = Path(__file__).resolve().parent
            result.case = os.path.relpath(case.resolve(), benchmark_dir)
            result.details = result.details.replace(str(benchmark_dir) + os.sep, '')
            result.details = re.sub(r'/tmp/veragrid-dss-[^/ ]+/case/', 'reference-copy/', result.details)
            try:
                case_relative: Path = case.resolve().relative_to(base.resolve())
            except ValueError:
                case_relative = Path('external') / case.parent.name / case.name
            result_dir: Path = args.results_dir / case_relative.parent / case_relative.stem
            write_case_results(result, result_dir, case)
            case_summary: Path = result_dir / 'summary.csv'
            if case_summary.resolve() != args.output.resolve():
                with case_summary.open('w', newline='', encoding='utf-8') as case_stream:
                    case_writer = csv.writer(case_stream)
                    case_writer.writerow(header)
                    case_writer.writerow(result.row())
            else:
                pass
            writer.writerow(result.row())
            stream.flush()
            print(f'  {result.status}: {result.details[:160]}', flush=True)
    if not args.case and not args.examples:
        feature_runner = runpy.run_path(str(Path(__file__).with_name('feature_benchmarks.py')))
        feature_runner['run_feature_suite'](Path(__file__).resolve().parent, executable)
    else:
        pass


if __name__ == '__main__':
    main()
