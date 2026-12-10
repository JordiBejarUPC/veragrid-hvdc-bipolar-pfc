# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

from VeraGridEngine.IO.dgs.devices.dgs_circuit import DgsCircuit
from VeraGridEngine.IO.dgs.parser.core.dgs_import_metadata import assign_import_template
from VeraGridEngine.IO.dgs.parser.dynamics.models.dynamic_model_import import DynamicModelImport
from VeraGridEngine.IO.dgs.parser.equipment.dgs_conversion_common import get_parallel_device_idtag
from VeraGridEngine.IO.dgs.parser.equipment.dgs_injection_conversions import get_capability_points, set_generator_capability_curves, set_generators_nominal_frequency
from pathlib import Path
from typing import Dict, List, Mapping

import numpy as np
import pytest

from VeraGridEngine.Devices.Branches.transformer import Transformer2W
from VeraGridEngine.Devices.Dynamic.emt_template import EmtModelTemplate
from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Devices.Injections.battery import Battery
from VeraGridEngine.Devices.Injections.generator import Generator
from VeraGridEngine.Devices.Injections.static_generator import StaticGenerator
from VeraGridEngine.Devices.Substation.bus import Bus
from VeraGridEngine.Devices.multi_circuit import MultiCircuit

import VeraGridEngine.IO.dgs.devices as dgs_dev




from VeraGridEngine.IO.file_open import FileOpen, FileOpenOptions
from VeraGridEngine.Simulations.Rms.rms_options import RmsOptions
from VeraGridEngine.Simulations.SmallSignalStabilityRms.small_signal_driver import SmallSignalStabilityRmsDriver
from VeraGridEngine.Simulations.SmallSignalStabilityRms.small_signal_options import RmsSmallSignalStabilityOptions
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Comparison, Expr, Var
from VeraGridEngine.Utils.procedural_logic import FixedSampleLogic, ProceduralLogicBase
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.enumerations import (DeviceType, DynamicSimulationMode, ExternalGridMode, FileType, GeneratorControlMode,
                                         ShuntControlMode, TapModuleControl, VarPowerFlowReferenceType)
import VeraGridEngine.api as gce

DGS_FOLDER: Path = Path(__file__).parents[2] / "data" / "grids" / "DGS"


@pytest.mark.parametrize("in_service", [True, False], ids=["online", "out-of-service"])
def test_dgs_external_angle_reference_requires_in_service_device(tmp_path: Path, in_service: bool) -> None:
    """An SL external source only declares a reference while in service.

    :param tmp_path: Location for the isolated DGS input.
    :param in_service: Whether the external source should remain in service.
    :return: None.
    """
    # Keep the terminal and topology fixed; change only source service status.
    fixture: Path = DGS_FOLDER / "DDconnection_non_auto_phaseA.dgs"
    lines: list[str] = fixture.read_bytes().decode("latin-1").splitlines(keepends=True)
    header: int = next(i for i, line in enumerate(lines) if line.startswith("$$ElmXnet;"))
    columns: list[str] = [column.split("(")[0] for column in lines[header].strip().split(";")[1:]]
    fields: list[str] = lines[header + 1].split(";")
    outserv: int = columns.index("outserv")
    assert fields[columns.index("bustp")].strip('"') == "SL"
    assert fields[outserv] == "0"
    if in_service:
        path: Path = fixture
    else:
        fields[outserv] = "1"
        lines[header + 1] = ";".join(fields)
        path = tmp_path / "inactive-external-reference.dgs"
        path.write_bytes("".join(lines).encode("latin-1"))

    # A stale declaration would allow this inactive source to anchor its island.
    opened: FileOpen = FileOpen(file_name=str(path), options=FileOpenOptions(file_type=FileType.DGS))
    grid: MultiCircuit = opened.open()
    assert len(grid.generators) == 1
    source: Generator = grid.generators[0]
    assert source.active == in_service
    assert source.bus is not None and source.bus.active and not source.bus.is_dc
    assert source.bus.is_slack == in_service
    warning_count: int = sum(entry.msg == "DGS case declares no active AC reference; using PV promotion."
                             for entry in opened.logger.entries)
    assert warning_count == (0 if in_service else 1)
    assert grid.to_dict().get("island_reference_policy") == ("DeclaredReference" if in_service else "PromotePv")


@pytest.mark.parametrize("in_service", [True, False], ids=["online", "out-of-service"])
def test_dgs_synchronous_angle_reference_requires_in_service_device(tmp_path: Path, in_service: bool) -> None:
    """The imported IEEE14 synchronous machine must not anchor an island when inactive.

    :param tmp_path: Location for the isolated DGS input.
    :param in_service: Whether the angle-reference source should remain in service.
    :return: None.
    """
    # The first ElmSym is the physical angle-reference machine in the versioned fixture.
    fixture: Path = DGS_FOLDER / "IEEE14_test.dgs"
    lines: list[str] = fixture.read_bytes().decode("latin-1").splitlines(keepends=True)
    header: int = next(i for i, line in enumerate(lines) if line.startswith("$$ElmSym;"))
    columns: list[str] = [column.split("(")[0] for column in lines[header].strip().split(";")[1:]]
    fields: list[str] = lines[header + 1].split(";")
    outserv: int = columns.index("outserv")
    assert fields[0].strip('" ') == "51"
    assert fields[columns.index("ip_ctrl")].strip() == "1"
    assert fields[outserv] == "0"
    if in_service:
        path: Path = fixture
    else:
        fields[outserv] = "1"
        lines[header + 1] = ";".join(fields)
        path = tmp_path / "inactive-ieee14-reference.dgs"
        path.write_bytes("".join(lines).encode("latin-1"))

    # Resolve the public imported device by its DGS identity, not insertion order.
    grid: MultiCircuit = FileOpen(str(path), options=FileOpenOptions(file_type=FileType.DGS)).open()
    source: Generator = next(gen for gen in grid.generators if gen.idtag == "51")
    assert source.active == in_service
    assert source.bus is not None and source.bus.active and not source.bus.is_dc
    assert source.bus.is_slack == in_service


