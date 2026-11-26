"""Run and audit native snapshot OPF options on canonical uploaded MATPOWER cases."""

import argparse
import gc
import json
import logging
import multiprocessing
import os
import re
import queue
import sys
import traceback
from enum import Enum
from pathlib import Path
from multiprocessing.queues import Queue
from time import perf_counter, sleep

# Select the checkout rather than the separately installed engine release.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

import networkx as nx
import numpy as np
import pandas as pd
import pypsa
from scipy.io import loadmat, savemat
import VeraGridEngine.api as vg
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.enumerations import ContingencyOperationTypes


class Study(Enum):
    """Snapshot studies requested by the user."""

    Default = "1a"
    Losses = "1b"
    Quadratic = "1c"
    Security = "1d"


class Engine(Enum):
    """Native benchmark engines."""

    VeraGrid = "veragrid"
    PyPSA = "pypsa"
    Matpower = "matpower"


class CaseData:
    """Canonical numeric input, retaining MATPOWER's internal row ordering."""

    __slots__ = ("directory", "base", "bus", "gen", "branch", "cost", "coefficients", "outages", "security_size")

    def __init__(self, directory: Path) -> None:
        """Load a MATPOWER-exported input.

        :param directory: Case artifact folder.
        :return: None.
        """
        raw: dict = loadmat(directory / "input.mat", simplify_cells=True)["mpc"]
        self.directory: Path = directory
        self.base: float = float(raw["baseMVA"])
        self.bus: np.ndarray = np.atleast_2d(raw["bus"])
        self.gen: np.ndarray = np.atleast_2d(raw["gen"])
        self.branch: np.ndarray = np.atleast_2d(raw["branch"])
        self.cost: np.ndarray = np.atleast_2d(raw["gencost"])[:len(self.gen)]
        self.coefficients: np.ndarray = np.zeros((len(self.gen), 3), dtype=float)
        for index, row in enumerate(self.cost):
            terms: int = int(row[3])
            if row[0] == 2 and 0 < terms <= 3:
                self.coefficients[index, 3 - terms:] = row[4:4 + terms]
            else:
                # Unsupported curves remain explicit, rather than being silently fitted.
                self.coefficients[index] = np.nan
        self.outages: np.ndarray = np.empty((0, 7), dtype=float)
        self.security_size: int = 0
        if (directory / "contingencies.mat").exists():
            contingency_data: dict = loadmat(directory / "contingencies.mat")
            self.outages = np.atleast_2d(contingency_data["contab"])
            self.security_size = int(contingency_data["security_size"].item())
        else:
            pass


def prepare_contingencies(data: CaseData) -> None:
    """Generate single outages while excluding graph bridges, including parallel-edge handling.

    :param data: Canonical case data.
    :return: None.
    """
    graph: nx.MultiGraph = nx.MultiGraph()
    graph.add_nodes_from(range(len(data.bus)))
    for index, row in enumerate(data.branch):
        graph.add_edge(int(row[0]) - 1, int(row[1]) - 1, key=index)
    bridges: set[tuple[int, int]] = set()
    for first, second in nx.bridges(graph):
        bridges.add((min(first, second), max(first, second)))
    eligible: np.ndarray = np.ones(len(data.branch), dtype=bool)
    for index, row in enumerate(data.branch):
        pair: tuple[int, int] = (min(int(row[0]), int(row[1])) - 1, max(int(row[0]), int(row[1])) - 1)
        eligible[index] = pair not in bridges
    generators: np.ndarray = np.flatnonzero(data.gen[:, 8] > 0.0)
    lines: np.ndarray = np.flatnonzero(eligible)
    table: np.ndarray = np.zeros((len(lines) + len(generators), 7), dtype=float)
    table[:, 0] = np.arange(1, len(table) + 1)
    table[:, 5] = 1.0
    table[:len(lines), 2] = 3.0
    table[:len(lines), 3] = lines + 1
    table[:len(lines), 4] = 11.0
    table[len(lines):, 2] = 2.0
    table[len(lines):, 3] = generators + 1
    table[len(lines):, 4] = 8.0
    data.outages = table
    # Native N-1 formulations are extensive/dense; bound their explicit expansion.
    data.security_size = 2 * (len(data.bus) + len(data.gen) + len(data.branch)) * (len(table) + 1)
    savemat(data.directory / "contingencies.mat", dict(contab=table, security_size=data.security_size))
    pd.DataFrame(dict(branch_row=np.arange(len(data.branch)), eligible=eligible,
                      from_bus=data.branch[:, 0].astype(int), to_bus=data.branch[:, 1].astype(int))).to_csv(
        data.directory / "branch_outage_eligibility.csv", index=False)
    metadata: dict[str, object] = dict(case=data.directory.name, buses=len(data.bus), generators=len(data.gen),
        branches=len(data.branch), excluded_bridges=int(np.sum(~eligible)), line_outages=len(lines),
        generator_outages=len(generators), security_size=data.security_size,
        nonunity_taps=int(np.sum((data.branch[:, 8] != 0) & (data.branch[:, 8] != 1))),
        shifted_branches=int(np.sum(data.branch[:, 9] != 0)), shunt_conductance_mw=float(np.sum(data.bus[:, 4])),
        negative_reactance_branches=int(np.sum(data.branch[:, 3] < 0)),
        quadratic_generators=int(np.sum(data.coefficients[:, 0] != 0)),
        generation_capacity_mw=float(np.sum(data.gen[:, 8])), demand_mw=float(np.sum(data.bus[:, 2] + data.bus[:, 4])))
    (data.directory / "case.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")


