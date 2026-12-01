"""Run and audit native snapshot OPF options on canonical uploaded MATPOWER cases."""

import argparse
import copy
import ctypes
import gc
import json
import logging
import multiprocessing
import os
import re
import queue
import sys
import threading
import traceback
import zipfile
from enum import Enum
from pathlib import Path
from multiprocessing.queues import Queue
from time import perf_counter, sleep
from uuid import NAMESPACE_URL, uuid5

# Select the checkout rather than the separately installed engine release.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

import networkx as nx
import numpy as np
import pandas as pd
import pypsa
from scipy.io import loadmat, savemat
import VeraGridEngine.api as vg
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Devices.Parents.editable_device import EditableDevice, GCProp
from VeraGridEngine.enumerations import ContingencyOperationTypes, SubObjectType
from VeraGridEngine.IO.veragrid.pack_unpack import get_objects_dictionary, gather_model_as_jsons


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


class StaticRecordKind(Enum):
    """Native static device sections used by the snapshot benchmark."""

    Bus = "bus"
    Load = "load"
    Shunt = "shunt"
    Generator = "generator"
    Line = "line"
    Transformer = "transformer2w"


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


def add_matpower_regions(grid: MultiCircuit, bus_data: np.ndarray,
                        case_name: str) -> tuple[dict[int, vg.Area], dict[int, vg.Zone]]:
    """Create source area/zone labels without inventing a hierarchy across areas.

    :param grid: Destination circuit.
    :param bus_data: MATPOWER bus rows in canonical order.
    :param case_name: Stable case identity for serialized group identifiers.
    :return: Source-number lookups for areas and zones.
    """
    areas: dict[int, vg.Area] = dict()
    zones: dict[int, vg.Zone] = dict()
    # Source numbers remain available as codes even when every bus belongs to group 1.
    for number in np.unique(bus_data[:, 6].astype(int)):
        area_id: str = uuid5(NAMESPACE_URL, f"pglib:{case_name}:area:{number}").hex
        area: vg.Area = vg.Area(name=f"Area {number}", code=str(number), idtag=area_id)
        area.color = f"#{area_id[:6]}"
        grid.add_area(area)
        areas[int(number)] = area
    for number in np.unique(bus_data[:, 10].astype(int)):
        zone_id: str = uuid5(NAMESPACE_URL, f"pglib:{case_name}:zone:{number}").hex
        parents: np.ndarray = np.unique(bus_data[bus_data[:, 10] == number, 6].astype(int))
        parent: vg.Area | None = areas[int(parents[0])] if len(parents) == 1 else None
        zone: vg.Zone = vg.Zone(name=f"Zone {number}", code=str(number), idtag=zone_id, area=parent)
        zone.color = f"#{zone_id[:6]}"
        grid.add_zone(zone)
        zones[int(number)] = zone
    return areas, zones


def static_record(data: CaseData, kind: StaticRecordKind, index: int,
                  prototype: dict[str, object]) -> dict[str, object]:
    """Populate one native static record without retaining a circuit object graph.

    :param data: Canonical snapshot inputs.
    :param kind: Native device section.
    :param index: Canonical row index.
    :param prototype: Native serialized defaults with generated symbolic fields omitted.
    :return: Independent native record with consistent snapshot/profile defaults.
    """
    record: dict[str, object] = copy.deepcopy(prototype)
    prefix: str = "gen" if kind == StaticRecordKind.Generator else kind.value
    if kind in (StaticRecordKind.Line, StaticRecordKind.Transformer):
        prefix = "branch"
    else:
        pass
    changes: dict[str, object] = dict(idtag=uuid5(NAMESPACE_URL, f"pglib:{data.directory.name}:{prefix}:{index}").hex,
                                      name=f"{prefix}_{index}", code="")
    if kind == StaticRecordKind.Bus:
        row: np.ndarray = data.bus[index]
        changes.update(dict(code=str(int(row[0])), Vnom=float(row[9]) if row[9] > 0 else 1.0,
            area=uuid5(NAMESPACE_URL, f"pglib:{data.directory.name}:area:{int(row[6])}").hex,
            zone=uuid5(NAMESPACE_URL, f"pglib:{data.directory.name}:zone:{int(row[10])}").hex,
            is_slack=bool(row[1] == 3), Vm0=float(row[7]), Va0=float(np.deg2rad(row[8])),
            Vmin=float(row[12]), Vmax=float(row[11])))
    elif kind in (StaticRecordKind.Load, StaticRecordKind.Shunt):
        row = data.bus[index]
        changes["bus"] = uuid5(NAMESPACE_URL, f"pglib:{data.directory.name}:bus:{index}").hex
        if kind == StaticRecordKind.Load:
            changes.update(dict(P=float(row[2]), Q=float(row[3]), Cost=10000.0))
        else:
            changes.update(dict(G=float(row[4]), B=float(row[5])))
    elif kind == StaticRecordKind.Generator:
        row = data.gen[index]
        bus_index: int = int(row[0]) - 1
        changes.update(dict(bus=uuid5(NAMESPACE_URL, f"pglib:{data.directory.name}:bus:{bus_index}").hex,
            P=float(row[1]), Pmin=float(row[9]), Pmax=float(row[8]), Qmin=float(row[4]),
            Qmax=float(row[3]), Vset=float(row[5]), active=bool(row[7]),
            Cost=float(data.coefficients[index, 1]), Cost0=float(data.coefficients[index, 2]),
            Cost2=float(data.coefficients[index, 0])))
    else:
        row = data.branch[index]
        first: int = int(row[0]) - 1
        second: int = int(row[1]) - 1
        changes.update(dict(bus_from=uuid5(NAMESPACE_URL, f"pglib:{data.directory.name}:bus:{first}").hex,
            bus_to=uuid5(NAMESPACE_URL, f"pglib:{data.directory.name}:bus:{second}").hex,
            R=float(row[2]), X=float(row[3]), B=float(row[4]), active=bool(row[10]),
            rate=float(row[5]) if row[5] > 0 else 1e9, Cost=100000.0, monitor_loading=bool(row[5] > 0)))
        if kind == StaticRecordKind.Transformer:
            first_voltage: float = float(data.bus[first, 9]) if data.bus[first, 9] > 0 else 1.0
            second_voltage: float = float(data.bus[second, 9]) if data.bus[second, 9] > 0 else 1.0
            changes.update(dict(tap_module=float(row[8]) if row[8] != 0 else 1.0,
                tap_phase=float(np.deg2rad(row[9])), HV=max(first_voltage, second_voltage),
                LV=min(first_voltage, second_voltage)))
        else:
            pass
    # Empty snapshot profiles must carry the same defaults as their scalar values.
    for key, value in changes.items():
        record[key] = value
        profile: object = record.get(f"{key}_prof", None)
        if isinstance(profile, dict):
            profile["default"] = value
        else:
            pass
    return record