@pytest.mark.parametrize("voltage_controlled", [False, True], ids=["static", "voltage-controlled"])
@pytest.mark.parametrize(("out_of_service", "cubicle_open"), [
    pytest.param(False, False, id="online"),
    pytest.param(True, False, id="out-of-service"),
    pytest.param(False, True, id="cubicle-open"),
])
def test_dgs_static_angle_reference_requires_effective_service(tmp_path: Path, voltage_controlled: bool,
                                                               out_of_service: bool, cubicle_open: bool) -> None:
    """Each Genstat host path requires effective service before declaring its angle reference.

    :param tmp_path: Location for the isolated DGS input.
    :param voltage_controlled: Convert the source through the voltage-controlled Generator path.
    :param out_of_service: Disable the physical source independently of the cubicle.
    :param cubicle_open: Open only the source cubicle switch.
    :return: None.
    """
    fixture: Path = DGS_FOLDER / "native_equipment_options_pf2024" / "genstat_reference_machine.dgs"
    lines: list[str] = fixture.read_bytes().decode("latin-1").splitlines(keepends=True)
    header: int = next(i for i, line in enumerate(lines) if line.startswith("$$ElmGenstat;"))
    columns: list[str] = [column.split("(")[0] for column in lines[header].strip().split(";")[1:]]
    fields: list[str] = lines[header + 1].split(";")
    outserv: int = columns.index("outserv")
    mode: int = columns.index("av_mode")
    unit_count: int = int(fields[columns.index("ngnum")])
    assert fields[0].strip() == "270" and fields[columns.index("ip_ctrl")] == "1"
    assert fields[outserv] == "0" and fields[mode] == "constq"
    # Keep the same fixture connectivity and vary only the routing and service controls.
    fields[mode] = "constv" if voltage_controlled else "constq"
    fields[outserv] = "1" if out_of_service else "0"
    lines[header + 1] = ";".join(fields)
    if cubicle_open:
        switch_header: int = next(i for i, line in enumerate(lines) if line.startswith("$$StaSwitch;"))
        lines.insert(switch_header + 1, "  9999;C;Reference breaker;346;0;;cbk;1;\n")
    else:
        pass
    path: Path = tmp_path / fixture.name
    path.write_bytes("".join(lines).encode("latin-1"))

    opened: FileOpen = FileOpen(str(path), options=FileOpenOptions(file_type=FileType.DGS))
    grid: MultiCircuit = opened.open()
    sources: list[Generator] | list[StaticGenerator] = (
        grid.generators if voltage_controlled else grid.static_generators)
    source_bus: Bus = next(bus for bus in grid.buses if bus.name == "AMD_LV_CT_EQ")
    expected_active: bool = not out_of_service and not cubicle_open
    assert source_bus.active and len(sources) == unit_count
    assert all(source.bus is source_bus and source.active == expected_active for source in sources)
    assert source_bus.is_slack == expected_active
    # The separate VD source declares a reference through its device mode, not Bus.is_slack.
    external_bus: Bus = next(bus for bus in grid.buses if bus.name == "SE_proyecto")
    assert any(grid_source.bus is external_bus and grid_source.active and grid_source.mode == ExternalGridMode.VD
               for grid_source in grid.external_grids)
    assert not external_bus.is_slack
    assert grid.to_dict().get("island_reference_policy") == "DeclaredReference"
    assert not any(entry.msg == "DGS case declares no active AC reference; using PV promotion."
                   for entry in opened.logger.entries)


def _read_dgs_rows(path: Path, element_class: str) -> Dict[str, Dict[str, str]]:
    """Read the rows of one DGS class, results included, by FID.

    :param path: DGS file
    :param element_class: DGS class name
    :return: Column-name dictionaries by FID
    """
    rows: Dict[str, Dict[str, str]] = dict()
    columns: List[str] = list()
    reading: bool = False
    with open(path, "r", encoding="latin-1") as handle:
        for raw in handle:
            line: str = raw.rstrip("\r\n")
            if line.startswith("$$"):
                header: List[str] = line[2:].split(";")
                reading = header[0] == element_class
                columns = [column.split("(")[0] for column in header[1:]]
            elif reading and line and not line.startswith("*"):
                row: Dict[str, str] = dict(zip(columns, [value.strip() for value in line.split(";")]))
                rows[row["FID"]] = row
            else:
                pass
    return rows