def make_veragrid(data: CaseData) -> MultiCircuit:
    """Build a native grid preserving source coefficients, taps, and branch identity.

    :param data: Canonical input.
    :return: Native grid.
    """
    grid: MultiCircuit = MultiCircuit(name=data.directory.name)
    grid.Sbase = data.base
    for index, row in enumerate(data.bus):
        bus: vg.Bus = vg.Bus(name=f"bus_{index}", code=str(int(row[0])), Vnom=float(row[9]) if row[9] > 0 else 1.0,
                            is_slack=bool(row[1] == 3), Vm0=float(row[7]), Va0=float(np.deg2rad(row[8])),
                            vmin=float(row[12]), vmax=float(row[11]))
        grid.add_bus(bus)
        if row[2] != 0.0 or row[3] != 0.0:
            grid.add_load(bus=bus, api_obj=vg.Load(name=f"load_{index}", P=float(row[2]), Q=float(row[3])))
        else:
            pass
        if row[4] != 0.0 or row[5] != 0.0:
            grid.add_shunt(bus=bus, api_obj=vg.Shunt(name=f"shunt_{index}", G=float(row[4]), B=float(row[5])))
        else:
            pass
    for index, row in enumerate(data.gen):
        generator: vg.Generator = vg.Generator(name=f"gen_{index}", P=float(row[1]),
            Pmin=float(row[9]), Pmax=float(row[8]), Qmin=float(row[4]), Qmax=float(row[3]),
            vset=float(row[5]), active=bool(row[7]), Cost=float(data.coefficients[index, 1]),
            Cost0=float(data.coefficients[index, 2]), Cost2=float(data.coefficients[index, 0]))
        grid.add_generator(bus=grid.buses[int(row[0]) - 1], api_obj=generator)
    for index, row in enumerate(data.branch):
        first: vg.Bus = grid.buses[int(row[0]) - 1]
        second: vg.Bus = grid.buses[int(row[1]) - 1]
        rate: float = float(row[5]) if row[5] > 0 else 1e9
        tap: float = float(row[8]) if row[8] != 0 else 1.0
        if tap != 1.0 or row[9] != 0 or first.Vnom != second.Vnom:
            transformer: vg.Transformer2W = vg.Transformer2W(name=f"branch_{index}",
                bus_from=first, bus_to=second, r=float(row[2]), x=float(row[3]), b=float(row[4]),
                rate=rate, monitor_loading=bool(row[5] > 0), tap_module=tap,
                tap_phase=float(np.deg2rad(row[9])), active=bool(row[10]))
            grid.add_transformer2w(transformer)
        else:
            line: vg.Line = vg.Line(name=f"branch_{index}", bus_from=first, bus_to=second,
                r=float(row[2]), x=float(row[3]), b=float(row[4]), rate=rate,
                monitor_loading=bool(row[5] > 0), active=bool(row[10]))
            grid.add_line(line)
    branches: list = grid.get_branches()
    branch_lookup: dict[int, object] = dict()
    for branch in branches:
        branch_lookup[int(branch.name.split("_")[1])] = branch
    for index, row in enumerate(data.outages):
        group: vg.ContingencyGroup = vg.ContingencyGroup(name=f"outage_{index}")
        grid.add_contingency_group(group)
        if row[2] == 3:
            device: object = branch_lookup[int(row[3]) - 1]
        else:
            device = grid.generators[int(row[3]) - 1]
        grid.add_contingency(vg.Contingency(device=device, name=group.name, group=group,
                                           prop=ContingencyOperationTypes.Active, value=0.0))
    model_folder: Path = Path(__file__).resolve().parent / "cases" / "VeraGrid"
    model_folder.mkdir(parents=True, exist_ok=True)
    vg.save_file(grid, str(model_folder / f"{data.directory.name}.veragrid"))
    return grid