def make_streamed_veragrid(data: CaseData, template_path: Path, output_path: Path) -> None:
    """Stream the native static snapshot format using bounded record memory.

    Generated RMS/EMT graphs are not source MATPOWER data and are left to native
    defaults on load. Electrical parameters, costs and snapshot profiles are retained.

    :param data: Canonical snapshot inputs.
    :param template_path: Small native archive made by the regular model builder.
    :param output_path: Destination archive, atomically replaced after completion.
    :return: None.
    """
    prototypes: dict = get_objects_dictionary()
    temporary: Path = output_path.with_suffix(".veragrid.tmp")
    voltage: np.ndarray = np.where(data.bus[:, 9] > 0, data.bus[:, 9], 1.0)
    first: np.ndarray = data.branch[:, 0].astype(int) - 1
    second: np.ndarray = data.branch[:, 1].astype(int) - 1
    taps: np.ndarray = np.where(data.branch[:, 8] != 0, data.branch[:, 8], 1.0)
    transformers: np.ndarray = (taps != 1.0) | (data.branch[:, 9] != 0) | (voltage[first] != voltage[second])
    record_members: set[str] = set(f"model_data/{kind.value}.model" for kind in StaticRecordKind)
    record_members.update(("model_data/area.model", "model_data/zone.model"))
    region_grid: MultiCircuit = MultiCircuit()
    add_matpower_regions(region_grid, data.bus, data.directory.name)
    region_data: dict = gather_model_as_jsons(region_grid)["model_data"]
    with zipfile.ZipFile(template_path) as source:
        with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as destination:
            # Keep native section names, circuit metadata and empty symbolic schemas.
            for member in source.namelist():
                if member.startswith("model_data/"):
                    if member == "model_data/circuit.model":
                        metadata: dict = json.loads(source.read(member))
                        metadata["name"] = data.directory.name
                        metadata["Sbase"] = data.base
                        metadata["idtag"] = uuid5(NAMESPACE_URL, f"pglib:{data.directory.name}:circuit").hex
                        destination.writestr(member, json.dumps(metadata))
                    elif member in ("model_data/time.model", "model_data/scenario.model"):
                        destination.writestr(member, source.read(member))
                    elif member in record_members:
                        pass
                    else:
                        destination.writestr(member, "[]")
                elif member.startswith("symbolic_data/"):
                    symbolic: object = json.loads(source.read(member))
                    destination.writestr(member, "{}" if isinstance(symbolic, dict) else "[]")
                else:
                    destination.writestr(member, source.read(member))
            # Use the native serializer for group defaults and reserve profiles.
            destination.writestr("model_data/area.model", json.dumps(region_data["area"]))
            destination.writestr("model_data/zone.model", json.dumps(region_data["zone"]))
            for kind in StaticRecordKind:
                member = f"model_data/{kind.value}.model"
                examples: list[dict[str, object]] = json.loads(source.read(member))
                prototype: dict[str, object] = examples[0]
                native_template: EditableDevice | None = prototypes.get(kind.value, None)
                assert isinstance(native_template, EditableDevice)
                # Source cases have no RMS/EMT data; avoid duplicating generated graphs.
                for key in tuple(prototype):
                    prop: GCProp | None = native_template.registered_properties.get(key, None)
                    if prop is not None and prop.tpe in (SubObjectType.DaeBlockType, SubObjectType.VarType, SubObjectType.ConstType):
                        prototype.pop(key)
                    else:
                        pass
                if kind == StaticRecordKind.Bus:
                    indices: np.ndarray = np.arange(len(data.bus))
                elif kind == StaticRecordKind.Load:
                    indices = np.flatnonzero((data.bus[:, 2] != 0) | (data.bus[:, 3] != 0))
                elif kind == StaticRecordKind.Shunt:
                    indices = np.flatnonzero((data.bus[:, 4] != 0) | (data.bus[:, 5] != 0))
                elif kind == StaticRecordKind.Generator:
                    indices = np.arange(len(data.gen))
                elif kind == StaticRecordKind.Transformer:
                    indices = np.flatnonzero(transformers)
                else:
                    indices = np.flatnonzero(~transformers)
                with destination.open(member, "w", force_zip64=True) as stream:
                    stream.write(b"[")
                    for position, index in enumerate(indices):
                        if position > 0:
                            stream.write(b",")
                        else:
                            pass
                        record: dict[str, object] = static_record(data, kind, int(index), prototype)
                        stream.write(json.dumps(record, separators=(",", ":")).encode("utf-8"))
                    stream.write(b"]")
                print(f"Streamed {data.directory.name}: {kind.value} {len(indices)}", flush=True)
    temporary.replace(output_path)


def prepare_stream_template() -> Path:
    """Ensure a small native archive supplies the current snapshot schema.

    :return: Native template containing buses, loads, shunts and both branch types.
    """
    root: Path = Path(__file__).resolve().parent
    template_path: Path = root / "cases" / "VeraGrid" / "pglib_opf_case89_pegase__api.veragrid"
    if template_path.exists():
        pass
    else:
        # Bootstrap through the standard serializer before streaming a large case.
        data: CaseData = CaseData(root / "pglib_results" / "pglib_opf_case89_pegase__api")
        grid: MultiCircuit = make_veragrid(data)
        assert all(load.Cost == 10000.0 for load in grid.loads)
        assert all(branch.Cost == 100000.0 for branch in grid.get_branches())
        del grid
        gc.collect()
    return template_path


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


def make_veragrid(data: CaseData, save_model: bool = True) -> MultiCircuit:
    """Build a native grid preserving source coefficients, taps, and branch identity.

    :param data: Canonical input.
    :param save_model: Persist the model only during explicit preparation.
    :return: Native grid.
    """
    grid: MultiCircuit = MultiCircuit(name=data.directory.name)
    grid.Sbase = data.base
    areas: dict[int, vg.Area]
    zones: dict[int, vg.Zone]
    areas, zones = add_matpower_regions(grid, data.bus, data.directory.name)
    for index, row in enumerate(data.bus):
        bus: vg.Bus = vg.Bus(name=f"bus_{index}", code=str(int(row[0])), Vnom=float(row[9]) if row[9] > 0 else 1.0,
                            is_slack=bool(row[1] == 3), Vm0=float(row[7]), Va0=float(np.deg2rad(row[8])),
                            vmin=float(row[12]), vmax=float(row[11]),
                            area=areas[int(row[6])], zone=zones[int(row[10])])
        grid.add_bus(bus)
        if row[2] != 0.0 or row[3] != 0.0:
            grid.add_load(bus=bus, api_obj=vg.Load(name=f"load_{index}", P=float(row[2]), Q=float(row[3]), Cost=10000.0))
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
                rate=rate, cost=100000.0, monitor_loading=bool(row[5] > 0), tap_module=tap,
                tap_phase=float(np.deg2rad(row[9])), active=bool(row[10]))
            grid.add_transformer2w(transformer)
        else:
            line: vg.Line = vg.Line(name=f"branch_{index}", bus_from=first, bus_to=second,
                r=float(row[2]), x=float(row[3]), b=float(row[4]), rate=rate,
                cost=100000.0, monitor_loading=bool(row[5] > 0), active=bool(row[10]))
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
    if save_model:
        model_folder: Path = Path(__file__).resolve().parent / "cases" / "VeraGrid"
        model_folder.mkdir(parents=True, exist_ok=True)
        vg.save_file(grid, str(model_folder / f"{data.directory.name}.veragrid"))
    else:
        # Solving must not overwrite the already prepared native file.
        pass
    return grid