def test_gb_svs_follow_the_powerfactory_law() -> None:
    """Each GB SVS is a Q-V droop shunt: at the PowerFactory voltages its law gives m:Q, and the load flow with
    reactive limits converges within the default iterations with every SVS on its law.

    :return: None.
    """
    path: Path = DGS_FOLDER / "gb_reduced_complete_static_dynamic.dgs"
    svs_rows: Dict[str, Dict[str, str]] = _read_dgs_rows(path, "ElmSvs")
    terms: Dict[str, Dict[str, str]] = _read_dgs_rows(path, "ElmTerm")
    cubic_terms: Dict[str, str] = {row["obj_id"]: row["fold_id"] for row in _read_dgs_rows(path, "StaCubic").values()}
    grid: MultiCircuit = FileOpen(
        file_name=str(path),
        options=FileOpenOptions(file_type=FileType.DGS, dgs_use_dynamic_information=False),
    ).open()
    shunts: List[gce.ControllableShunt] = [shunt for shunt in grid.controllable_shunts
                                           if shunt.control_mode == ShuntControlMode.QVDroop]
    assert len(shunts) == len(svs_rows) == 29
    with_node: int = 0
    for shunt in shunts:
        row: Dict[str, str] = svs_rows[shunt.idtag]
        if row["cpCtrlNode"]:
            vm: float = float(terms[cubic_terms[shunt.idtag]]["m:u"])
            vc: float = float(terms[shunt.control_bus.idtag]["m:u"])
            law: float = float(np.clip(shunt.Qdroop * (shunt.Vset - vc), shunt.Bmin * vm ** 2, shunt.Bmax * vm ** 2))
            assert law == pytest.approx(float(row["m:Q:bus1"]), abs=0.5)
            with_node += 1
        else:
            pass


    assert with_node == 27

    results = gce.power_flow(grid, gce.PowerFlowOptions(control_q=True), scn_idx=0)
    assert results.converged
    # The fixed AC filters share contracted HVDC terminals with generators.
    # Their reported Q must remain close to the DGS operating point after
    # allocating the solved nodal injection to individual devices.
    genstat_rows: Dict[str, Dict[str, str]] = _read_dgs_rows(path, "ElmGenstat")
    for index, generator in enumerate(grid.generators):
        if generator.idtag in ("3989", "4027"):
            expected_q: float = float(genstat_rows[generator.idtag]["m:Q:bus1"])
            assert results.gen_q[index] == pytest.approx(expected_q, abs=5.0)
        else:
            pass
    buses: List[Bus] = list(grid.buses)
    for k, shunt in enumerate(grid.controllable_shunts):
        if shunt.control_mode == ShuntControlMode.QVDroop:
            vm = float(abs(results.voltage[buses.index(shunt.bus)]))
            vc = float(abs(results.voltage[buses.index(shunt.control_bus)]))
            law = float(np.clip(shunt.Qdroop * (shunt.Vset - vc), shunt.Bmin * vm ** 2, shunt.Bmax * vm ** 2))
            assert -results.shunt_q[len(grid.shunts) + k] == pytest.approx(law, abs=1e-6 * grid.Sbase)
        else:
            pass


def test_gb_load_flow_matches_powerfactory() -> None:
    """The GB load flow reproduces PowerFactory's solved 400 kV voltages and the Q of every machine.

    Two PF conventions decide it. The HVDC links are Q-V droop terminals whose capability curve gives no Q at P=0,
    so they inject nothing; unclipped, they lifted the south by up to 0.017 pu. The synchronous condensers are
    motors (i_mot=1), whose Q limits PF states load oriented; read as injections, Z18 condenser broke its limit.

    :return: None.
    """
    path: Path = DGS_FOLDER / "gb_reduced_complete_static_dynamic.dgs"
    terms: Dict[str, Dict[str, str]] = _read_dgs_rows(path, "ElmTerm")
    sources: Dict[str, Dict[str, str]] = _read_dgs_rows(path, "ElmSym")
    sources.update(_read_dgs_rows(path, "ElmGenstat"))
    grid: MultiCircuit = FileOpen(
        file_name=str(path),
        options=FileOpenOptions(file_type=FileType.DGS, dgs_use_dynamic_information=False),
    ).open()
    results = gce.power_flow(grid, gce.PowerFlowOptions(control_q=True), scn_idx=0)
    assert results.converged

    # Transmission voltages: every energised 400 kV terminal within 0.002 pu of PF.
    checked_buses: int = 0
    for index, bus in enumerate(grid.buses):
        row: Dict[str, str] | None = terms.get(bus.idtag, None)
        if row is not None and row["uknom"] == "400" and row["m:u"] not in ("", "0"):
            assert abs(results.voltage[index]) == pytest.approx(float(row["m:u"]), abs=2.0e-3), bus.name
            checked_buses += 1
        else:
            pass
    assert checked_buses > 400

    # Reactive power of each PF machine, its parallel units (FID:k) summed.
    machine_q: Dict[str, float] = dict()
    for index, generator in enumerate(grid.generators):
        fid: str = generator.idtag.split(":")[0]
        machine_q[fid] = machine_q.get(fid, 0.0) + float(results.gen_q[index])
    for index, battery in enumerate(grid.batteries):
        fid = battery.idtag.split(":")[0]
        machine_q[fid] = machine_q.get(fid, 0.0) + float(results.battery_q[index])
    checked_machines: int = 0
    hvdc_droops: int = 0
    motors: int = 0
    for fid, q in machine_q.items():
        source: Dict[str, str] | None = sources.get(fid, None)
        if source is not None and source.get("m:Qsum:bus1", "") != "":
            expected: float = float(source["m:Qsum:bus1"])
            assert q == pytest.approx(expected, abs=10.0), source["loc_name"]
            checked_machines += 1
            if source.get("cCategory", "") == "HVDC Terminal" and source["av_mode"] == "vdroop":
                assert q == pytest.approx(0.0, abs=1.0e-3), source["loc_name"]
                hvdc_droops += 1
            elif source.get("i_mot", "") == "1":
                assert q == pytest.approx(expected, abs=1.0), source["loc_name"]
                motors += 1
            else:
                pass
        else:
            pass
    assert checked_machines > 100
    assert hvdc_droops == 9
    assert motors == 6