def make_pypsa(data: CaseData) -> pypsa.Network:
    """Build native PyPSA components with explicit cost/status handling.

    :param data: Canonical input.
    :return: PyPSA network in the source row ordering.
    """
    network: pypsa.Network = pypsa.Network(name=data.directory.name)
    buses: pd.Index = pd.Index([f"bus_{index}" for index in range(len(data.bus))])
    voltage: np.ndarray = np.where(data.bus[:, 9] > 0, data.bus[:, 9], 1.0)
    network.add("Bus", buses, v_nom=voltage, carrier="AC", v_mag_pu_set=data.bus[:, 7])
    network.add("Load", [f"load_{index}" for index in range(len(data.bus))], bus=buses,
                p_set=data.bus[:, 2], q_set=data.bus[:, 3])
    # Fixed real shunts are constant consumption in the MATPOWER DC model.
    network.add("Load", [f"gs_{index}" for index in range(len(data.bus))], bus=buses, p_set=data.bus[:, 4])
    capacity: np.ndarray = np.maximum(np.abs(data.gen[:, 8]), 1.0)
    network.add("Generator", [f"gen_{index}" for index in range(len(data.gen))],
        bus=buses[data.gen[:, 0].astype(int) - 1], p_nom=capacity,
        p_min_pu=data.gen[:, 9] / capacity, p_max_pu=data.gen[:, 8] / capacity,
        marginal_cost=data.coefficients[:, 1], marginal_cost_quadratic=data.coefficients[:, 0],
        control="PV")
    # MATPOWER PG is an initial guess; PyPSA 1.4 p_set is a hard dispatch constraint.
    network.generators["source_initial_pg"] = data.gen[:, 1]
    for index, row in enumerate(data.bus):
        if row[1] == 3:
            names: pd.Index = network.generators.index[network.generators.bus == f"bus_{index}"]
            if len(names) > 0:
                network.generators.loc[names[0], "control"] = "Slack"
            else:
                pass
        else:
            pass
    for index, row in enumerate(data.branch):
        first: int = int(row[0]) - 1
        second: int = int(row[1]) - 1
        rate: float = float(row[5]) if row[5] > 0 else 1e9
        tap: float = float(row[8]) if row[8] != 0 else 1.0
        if tap != 1.0 or row[9] != 0 or voltage[first] != voltage[second]:
            network.add("Transformer", f"branch_{index}", bus0=buses[first], bus1=buses[second],
                r=float(row[2]) * rate / data.base, x=float(row[3]) * rate / data.base,
                b=float(row[4]) * data.base / rate, s_nom=rate, tap_ratio=tap,
                phase_shift=float(row[9]), model="pi")
        else:
            network.add("Line", f"branch_{index}", bus0=buses[first], bus1=buses[second],
                r=float(row[2]) * voltage[first] ** 2 / data.base,
                x=float(row[3]) * voltage[first] ** 2 / data.base,
                b=float(row[4]) * data.base / voltage[first] ** 2, s_nom=rate)
    model_folder: Path = Path(__file__).resolve().parent / "cases" / "PyPSA"
    model_folder.mkdir(parents=True, exist_ok=True)
    network.export_to_netcdf(model_folder / f"{data.directory.name}.nc")
    return network


def write_outcome(data: CaseData, engine: Engine, study: Study, status: str, message: str,
                  elapsed: float, arrays: dict[str, np.ndarray] | None = None) -> None:
    """Checkpoint a result so individual failures do not invalidate the suite.

    :param data: Case input.
    :param engine: Engine identifier.
    :param study: Study identifier.
    :param status: Native success, failure, unsupported, or resource status.
    :param message: Diagnostic evidence.
    :param elapsed: Wall seconds including formulation.
    :param arrays: Numeric results, only when a solution was returned.
    :return: None.
    """
    prefix: Path = data.directory / f"{engine.value}_{study.value}"
    if arrays is not None:
        np.savez_compressed(prefix.with_suffix(".npz"), pg=arrays["pg"], pf=arrays["pf"], pt=arrays["pt"],
            angles=arrays["angles"], shed=arrays["shed"], losses=arrays["losses"])
    else:
        pass
    prefix.with_suffix(".json").write_text(json.dumps(dict(status=status, message=message, seconds=elapsed), indent=2), encoding="utf-8")


def solve_veragrid(data: CaseData, grid: MultiCircuit, study: Study) -> tuple[str, str, dict[str, np.ndarray] | None]:
    """Run the native VeraGrid option without replacing its formulation.

    :param data: Canonical input.
    :param grid: Native grid.
    :param study: Requested study.
    :return: Status, explanation, and native result arrays.
    """
    options: vg.OptimalPowerFlowOptions = vg.OptimalPowerFlowOptions(
        add_losses_approximation=study == Study.Losses, quadratic_costs=study == Study.Quadratic,
        consider_contingencies=study == Study.Security,
        contingency_groups_used=grid.get_contingency_groups() if study == Study.Security else None)
    driver: vg.OptimalPowerFlowDriver = vg.OptimalPowerFlowDriver(grid=grid, options=options)
    driver.run()
    if driver.results.converged:
        ordering: np.ndarray = np.array([int(branch.name.split("_")[1]) for branch in grid.get_branches()])
        pf: np.ndarray = np.zeros(len(data.branch), dtype=float)
        pt: np.ndarray = np.zeros(len(data.branch), dtype=float)
        losses: np.ndarray = np.zeros(len(data.branch), dtype=float)
        pf[ordering] = driver.results.Sf.real
        pt[ordering] = driver.results.St.real
        losses[ordering] = driver.results.losses
        shed: np.ndarray = np.zeros(len(data.bus), dtype=float)
        for index, load in enumerate(grid.loads):
            shed[int(load.name.split("_")[1])] = driver.results.load_shedding[index]
        arrays: dict[str, np.ndarray] = dict(pg=driver.results.generator_power.copy(), pf=pf, pt=pt,
            angles=np.angle(driver.results.voltage), shed=shed, losses=losses)
        return "optimal", str(driver.logger), arrays
    else:
        return "not_solved", str(driver.logger), None