def make_pypsa(data: CaseData, save_model: bool = True) -> pypsa.Network:
    """Build native PyPSA components with explicit cost/status handling.

    :param data: Canonical input.
    :param save_model: Persist the model only during explicit preparation.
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
    # Batch component creation avoids repeated DataFrame growth on large grids.
    first: np.ndarray = data.branch[:, 0].astype(int) - 1
    second: np.ndarray = data.branch[:, 1].astype(int) - 1
    rates: np.ndarray = np.where(data.branch[:, 5] > 0, data.branch[:, 5], 1e9)
    taps: np.ndarray = np.where(data.branch[:, 8] != 0, data.branch[:, 8], 1.0)
    transformers: np.ndarray = (taps != 1.0) | (data.branch[:, 9] != 0) | (voltage[first] != voltage[second])
    for component in ("Line", "Transformer"):
        selected: np.ndarray = np.flatnonzero(transformers if component == "Transformer" else ~transformers)
        names: list[str] = [f"branch_{index}" for index in selected]
        if len(selected) > 0:
            if component == "Transformer":
                network.add(component, names, bus0=buses[first[selected]], bus1=buses[second[selected]],
                    r=data.branch[selected, 2] * rates[selected] / data.base,
                    x=data.branch[selected, 3] * rates[selected] / data.base,
                    b=data.branch[selected, 4] * data.base / rates[selected], s_nom=rates[selected],
                    tap_ratio=taps[selected], phase_shift=data.branch[selected, 9], model="pi")
            else:
                network.add(component, names, bus0=buses[first[selected]], bus1=buses[second[selected]],
                    r=data.branch[selected, 2] * voltage[first[selected]] ** 2 / data.base,
                    x=data.branch[selected, 3] * voltage[first[selected]] ** 2 / data.base,
                    b=data.branch[selected, 4] * data.base / voltage[first[selected]] ** 2, s_nom=rates[selected])
        else:
            pass
    if save_model:
        model_folder: Path = Path(__file__).resolve().parent / "cases" / "PyPSA"
        model_folder.mkdir(parents=True, exist_ok=True)
        network.export_to_netcdf(model_folder / f"{data.directory.name}.nc")
    else:
        pass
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
    temporary_metadata: Path = prefix.with_name(f"{prefix.name}.{os.getpid()}.{threading.get_ident()}.json.tmp")
    temporary_metadata.write_text(json.dumps(dict(status=status, message=message, seconds=elapsed), indent=2), encoding="utf-8")
    temporary_metadata.replace(prefix.with_suffix(".json"))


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
                    grid = make_veragrid(data, save_model=False)
                else:
                    network = make_pypsa(data, save_model=False)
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


class WindowsMemoryStatus(ctypes.Structure):
    """Native memory-status record used to reserve system commit headroom."""

    __slots__ = tuple()
    _fields_ = list((
        ("length", ctypes.c_uint32), ("load", ctypes.c_uint32),
        ("total_physical", ctypes.c_uint64), ("available_physical", ctypes.c_uint64),
        ("total_commit", ctypes.c_uint64), ("available_commit", ctypes.c_uint64),
        ("total_virtual", ctypes.c_uint64), ("available_virtual", ctypes.c_uint64),
        ("available_extended", ctypes.c_uint64)))


def system_commit_available() -> int:
    """Read available Windows commit without adding a monitoring dependency.

    :return: Available committed-memory budget, or an unbounded fallback elsewhere.
    """
    if os.name == "nt":
        status: WindowsMemoryStatus = WindowsMemoryStatus()
        status.length = ctypes.sizeof(status)
        success: int = ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
        if success:
            return int(status.available_commit)
        else:
            return 2 ** 63 - 1
    else:
        return 2 ** 63 - 1


class DirectWatchdog(threading.Thread):
    """Checkpoint and exit an oversized direct job without a second engine process."""

    __slots__ = ("directory", "engine", "study", "wall_seconds", "started", "stopping")

    def __init__(self, directory: Path, engine: Engine, study: str, wall_seconds: float) -> None:
        """Track one active job's wall time and system memory headroom.

        :param directory: Canonical case and checkpoint directory.
        :param engine: Active native engine.
        :param study: Selected study.
        :param wall_seconds: Maximum case wall duration.
        """
        super().__init__(daemon=True)
        self.directory: Path = directory
        self.engine: Engine = engine
        self.study: str = study
        self.wall_seconds: float = wall_seconds
        self.started: float = perf_counter()
        self.stopping: threading.Event = threading.Event()

    def run(self) -> None:
        """Persist an interrupted outcome before the OS releases native allocations.

        :return: None.
        """
        while not self.stopping.wait(0.2):
            elapsed: float = perf_counter() - self.started
            expired: bool = elapsed > self.wall_seconds
            limited: bool = system_commit_available() < 512 * 1024 * 1024
            if expired or limited:
                status: str = "memory_limit" if limited else "timeout"
                record_interruption(self.directory, self.engine, self.study, status, elapsed)
                print(f"Stopped {self.engine.value} {self.directory.name}: {status}", flush=True)
                # The launcher resumes remaining cases in a fresh interpreter.
                os._exit(75)
            else:
                pass

    def finish(self) -> None:
        """Stop monitoring after the case has closed its checkpoint files.

        :return: None.
        """
        self.stopping.set()
        self.join()


def run_direct(pending: list[tuple[Path, Engine]], wall_seconds: float, study: str, rerun: bool) -> None:
    """Run native jobs without duplicating engine imports in a supervisor.

    :param pending: Remaining engine/case pairs.
    :param wall_seconds: Maximum duration per job.
    :param study: Selected study.
    :param rerun: Replace existing outcomes when explicitly requested.
    :return: None.
    """
    for index, (directory, engine) in enumerate(pending):
        print(f"Started {engine.value} {directory.name}", flush=True)
        watchdog: DirectWatchdog = DirectWatchdog(directory, engine, study, wall_seconds)
        watchdog.start()
        try:
            CaseWorker(directory, engine, study, rerun).run()
        finally:
            watchdog.finish()
        gc.collect()
        print(f"Completed remaining engine/case jobs: {index + 1}/{len(pending)}", flush=True)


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
            memory_limited: bool = state.directory is not None and system_commit_available() < 512 * 1024 * 1024
            if expired or memory_limited or not state.process.is_alive():
                state.process.terminate() if state.process.is_alive() else None
                state.process.join()
                if state.directory is not None and state.engine is not None:
                    interruption: str = "memory_limit" if memory_limited else ("timeout" if expired else "process_error")
                    record_interruption(state.directory, state.engine, study, interruption, perf_counter() - state.started)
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


def summarize(root: Path, exclude_sad: bool = False, matpower_trial: bool = False,
              max_buses: int = 0) -> None:
    """Audit physical residuals and produce pairwise differences without forcing agreement.

    :param root: Suite output directory.
    :param exclude_sad: Omit SAD cases from this report.
    :param matpower_trial: Compare against the step-control MATPOWER run.
    :param max_buses: Exclusive bus-count limit; zero includes all sizes.
    :return: None.
    """
    rows: list[dict[str, object]] = list()
    comparisons: list[dict[str, object]] = list()
    for directory in sorted(root.iterdir()):
        if (directory.is_dir() and (directory / "input.mat").exists()
                and not (exclude_sad and directory.name.endswith('__sad'))
                and (max_buses == 0 or json.loads((directory / "model_preparation.json").read_text(encoding="utf-8"))["buses"] < max_buses)
                and (not (directory / "model_preparation.json").exists()
                     or json.loads((directory / "model_preparation.json").read_text(encoding="utf-8"))["status"] == "prepared")):
            data: CaseData = CaseData(directory)
            for study in (Study.Default,):
                available: dict[Engine, dict[str, np.ndarray]] = dict()
                for engine in Engine:
                    metadata: dict[str, object] | None = None
                    arrays: dict[str, np.ndarray] | None = None
                    path: Path = directory / f"{engine.value}_{study.value}"
                    if engine == Engine.Matpower and matpower_trial:
                        path = directory / f"matpower_{study.value}_step_control_500"
                    else:
                        pass
                    if engine == Engine.Matpower and path.with_suffix(".mat").exists():
                        native: dict = loadmat(path.with_suffix(".mat"), simplify_cells=True)["result"]
                        metadata = dict(status=str(native["status"]), message=str(native["message"]), seconds=float(native["seconds"]))
                        metadata["iterations"] = native.get("iterations", np.nan)
                        metadata["termination_code"] = native.get("termination_code", np.nan)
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
                    # Native optimal status is insufficient when returned arrays are non-finite.
                    if arrays is not None and not all(np.all(np.isfinite(values)) for values in arrays.values()):
                        metadata["message"] = "Native solver reported optimal, but result arrays contain NaN or infinity; numeric comparisons excluded. " + str(metadata["message"])
                        metadata["status"] = "invalid_results"
                        arrays = None
                    else:
                        pass
                    if metadata is not None:
                        record: dict[str, object] = dict(case=directory.name, study=study.value, engine=engine.value,
                            buses=len(data.bus), generators=len(data.gen), branches=len(data.branch),
                            status=metadata["status"], seconds=metadata["seconds"], message=metadata["message"])
                        record["iterations"] = metadata.get("iterations", np.nan)
                        record["termination_code"] = metadata.get("termination_code", np.nan)
                        if arrays is not None:
                            available[engine] = arrays
                            record.update(audit_result(data, arrays, study))
                            record["generation_cost"] = record["total_cost"]
                            if engine == Engine.VeraGrid:
                                objectives: list[str] = re.findall(r'Objective function\s+([-+0-9.eE]+)', str(metadata["message"]))
                                record["raw_objective_times_base"] = float(objectives[-1]) * data.base if len(objectives) > 0 else np.nan
                                record["constant_cost_scaling_correction"] = (data.base - 1.0) * float(np.sum(data.coefficients[:, 2]))
                                record["total_cost"] = record["raw_objective_times_base"] - record["constant_cost_scaling_correction"]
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
                            # Remove stale detail exports from an older accepted run.
                            for detail_suffix in ("buses", "branches"):
                                stale_export: Path = directory / f"{engine.value}_1a_{detail_suffix}.csv"
                                if stale_export.exists():
                                    stale_export.unlink()
                                else:
                                    pass
                        rows.append(record)
                    else:
                        rows.append(dict(case=directory.name, study=study.value, engine=engine.value, status="pending"))
                write_component_comparisons(data, available)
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
                            cost_flag=relative_cost > 1e-5, comparable=False))
                    else:
                        pass
        else:
            pass
    # Trim native log padding without altering the recorded numerical results.
    for record in rows:
        record["message"] = "\n".join(line.rstrip() for line in str(record.get("message", "")).splitlines())
    pd.DataFrame(rows).to_csv(root / "summary_1a.csv", index=False)
    pd.DataFrame(comparisons).to_csv(root / "comparisons.csv", index=False)
    report_lines: list[str] = list()
    report_lines.append("# Snapshot economic dispatch: 1a\n")
    if max_buses > 0:
        report_lines.append(f"Only grids with fewer than {max_buses} buses are included. This report uses saved checkpoints.\n")
    else:
        pass
    if exclude_sad:
        report_lines.append("Scope: base and API AC cases only. SAD and AC/DC cases are excluded.\n")
    else:
        pass
    if matpower_trial:
        report_lines.append("MATPOWER uses MIPS with step-size control enabled and a 500-iteration limit. Original baseline checkpoints are preserved. Actual iterations and termination codes are recorded in summary_1a.csv.\n")
    else:
        pass
    report_lines.append("Constraint caveat: PyPSA and VeraGrid model adapters do not enforce the source branch ANGMIN/ANGMAX limits equivalently to MATPOWER. Differences are diagnostic, not proof of solver error. VeraGrid permits penalized load shedding and thermal violations.\n")
    report_lines.append("Native DC formulations, with losses, quadratic costs and contingencies disabled. Failed solves have no accepted numeric results.\n")
    report_lines.append("Detailed branch loading and angle differences are in each engine's `*_1a_branches.csv`; generation, demand, served demand and generation cost per bus are in `*_1a_buses.csv`.\n")
    report_lines.append("Generation cost uses source linear/constant coefficients. VeraGrid total cost includes native penalties and corrects the mixed-unit objective constant: baseMVA times logged objective minus (baseMVA minus 1) times sum(c0). Raw objective conversion and correction are retained in summary_1a.csv. Other tools have hard constraints and no added shedding. Equal-cost alternatives and native constraint differences must be considered before calling a difference a solver error.\n")
    append_checkpoint_overview(root, rows, comparisons, report_lines)
    append_three_tool_cost_comparison(root, rows, report_lines)
    write_comparison_report(root, False)
    write_comparison_report(root, True)
    report_lines.append("\n[Focused branch loading and angle-difference report](BRANCH_COMPARISON_1a.md).\n")
    report_lines.append("\n[Consolidated loading, generation, load, angle and generation-cost report](QUANTITY_COMPARISON_1a.md).\n")
    report_lines.append("| Case | Tool | Status | Generation cost | Total cost | Maximum loading (%) |\n|---|---|---|---:|---:|---:|")
    for record in rows:
        report_lines.append(f"| {record['case']} | {record['engine']} | {record['status']} | {record.get('generation_cost', 'N/A')} | {record.get('total_cost', 'N/A')} | {record.get('loading_max_percent', 'N/A')} |")
    (root / "REPORT_1a.md").write_text("\n".join(report_lines), encoding="utf-8")


def write_component_comparisons(data: CaseData, available: dict[Engine, dict[str, np.ndarray]]) -> None:
    """Export aligned generator, load and branch values for all three tools.

    :param data: Canonical input and component ordering.
    :param available: Accepted finite output arrays for the selected solver runs.
    :return: None.
    """
    # MATPOWER stores demand per bus; each nonzero P/Q bus becomes one model load.
    load_indices: np.ndarray = np.flatnonzero((data.bus[:, 2] != 0) | (data.bus[:, 3] != 0))
    generators: pd.DataFrame = pd.DataFrame(dict(generator=[f"gen_{index}" for index in range(len(data.gen))],
        canonical_generator_row=np.arange(len(data.gen)) + 1, bus=data.gen[:, 0].astype(int),
        pmin_mw=data.gen[:, 9], pmax_mw=data.gen[:, 8], marginal_cost=data.coefficients[:, 1]))
    buses: pd.DataFrame = pd.DataFrame(dict(bus=data.bus[:, 0].astype(int)))
    loads: pd.DataFrame = pd.DataFrame(dict(load=[f"load_{index}" for index in load_indices],
        bus=data.bus[load_indices, 0].astype(int), requested_p_mw=data.bus[load_indices, 2],
        source_q_mvar=data.bus[load_indices, 3], source_bus_shunt_gs_mw=data.bus[load_indices, 4]))
    branches: pd.DataFrame = pd.DataFrame(dict(branch=[f"branch_{index}" for index in range(len(data.branch))],
        canonical_branch_row=np.arange(len(data.branch)) + 1, from_bus=data.branch[:, 0].astype(int),
        to_bus=data.branch[:, 1].astype(int), rate_a_mw=data.branch[:, 5],
        angle_min_degrees=data.branch[:, 11], angle_max_degrees=data.branch[:, 12]))
    first: np.ndarray = data.branch[:, 0].astype(int) - 1
    second: np.ndarray = data.branch[:, 1].astype(int) - 1
    # An unrated branch has no defined percentage; do not report a false zero loading.
    ratings: np.ndarray = np.where(data.branch[:, 5] > 0, data.branch[:, 5], np.nan)
    for engine in (Engine.Matpower, Engine.VeraGrid, Engine.PyPSA):
        arrays: dict[str, np.ndarray] | None = available.get(engine, None)
        if arrays is not None:
            generators[f"{engine.value}_generation_mw"] = arrays["pg"]
            # Aggregate canonical generator rows before comparing network injections.
            buses[f"{engine.value}_generation_mw"] = np.bincount(data.gen[:, 0].astype(int) - 1, weights=arrays["pg"], minlength=len(data.bus))
            generators[f"{engine.value}_generation_cost"] = data.coefficients[:, 1] * arrays["pg"] + data.coefficients[:, 2]
            loads[f"{engine.value}_served_p_mw"] = data.bus[load_indices, 2] - arrays["shed"][load_indices]
            loads[f"{engine.value}_shed_mw"] = arrays["shed"][load_indices]
            branches[f"{engine.value}_angle_difference_degrees"] = np.rad2deg(arrays["angles"][first] - arrays["angles"][second])
            branches[f"{engine.value}_loading_percent"] = 100 * np.maximum(np.abs(arrays["pf"]), np.abs(arrays["pt"])) / ratings
            branches[f"{engine.value}_from_flow_mw"] = arrays["pf"]
        else:
            # Missing, failed and invalid solutions remain missing in comparisons.
            generators[f"{engine.value}_generation_mw"] = np.nan
            buses[f"{engine.value}_generation_mw"] = np.nan
            generators[f"{engine.value}_generation_cost"] = np.nan
            loads[f"{engine.value}_served_p_mw"] = np.nan
            loads[f"{engine.value}_shed_mw"] = np.nan
            branches[f"{engine.value}_angle_difference_degrees"] = np.nan
            branches[f"{engine.value}_loading_percent"] = np.nan
            branches[f"{engine.value}_from_flow_mw"] = np.nan
    # Signed pairwise deltas retain the direction of every discrepancy.
    for first_engine, second_engine in ((Engine.Matpower, Engine.VeraGrid), (Engine.Matpower, Engine.PyPSA), (Engine.VeraGrid, Engine.PyPSA)):
        prefix: str = f"{second_engine.value}_minus_{first_engine.value}"
        generators[f"{prefix}_generation_mw"] = generators[f"{second_engine.value}_generation_mw"] - generators[f"{first_engine.value}_generation_mw"]
        buses[f"{prefix}_generation_mw"] = buses[f"{second_engine.value}_generation_mw"] - buses[f"{first_engine.value}_generation_mw"]
        loads[f"{prefix}_served_p_mw"] = loads[f"{second_engine.value}_served_p_mw"] - loads[f"{first_engine.value}_served_p_mw"]
        branches[f"{prefix}_angle_degrees"] = branches[f"{second_engine.value}_angle_difference_degrees"] - branches[f"{first_engine.value}_angle_difference_degrees"]
        branches[f"{prefix}_loading_pp"] = branches[f"{second_engine.value}_loading_percent"] - branches[f"{first_engine.value}_loading_percent"]
    generators.to_csv(data.directory / "generators_comparison_1a.csv", index=False)
    buses.to_csv(data.directory / "bus_generation_comparison_1a.csv", index=False)
    loads.to_csv(data.directory / "loads_comparison_1a.csv", index=False)
    branches.to_csv(data.directory / "branches_comparison_1a.csv", index=False)
    write_component_difference_statistics(data.directory, generators, buses, loads, branches)


def write_component_difference_statistics(directory: Path, generators: pd.DataFrame,
                                         buses: pd.DataFrame, loads: pd.DataFrame, branches: pd.DataFrame) -> None:
    """Calculate absolute component-difference distributions for each tool pair.

    :param directory: Grid output directory.
    :param generators: Aligned generator outputs.
    :param buses: Generation summed across all generators at each bus, including zero-generation buses.
    :param loads: Aligned served-load outputs.
    :param branches: Aligned branch outputs.
    :return: None.
    """
    statistics: list[dict[str, object]] = list()
    for first_engine, second_engine in ((Engine.Matpower, Engine.VeraGrid), (Engine.Matpower, Engine.PyPSA), (Engine.VeraGrid, Engine.PyPSA)):
        prefix: str = f"{second_engine.value}_minus_{first_engine.value}"
        for quantity, units, frame, suffix in (("generator_power", "MW", generators, "generation_mw"),
            ("bus_generation", "MW", buses, "generation_mw"),
            ("served_load", "MW", loads, "served_p_mw"),
            ("branch_angle_difference", "degrees", branches, "angle_degrees"),
            ("branch_loading", "percentage_points", branches, "loading_pp")):
            values: np.ndarray = np.abs(frame[f"{prefix}_{suffix}"].to_numpy(dtype=float))
            finite: np.ndarray = values[np.isfinite(values)]
            if len(finite) > 0:
                maximum: float = float(np.max(finite))
                percentile_99: float = float(np.percentile(finite, 99, method="linear"))
                percentile_90: float = float(np.percentile(finite, 90, method="linear"))
                average: float = float(np.mean(finite))
            else:
                maximum = np.nan
                percentile_99 = np.nan
                percentile_90 = np.nan
                average = np.nan
            statistics.append(dict(case=directory.name, first=first_engine.value, second=second_engine.value,
                quantity=quantity, units=units, component_count=len(values), compared_count=len(finite),
                maximum_absolute_difference=maximum, p99_absolute_difference=percentile_99,
                p90_absolute_difference=percentile_90, mean_absolute_difference=average))
    pd.DataFrame(statistics).to_csv(directory / "difference_statistics_1a.csv", index=False)


def append_three_tool_cost_comparison(root: Path, rows: list[dict[str, object]], report_lines: list[str]) -> None:
    """Add wide cost comparisons and links to each aligned component table.

    :param root: Report and checkpoint directory.
    :param rows: Accepted results and explicit failure statuses.
    :param report_lines: Report paragraphs to extend.
    :return: None.
    """
    # One row per case puts generation and system costs next to each other.
    costs: pd.DataFrame = pd.DataFrame(rows).pivot(index="case", columns="engine",
        values=["status", "generation_cost", "total_cost"])
    costs.columns = pd.Index([f"{engine}_{metric}" for metric, engine in costs.columns])
    costs.to_csv(root / "costs_comparison_1a.csv")
    report_lines.append("\n## Three-tool comparison\n\nEvery generator, load and branch is aligned by its canonical MATPOWER row and model name. The linked CSV tables contain MATPOWER, VeraGrid and PyPSA values side by side, plus signed pairwise differences. Blank values mean no accepted finite result; they never mean zero. Component rows refer to the canonical imported model, including parallel branches and multiple generators on the same bus.\n")
    report_lines.append("MATPOWER source demand is aggregated per bus, so a load here means the single load constructed from that bus's PD/QD fields. Served active load is reconstructed from input demand minus saved shedding, rather than independently metered output. Bus shunt GS is shown separately and is not counted as a demand device. Reactive demand is input context only for this DC study.\n")
    report_lines.append("Branch angles use theta_from minus theta_to in degrees. Loading uses 100 times max(abs(P_from), abs(P_to)) divided by source RATE_A; unrated branches have blank percentages. Loading differences are percentage points. Generator power and active load are MW. Generation cost is the sum of source linear and constant generator costs; system cost includes VeraGrid's native penalties. MATPOWER/PyPSA have no added shedding or overload penalties in this study, so their system and generation costs coincide. No elapsed-time energy scaling is applied.\n")
    report_lines.append("[Download all case costs side by side](costs_comparison_1a.csv). Solver statuses and physical audit flags are in [summary_1a.csv](summary_1a.csv).\n")
    report_lines.append("| Case | MATPOWER generation cost | VeraGrid generation cost | PyPSA generation cost | MATPOWER system cost | VeraGrid system cost | PyPSA system cost | Component comparisons |\n|---|---:|---:|---:|---:|---:|---:|---|")
    for case_name, cost_row in costs.iterrows():
        values: list[str] = list()
        for metric in ("generation_cost", "total_cost"):
            for engine in (Engine.Matpower, Engine.VeraGrid, Engine.PyPSA):
                value: object = cost_row[f"{engine.value}_{metric}"]
                values.append(f"{float(value):.8g}" if pd.notna(value) else "N/A")
        links: str = f"[Generators]({case_name}/generators_comparison_1a.csv), [Generation per bus]({case_name}/bus_generation_comparison_1a.csv), [Loads]({case_name}/loads_comparison_1a.csv), [Branches]({case_name}/branches_comparison_1a.csv)"
        report_lines.append(f"| {case_name} | " + " | ".join(values) + f" | {links} |")
    # Aggregate the per-grid component distributions without pooling unlike grids.
    statistics_frames: list[pd.DataFrame] = [pd.read_csv(root / str(case_name) / "difference_statistics_1a.csv") for case_name in costs.index]
    statistics: pd.DataFrame = pd.concat(statistics_frames, ignore_index=True)
    statistics.to_csv(root / "component_difference_statistics_1a.csv", index=False)
    report_lines.append("\n## Per-grid component difference statistics\n\nFor each grid, each quantity and each tool pair, statistics use absolute differences across corresponding components: maximum, 99th percentile, 90th percentile and arithmetic mean. Percentiles use linear interpolation, not confidence intervals or relative percentages. All three tool pairs are included. Unavailable results and unrated branch loadings are excluded, with compared/total counts shown; no valid pairs gives N/A, not zero.\n\n[Download component difference statistics](component_difference_statistics_1a.csv). Each grid also has difference_statistics_1a.csv.\n")
    report_lines.append("| Case | First | Second | Quantity | Units | Compared/total | Largest | P99 | P90 | Average |\n|---|---|---|---|---|---:|---:|---:|---:|---:|")
    for _, statistic in statistics.iterrows():
        formatted: list[str] = [f"{float(statistic[column]):.8g}" if pd.notna(statistic[column]) else "N/A" for column in ("maximum_absolute_difference", "p99_absolute_difference", "p90_absolute_difference", "mean_absolute_difference")]
        report_lines.append(f"| {statistic['case']} | {statistic['first']} | {statistic['second']} | {statistic['quantity']} | {statistic['units']} | {statistic['compared_count']}/{statistic['component_count']} | " + " | ".join(formatted) + " |")
    # Costs are scalar case totals, so report direct differences rather than percentiles.
    cost_differences: list[dict[str, object]] = list()
    for case_name, cost_row in costs.iterrows():
        for first_engine, second_engine in ((Engine.Matpower, Engine.VeraGrid), (Engine.Matpower, Engine.PyPSA), (Engine.VeraGrid, Engine.PyPSA)):
            generation_difference: float = float(cost_row[f"{second_engine.value}_generation_cost"]) - float(cost_row[f"{first_engine.value}_generation_cost"])
            system_difference: float = float(cost_row[f"{second_engine.value}_total_cost"]) - float(cost_row[f"{first_engine.value}_total_cost"])
            cost_differences.append(dict(case=case_name, first=first_engine.value, second=second_engine.value,
                generation_cost_difference=generation_difference, generation_cost_absolute_difference=abs(generation_difference),
                system_cost_difference=system_difference, system_cost_absolute_difference=abs(system_difference)))
    pd.DataFrame(cost_differences).to_csv(root / "cost_differences_1a.csv", index=False)
    report_lines.append("\n## Per-grid total cost differences\n\nSigned differences are second tool minus first tool, in source cost units; absolute differences are also included in [cost_differences_1a.csv](cost_differences_1a.csv). No percentiles are applied to scalar totals.\n\n| Case | First | Second | Generation cost difference | System cost difference |\n|---|---|---|---:|---:|")
    for difference in cost_differences:
        formatted_costs: list[str] = [f"{float(difference[column]):.8g}" if pd.notna(difference[column]) else "N/A" for column in ("generation_cost_difference", "system_cost_difference")]
        report_lines.append(f"| {difference['case']} | {difference['first']} | {difference['second']} | " + " | ".join(formatted_costs) + " |")
    # Pairwise availability must not depend on the third tool's success.
    two_tool_cases: pd.Index = costs.index[(costs["pypsa_status"] == "optimal")
        & (costs["veragrid_status"] == "optimal") & (costs["matpower_status"] != "optimal")]
    two_tool_statistics: pd.DataFrame = statistics.loc[statistics["case"].isin(two_tool_cases)
        & (statistics["first"] == "veragrid") & (statistics["second"] == "pypsa")]
    two_tool_costs: pd.DataFrame = pd.DataFrame(cost_differences)
    two_tool_costs = two_tool_costs.loc[two_tool_costs["case"].isin(two_tool_cases)
        & (two_tool_costs["first"] == "veragrid") & (two_tool_costs["second"] == "pypsa")]
    two_tool_statistics.to_csv(root / "pypsa_veragrid_without_matpower_statistics_1a.csv", index=False)
    two_tool_costs.to_csv(root / "pypsa_veragrid_without_matpower_costs_1a.csv", index=False)
    report_lines.append(f"\n## PyPSA and VeraGrid converged without a usable MATPOWER result\n\n{len(two_tool_cases)} grids have accepted PyPSA and VeraGrid solutions but no accepted MATPOWER solution. Their pairwise comparison is retained independently of MATPOWER's status. Statistics below are absolute differences; signed costs are PyPSA minus VeraGrid. The same differences also appear in the full comparison tables.\n\n[Component statistics](pypsa_veragrid_without_matpower_statistics_1a.csv) and [cost differences](pypsa_veragrid_without_matpower_costs_1a.csv).\n\n| Case | Quantity | Units | Compared/total | Largest | P99 | P90 | Average |\n|---|---|---|---:|---:|---:|---:|---:|")
    for _, statistic in two_tool_statistics.iterrows():
        formatted_pair: list[str] = [f"{float(statistic[column]):.8g}" if pd.notna(statistic[column]) else "N/A" for column in ("maximum_absolute_difference", "p99_absolute_difference", "p90_absolute_difference", "mean_absolute_difference")]
        report_lines.append(f"| {statistic['case']} | {statistic['quantity']} | {statistic['units']} | {statistic['compared_count']}/{statistic['component_count']} | " + " | ".join(formatted_pair) + " |")
    report_lines.append("\n| Case | MATPOWER status | Generation cost difference | System cost difference |\n|---|---|---:|---:|")
    for _, difference in two_tool_costs.iterrows():
        report_lines.append(f"| {difference['case']} | {costs.loc[difference['case'], 'matpower_status']} | {difference['generation_cost_difference']:.8g} | {difference['system_cost_difference']:.8g} |")


def write_comparison_report(root: Path, include_dispatch: bool) -> None:
    """Report component and optional dispatch/cost discrepancies from saved CSVs.

    :param root: Directory containing the completed comparison exports.
    :param include_dispatch: Include generator power, load and generation cost.
    :return: None.
    """
    # Use the selected report scope rather than discovering unrelated saved cases.
    statistics: pd.DataFrame = pd.read_csv(root / "component_difference_statistics_1a.csv")
    if include_dispatch:
        prefix: str = "quantity"
        title: str = "Loading, generation, load, angle and generation-cost comparison"
        report_name: str = "QUANTITY_COMPARISON_1a.md"
    else:
        prefix = "branch"
        title = "Branch loading and angle-difference comparison"
        report_name = "BRANCH_COMPARISON_1a.md"
        statistics = statistics.loc[statistics["quantity"].isin(("branch_loading", "branch_angle_difference"))]
    statistics.to_csv(root / f"{prefix}_difference_statistics_1a.csv", index=False)
    lines: list[str] = list()
    lines.append(f"# {title}\n")
    lines.append("Scope: 114 base/API AC grids with fewer than 10,000 buses; SAD and AC/DC grids excluded. Saved results only; no simulations were run for this report. MATPOWER uses MIPS step control with 500 maximum iterations. Failed or non-finite results are excluded independently for each tool pair.\n")
    lines.append("Loading is 100 × max(|P_from|, |P_to|) / source RATE_A. Loading differences are percentage points (pp), not relative percentages. Unrated branches are excluded from loading statistics. Branch angle is theta_from minus theta_to in degrees; comparisons use the saved angles directly, without wrapping differences modulo 360 degrees. Parallel branches retain separate canonical rows.\n")
    if include_dispatch:
        lines.append("Generator power is compared per canonical generator and as total generation per bus (including buses with no generators). Bus aggregation distinguishes different allocations among colocated generators from different network injections. Equal marginal costs and matching generation cost support an alternative-optimum interpretation; bus agreement alone does not prove equal costs or network agreement. Served load is input PD minus shedding; GS remains separate. Generation cost is source linear plus constant costs.\n")
    else:
        pass
    lines.append("Each grid's statistics are the maximum, 99th percentile, 90th percentile and mean absolute difference across corresponding components. Percentiles use linear interpolation. The overview below takes the median of each per-grid statistic, giving every grid equal weight; its final column is the largest individual difference across all grids.\n")
    lines.append("## Overview\n\n| First | Second | Quantity | Units | Grids | Median largest | Median P99 | Median P90 | Median average | Largest overall |\n|---|---|---|---|---:|---:|---:|---:|---:|---:|")
    for (first, second, quantity), group in statistics.groupby(["first", "second", "quantity"]):
        valid: pd.DataFrame = group.loc[group["compared_count"] > 0]
        lines.append(f"| {first} | {second} | {quantity} | {group['units'].iloc[0]} | {len(valid)} | {valid['maximum_absolute_difference'].median():.8g} | {valid['p99_absolute_difference'].median():.8g} | {valid['p90_absolute_difference'].median():.8g} | {valid['mean_absolute_difference'].median():.8g} | {valid['maximum_absolute_difference'].max():.8g} |")
    # Keep only candidate extremes per grid before combining the larger networks.
    candidates: list[pd.DataFrame] = list()
    for case_name in statistics["case"].unique():
        branches: pd.DataFrame = pd.read_csv(root / str(case_name) / "branches_comparison_1a.csv")
        specifications: list[tuple[str, str, str, str, pd.DataFrame, str]] = list()
        specifications.append(("branch_loading", "loading_pp", "loading_percent", "pp", branches, "branch"))
        specifications.append(("branch_angle_difference", "angle_degrees", "angle_difference_degrees", "degrees", branches, "branch"))
        if include_dispatch:
            generators: pd.DataFrame = pd.read_csv(root / str(case_name) / "generators_comparison_1a.csv")
            loads: pd.DataFrame = pd.read_csv(root / str(case_name) / "loads_comparison_1a.csv")
            specifications.append(("generator_power", "generation_mw", "generation_mw", "MW", generators, "generator"))
            buses: pd.DataFrame = pd.read_csv(root / str(case_name) / "bus_generation_comparison_1a.csv")
            specifications.append(("bus_generation", "generation_mw", "generation_mw", "MW", buses, "bus"))
            specifications.append(("served_load", "served_p_mw", "served_p_mw", "MW", loads, "load"))
        else:
            pass
        for first_engine, second_engine in ((Engine.Matpower, Engine.VeraGrid), (Engine.Matpower, Engine.PyPSA), (Engine.VeraGrid, Engine.PyPSA)):
            for quantity, suffix, metric, units, frame, identity in specifications:
                column: str = f"{second_engine.value}_minus_{first_engine.value}_{suffix}"
                differences: pd.Series = frame[column].abs()
                selected: pd.Index = differences.nlargest(10).dropna().index
                extreme: pd.DataFrame = frame.reindex(columns=["branch", "canonical_branch_row", "from_bus", "to_bus", "rate_a_mw", "angle_min_degrees", "angle_max_degrees"]).loc[selected].copy()
                extreme["component"] = frame.loc[selected, identity]
                if identity == "branch":
                    extreme["location"] = frame.loc[selected, "from_bus"].astype(str) + " to " + frame.loc[selected, "to_bus"].astype(str)
                else:
                    extreme["location"] = "bus " + frame.loc[selected, "bus"].astype(str)
                extreme["case"] = case_name
                extreme["first"] = first_engine.value
                extreme["second"] = second_engine.value
                extreme["quantity"] = quantity
                extreme["units"] = units
                extreme["first_value"] = frame.loc[selected, f"{first_engine.value}_{metric}"]
                extreme["second_value"] = frame.loc[selected, f"{second_engine.value}_{metric}"]
                extreme["absolute_difference"] = differences.loc[selected]
                candidates.append(extreme)
    extremes: pd.DataFrame = pd.concat(candidates, ignore_index=True).sort_values("absolute_difference", ascending=False)
    extremes = extremes.groupby(["first", "second", "quantity"], sort=False).head(10)
    extremes.to_csv(root / f"{prefix}_difference_outliers_1a.csv", index=False)
    lines.append(f"\n## Largest individual component discrepancies\n\nThe ten largest discrepancies for each quantity and tool pair are listed below. Names and bus numbers use the canonical imported model. Source branch ratings and angle limits are included in [the outlier CSV]({prefix}_difference_outliers_1a.csv). A difference between tools is not itself a source-limit violation.\n\n| Case | Component | Location | First | Second | Quantity | First value | Second value | Absolute difference | Units |\n|---|---|---|---|---|---|---:|---:|---:|---|")
    for _, row in extremes.iterrows():
        lines.append(f"| {row['case']} | {row['component']} | {row['location']} | {row['first']} | {row['second']} | {row['quantity']} | {row['first_value']:.8g} | {row['second_value']:.8g} | {row['absolute_difference']:.8g} | {row['units']} |")
    # Physical violations remain separate from pairwise agreement or disagreement.
    summary: pd.DataFrame = pd.read_csv(root / "summary_1a.csv")
    lines.append("\n## Source-limit audit\n\nOnly accepted finite optimal results are audited. Angle violations use source ANGMIN/ANGMAX; overloads use source RATE_A. Numerical flag thresholds are 0.0001 degrees and 0.0001 percentage points.\n\n| Tool | Accepted grids | Grids with overload | Grids with angle violations | Largest angle violation (degrees) |\n|---|---:|---:|---:|---:|")
    for engine, group in summary.groupby("engine"):
        accepted: pd.DataFrame = group.loc[group["status"] == "optimal"]
        lines.append(f"| {engine} | {len(accepted)} | {int((accepted['loading_max_percent'] > 100.0001).sum())} | {int((accepted['branch_angle_limit_max_degrees'] > 0.0001).sum())} | {accepted['branch_angle_limit_max_degrees'].max():.8g} |")
    lines.append("\nInterpretation: the model adapters do not impose source branch angle limits equivalently across the tools. Transformer/phase-shift modeling, result mapping, and alternative optimal dispatches also require investigation before attributing an outlier to a solver. VeraGrid permits penalized thermal violations. Agreement in loading does not imply agreement in reported angle differences. This report identifies discrepancies; it does not establish their causes.\n")
    lines.append(f"## Per-grid statistics\n\nAll three tool pairs are included, even when the third tool failed. Blank statistics mean no accepted comparison. Counts show compared / total components; excluded unrated branches reduce loading coverage.\n\n[Download all component statistics]({prefix}_difference_statistics_1a.csv). Detailed aligned values are in each grid's component comparison CSVs.\n\n| Case | First | Second | Quantity | Units | Compared/total | Largest | P99 | P90 | Average |\n|---|---|---|---|---|---:|---:|---:|---:|---:|")
    for _, row in statistics.iterrows():
        formatted: list[str] = [f"{float(row[column]):.8g}" if pd.notna(row[column]) else "N/A" for column in ("maximum_absolute_difference", "p99_absolute_difference", "p90_absolute_difference", "mean_absolute_difference")]
        lines.append(f"| {row['case']} | {row['first']} | {row['second']} | {row['quantity']} | {row['units']} | {row['compared_count']}/{row['component_count']} | " + " | ".join(formatted) + " |")
    if include_dispatch:
        append_generation_cost_report(root, lines)
        append_bus_allocation_report(root, statistics, lines)
    else:
        pass
    (root / report_name).write_text("\n".join(lines), encoding="utf-8")


def append_bus_allocation_report(root: Path, statistics: pd.DataFrame, lines: list[str]) -> None:
    """Identify dispatch differences consistent with equal-cost colocated allocations.

    :param root: Saved comparison directory.
    :param statistics: Per-grid absolute difference statistics.
    :param lines: Report paragraphs to extend.
    :return: None.
    """
    costs: pd.DataFrame = pd.read_csv(root / "costs_comparison_1a.csv").set_index("case")
    records: list[dict[str, object]] = list()
    # Only accepted pairs can support an allocation diagnosis; missing remains missing.
    for case_name in statistics["case"].unique():
        generators: pd.DataFrame = pd.read_csv(root / str(case_name) / "generators_comparison_1a.csv")
        case_statistics: pd.DataFrame = statistics.loc[statistics["case"] == case_name]
        for (first, second), group in case_statistics.groupby(["first", "second"]):
            values: pd.Series = group.set_index("quantity")["maximum_absolute_difference"]
            if pd.notna(values["bus_generation"]):
                changed: pd.DataFrame = generators.loc[generators[f"{second}_minus_{first}_generation_mw"].abs() > 0.001]
                # Every bus with a material redistribution must have equal changed slopes.
                spreads: pd.Series = changed.groupby("bus")["marginal_cost"].max() - changed.groupby("bus")["marginal_cost"].min()
                equal_slopes: bool = bool((spreads <= 1e-9).all())
                first_cost: float = float(costs.loc[case_name, f"{first}_generation_cost"])
                cost_gap: float = abs(float(costs.loc[case_name, f"{second}_generation_cost"]) - first_cost)
                candidate: bool = bool(values["generator_power"] > 1.0 and values["bus_generation"] <= 0.001 and equal_slopes and cost_gap <= max(0.01, abs(first_cost) * 1e-8))
                records.append(dict(case=case_name, first=first, second=second,
                    generator_max_difference_mw=values["generator_power"], bus_generation_max_difference_mw=values["bus_generation"],
                    generation_cost_absolute_difference=cost_gap, changed_generators_have_equal_cost_per_bus=equal_slopes,
                    loading_max_difference_pp=values["branch_loading"], same_bus_equal_cost_allocation_candidate=candidate))
            else:
                pass
    diagnostics: pd.DataFrame = pd.DataFrame(records)
    diagnostics.to_csv(root / "bus_allocation_diagnostics_1a.csv", index=False)
    lines.append("\n## Generation allocation versus bus injections\n\nCandidate alternative allocations require generator maximum difference > 1 MW, bus-generation maximum difference <= 0.001 MW, equal marginal costs within each affected bus (spread <= 1e-9), and generation-cost gap <= max(0.01, abs(first cost) * 1e-8). Affected generators differ by > 0.001 MW. These are diagnostic tolerances, not solver options. Loading agreement is shown separately; this classification does not excuse other constraint or angle discrepancies.\n\n[All accepted-pair diagnostics](bus_allocation_diagnostics_1a.csv).\n\n| Case | First | Second | Generator max (MW) | Bus max (MW) | Cost gap | Loading max (pp) |\n|---|---|---|---:|---:|---:|---:|")
    for _, row in diagnostics.loc[diagnostics["same_bus_equal_cost_allocation_candidate"]].iterrows():
        lines.append(f"| {row['case']} | {row['first']} | {row['second']} | {row['generator_max_difference_mw']:.8g} | {row['bus_generation_max_difference_mw']:.8g} | {row['generation_cost_absolute_difference']:.8g} | {row['loading_max_difference_pp']:.8g} |")


def append_generation_cost_report(root: Path, lines: list[str]) -> None:
    """Add overview and per-grid generation costs and direct pairwise differences.

    :param root: Directory containing saved cost comparisons.
    :param lines: Report paragraphs to extend.
    :return: None.
    """
    differences: pd.DataFrame = pd.read_csv(root / "cost_differences_1a.csv")
    costs: pd.DataFrame = pd.read_csv(root / "costs_comparison_1a.csv").set_index("case")
    lines.append("\n## Generation-cost comparison\n\nDifferences are second tool minus first tool. Absolute gaps are also shown. Relative gaps use the first tool's absolute cost with a minimum denominator of 1. Median and maximum relative gaps summarize case-level totals; no component percentiles are applied to cost.\n\n| First | Second | Grids | Median absolute gap | Largest absolute gap | Median relative gap (%) | Largest relative gap (%) |\n|---|---|---:|---:|---:|---:|---:|")
    for (first, second), group in differences.groupby(["first", "second"]):
        valid: pd.DataFrame = group.dropna(subset=["generation_cost_difference"])
        base: np.ndarray = costs.loc[valid["case"], f"{first}_generation_cost"].to_numpy(dtype=float)
        relative: np.ndarray = 100 * valid["generation_cost_absolute_difference"].to_numpy() / np.maximum(np.abs(base), 1.0)
        lines.append(f"| {first} | {second} | {len(valid)} | {valid['generation_cost_absolute_difference'].median():.8g} | {valid['generation_cost_absolute_difference'].max():.8g} | {np.median(relative):.8g} | {np.max(relative):.8g} |")
    lines.append("\n### Per-grid generation costs\n\n[Download cost differences](cost_differences_1a.csv). N/A means one or both tools have no accepted result.\n\n| Case | First | Second | First generation cost | Second generation cost | Signed difference | Absolute difference |\n|---|---|---|---:|---:|---:|---:|")
    for _, row in differences.iterrows():
        values: tuple[float, float, float, float] = (float(costs.loc[row['case'], f"{row['first']}_generation_cost"]),
            float(costs.loc[row['case'], f"{row['second']}_generation_cost"]),
            float(row["generation_cost_difference"]), float(row["generation_cost_absolute_difference"]))
        formatted: list[str] = [f"{value:.8g}" if np.isfinite(value) else "N/A" for value in values]
        lines.append(f"| {row['case']} | {row['first']} | {row['second']} | " + " | ".join(formatted) + " |")


def append_checkpoint_overview(root: Path, rows: list[dict[str, object]],
                               comparisons: list[dict[str, object]], report_lines: list[str]) -> None:
    """Explain saved outcomes, physical discrepancies and the partial solver trial.

    :param root: Checkpoint directory.
    :param rows: Selected baseline results and audit metrics.
    :param comparisons: Pairwise diagnostics on accepted solutions.
    :param report_lines: Report paragraphs to extend.
    :return: None.
    """
    # Summarize completed attempts separately from accepted solutions.
    report_lines.append("## Saved outcomes\n\n| Tool | Cases | Optimal | Other completed | Pending |\n|---|---:|---:|---:|---:|")
    for engine in Engine:
        selected: list[dict[str, object]] = [row for row in rows if row["engine"] == engine.value]
        optimal: int = sum(str(row["status"]).startswith("optimal") for row in selected)
        pending: int = sum(row["status"] == "pending" for row in selected)
        report_lines.append(f"| {engine.value} | {len(selected)} | {optimal} | {len(selected) - optimal - pending} | {pending} |")
    report_lines.append("## Physical audit flags\n\nThresholds: nodal residual > 0.001 MW; loading > 100.0001%; source angle limit violation > 0.0001 degrees; shedding > 0.001 MW. These are diagnostic thresholds, not solver settings.\n\n| Tool | Balance flags | Overload flags | Angle flags | Shedding flags |\n|---|---:|---:|---:|---:|")
    for engine in Engine:
        accepted: list[dict[str, object]] = [row for row in rows if row["engine"] == engine.value and str(row["status"]).startswith("optimal")]
        balance_flags: int = sum(float(row["nodal_balance_max_mw"]) > 0.001 for row in accepted)
        loading_flags: int = sum(float(row["loading_max_percent"]) > 100.0001 for row in accepted)
        angle_flags: int = sum(float(row["branch_angle_limit_max_degrees"]) > 0.0001 for row in accepted)
        shed_flags: int = sum(float(row["shedding_mw"]) > 0.001 for row in accepted)
        report_lines.append(f"| {engine.value} | {balance_flags} | {loading_flags} | {angle_flags} | {shed_flags} |")
    # Preserve the original MATPOWER comparison while exposing each trial outcome.
    trial_rows: list[dict[str, object]] = list()
    for row in rows:
        if row["engine"] == Engine.Matpower.value:
            checkpoint: Path = root / str(row["case"]) / "matpower_1a_step_control_500.mat"
            trial: dict = loadmat(checkpoint, simplify_cells=True)["result"] if checkpoint.exists() else dict(status="pending")
            baseline: dict = loadmat(root / str(row["case"]) / "matpower_1a.mat", simplify_cells=True)["result"]
            trial_rows.append(dict(case=row["case"], baseline_status=baseline["status"], trial_status=trial["status"],
                                   iterations=trial.get("iterations", np.nan), max_iterations=500,
                                   termination_code=trial.get("termination_code", np.nan),
                                   seconds=trial.get("seconds", np.nan)))
        else:
            pass
    pd.DataFrame(trial_rows).to_csv(root / "matpower_step_control_500_comparison.csv", index=False)
    recovered: int = sum(row["baseline_status"] != "optimal" and row["trial_status"] == "optimal" for row in trial_rows)
    regressed: int = sum(row["baseline_status"] == "optimal" and row["trial_status"] not in ("optimal", "pending") for row in trial_rows)
    unfinished: int = sum(row["trial_status"] == "pending" for row in trial_rows)
    trial_optimal: int = sum(row["trial_status"] == "optimal" for row in trial_rows)
    baseline_optimal: int = sum(row["baseline_status"] == "optimal" for row in trial_rows)
    invalid_count: int = sum(row["status"] == "invalid_results" for row in rows)
    report_lines.append(f"\n## MATPOWER step-control experiment\n\nMIPS step control was enabled with a 500-iteration limit, keeping physical limits and tolerances unchanged. The original baseline reported {baseline_optimal} optimal cases. The trial reported {trial_optimal} optimal cases; {recovered} previously unsuccessful cases recovered; {regressed} previously successful cases regressed; {unfinished} trial cases remain unfinished. These are native statuses: the report separately rejects {invalid_count} selected result sets containing NaN or infinity, so accepted optimal counts can be smaller. No missing trial result is replaced silently with a baseline result. The main tables use the MATPOWER configuration stated above; the separate matpower_step_control_500_comparison.csv contains original baseline status, trial status and actual iterations per case.\n")
    report_lines.append("\n## Physical residual cases\n\nLarge residuals need model/import or result-mapping investigation; a native optimal status alone does not validate the source equations.\n\n| Case | Tool | Maximum nodal residual (MW) | Maximum branch-equation residual (MW) | Angle violation (degrees) | Shedding (MW) |\n|---|---|---:|---:|---:|---:|")
    for row in rows:
        if str(row["status"]).startswith("optimal") and (float(row["nodal_balance_max_mw"]) > 0.001 or float(row["dc_branch_equation_max_mw"]) > 0.001 or float(row["branch_angle_limit_max_degrees"]) > 0.0001 or float(row["shedding_mw"]) > 0.001):
            report_lines.append(f"| {row['case']} | {row['engine']} | {row['nodal_balance_max_mw']:.6g} | {row['dc_branch_equation_max_mw']:.6g} | {row['branch_angle_limit_max_degrees']:.6g} | {row['shedding_mw']:.6g} |")
        else:
            pass
    # Rank discrepancies without declaring a different feasible set a solver defect.
    ranked: pd.DataFrame = pd.DataFrame(comparisons).sort_values("relative_cost_gap", ascending=False).head(15)
    report_lines.append("## Largest generation-cost discrepancies\n\nGaps are absolute differences divided by the first tool's absolute generation cost (minimum denominator 1). Penalty-inclusive total costs are listed separately in summary_1a.csv.\n\n| Case | First | Second | Cost gap (%) | Flow difference (MW) | Angle difference (degrees) |\n|---|---|---|---:|---:|---:|")
    for _, comparison in ranked.iterrows():
        report_lines.append(f"| {comparison['case']} | {comparison['first']} | {comparison['second']} | {100 * comparison['relative_cost_gap']:.6g} | {comparison['branch_flow_max_difference_mw']:.6g} | {comparison['branch_angle_max_difference_degrees']:.6g} |")
    report_lines.append("## Unsuccessful attempts\n\n| Case | Tool | Status | Detail |\n|---|---|---|---|")
    for row in rows:
        if not str(row["status"]).startswith("optimal"):
            detail: str = str(row.get("message", "No completed checkpoint")).replace("\n", " ").replace("|", "/")
            report_lines.append(f"| {row['case']} | {row['engine']} | {row['status']} | {detail[:600]} |")
        else:
            pass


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
    parser.add_argument("--phase", choices=("prepare", "models", "stream-models", "veragrid-models", "solve", "summarize"), default="solve")
    parser.add_argument("--case", default="all")
    parser.add_argument("--study", choices=("all", "1a", "1b", "1c", "1d"), default="all")
    parser.add_argument("--engine", choices=("all", "veragrid", "pypsa"), default="all")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--wall-seconds", type=float, default=600.0)
    parser.add_argument("--rerun", action="store_true")
    parser.add_argument("--retry-timeouts", action="store_true")
    parser.add_argument("--ac-only", action="store_true")
    parser.add_argument("--exclude-sad", action="store_true")
    parser.add_argument("--matpower-trial", action="store_true")
    parser.add_argument("--max-buses", type=int, default=0)
    parser.add_argument("--results-root", type=Path, default=None)
    parser.add_argument("--single-process", action="store_true")
    arguments: argparse.Namespace = parser.parse_args()
    root: Path = arguments.results_root.resolve() if arguments.results_root is not None else Path(__file__).resolve().parent / "pglib_results"
    directories: list[Path] = list()
    for directory in root.iterdir():
        if (directory.is_dir() and (directory / "input.mat").exists() and arguments.case in ("all", directory.name)
                and not (arguments.exclude_sad and directory.name.endswith('__sad'))
                and (arguments.max_buses == 0 or json.loads((directory / "model_preparation.json").read_text(encoding="utf-8"))["buses"] < arguments.max_buses)):
            if arguments.ac_only:
                preparation: dict = json.loads((directory / "model_preparation.json").read_text(encoding="utf-8"))
                if preparation["status"] == "prepared":
                    directories.append(directory)
                else:
                    pass
            else:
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
    elif arguments.phase == "veragrid-models":
        for directory in directories:
            data: CaseData = CaseData(directory)
            grid: MultiCircuit = make_veragrid(data)
            assert all(load.Cost == 10000.0 for load in grid.loads)
            assert all(branch.Cost == 100000.0 for branch in grid.get_branches())
            print(f"Updated and validated VeraGrid costs: {directory.name}", flush=True)
            del grid
            gc.collect()
    elif arguments.phase == "stream-models":
        for directory in directories:
            data: CaseData = CaseData(directory)
            if arguments.engine in ("all", "veragrid"):
                make_streamed_veragrid(data, prepare_stream_template(),
                    Path(__file__).resolve().parent / "cases" / "VeraGrid" / f"{directory.name}.veragrid")
                gc.collect()
            else:
                pass
            if arguments.engine in ("all", "pypsa"):
                network: pypsa.Network = make_pypsa(data)
                assert len(network.buses) == len(data.bus)
                assert len(network.generators) == len(data.gen)
                assert len(network.lines) + len(network.transformers) == len(data.branch)
                del network
                gc.collect()
            else:
                pass
            print(f"Recreated static model files: {directory.name}", flush=True)
    elif arguments.phase == "models":
        for directory in directories:
            data: CaseData = CaseData(directory)
            # Avoid retaining a full native graph and its symbolic serialization
            # together on machines that cannot hold the largest synthetic cases.
            if len(data.bus) > 30000 and len(data.outages) == 0:
                make_streamed_veragrid(data, prepare_stream_template(),
                    Path(__file__).resolve().parent / "cases" / "VeraGrid" / f"{directory.name}.veragrid")
            else:
                grid: MultiCircuit = make_veragrid(data)
                assert all(load.Cost == 10000.0 for load in grid.loads)
                assert all(branch.Cost == 100000.0 for branch in grid.get_branches())
                del grid
            gc.collect()
            network: pypsa.Network = make_pypsa(data)
            assert len(network.buses) == len(data.bus)
            assert len(network.lines) + len(network.transformers) == len(data.branch)
            raw: dict = loadmat(directory / "input.mat", simplify_cells=True)["mpc"]
            dc_fields: list[str] = [key for key in ("dcbus", "dcconv", "dcbranch", "busdc", "convdc", "branchdc", "dcline") if key in raw]
            (directory / "model_preparation.json").write_text(json.dumps(dict(
                status="requires_dc_conversion" if len(dc_fields) > 0 else "prepared",
                dc_fields=dc_fields, load_cost=10000, branch_cost=100000,
                buses=len(data.bus), generators=len(data.gen), branches=len(data.branch)), indent=2), encoding="utf-8")
            print(f"Prepared both models: {directory.name}; DC extensions: {dc_fields}", flush=True)
            del network
            gc.collect()
    elif arguments.phase == "summarize":
        summarize(root, arguments.exclude_sad, arguments.matpower_trial, arguments.max_buses)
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
        if arguments.single_process:
            run_direct(pending, arguments.wall_seconds, arguments.study, arguments.rerun or arguments.retry_timeouts)
        else:
            run_queue(pending, arguments.workers, arguments.wall_seconds, arguments.study, arguments.rerun or arguments.retry_timeouts)
        summarize(root, arguments.exclude_sad, arguments.matpower_trial, arguments.max_buses)


if __name__ == "__main__":
    main()
else:
    pass