def test_gb_dgs_rms_equilibrium_with_governor_limit_1_2(tmp_path: Path) -> None:
    """Run PF and SSA with the two overdriven governor valve limits set to 1.2.

    :param tmp_path: Writable location for the symbolic block cache.
    :return: None.
    """
    path: Path = DGS_FOLDER / "gb_reduced_complete_static_dynamic.dgs"
    grid: MultiCircuit = FileOpen(
        file_name=str(path),
        options=FileOpenOptions(
            file_type=FileType.DGS,
            dgs_use_dynamic_information=True,
            dgs_dynamic_simulation_mode=DynamicSimulationMode.RMS,
        ),
    ).open()
    other_found: bool = False
    storage_found: bool = False
    for generator in grid.generators:
        if generator.idtag == "4362":
            assert generator.P == pytest.approx(11.0)
            generator.rms_model.set_parameter_in_model(var_name="gov_GOV__A1U", new_value=1.2)
            other_found = True
        elif generator.idtag == "4387":
            assert generator.P == pytest.approx(2.3)
            generator.rms_model.set_parameter_in_model(var_name="gov_GOV__A1U", new_value=1.2)
            storage_found = True
        else:
            pass
    assert other_found and storage_found

    pf_results: gce.PowerFlowResults = gce.power_flow(
        grid, gce.PowerFlowOptions(control_q=True), scn_idx=0
    )
    assert pf_results.converged
    rms_options: RmsOptions = RmsOptions(
        block_string_cache_path=str(tmp_path / "gb_blocks.sqlite")
    )
    driver: SmallSignalStabilityRmsDriver = SmallSignalStabilityRmsDriver(
        grid=grid,
        rms_options=rms_options,
        sss_options=RmsSmallSignalStabilityOptions(k=80, ss_assessment_time=0.0),
        pf_results=pf_results,
    )
    x0: np.ndarray = driver.problem.get_x0()
    dx0: np.ndarray = np.zeros_like(x0)
    state_residual: np.ndarray = np.asarray(driver.problem.rhs_state(x0, dx0), dtype=float)
    algebraic_residual: np.ndarray = np.asarray(driver.problem.rhs_algebraic(x0, dx0), dtype=float)
    assert np.max(np.abs(state_residual)) < 1e-6
    assert np.max(np.abs(algebraic_residual)) < 1e-6
    driver.run()
    assert driver.results.eigenvalues.size == 80
    assert np.isfinite(driver.results.eigenvalues).all()
    assert np.count_nonzero(np.abs(driver.results.eigenvalues) > 1e-8) > 0


def test_gb_dgs_synchronous_motors_carry_load_torque() -> None:
    """The GB synchronous condensers (ElmSym.i_mot = 1) are imported with motor mechanics in RMS.

    PowerFactory drives a motor shaft with the load torque xmdm instead of a turbine power pt
    (ElmSym reference, eq. 102). Every active motor's RMS model must expose xmdm, and no generator
    (i_mot = 0) may get it, so the mechanical orientation follows the DGS selector.

    :return: None.
    """
    path: Path = DGS_FOLDER / "gb_reduced_complete_static_dynamic.dgs"
    machines: Dict[str, Dict[str, str]] = _read_dgs_rows(path, "ElmSym")
    grid: MultiCircuit = FileOpen(
        file_name=str(path),
        options=FileOpenOptions(
            file_type=FileType.DGS,
            dgs_use_dynamic_information=True,
            dgs_dynamic_simulation_mode=DynamicSimulationMode.RMS,
        ),
    ).open()
    motors: int = 0
    generators: int = 0
    for generator in grid.generators:
        source: Dict[str, str] | None = machines.get(generator.idtag.split(":")[0], None)
        if source is not None and generator.active and not generator.rms_model.empty():
            # Collect every variable name the machine model declares, wherever the
            # importer placed the command (input port, held event or initializer).
            names: set[str] = set()
            block: Block
            for block in generator.rms_model.get_all_blocks():
                variable: Var
                for variable in block.in_vars:
                    names.add(variable.name)
                for variable in block.event_dict:
                    names.add(variable.name)
                for variable in block.init_eqs:
                    names.add(variable.name)
            if source.get("i_mot", "") == "1":
                assert "xmdm" in names, generator.name
                motors += 1
            else:
                assert "xmdm" not in names, generator.name
                generators += 1
        else:
            pass
    assert motors == 6
    assert generators > 0