def solve_pypsa(data: CaseData, network: pypsa.Network, study: Study) -> tuple[str, str, dict[str, np.ndarray] | None]:
    """Run native PyPSA optimization, retaining unsupported generator-security scope.

    :param data: Canonical input.
    :param network: Native network.
    :param study: Requested study.
    :return: Status, explanation, and result arrays.
    """
    network.generators.loc[:, "marginal_cost_quadratic"] = data.coefficients[:, 0] if study == Study.Quadratic else 0.0
    status: tuple[str, str]
    if study == Study.Security:
        outages: list[tuple[str, str]] = list()
        for row in data.outages:
            if row[2] == 3:
                name: str = f"branch_{int(row[3]) - 1}"
                component: str = "Line" if name in network.lines.index else "Transformer"
                outages.append((component, name))
            else:
                pass
        status = network.optimize.optimize_security_constrained(branch_outages=pd.MultiIndex.from_tuples(outages),
            solver_name="highs", io_api="direct", log_to_console=False,
            model_kwargs=dict(consistency_check=False, include_objective_constant=False))
    else:
        network.optimize.create_model(transmission_losses=study == Study.Losses,
                                      consistency_check=False, include_objective_constant=False)
        status = network.optimize.solve_model(solver_name="highs", io_api="direct", log_to_console=False)
    if status == ("ok", "optimal"):
        pf: np.ndarray = np.zeros(len(data.branch), dtype=float)
        pt: np.ndarray = np.zeros(len(data.branch), dtype=float)
        for names, first, second in ((network.lines.index, network.lines_t.p0, network.lines_t.p1),
                                      (network.transformers.index, network.transformers_t.p0, network.transformers_t.p1)):
            for name in names:
                index: int = int(name.split("_")[1])
                pf[index] = float(first.loc["now", name])
                pt[index] = float(second.loc["now", name])
        arrays: dict[str, np.ndarray] = dict(pg=network.generators_t.p.loc["now"].to_numpy().copy(),
            pf=pf, pt=pt, angles=network.buses_t.v_ang.loc["now"].to_numpy().copy(),
            shed=np.zeros(len(data.bus), dtype=float), losses=pf + pt)
        if study == Study.Security:
            return "optimal_partial_security", "Native PyPSA SCLOPF constrains line/transformer outages only; generator outages are unsupported.", arrays
        else:
            return "optimal", "Native PyPSA optimizer; no load shedding or soft thermal limits added.", arrays
    else:
        return "not_solved", str(status), None


class CaseWorker(multiprocessing.Process):
    """Isolate engine failures and enforce an external per-case wall limit."""

    __slots__ = ("directory", "engine", "selected_study", "rerun")

    def __init__(self, directory: Path, engine: Engine, selected_study: str, rerun: bool) -> None:
        """Initialize one engine/case job.

        :param directory: Canonical input folder.
        :param engine: Native engine to run.
        :param selected_study: Study identifier or all.
        :param rerun: Replace prior outcomes for the selected case and studies.
        :return: None.
        """
        super().__init__()
        self.directory: Path = directory
        self.engine: Engine = engine
        self.selected_study: str = selected_study
        self.rerun: bool = rerun

    def run(self) -> None:
        """Build the grid and checkpoint every native study.

        :return: None.
        """
        logging.getLogger("pypsa").setLevel(logging.ERROR)
        logging.getLogger("linopy").setLevel(logging.ERROR)
        pypsa.options.api.legacy_string_dtype = False
        data: CaseData = CaseData(self.directory)
        grid: MultiCircuit | None = None
        network: pypsa.Network | None = None
        started: float = perf_counter()
        try:
            if np.all(np.isfinite(data.coefficients)):
                if self.engine == Engine.VeraGrid:
                    grid = make_veragrid(data)
                else:
                    network = make_pypsa(data)
            else:
                for study in Study:
                    write_outcome(data, self.engine, study, "unsupported_cost", "Source cost model is not polynomial of degree <= 2.", 0.0)
                return
        except Exception:
            for study in (Study.Default,):
                write_outcome(data, self.engine, study, "conversion_error", traceback.format_exc(), perf_counter() - started)
            return
        for study in (Study.Default, Study.Quadratic, Study.Losses, Study.Security):
            filename: Path = data.directory / f"{self.engine.value}_{study.value}.json"
            if (self.selected_study in ("all", study.value)) and (self.rerun or not filename.exists()):
                started = perf_counter()
                if study == Study.Security and data.security_size > 500000:
                    write_outcome(data, self.engine, study, "resource_limit", "Native N-1 expansion exceeds 500000 estimated state-equation entries.", 0.0)
                else:
                    # A heartbeat records the active study if this process reaches its wall limit.
                    (data.directory / f"{self.engine.value}_active.txt").write_text(study.value, encoding="utf-8")
                    try:
                        if self.engine == Engine.VeraGrid and grid is not None:
                            status, message, arrays = solve_veragrid(data, grid, study)
                        elif network is not None:
                            status, message, arrays = solve_pypsa(data, network, study)
                        else:
                            status, message, arrays = "conversion_error", "Native model unavailable", None
                        write_outcome(data, self.engine, study, status, message, perf_counter() - started, arrays)
                    except Exception:
                        write_outcome(data, self.engine, study, "error", traceback.format_exc(), perf_counter() - started)
                    print(f"{self.engine.value} {data.directory.name} {study.value}: checkpointed", flush=True)
            else:
                pass


class PersistentWorker(multiprocessing.Process):
    """Reuse imported engines between cases while retaining process isolation."""

    __slots__ = ("jobs", "events", "study", "rerun")

    def __init__(self, jobs: Queue, events: Queue, study: str, rerun: bool) -> None:
        """Initialize a queue consumer.

        :param jobs: Pending engine/case pairs.
        :param events: Start/finish notifications for the parent wall timer.
        :param study: Study selection.
        :param rerun: Whether to replace prior checkpoints.
        :return: None.
        """
        super().__init__()
        self.jobs: Queue = jobs
        self.events: Queue = events
        self.study: str = study
        self.rerun: bool = rerun

    def run(self) -> None:
        """Process independent cases without paying import overhead for each one.

        :return: None.
        """
        job: tuple[str, str] | None = self.jobs.get()
        while job is not None:
            directory: Path = Path(job[0])
            engine: Engine = Engine(job[1])
            self.events.put((os.getpid(), "started", job[0], job[1]))
            CaseWorker(directory, engine, self.study, self.rerun).run()
            gc.collect()
            self.events.put((os.getpid(), "finished", job[0], job[1]))
            job = self.jobs.get()


class WorkerState:
    """Parent-side state for one isolated engine process."""

    __slots__ = ("process", "directory", "engine", "started")

    def __init__(self, process: PersistentWorker) -> None:
        """Initialize the worker's current-case timer.

        :param process: Persistent child process.
        :return: None.
        """
        self.process: PersistentWorker = process
        self.directory: Path | None = None
        self.engine: Engine | None = None
        self.started: float = perf_counter()


def record_interruption(directory: Path, engine: Engine, study_selection: str, status: str, elapsed: float) -> None:
    """Record unfinished studies after a child timeout or native crash.

    :param directory: Case folder.
    :param engine: Interrupted engine.
    :param study_selection: Requested study selection.
    :param status: Timeout or process error.
    :param elapsed: Case wall duration.
    :return: None.
    """
    data: CaseData = CaseData(directory)
    for study in Study:
        checkpoint: Path = directory / f"{engine.value}_{study.value}.json"
        if study_selection in ("all", study.value) and not checkpoint.exists():
            if study == Study.Security and data.security_size > 500000:
                write_outcome(data, engine, study, "resource_limit", "Native N-1 expansion exceeds 500000 estimated entries.", 0.0)
            else:
                write_outcome(data, engine, study, status, "Native case execution was interrupted; no unfinished solution is accepted.", elapsed)
        else:
            pass