def test_gb_dgs_activates_its_controllers_when_opened() -> None:
    """Assign every controller of the GB export through the user file-open path.

    :return: None.
    """
    path: Path = DGS_FOLDER / "gb_reduced_complete_static_dynamic.dgs"
    opened: FileOpen = FileOpen(
        file_name=str(path),
        options=FileOpenOptions(
            file_type=FileType.DGS,
            dgs_use_dynamic_information=True,
            dgs_dynamic_simulation_mode=DynamicSimulationMode.RMS,
        ),
    )
    grid: MultiCircuit = opened.open()
    # The export deliberately disconnects 28 battery/solar sources. Their
    # skipped controllers must not be reported as missing active-model inputs.
    genstat_rows: Dict[str, Dict[str, str]] = _read_dgs_rows(path, "ElmGenstat")
    for device in grid.get_injection_devices_iter():
        source_row: Dict[str, str] | None = genstat_rows.get(device.idtag, None)
        if device.active:
            assert not device.rms_model.empty(), device.name
        elif source_row is not None and source_row["outserv"] == "1":
            assert not any(
                entry.device == device.name and entry.msg.startswith("DGS ElmGenstat RMS model unsupported")
                for entry in opened.logger.entries)
        else:
            pass
    counts: Dict[str, int] = dict()
    for generator in grid.generators:
        if generator.rms_template is not None:
            name: str = generator.rms_template.name.split(" [")[0]
            counts[name] = counts.get(name, 0) + 1
            assert not generator.rms_model.empty()
            # Startup selectors must retain the exact signal identities owned
            # by this device; repeated local names in nested filters are not
            # interchangeable controller connections.
            blocks: List[Block] = generator.rms_model.get_all_blocks()
            declared_uids: set[int] = set()
            child: Block
            variable: Var
            mapping: Mapping[Var, Expr]
            entry: ProceduralLogicBase
            for child in blocks:
                variables: List[Var]
                for variables in (child.in_vars, child.out_vars, child.state_vars,
                                  child.algebraic_vars, child.diff_vars, child.reformulated_vars):
                    declared_uids.update(variable.uid for variable in variables)
                for mapping in (child.parameters, child.event_dict, child.mode_dict,
                                child.init_eqs, child.diff_init_eqs):
                    declared_uids.update(variable.uid for variable in mapping)
            for child in blocks:
                for entry in child.procedural_logic:
                    if isinstance(entry, FixedSampleLogic):
                        condition: Expr = (entry.condition_expr.to_expression()
                                           if isinstance(entry.condition_expr, Comparison)
                                           else entry.condition_expr)
                        assert all(variable.uid in declared_uids for variable in condition.get_vars()), (
                            generator.name, child.name, str(condition))
                    else:
                        pass
        else:
            pass
    # Out-of-service equipment keeps no dynamics: Z07, Z08 and Z16 Battery are outserv=1
    assert counts.get("WECC BESS Control System", 0) == 25
    assert counts.get("WECC WT Control System Type 4B", 0) == 28
    assert counts.get("Gen Control-Sync Condenser", 0) == 6
    hvdc_static_count: int = 0
    static_generator: StaticGenerator
    for static_generator in grid.static_generators:
        if (static_generator.rms_template is not None
                and static_generator.rms_template.name.startswith("WECC HVDC")):
            assert not static_generator.rms_model.empty()
            hvdc_static_count += 1
        else:
            pass
    hvdc_generator_count: int = sum(count for name, count in counts.items() if name.startswith("WECC HVDC"))
    assert hvdc_generator_count + hvdc_static_count == 7
    hvdc_droop_ids: set[str] = set(
        row["FID"] for row in genstat_rows.values()
        if row["cCategory"] == "HVDC Terminal" and row["av_mode"] == "vdroop")
    # The HVDC droop terminals are generators: their Q-V droop clips to the PF capability curve.
    hvdc_droop_hosts: List[Generator] = list(
        host for host in grid.generators if host.idtag in hvdc_droop_ids)
    assert len(hvdc_droop_hosts) == len(hvdc_droop_ids) == 9
    assert all(host.control_mode == GeneratorControlMode.QVDroop and host.use_reactive_power_curve
               for host in hvdc_droop_hosts)
    # Declared SVC controllers must replace the static held-susceptance shell.
    # Their integrator states are needed for both RMS and small-signal results.
    assert len(grid.controllable_shunts) == 29
    for shunt in grid.controllable_shunts:
        assert shunt.rms_template is not None
        assert any(block.state_vars for block in shunt.rms_model.get_all_blocks()), shunt.name
    assert grid.fBase == 50.0
    assert all(generator.freq == 50.0 for generator in grid.generators)
    # Z13 and Z16 Solar (constq) remain PV with their curves. The nine HVDC
    # vdroop terminals are Q-V droop generators (not PV) with their curves.
    # The 28 Marine sources and the out-of-service Solar (3) and Hydrogen (1) station members
    # are generators with their curves as well: out-of-service station members keep the
    # station voltage control, and the one Marine outside a station keeps its Q-V droop.
    assert sum(generator.use_reactive_power_curve for generator in grid.generators) == 276
    # GAS ZONE 13 sits at tap 2 of 1..19: PowerFactory's tap-dependent impedance raises |z| by 16.59 %
    # Looked up by name: a new export renumbers the FIDs.
    gas_zone_13: Transformer2W = [branch for branch in grid.transformers2w if branch.name == "GAS ZONE 13"][0]
    correction_real, correction_imag = gas_zone_13.tap_changer.get_impedance_correction()
    assert abs(complex(gas_zone_13.R * correction_real, gas_zone_13.X * correction_imag)) == pytest.approx(
        1.1659 * abs(complex(gas_zone_13.R, gas_zone_13.X)), rel=1e-4)
    transformers: Dict[str, float] = {branch.name: branch.tap_module for branch in grid.transformers2w}
    assert transformers["Battery ZONE 02"] == pytest.approx(0.988888, abs=1e-6)
    assert all(branch.tap_module_control_mode != TapModuleControl.Vm for branch in grid.transformers2w)
    assert all(abs(branch.tap_module - branch.tap_changer.get_tap_module()) < 1e-9 for branch in grid.transformers2w)
    moved: Transformer2W = [branch for branch in grid.transformers2w if branch.name == "Battery ZONE 02"][0]
    moved.tap_up()
    assert moved.tap_module == pytest.approx(0.977778, abs=1e-6)
    moved.tap_down()
    assert moved.tap_module == pytest.approx(0.988888, abs=1e-6)
    assert gce.power_flow(grid, scn_idx=0).converged


def test_capability_curve_reads_the_units_it_declares() -> None:
    """Read the p.u. columns of a curve in per-unit input mode.

    :return: None.
    """
    header_map: Dict[str, int] = {"ID": 0, "inputmod": 1, "cap_Ppu:SIZEROW": 2, "cap_Ppu:0": 3, "cap_Ppu:1": 4,
                                  "cap_Qmnpu:SIZEROW": 5, "cap_Qmnpu:0": 6, "cap_Qmnpu:1": 7,
                                  "cap_Qmxpu:SIZEROW": 8, "cap_Qmxpu:0": 9, "cap_Qmxpu:1": 10}
    curve: dgs_dev.IntQlim = dgs_dev.IntQlim.parse_line("1;1;2;1;0;2;-0.2;-0.5;2;0.2;0.5", header_map)
    assert curve.active_power == [1.0, 0.0]
    machine: dgs_dev.ElmSym = dgs_dev.ElmSym()
    machine.scaleQmin = 50.0
    machine.scaleQmax = 200.0
    points: np.ndarray = get_capability_points(curve=curve, source=machine, snom=10.0)
    assert points.tolist() == [[0.0, -2.5, 10.0], [10.0, -1.0, 4.0]]


@pytest.mark.parametrize("row, expected", [
    ("1;1;2;0,5;1;2;-0,2;-0,5;2;0,2;0,5", [0.5, 1.0]),
    ("1;1;2;;1;2;-0.2;-0.5;2;0.2;0.5", []),
    ("1;1;3;0;1;2;-0.2;-0.5;2;0.2;0.5", []),
])
def test_capability_curve_survives_what_the_export_writes(row: str, expected: List[float]) -> None:
    """Read decimal commas, and drop a curve with a missing point without failing.

    :param row: Raw DGS row.
    :param expected: Expected active power points.
    :return: None.
    """
    header_map: Dict[str, int] = {"ID": 0, "inputmod": 1, "cap_Ppu:SIZEROW": 2, "cap_Ppu:0": 3, "cap_Ppu:1": 4,
                                  "cap_Qmnpu:SIZEROW": 5, "cap_Qmnpu:0": 6, "cap_Qmnpu:1": 7,
                                  "cap_Qmxpu:SIZEROW": 8, "cap_Qmxpu:0": 9, "cap_Qmxpu:1": 10}
    assert dgs_dev.IntQlim.parse_line(row, header_map).active_power == expected


@pytest.mark.parametrize("row, expected", [("1;;", (None, None)), ("1;50;200", (50.0, 200.0))])
def test_blank_capability_scale_means_no_scaling(row: str, expected: tuple[float | None, float | None]) -> None:
    """Keep a blank scale cell apart from a scale of zero.

    :param row: Raw DGS row.
    :param expected: Expected lower and upper scale.
    :return: None.
    """
    machine: dgs_dev.ElmSym = dgs_dev.ElmSym.parse_line(row, {"ID": 0, "scaleQmin": 1, "scaleQmax": 2})
    assert (machine.scaleQmin, machine.scaleQmax) == expected


def test_curves_warn_only_when_they_cannot_be_applied_as_declared() -> None:
    """Warn on a voltage-dependent curve, and stay silent on a machine without a curve.

    :return: None.
    """
    grid: MultiCircuit = MultiCircuit()
    bus: Bus = Bus(name="Bus")
    grid.add_bus(bus)
    dgs_grid: DgsCircuit = DgsCircuit()
    curve: dgs_dev.IntQlim = dgs_dev.IntQlim()
    curve.ID = "9"
    curve.voltagedep = 1
    curve.active_power = [0.0]
    curve.reactive_power_min = [-1.0]
    curve.reactive_power_max = [1.0]
    dgs_grid.intqlims.append(curve)
    dependent: dgs_dev.ElmSym = dgs_dev.ElmSym()
    dependent.ID = "1"
    dependent.pQlimType = "9"
    plain: dgs_dev.ElmSym = dgs_dev.ElmSym()
    plain.ID = "2"
    dgs_grid.elmsyms.extend([dependent, plain])
    grid.add_generator(bus=bus, api_obj=Generator(name="A", idtag="1"))
    grid.add_generator(bus=bus, api_obj=Generator(name="B", idtag="2"))
    logger: Logger = Logger()
    set_generator_capability_curves(grid=grid, dgs_grid=dgs_grid, logger=logger)
    assert [entry.device for entry in logger.entries] == ["A"]
    assert "voltage dependency" in logger.entries[0].msg