def run_queue(pending: list[tuple[Path, Engine]], workers: int, wall_seconds: float, study: str, rerun: bool) -> None:
    """Schedule native cases with reusable isolated workers and per-case wall limits.

    :param pending: Engine/case pairs.
    :param workers: Concurrent processes.
    :param wall_seconds: Maximum external wall duration per engine/case.
    :param study: Selected study.
    :param rerun: Replace existing outcomes.
    :return: None.
    """
    jobs: Queue = multiprocessing.Queue()
    events: Queue = multiprocessing.Queue()
    states: list[WorkerState] = list()
    for directory, engine in pending:
        jobs.put((str(directory), engine.value))
    for index in range(min(workers, len(pending))):
        process: PersistentWorker = PersistentWorker(jobs, events, study, rerun)
        process.start()
        states.append(WorkerState(process))
    completed: int = 0
    while completed < len(pending):
        drained: bool = False
        while not drained:
            try:
                event: tuple[int, str, str, str] = events.get_nowait()
            except queue.Empty:
                drained = True
            else:
                for state in states:
                    if state.process.pid == event[0]:
                        if event[1] == "started":
                            state.directory = Path(event[2])
                            state.engine = Engine(event[3])
                            state.started = perf_counter()
                            print(f"Started {event[3]} {state.directory.name}", flush=True)
                        else:
                            state.directory = None
                            state.engine = None
                            completed += 1
                            print(f"Completed engine/case jobs: {completed}/{len(pending)}", flush=True)
                    else:
                        pass
        for state in states:
            expired: bool = state.directory is not None and perf_counter() - state.started > wall_seconds
            if expired or not state.process.is_alive():
                state.process.terminate() if state.process.is_alive() else None
                state.process.join()
                if state.directory is not None and state.engine is not None:
                    record_interruption(state.directory, state.engine, study, "timeout" if expired else "process_error", perf_counter() - state.started)
                    completed += 1
                    state.directory = None
                    state.engine = None
                else:
                    raise RuntimeError("Native worker failed before it could start a case")
                replacement: PersistentWorker = PersistentWorker(jobs, events, study, rerun)
                replacement.start()
                state.process = replacement
            else:
                pass
        sleep(0.2)
    for state in states:
        jobs.put(None)
    for state in states:
        state.process.join()


def summarize(root: Path) -> None:
    """Audit physical residuals and produce pairwise differences without forcing agreement.

    :param root: Suite output directory.
    :return: None.
    """
    rows: list[dict[str, object]] = list()
    comparisons: list[dict[str, object]] = list()
    for directory in sorted(root.iterdir()):
        if directory.is_dir() and (directory / "input.mat").exists():
            data: CaseData = CaseData(directory)
            for study in (Study.Default,):
                available: dict[Engine, dict[str, np.ndarray]] = dict()
                for engine in Engine:
                    metadata: dict[str, object] | None = None
                    arrays: dict[str, np.ndarray] | None = None
                    path: Path = directory / f"{engine.value}_{study.value}"
                    if engine == Engine.Matpower and path.with_suffix(".mat").exists():
                        native: dict = loadmat(path.with_suffix(".mat"), simplify_cells=True)["result"]
                        metadata = dict(status=str(native["status"]), message=str(native["message"]), seconds=float(native["seconds"]))
                        if native.get("success", False):
                            arrays = dict()
                            for key in ("pg", "pf", "pt", "angles", "shed", "losses"):
                                arrays[key] = np.atleast_1d(native[key]).astype(float)
                        else:
                            pass
                    elif path.with_suffix(".json").exists():
                        metadata = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
                        if str(metadata["status"]).startswith("optimal") and path.with_suffix(".npz").exists():
                            with np.load(path.with_suffix(".npz")) as stored:
                                arrays = dict(pg=stored["pg"], pf=stored["pf"], pt=stored["pt"],
                                    angles=stored["angles"], shed=stored["shed"], losses=stored["losses"])
                        else:
                            pass
                    else:
                        pass
                    if metadata is not None:
                        record: dict[str, object] = dict(case=directory.name, study=study.value, engine=engine.value,
                            buses=len(data.bus), generators=len(data.gen), branches=len(data.branch),
                            status=metadata["status"], seconds=metadata["seconds"], message=metadata["message"])
                        if arrays is not None:
                            available[engine] = arrays
                            record.update(audit_result(data, arrays, study))
                            record["generation_cost"] = record["total_cost"]
                            if engine == Engine.VeraGrid:
                                objectives: list[str] = re.findall(r'Objective function\s+([-+0-9.eE]+)', str(metadata["message"]))
                                record["total_cost"] = float(objectives[-1]) * data.base if len(objectives) > 0 else np.nan
                            else:
                                pass
                            bus_generation: np.ndarray = np.bincount(data.gen[:, 0].astype(int) - 1, weights=arrays["pg"], minlength=len(data.bus))
                            generator_cost: np.ndarray = data.coefficients[:, 1] * arrays["pg"] + data.coefficients[:, 2]
                            pd.DataFrame(dict(bus=data.bus[:, 0].astype(int), generation_mw=bus_generation,
                                load_mw=data.bus[:, 2], served_load_mw=data.bus[:, 2] - arrays["shed"],
                                shedding_mw=arrays["shed"], generation_cost=np.bincount(data.gen[:, 0].astype(int) - 1, weights=generator_cost, minlength=len(data.bus)))).to_csv(
                                    directory / f"{engine.value}_1a_buses.csv", index=False)
                            ratings: np.ndarray = np.where(data.branch[:, 5] > 0, data.branch[:, 5], np.inf)
                            pd.DataFrame(dict(branch=np.arange(len(data.branch)), from_bus=data.branch[:, 0].astype(int),
                                to_bus=data.branch[:, 1].astype(int), loading_percent=100 * np.maximum(np.abs(arrays["pf"]), np.abs(arrays["pt"])) / ratings,
                                angle_difference_degrees=np.rad2deg(arrays["angles"][data.branch[:, 0].astype(int) - 1] - arrays["angles"][data.branch[:, 1].astype(int) - 1]))).to_csv(
                                    directory / f"{engine.value}_1a_branches.csv", index=False)
                        else:
                            pass
                        rows.append(record)
                    else:
                        rows.append(dict(case=directory.name, study=study.value, engine=engine.value, status="pending"))
                for first_engine, second_engine in ((Engine.Matpower, Engine.PyPSA), (Engine.Matpower, Engine.VeraGrid), (Engine.PyPSA, Engine.VeraGrid)):
                    first: dict[str, np.ndarray] | None = available.get(first_engine, None)
                    second: dict[str, np.ndarray] | None = available.get(second_engine, None)
                    if first is not None and second is not None:
                        first_audit: dict[str, float] = audit_result(data, first, study)
                        second_audit: dict[str, float] = audit_result(data, second, study)
                        angular_first: np.ndarray = first["angles"][data.branch[:, 0].astype(int) - 1] - first["angles"][data.branch[:, 1].astype(int) - 1]
                        angular_second: np.ndarray = second["angles"][data.branch[:, 0].astype(int) - 1] - second["angles"][data.branch[:, 1].astype(int) - 1]
                        relative_cost: float = abs(first_audit["total_cost"] - second_audit["total_cost"]) / max(abs(first_audit["total_cost"]), 1.0)
                        ratings: np.ndarray = np.where(data.branch[:, 5] > 0, data.branch[:, 5], np.inf)
                        first_loading: np.ndarray = 100 * np.maximum(np.abs(first["pf"]), np.abs(first["pt"])) / ratings
                        second_loading: np.ndarray = 100 * np.maximum(np.abs(second["pf"]), np.abs(second["pt"])) / ratings
                        comparisons.append(dict(case=directory.name, study=study.value, first=first_engine.value, second=second_engine.value,
                            relative_cost_gap=relative_cost, generator_max_difference_mw=float(np.max(np.abs(first["pg"] - second["pg"]))),
                            branch_flow_max_difference_mw=float(np.max(np.abs(first["pf"] - second["pf"]))),
                            branch_loading_max_difference_pp=float(np.max(np.abs(first_loading - second_loading))),
                            branch_angle_max_difference_degrees=float(np.rad2deg(np.max(np.abs(angular_first - angular_second)))),
                            shedding_difference_mw=float(np.sum(second["shed"]) - np.sum(first["shed"])),
                            cost_flag=relative_cost > 1e-5, comparable=study not in (Study.Losses, Study.Security)))
                    else:
                        pass
        else:
            pass
    pd.DataFrame(rows).to_csv(root / "summary_1a.csv", index=False)
    pd.DataFrame(comparisons).to_csv(root / "comparisons.csv", index=False)
    report_lines: list[str] = list()
    report_lines.append("# Snapshot economic dispatch: 1a\n")
    report_lines.append("Native DC formulations, with losses, quadratic costs and contingencies disabled. Failed solves have no accepted numeric results.\n")
    report_lines.append("Detailed branch loading and angle differences are in each engine's `*_1a_branches.csv`; generation, demand, served demand and generation cost per bus are in `*_1a_buses.csv`.\n")
    report_lines.append("Generation cost uses source linear/constant coefficients. VeraGrid total cost is its logged objective including native penalties, converted from the per-unit objective by baseMVA. Other tools have hard constraints and no added shedding. Equal-cost alternatives and native constraint differences must be considered before calling a difference a solver error.\n")
    report_lines.append("| Case | Tool | Status | Generation cost | Total cost | Maximum loading (%) |\n|---|---|---|---:|---:|---:|")
    for record in rows:
        report_lines.append(f"| {record['case']} | {record['engine']} | {record['status']} | {record.get('generation_cost', 'N/A')} | {record.get('total_cost', 'N/A')} | {record.get('loading_max_percent', 'N/A')} |")
    (root / "REPORT_1a.md").write_text("\n\n".join(report_lines), encoding="utf-8")