def test_every_parallel_machine_and_battery_takes_its_curve() -> None:
    """Assign the curve across parallel machines and batteries, and warn on a dangling pointer.

    :return: None.
    """
    grid: MultiCircuit = MultiCircuit()
    bus: Bus = Bus(name="Bus")
    grid.add_bus(bus)
    dgs_grid: DgsCircuit = DgsCircuit()
    curve: dgs_dev.IntQlim = dgs_dev.IntQlim()
    curve.ID = "9"
    curve.inputmod = 1
    curve.active_power = [0.0, 1.0]
    curve.reactive_power_min = [-0.5, -0.1]
    curve.reactive_power_max = [0.5, 0.1]
    dgs_grid.intqlims.append(curve)
    parallel: dgs_dev.ElmSym = dgs_dev.ElmSym()
    parallel.ID = "1"
    parallel.ngnum = 2
    parallel.pQlimType = "9"
    storage: dgs_dev.ElmGenstat = dgs_dev.ElmGenstat()
    storage.ID = "2"
    storage.pQlimType = "9"
    dangling: dgs_dev.ElmGenstat = dgs_dev.ElmGenstat()
    dangling.ID = "3"
    dangling.pQlimType = "8"
    dgs_grid.elmsyms.append(parallel)
    dgs_grid.elmgenstats.extend([storage, dangling])
    first: Generator = Generator(name="A", idtag=get_parallel_device_idtag("1", 0, 2), Snom=10.0)
    second: Generator = Generator(name="B", idtag=get_parallel_device_idtag("1", 1, 2), Snom=10.0)
    lost: Generator = Generator(name="C", idtag="3", Snom=10.0)
    battery: Battery = Battery(name="D", idtag="2", Snom=10.0)
    for generator in (first, second, lost):
        grid.add_generator(bus=bus, api_obj=generator)
    grid.add_battery(bus=bus, api_obj=battery)
    logger: Logger = Logger()
    set_generator_capability_curves(grid=grid, dgs_grid=dgs_grid, logger=logger)
    for machine in (first, second, battery):
        assert machine.use_reactive_power_curve
        assert (machine.Qmin, machine.Qmax) == (-5.0, 5.0)
    assert not lost.use_reactive_power_curve
    assert any("capability curve unavailable" in entry.msg for entry in logger.entries)


def test_rejected_tap_table_is_reported(tmp_path: Path) -> None:
    """Warn when a tap law reaches a module the changer cannot hold.

    :param tmp_path: Temporary folder fixture.
    :return: None.
    """
    source: Path = DGS_FOLDER / "hvdc_vsc_v3_complete_static_dynamic.dgs"
    lines: List[str] = source.read_bytes().decode("utf-8").split("\n")
    header: int = [index for index, line in enumerate(lines) if line.startswith("$$TypTr2;")][0]
    dutap: int = [column.split("(")[0] for column in lines[header].strip().split(";")[1:]].index("dutap")
    index: int = header + 1
    while lines[index].strip() != "":
        fields: List[str] = lines[index].split(";")
        fields[dutap] = "200"
        lines[index] = ";".join(fields)
        index += 1
    path: Path = tmp_path / "steep.dgs"
    path.write_bytes("\n".join(lines).encode("utf-8"))
    opened: FileOpen = FileOpen(file_name=str(path), options=FileOpenOptions(file_type=FileType.DGS))
    opened.open()
    assert any("tap table rejected" in entry.msg for entry in opened.logger.entries)


def test_tap_control_stays_without_a_solved_position(tmp_path: Path) -> None:
    """Keep the Vm control of a DGS that has no solved tap position, and freeze it otherwise.

    :param tmp_path: Temporary folder fixture.
    :return: None.
    """
    source: Path = DGS_FOLDER / "hvdc_vsc_v3_complete_static_dynamic.dgs"
    solved: MultiCircuit = FileOpen(file_name=str(source), options=FileOpenOptions(file_type=FileType.DGS)).open()
    assert all(branch.tap_module_control_mode != TapModuleControl.Vm for branch in solved.transformers2w)
    unsolved_path: Path = tmp_path / "unsolved.dgs"
    unsolved_path.write_bytes(source.read_bytes().replace(b"c:nntap", b"c:unused"))
    unsolved: MultiCircuit = FileOpen(file_name=str(unsolved_path), options=FileOpenOptions(file_type=FileType.DGS)).open()
    assert all(branch.tap_module_control_mode == TapModuleControl.Vm for branch in unsolved.transformers2w)


def test_absolute_capability_curve_ignores_the_machine_rating() -> None:
    """Take MW and Mvar as they are when the curve is not in per unit.

    :return: None.
    """
    curve: dgs_dev.IntQlim = dgs_dev.IntQlim()
    curve.active_power = [0.0]
    curve.reactive_power_min = [-1.0]
    curve.reactive_power_max = [1.0]
    points: np.ndarray = get_capability_points(curve=curve, source=dgs_dev.ElmSym(), snom=10.0)
    assert points.tolist() == [[0.0, -1.0, 1.0]]


def _open_with_nominal_frequency(frequency: str, folder: Path) -> MultiCircuit:
    """Open a small repository DGS after rewriting the ``frnom`` of its ElmNet.

    :param frequency: Text written in the ``frnom`` column.
    :param folder: Temporary folder receiving the rewritten file.
    :return: Opened circuit.
    """
    text: str = (DGS_FOLDER / "SinglePhasePowerGroundedStar.dgs").read_bytes().decode("utf-8")
    lines: List[str] = text.split("\n")
    header: int = [index for index, line in enumerate(lines) if line.startswith("$$ElmNet;")][0]
    fields: List[str] = lines[header + 1].split(";")
    fields[4] = frequency
    lines[header + 1] = ";".join(fields)
    path: Path = folder / "frequency.dgs"
    path.write_bytes("\n".join(lines).encode("utf-8"))
    return FileOpen(file_name=str(path), options=FileOpenOptions(file_type=FileType.DGS)).open()