def audit_result(data: CaseData, arrays: dict[str, np.ndarray], study: Study) -> dict[str, float]:
    """Check physical source equations and evaluate the same original cost function.

    :param data: Source matrices.
    :param arrays: Native result arrays in canonical ordering.
    :param study: Determines whether quadratic coefficients are active.
    :return: Physical metrics; source-constraint violations remain visible.
    """
    count: int = len(data.bus)
    first: np.ndarray = data.branch[:, 0].astype(int) - 1
    second: np.ndarray = data.branch[:, 1].astype(int) - 1
    injection: np.ndarray = np.bincount(data.gen[:, 0].astype(int) - 1, weights=arrays["pg"], minlength=count)
    mismatch: np.ndarray = injection + arrays["shed"] - data.bus[:, 2] - data.bus[:, 4]
    mismatch -= np.bincount(first, weights=arrays["pf"], minlength=count)
    mismatch -= np.bincount(second, weights=arrays["pt"], minlength=count)
    angle: np.ndarray = arrays["angles"][first] - arrays["angles"][second]
    tap: np.ndarray = np.where(data.branch[:, 8] == 0, 1.0, data.branch[:, 8])
    valid: np.ndarray = data.branch[:, 3] != 0
    expected: np.ndarray = data.base * (angle[valid] - np.deg2rad(data.branch[valid, 9])) / (data.branch[valid, 3] * tap[valid])
    center: np.ndarray = 0.5 * (arrays["pf"] - arrays["pt"])
    monitored: np.ndarray = data.branch[:, 5] > 0
    loading: np.ndarray = np.zeros(len(data.branch), dtype=float)
    loading[monitored] = 100 * np.maximum(np.abs(arrays["pf"][monitored]), np.abs(arrays["pt"][monitored])) / data.branch[monitored, 5]
    angular_violation: np.ndarray = np.maximum(np.rad2deg(angle) - data.branch[:, 12], data.branch[:, 11] - np.rad2deg(angle))
    quadratic: np.ndarray = data.coefficients[:, 0] if study == Study.Quadratic else np.zeros(len(data.gen))
    cost: float = float(np.sum(quadratic * arrays["pg"] ** 2 + data.coefficients[:, 1] * arrays["pg"] + data.coefficients[:, 2]))
    bounds: float = max(float(np.max(arrays["pg"] - data.gen[:, 8])), float(np.max(data.gen[:, 9] - arrays["pg"])), 0.0)
    return dict(total_cost=cost, generation_mw=float(np.sum(arrays["pg"])), shedding_mw=float(np.sum(arrays["shed"])),
        losses_mw=float(np.sum(arrays["losses"])), nodal_balance_max_mw=float(np.max(np.abs(mismatch))),
        dc_branch_equation_max_mw=float(np.max(np.abs(center[valid] - expected))),
        generation_bound_max_mw=bounds, loading_max_percent=float(np.max(loading)),
        overloaded_branches=float(np.sum(loading > 100.0001)),
        branch_angle_limit_max_degrees=max(float(np.max(angular_violation)), 0.0))


def main() -> None:
    """Prepare contingencies, run isolated native cases, and summarize checkpoints.

    :return: None.
    """
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=("prepare", "solve", "summarize"), default="solve")
    parser.add_argument("--case", default="all")
    parser.add_argument("--study", choices=("all", "1a", "1b", "1c", "1d"), default="all")
    parser.add_argument("--engine", choices=("all", "veragrid", "pypsa"), default="all")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--wall-seconds", type=float, default=600.0)
    parser.add_argument("--rerun", action="store_true")
    parser.add_argument("--retry-timeouts", action="store_true")
    arguments: argparse.Namespace = parser.parse_args()
    root: Path = Path(__file__).resolve().parent / "pglib_results"
    directories: list[Path] = list()
    for directory in root.iterdir():
        if directory.is_dir() and (directory / "input.mat").exists() and arguments.case in ("all", directory.name):
            directories.append(directory)
        else:
            pass
    # Numeric input sizes give a deterministic small-to-large execution order.
    sizes: np.ndarray = np.array([(directory / "input.mat").stat().st_size for directory in directories])
    directories = [directories[int(index)] for index in np.argsort(sizes)]
    if arguments.phase == "prepare":
        for directory in directories:
            prepare_contingencies(CaseData(directory))
        print(f"Prepared {len(directories)} canonical cases", flush=True)
    elif arguments.phase == "summarize":
        summarize(root)
    else:
        pending: list[tuple[Path, Engine]] = list()
        for directory in directories:
            for engine in (Engine.VeraGrid, Engine.PyPSA):
                if arguments.engine in ("all", engine.value):
                    missing: bool = False
                    for study in Study:
                        if arguments.study in ("all", study.value) and not (directory / f"{engine.value}_{study.value}.json").exists():
                            missing = True
                        else:
                            pass
                    retry: bool = False
                    if arguments.retry_timeouts:
                        for study in Study:
                            checkpoint: Path = directory / f"{engine.value}_{study.value}.json"
                            if arguments.study in ("all", study.value) and checkpoint.exists():
                                outcome: dict = json.loads(checkpoint.read_text(encoding="utf-8"))
                                retry = retry or outcome["status"] == "timeout"
                            else:
                                pass
                    else:
                        pass
                    if missing or arguments.rerun or retry:
                        pending.append((directory, engine))
                    else:
                        pass
                else:
                    pass
        run_queue(pending, arguments.workers, arguments.wall_seconds, arguments.study, arguments.rerun or arguments.retry_timeouts)
        summarize(root)


if __name__ == "__main__":
    main()
else:
    pass