@pytest.mark.parametrize("frnom, expected", [("60", 60.0), ("0", 50.0)])
def test_elmnet_frequency_owns_the_system_frequency(tmp_path: Path, frnom: str, expected: float) -> None:
    """Take the system frequency from the ElmNet, and refuse a null one.

    :param tmp_path: Temporary folder fixture.
    :param frnom: Text written in the ``frnom`` column.
    :param expected: Expected system frequency in Hz.
    :return: None.
    """
    assert _open_with_nominal_frequency(frnom, tmp_path).fBase == expected


def test_every_machine_takes_the_nominal_frequency() -> None:
    """Give generators and batteries the same nominal frequency.

    :return: None.
    """
    grid: MultiCircuit = MultiCircuit()
    bus: Bus = Bus(name="Bus")
    grid.add_bus(bus)
    generator: Generator = Generator(name="Machine", freq=50.0)
    battery: Battery = Battery(name="Storage")
    grid.add_generator(bus=bus, api_obj=generator)
    grid.add_battery(bus=bus, api_obj=battery)
    set_generators_nominal_frequency(grid=grid, frequency=60.0)
    assert generator.freq == 60.0
    assert battery.freq == 60.0


def _build_unbuildable_block(name: str) -> Block:
    """Build a block that declares a generator interface but cannot build a model.

    :param name: Block name.
    :return: Block rejected by the template setters.
    """
    block: Block = Block(name=name)
    block.in_vars = [Var(name="Vm", reference=VarPowerFlowReferenceType.Vm),
                     Var(name="Va", reference=VarPowerFlowReferenceType.Va)]
    block.external_mapping = {VarPowerFlowReferenceType.P: Var(name="Pg"), VarPowerFlowReferenceType.Q: Var(name="Qg")}
    block.out_vars = None
    return block


def test_rejected_rms_template_is_not_left_on_its_host() -> None:
    """Leave the host empty when its RMS template cannot build a model.

    :return: None.
    """
    host: Generator = Generator(name="Host")
    host.set_var_factory(VarFactory())
    template: RmsModelTemplate = RmsModelTemplate(name="Broken")
    template.block = _build_unbuildable_block("Broken")
    with pytest.raises((TypeError, ValueError, KeyError)):
        assign_import_template(host, template)
    assert host.rms_template is None


class _UnattachableGenerator(Generator):
    """Generator whose bus refuses the attachment that follows the model publication."""

    @property
    def bus(self) -> Bus:
        """Refuse every read of the connection bus.

        :return: Never returns.
        """
        raise ValueError("Bus refuses the attachment")

    @bus.setter
    def bus(self, val: Bus | None) -> None:
        """Ignore the connection bus.

        :param val: Connection bus.
        :return: None.
        """
        pass


def test_rejected_emt_template_restores_the_previous_model() -> None:
    """Bring back the previous EMT model when attaching the new one fails.

    The EMT setter publishes the new model before it attaches it to the bus.

    :return: None.
    """
    host: Generator = _UnattachableGenerator(name="Host")
    host.set_var_factory(VarFactory())
    previous_model: Block = host.emt_model
    template: EmtModelTemplate = EmtModelTemplate(name="Unattachable")
    template.block = Block(name="Unattachable")
    with pytest.raises(ValueError):
        assign_import_template(host, template)
    assert host.emt_template is None
    assert host.emt_model is previous_model


def test_host_rejection_warns_and_retires_the_template() -> None:
    """Report a rejected template and keep it out of the assignable catalogue.

    :return: None.
    """
    grid: MultiCircuit = MultiCircuit()
    bus: Bus = Bus(name="Bus")
    grid.add_bus(bus)
    host: Generator = Generator(name="Host", idtag="GEN_FID")
    grid.add_generator(bus=bus, api_obj=host)
    logger: Logger = Logger()
    importer: DynamicModelImport = DynamicModelImport(DgsCircuit(), grid, DynamicSimulationMode.RMS, logger)
    template: RmsModelTemplate = RmsModelTemplate(name="Broken")
    template.block = _build_unbuildable_block("Broken")
    template.tpe = DeviceType.GeneratorDevice
    activated: bool = importer._activate_dgs_direct_template(
        template_obj=template,
        host_identity=("GEN_FID", DeviceType.GeneratorDevice, "ElmGenstat", "Host"),
        native_kind=None,
    )
    assert not activated
    assert host.rms_template is None
    assert template.tpe == DeviceType.DynamicModelHostDevice
    assert any("rejected its template" in entry.msg for entry in logger.entries)


def test_gb_out_of_service_branches_do_not_conduct_in_rms() -> None:
    """An outserv branch keeps its RMS shell with conduction status u = 0, so it carries no power at t = 0.

    :return: None.
    """
    path: Path = DGS_FOLDER / "gb_reduced_complete_static_dynamic.dgs"
    grid: MultiCircuit = FileOpen(
        file_name=str(path),
        options=FileOpenOptions(
            file_type=FileType.DGS,
            dgs_use_dynamic_information=True,
            dgs_dynamic_simulation_mode=DynamicSimulationMode.RMS,
        ),
    ).open()
    status: Dict[bool, List[float]] = dict(((True, list()), (False, list())))
    for branch in grid.get_branches_iter(add_vsc=False, add_hvdc=False, add_switch=True):
        for block in branch.rms_model.get_all_blocks():
            for parameter, value in block.event_dict.items():
                if parameter.name == "u":
                    status[bool(branch.active)].append(float(value.value))
    assert len(status[False]) > 0  # the export has out-of-service transformers
    assert set(status[False]) == {0.0}
    assert set(status[True]) == {1.0}
