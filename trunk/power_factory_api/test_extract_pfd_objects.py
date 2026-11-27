"""End-to-end checks for the experimental PFD to DGS extraction."""

from VeraGridEngine.IO.dgs.devices.dgs_circuit import DgsCircuit
from VeraGridEngine.IO.dgs.parser.equipment.dgs_circuit_construction import build_typcab_catalogue
from VeraGridEngine.IO.dgs.parser.equipment.dgs_injection_conversions import extract_shunt_gb
from VeraGridEngine.IO.dgs.devices.dgs_events import DgsEventDeclaration, DgsEventKind, DgsEventOrigin



from pathlib import Path
from collections import Counter
import csv
import io
import math
import struct
from typing import Any

from trunk.power_factory_api.extract_pfd_objects import Field, Schema, collect_pfd_library_subtree, decode_pfd_text, match_pfd_library_references, pfd_cable_core_properties, pfd_cable_outer_diameter, pfd_cable_sheath_resistivity, pfd_line_to_ground_voltage, pfd_shunt_connection, pfd_shunt_neutral, pfd_to_dgs_circuit, read_arrangement_data, read_dip_logic, read_discrete_scale, read_dpl, read_dsl_tail, read_electrical_matrix_data, read_electrical_type_data, read_event_folder, read_external_reference_table, read_fixed_references, read_format_selection, read_generator_references, read_graphic_layer, read_level_visibility, read_monitor_data, read_objects, read_pfd_identity_table, read_pfd_reference_tail, read_characteristic_matrix, read_outage_data, read_plot_data, read_plot_presentation, read_project_folder, read_python_command, read_recloser_data, read_relay_references, read_relay_type, read_result_data, read_protection_data, read_scheme_data, read_selection_data, read_source_root, read_subset_data, read_symbol_data, read_title_settings, read_typcab_fixed_arrays, read_typcabmult_fixed_arrays, read_visual_text_format, read_window_path, resolve_pfd_library_objects, validate_empty_extension
from trunk.power_factory_api.extract_pfd_objects import decode_pfd, read_schemas, read_elmfolder_data, read_load_shedding_type, read_external_data_manager, read_tower_references, read_variable_text, read_external_model, read_model_type, pfd_objects_to_dgs_circuit
from trunk.power_factory_api.extract_pfd_objects import log_pfd_diagnostics
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.IO.dgs.devices.dgs_circuit import DgsUnmappedObject
from VeraGridEngine.IO.dgs.dgs_to_veragrid import dgs_to_circuit

import VeraGridEngine.IO.dgs.devices as dgs_dev











































from VeraGridEngine.IO.file_open import FileOpen
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowDriver
from VeraGridEngine.Simulations.PowerFlow.power_flow_options import PowerFlowOptions


def test_psse_and_phase_balance_commands(tmp_path: Path) -> None:
    """Preserve command paths, references and phase balance settings.

    :param tmp_path: Directory for the DGS round trip.
    :return: None.
    """
    names: list[tuple[str, int]] = [("rawname", 307), ("seqname", 307), ("dynname", 307),
                                    ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                    ("targpath", 400), ("charact", 500)]
    schema: Schema = Schema("ComPsse", [Field(name, kind, 0, 0) for name, kind in names])
    payload: bytes = struct.pack("<I", 5) + b"a.raw" + struct.pack("<IIIQQ", 0, 0, 0, 7, 8)
    fields: dict[str, Any] | None = read_electrical_matrix_data(payload, 0, len(payload), schema)
    assert fields is not None and fields["rawname"] == "a.raw" and fields["targpath"] == "8"
    assert read_electrical_matrix_data(payload[:-1], 0, len(payload) - 1, schema) is None
    balance_names: list[tuple[str, int]] = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                            ("startElm", 400), ("fixedElts", 400), ("charact", 500)]
    balance_schema: Schema = Schema("ComBalance", [Field(name, kind, 0, 0) for name, kind in balance_names])
    balance_payload: bytes = struct.pack("<IQQQ", 0, 7, 9, 10)
    balance_fields: dict[str, Any] | None = read_electrical_matrix_data(
        balance_payload, 0, len(balance_payload), balance_schema)
    assert balance_fields is not None and balance_fields["startElm"] == "9" and balance_fields["fixedElts"] == "10"
    assert read_electrical_matrix_data(balance_payload[:-1], 0, len(balance_payload) - 1, balance_schema) is None
    assert read_electrical_matrix_data(struct.pack("<I", 1) + b"x" + balance_payload[4:], 0,
                                       len(balance_payload) + 1, balance_schema) is None
    circuit: DgsCircuit = DgsCircuit()
    psse: dgs_dev.ComPsse = dgs_dev.ComPsse()
    psse.ID = "1"
    psse.rawname = "a.raw"
    psse.targpath = "8"
    balance: dgs_dev.ComBalance = dgs_dev.ComBalance()
    balance.ID = "2"
    balance.startElm = "9"
    balance.mutationRate = 0.1
    circuit.compsses.append(psse)
    circuit.combalances.append(balance)
    path: Path = tmp_path / "commands.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.compsses[0].rawname == "a.raw" and restored.compsses[0].targpath == "8"
    assert restored.combalances[0].startElm == "9" and restored.combalances[0].mutationRate == 0.1


def test_pfd_diagnostic_counts_and_missing_targets() -> None:
    """Identify unmapped classes and distinguish present and missing targets.

    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    curve: dgs_dev.ChaVec = dgs_dev.ChaVec()
    curve.ID = "1"
    curve.scale = "99"
    circuit.chavecs.append(curve)
    circuit.unmapped_objects.append(DgsUnmappedObject("2", "", "UnknownType", dict(), 0))
    circuit.pfd_external_references["99"] = "Database.IntFolder\\Scale.TriFreq"
    circuit.pfd_external_references["2"] = "Database.IntFolder\\Present.UnknownType"
    log_pfd_diagnostics(circuit, {"1", "2"})
    assert any(entry.msg == "PFD unmapped object class" and entry.device_class == "UnknownType"
               and entry.value == "1" for entry in circuit.logger.entries)
    assert any(entry.msg == "PFD object reference is unresolved" and entry.device == "1"
               and entry.device_property == "scale" and entry.value == "99"
               and entry.expected_value.endswith("Scale.TriFreq") for entry in circuit.logger.entries)
    assert any(entry.msg == "PFD unresolved references" and entry.value == "1" for entry in circuit.logger.entries)
    assert not any(entry.msg == "PFD external reference is unresolved" and entry.device == "2"
                   for entry in circuit.logger.entries)


def test_registered_dgs_classes_preserve_identity() -> None:
    """Require every registered source class to serialize its identity.

    :return: None.
    """
    for element_class in DgsCircuit.ELEMENT_CLASS_BY_KIND.values():
        assert any(prop.py_name == "ID" for prop in element_class.properties_list), element_class.__name__
        if "fold_id" in element_class.__slots__:
            assert any(prop.py_name == "fold_id" for prop in element_class.properties_list), element_class.__name__
        else:
            pass


def test_text_after_arrays_requires_valid_record() -> None:
    """Decode text only if array sizes and all trailing references validate.

    :return: None.
    """
    entries: list[tuple[str, int]] = [("values", 300), ("matrix", 301), ("desc", 302),
                                      ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                      ("bus1", 400), ("refs", 401), ("charact", 500)]
    schema: Schema = Schema("Synthetic", [Field(name, kind, 0, 0) for name, kind in entries])
    payload: bytes = (struct.pack("<IdIIdI", 1, 2.0, 1, 1, 3.0, 4) + b"test"
                      + struct.pack("<IQQIQ", 0, 9, 3, 1, 4))
    assert read_variable_text(payload, 0, len(payload), schema, {3, 4}) == {
        "values": [2.0], "matrix": [[3.0]], "matrix:SIZECOL": 1, "desc": "test", "root_id": "9", "bus1": "3", "refs": ["4"]}
    assert read_variable_text(payload[:-1], 0, len(payload) - 1, schema, {3, 4}) is None
    assert read_variable_text(payload, 0, len(payload), schema, {3}) is None
    oversized: bytes = payload[:12] + struct.pack("<II", 0xffffffff, 0) + payload[20:]
    assert read_variable_text(oversized, 0, len(oversized), schema, {3, 4}) is None
    negative_offset: Schema = Schema("Synthetic", [Field("values", 300, 0, -1)])
    assert read_variable_text(payload, 0, len(payload), negative_offset, {3, 4}) is None
    characteristic_schema: Schema = Schema("ChaVec", [Field(name, kind, 0, 0) for name, kind in
                                                       (("vector", 300), ("root_id", 400), ("fold_id", 400),
                                                        ("scale", 400), ("charact", 500))])
    characteristic_payload: bytes = struct.pack("<IdQQ", 1, 2.5, 9, 3)
    characteristic_fields: dict[str, Any] | None = read_variable_text(
        characteristic_payload, 0, len(characteristic_payload), characteristic_schema, {3})
    assert characteristic_fields == {"vector": [2.5], "root_id": "9", "scale": "3"}
    source_data: bytes = struct.pack("<I", len(characteristic_payload)) + characteristic_payload
    records: list[dict[str, Any]] = [{"id": 1, "class_id": 1, "class_name": "ChaVec", "offset": 4,
                                     "parent_id": 0, "attributes": {"loc_name": "unknown scale"}}]
    converted: DgsCircuit = pfd_objects_to_dgs_circuit(source_data, {1: characteristic_schema}, records, None)
    assert converted.chavecs[0].vector == [2.5] and converted.chavecs[0].scale == "3"
    assert converted.chavecs[0].root_id == "9" and converted.chavecs[0].raw_pfd_payload is None
    assert "PFD characteristic scale reference is not identified" in str(converted.logger)
    malformed_payload: bytes = struct.pack("<I", 0xffffffff) + characteristic_payload[4:]
    malformed_source: bytes = struct.pack("<I", len(malformed_payload)) + malformed_payload
    malformed_circuit: DgsCircuit = pfd_objects_to_dgs_circuit(malformed_source, {1: characteristic_schema}, records, None)
    assert malformed_circuit.chavecs[0].vector == []
    assert malformed_circuit.chavecs[0].raw_pfd_payload == malformed_payload
    assert "PFD characteristic scale reference is not identified" not in str(malformed_circuit.logger)
    empty_payload: bytes = struct.pack("<IQQ", 0, 0, 3)
    empty_source: bytes = struct.pack("<I", len(empty_payload)) + empty_payload
    empty_circuit: DgsCircuit = pfd_objects_to_dgs_circuit(empty_source, {1: characteristic_schema}, records, None)
    assert empty_circuit.chavecs[0].vector == [] and empty_circuit.chavecs[0].scale == "3"
    assert empty_circuit.chavecs[0].root_id is None and empty_circuit.chavecs[0].raw_pfd_payload is None
    assert "PFD characteristic scale reference is not identified" in str(empty_circuit.logger)
    truncated_payload: bytes = characteristic_payload[:-1]
    truncated_source: bytes = struct.pack("<I", len(truncated_payload)) + truncated_payload
    truncated_circuit: DgsCircuit = pfd_objects_to_dgs_circuit(truncated_source, {1: characteristic_schema}, records, None)
    assert truncated_circuit.chavecs[0].raw_pfd_payload == truncated_payload
    assert "PFD characteristic scale reference is not identified" not in str(truncated_circuit.logger)


def test_electrical_extra_vectors_round_trip(tmp_path: Path) -> None:
    """Retain line impedance and generator reactive-cost vectors.

    :param tmp_path: Temporary output directory.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    line: dgs_dev.ElmLne = dgs_dev.ElmLne()
    line.ID = "1"
    line.pfd_vectors = {"Rsvec": [1.5, 2.5], "Lsvec": [3.5]}
    circuit.elmlnes.append(line)
    machine: dgs_dev.ElmSym = dgs_dev.ElmSym()
    machine.ID = "2"
    machine.pfd_vectors = {"cpower_Q": [1.0, 2.0], "ccost_Q": [3.0], "vecBreakpointsQ": [4.0]}
    circuit.elmsyms.append(machine)
    static_generator: dgs_dev.ElmGenstat = dgs_dev.ElmGenstat()
    static_generator.ID = "3"
    static_generator.pfd_vectors = {"cpower_Q": [5.0], "ccost_Q": [6.0], "vecBreakpointsQ": [7.0]}
    circuit.elmgenstats.append(static_generator)
    capacitor: dgs_dev.ElmScap = dgs_dev.ElmScap()
    capacitor.ID = "4"
    capacitor.desc = "capacitor; description\nsecond line"
    capacitor.cimRdfId = "capacitor-cim"
    capacitor.pfd_vectors = {"Im": [0.0, 1.0], "Vm": [2.0, 3.0]}
    circuit.elmscaps.append(capacitor)
    reactor: dgs_dev.ElmSind = dgs_dev.ElmSind()
    reactor.ID = "5"
    reactor.desc = "reactor description"
    reactor.cimRdfId = "reactor-cim"
    reactor.pfd_vectors = {"satcur": [1.0, 2.0], "satflux": [3.0, 4.0]}
    circuit.elmsinds.append(reactor)
    motor_type: dgs_dev.TypAsmo = dgs_dev.TypAsmo()
    motor_type.ID = "6"
    motor_type.pfd_vectors = {"tab_w": [0.5, 1.0], "tab_Tpu": [0.2, 0.3], "satV": [1.0]}
    circuit.typasmos.append(motor_type)
    output: Path = tmp_path / "electrical_vectors.dgs"
    circuit.write_dgs(str(output))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(output))
    assert restored.elmlnes[0].pfd_vectors == line.pfd_vectors
    assert restored.elmsyms[0].pfd_vectors == machine.pfd_vectors
    assert restored.elmgenstats[0].pfd_vectors == static_generator.pfd_vectors
    assert restored.elmscaps[0].pfd_vectors == capacitor.pfd_vectors
    assert restored.elmsinds[0].pfd_vectors == reactor.pfd_vectors
    assert restored.elmscaps[0].desc == capacitor.desc and restored.elmscaps[0].cimRdfId == "capacitor-cim"
    assert restored.elmsinds[0].desc == reactor.desc and restored.elmsinds[0].cimRdfId == "reactor-cim"
    assert restored.typasmos[0].pfd_vectors == motor_type.pfd_vectors


def test_electrical_extra_vectors_from_pfd() -> None:
    """Decode line and generator vectors from variable-length PFD records.

    :return: None.
    """
    line_schema: Schema = Schema("ElmLne", [Field("Rsvec", 300, 0, 0), Field("Lsvec", 300, 0, 0)])
    generator_schema: Schema = Schema("ElmGenstat", [Field("cpower_Q", 300, 0, 0),
                                                     Field("ccost_Q", 300, 0, 0),
                                                     Field("vecBreakpointsQ", 300, 0, 0)])
    line_payload: bytes = struct.pack("<IdId", 1, 1.5, 1, 2.5)
    generator_payload: bytes = struct.pack("<IdIdId", 1, 3.5, 1, 4.5, 1, 5.5)
    source_data: bytes = (struct.pack("<I", len(line_payload)) + line_payload
                          + struct.pack("<I", len(generator_payload)) + generator_payload)
    records: list[dict[str, Any]] = [
        {"id": 1, "class_id": 1, "class_name": "ElmLne", "offset": 4, "parent_id": 0,
         "attributes": {"loc_name": "line"}},
        {"id": 2, "class_id": 2, "class_name": "ElmGenstat", "offset": len(line_payload) + 8, "parent_id": 0,
         "attributes": {"loc_name": "generator"}},
    ]
    circuit: DgsCircuit = pfd_objects_to_dgs_circuit(source_data, {1: line_schema, 2: generator_schema}, records, None)
    assert circuit.elmlnes[0].pfd_vectors == {"Rsvec": [1.5], "Lsvec": [2.5]}
    assert circuit.elmgenstats[0].pfd_vectors == {"cpower_Q": [3.5], "ccost_Q": [4.5], "vecBreakpointsQ": [5.5]}


def test_valve_pfd_references(tmp_path: Path) -> None:
    """Retain valve source text and terminal references.

    :param tmp_path: Temporary output directory.
    :return: None.
    """
    entries: list[tuple[str, int]] = [("desc", 302), ("dataExtBlob", 303), ("root_id", 400),
                                      ("fold_id", 400), ("bus1", 400), ("bus2", 400), ("charact", 500)]
    schema: Schema = Schema("ElmValve", [Field(name, kind, 0, 0) for name, kind in entries])
    payload: bytes = struct.pack("<I4sIQQQ", 4, b"test", 0, 1, 1, 1)
    source_data: bytes = struct.pack("<I", len(payload)) + payload
    records: list[dict[str, Any]] = [{"id": 1, "class_id": 1, "class_name": "ElmValve", "offset": 4,
                                     "parent_id": 0, "attributes": {"loc_name": "valve"}}]
    circuit: DgsCircuit = pfd_objects_to_dgs_circuit(source_data, {1: schema}, records, None)
    valve: dgs_dev.ElmValve = circuit.elmvalves[0]
    assert valve.desc == "test" and valve.root_id == valve.bus1 == valve.bus2 == "1"
    output: Path = tmp_path / "valve.dgs"
    circuit.write_dgs(str(output))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(output))
    assert restored.elmvalves[0].desc == "test" and restored.elmvalves[0].bus1 == "1"
    assert restored.elmvalves[0].bus2 == "1"


def test_voltage_source_pfd_references(tmp_path: Path) -> None:
    """Retain voltage-source text, vectors and scalar PFD references.

    :param tmp_path: Temporary output directory.
    :return: None.
    """
    entries: list[tuple[str, int]] = [("ifreqs", 300), ("desc", 302), ("root_id", 400),
                                      ("fold_id", 400), ("bus1", 400), ("fcharR1", 400),
                                      ("p_uctrl", 400), ("charact", 500)]
    schema: Schema = Schema("ElmVac", [Field(name, kind, 0, 0) for name, kind in entries])
    payload: bytes = struct.pack("<IdI4sQQQQ", 1, 50.0, 4, b"test", 1, 1, 1, 1)
    source_data: bytes = struct.pack("<I", len(payload)) + payload
    records: list[dict[str, Any]] = [{"id": 1, "class_id": 1, "class_name": "ElmVac", "offset": 4,
                                     "parent_id": 0, "attributes": {"loc_name": "voltage source", "usetp2": 0.3,
                                                                      "Ksf": 2.5, "GPSlat": -12.5}}]
    circuit: DgsCircuit = pfd_objects_to_dgs_circuit(source_data, {1: schema}, records, None)
    source: dgs_dev.ElmVac = circuit.elmvacs[0]
    assert source.pfd_vectors["ifreqs"] == [50.0] and source.desc == "test"
    assert source.usetp2 == 0.3 and source.Ksf == 2.5 and source.GPSlat == -12.5
    assert source.root_id == source.bus1 == source.fcharR1 == source.p_uctrl == "1"
    output: Path = tmp_path / "voltage_source_references.dgs"
    circuit.write_dgs(str(output))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(output))
    assert restored.elmvacs[0].root_id == restored.elmvacs[0].bus1 == "1"
    assert restored.elmvacs[0].fcharR1 == restored.elmvacs[0].p_uctrl == "1"
    assert restored.elmvacs[0].usetp2 == 0.3 and restored.elmvacs[0].Ksf == 2.5
    assert restored.elmvacs[0].GPSlat == -12.5


def test_switch_type_pfd_vectors(tmp_path: Path) -> None:
    """Retain switch envelope and protection curves from PFD through DGS.

    :param tmp_path: Temporary output directory.
    :return: None.
    """
    entries: list[tuple[str, int]] = [("time_Env", 300), ("v_Env", 300), ("Im", 300), ("Vm", 300),
                                      ("desc", 302), ("root_id", 400), ("fold_id", 400), ("charact", 500)]
    schema: Schema = Schema("TypSwitch", [Field(name, kind, 0, 0) for name, kind in entries])
    payload: bytes = struct.pack("<IdIdIdIdI4sQ", 1, 1.0, 1, 2.0, 1, 3.0, 1, 4.0, 4, b"test", 0)
    source_data: bytes = struct.pack("<I", len(payload)) + payload
    records: list[dict[str, Any]] = [{"id": 1, "class_id": 1, "class_name": "TypSwitch", "offset": 4,
                                     "parent_id": 0, "attributes": {"loc_name": "switch"}}]
    circuit: DgsCircuit = pfd_objects_to_dgs_circuit(source_data, {1: schema}, records, None)
    assert circuit.typswitches[0].pfd_vectors == {"time_Env": [1.0], "v_Env": [2.0], "Im": [3.0], "Vm": [4.0]}
    assert circuit.typswitches[0].desc == "test"
    malformed_payload: bytes = struct.pack("<I", 0xffffffff) + payload[4:]
    malformed_source: bytes = struct.pack("<I", len(malformed_payload)) + malformed_payload
    malformed_circuit: DgsCircuit = pfd_objects_to_dgs_circuit(malformed_source, {1: schema}, records, None)
    assert malformed_circuit.typswitches[0].raw_pfd_payload == malformed_payload
    malformed_circuit.write_dgs(str(tmp_path / "opaque_switch.dgs"))
    assert "instrument, switch, valve or series-capacitor data cannot be serialized" in str(malformed_circuit.logger)
    output: Path = tmp_path / "switch_type.dgs"
    circuit.write_dgs(str(output))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(output))
    assert restored.typswitches[0].pfd_vectors == circuit.typswitches[0].pfd_vectors
    assert restored.typswitches[0].desc == "test"


def test_reactor_and_motor_type_pfd_vectors(tmp_path: Path) -> None:
    """Decode and round-trip reactor and motor-type characteristic vectors.

    :param tmp_path: Temporary output directory.
    :return: None.
    """
    for class_name, names in (("ElmSind", ("satcur", "satflux")), ("TypAsmo", ("tab_w", "tab_Tpu"))):
        schema: Schema = Schema(class_name, [Field(name, 300, 0, 0) for name in names])
        payload: bytes = struct.pack("<I2dId", 2, 1.0, 2.0, 1, 3.0)
        source_data: bytes = struct.pack("<I", len(payload)) + payload
        records: list[dict[str, Any]] = [{"id": 1, "class_id": 1, "class_name": class_name, "offset": 4,
                                         "parent_id": 0, "attributes": {"loc_name": "device"}}]
        circuit: DgsCircuit = pfd_objects_to_dgs_circuit(source_data, {1: schema}, records, None)
        if class_name == "ElmSind":
            assert circuit.elmsinds[0].pfd_vectors == {"satcur": [1.0, 2.0], "satflux": [3.0]}
        else:
            assert circuit.typasmos[0].pfd_vectors == {"tab_w": [1.0, 2.0], "tab_Tpu": [3.0]}
        output: Path = tmp_path / f"{class_name}.dgs"
        circuit.write_dgs(str(output))
        restored: DgsCircuit = DgsCircuit()
        restored.parse_dgs(str(output))
        if class_name == "ElmSind":
            assert restored.elmsinds[0].pfd_vectors == circuit.elmsinds[0].pfd_vectors
        else:
            assert restored.typasmos[0].pfd_vectors == circuit.typasmos[0].pfd_vectors


def test_induction_machine_variable_fields(tmp_path: Path) -> None:
    """Retain induction-machine vectors, matrix and reference arrays.

    :param tmp_path: Temporary output directory.
    :return: None.
    """
    entries: list[tuple[str, int]] = [("chr_p", 300), ("chr_slip", 300), ("mdTradd", 301),
                                      ("root_id", 400), ("fold_id", 400), ("pCharYrMW", 401),
                                      ("pCharYrWS", 401), ("charact", 500)]
    schema: Schema = Schema("ElmAsm", [Field(name, kind, 0, 0) for name, kind in entries])
    payload: bytes = struct.pack("<IdIdII2dQIQIQQ", 1, 2.0, 1, 0.1, 1, 2, 3.0, 4.0, 0, 1, 1, 2, 0, 1)
    source_data: bytes = struct.pack("<I", len(payload)) + payload
    records: list[dict[str, Any]] = [{"id": 1, "class_id": 1, "class_name": "ElmAsm", "offset": 4,
                                     "parent_id": 0, "attributes": {"loc_name": "machine"}}]
    circuit: DgsCircuit = pfd_objects_to_dgs_circuit(source_data, {1: schema}, records, None)
    machine: dgs_dev.ElmAsm = circuit.elmasms[0]
    assert machine.pfd_vectors == {"chr_p": [2.0], "chr_slip": [0.1]}
    assert machine.pfd_matrices["mdTradd"] == [[3.0, 4.0]]
    assert machine.pCharYrMW == ["1"] and machine.pCharYrWS == [None, "1"]
    malformed_payload: bytes = struct.pack("<I", 0xffffffff) + payload[4:]
    malformed_source: bytes = struct.pack("<I", len(malformed_payload)) + malformed_payload
    malformed_circuit: DgsCircuit = pfd_objects_to_dgs_circuit(malformed_source, {1: schema}, records, None)
    assert malformed_circuit.elmasms[0].raw_pfd_payload == malformed_payload
    malformed_circuit.write_dgs(str(tmp_path / "opaque_induction_machine.dgs"))
    assert "induction-machine or reactor data cannot be serialized" in str(malformed_circuit.logger)
    output: Path = tmp_path / "induction_machine.dgs"
    circuit.write_dgs(str(output))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(output))
    assert restored.elmasms[0].pfd_vectors == machine.pfd_vectors
    assert restored.elmasms[0].pfd_matrices == machine.pfd_matrices
    assert restored.elmasms[0].pCharYrMW == machine.pCharYrMW and restored.elmasms[0].pCharYrWS == machine.pCharYrWS
    empty_machine: dgs_dev.ElmAsm = dgs_dev.ElmAsm()
    empty_machine.ID = "2"
    empty_machine.pfd_matrices["mdTradd"] = []
    empty_machine.pfd_matrix_columns["mdTradd"] = 3
    circuit.elmasms.append(empty_machine)
    circuit.write_dgs(str(output))
    restored = DgsCircuit()
    restored.parse_dgs(str(output))
    assert restored.elmasms[1].pfd_matrices["mdTradd"] == []
    assert restored.elmasms[1].pfd_matrix_columns["mdTradd"] == 3
    malformed: dgs_dev.ElmAsm = dgs_dev.ElmAsm.parse_line("3;0;999999999", {
        "ID": 0, "mdTradd:SIZEROW": 1, "mdTradd:SIZECOL": 2})
    assert malformed.pfd_matrices["mdTradd"] == [] and not malformed.pfd_matrix_columns
    malformed_capability: dgs_dev.ChaMat = dgs_dev.ChaMat.parse_line("4;0;999999999", {
        "ID": 0, "matrix:SIZEROW": 1, "matrix:SIZECOL": 2})
    assert malformed_capability.matrix_SIZECOL == 0
    malformed_line: dgs_dev.ElmLne = dgs_dev.ElmLne.parse_line("5;0;999999999", {
        "ID": 0, "tmat:SIZEROW": 1, "tmat:SIZECOL": 2})
    malformed_shunt: dgs_dev.ElmShnt = dgs_dev.ElmShnt.parse_line("6;0;999999999", {
        "ID": 0, "mTaps:SIZEROW": 1, "mTaps:SIZECOL": 2})
    malformed_transformer: dgs_dev.ElmTr2 = dgs_dev.ElmTr2.parse_line("7;0;999999999", {
        "ID": 0, "coldloadtab2:SIZEROW": 1, "coldloadtab2:SIZECOL": 2})
    assert malformed_line.tmat_SIZECOL == 0
    assert malformed_shunt.pfd_matrix_columns["mTaps"] == 0
    assert malformed_transformer.pfd_matrix_columns["coldloadtab2"] == 0


def test_instrument_transformer_taps(tmp_path: Path) -> None:
    """Retain all instrument transformer taps through conversion and export.

    :param tmp_path: Temporary output directory.
    :return: None.
    """
    entries: list[tuple[str, int]] = [("primtaps", 300), ("sectaps", 300), ("root_id", 400),
                                      ("fold_id", 400), ("charact", 500)]
    schema: Schema = Schema("TypCt", [Field(name, kind, 0, 0) for name, kind in entries])
    payload: bytes = struct.pack("<I3dIdQ", 3, 200.0, 400.0, 600.0, 1, 1.0, 0)
    source_data: bytes = struct.pack("<I", len(payload)) + payload
    records: list[dict[str, Any]] = [{"id": 1, "class_id": 1, "class_name": "TypCt", "offset": 4,
                                     "parent_id": 0, "attributes": {"loc_name": "current transformer"}}]
    circuit: DgsCircuit = pfd_objects_to_dgs_circuit(source_data, {1: schema}, records, None)
    assert circuit.typcts[0].primtaps == [200.0, 400.0, 600.0] and circuit.typcts[0].sectaps == [1.0]
    malformed_payload: bytes = struct.pack("<I", 0xffffffff) + payload[4:]
    malformed_source: bytes = struct.pack("<I", len(malformed_payload)) + malformed_payload
    malformed_circuit: DgsCircuit = pfd_objects_to_dgs_circuit(malformed_source, {1: schema}, records, None)
    assert malformed_circuit.typcts[0].raw_pfd_payload == malformed_payload
    malformed_circuit.write_dgs(str(tmp_path / "opaque_instrument.dgs"))
    assert "instrument, switch, valve or series-capacitor data cannot be serialized" in str(malformed_circuit.logger)
    voltage_type: dgs_dev.TypVt = dgs_dev.TypVt()
    voltage_type.ID = "2"
    voltage_type.primtaps = [400.0, None, 1000.0]
    voltage_type.desc = "voltage; transformer\nsecond line"
    voltage_type.typemetadata_version = "v001.0"
    circuit.typvts.append(voltage_type)
    output: Path = tmp_path / "instrument_taps.dgs"
    circuit.write_dgs(str(output))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(output))
    assert restored.typcts[0].primtaps == [200.0, 400.0, 600.0] and restored.typcts[0].sectaps == [1.0]
    assert restored.typvts[0].primtaps == [400.0, None, 1000.0]
    assert restored.typvts[0].desc == voltage_type.desc
    assert restored.typvts[0].typemetadata_version == "v001.0"
    empty_current: dgs_dev.TypCt = dgs_dev.TypCt.parse_line("3;0;0", {"ID": 0, "primtaps:SIZEROW": 1, "sectaps:SIZEROW": 2})
    assert empty_current.primtaps == [] and empty_current.sectaps == []
    malformed_voltage: dgs_dev.TypVt = dgs_dev.TypVt.parse_line("4;999999999;400", {
        "ID": 0, "primtaps:SIZEROW": 1, "primtaps:0": 2})
    assert malformed_voltage.primtaps == []


def test_station_controller_pfd_shunt_references(tmp_path: Path) -> None:
    """Retain ordered controller and shunt references from a PFD record.

    :param tmp_path: Temporary output directory.
    :return: None.
    """
    entries: list[tuple[str, int]] = [("vqq", 300), ("root_id", 400), ("fold_id", 400),
                                      ("psym", 401), ("pshunts", 401), ("charact", 500)]
    schema: Schema = Schema("ElmStactrl", [Field(name, kind, 0, 0) for name, kind in entries])
    payload: bytes = struct.pack("<IdQIQIQQ", 1, 1.0, 0, 1, 1, 2, 0, 1)
    source_data: bytes = struct.pack("<I", len(payload)) + payload
    records: list[dict[str, Any]] = [{"id": 1, "class_id": 1, "class_name": "ElmStactrl", "offset": 4,
                                     "parent_id": 0, "attributes": {"loc_name": "controller"}}]
    circuit: DgsCircuit = pfd_objects_to_dgs_circuit(source_data, {1: schema}, records, None)
    assert circuit.elmstactrls[0].psym == ["1"] and circuit.elmstactrls[0].pshunts == [None, "1"]
    output: Path = tmp_path / "controller.dgs"
    circuit.write_dgs(str(output))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(output))
    assert restored.elmstactrls[0].pshunts == [None, "1"]


def test_external_model_payload(tmp_path: Path) -> None:
    """Retain binary model attributes and ordered object references.

    :param tmp_path: Temporary DGS directory.
    :return: None.
    """
    entries: list[tuple[str, int]] = [("arrayName", 302), ("desc", 302), ("checksum", 302), ("attrs", 303),
                                     ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400), ("typ_id", 400),
                                     ("arrayObject", 401), ("charact", 500), ("contents", 500)]
    schema: Schema = Schema("ElmMdl", [Field(name, kind, 0, 0) for name, kind in entries])
    payload: bytes = (struct.pack("<I", 1) + b"x" + struct.pack("<I", 4) + b"note" + struct.pack("<I", 0)
                      + struct.pack("<I", 3) + b"[1]" + struct.pack("<IQQIQQ", 0, 9, 2, 2, 3, 0))
    decoded: dict[str, Any] | None = read_external_model(payload, 0, len(payload), schema, {2, 3})
    assert decoded is not None and decoded["attrs"] == b"[1]" and decoded["arrayObject"] == ["3", None]
    assert decoded["root_id"] == "9" and decoded["typ_id"] == "2" and decoded["desc"] == "note"
    assert read_external_model(payload[:-1], 0, len(payload) - 1, schema, {2, 3}) is None
    assert read_external_model(payload, 0, len(payload), schema, {2}) is None
    bad_offset: Schema = Schema("ElmMdl", [Field(name, kind, 0, -1 if index == 0 else 0)
                                          for index, (name, kind) in enumerate(entries)])
    assert read_external_model(payload, 0, len(payload), bad_offset, {2, 3}) is None
    circuit: DgsCircuit = DgsCircuit()
    model: dgs_dev.ElmMdl = dgs_dev.ElmMdl()
    model.ID, model.attrs, model.arrayObject = "1", b"[1]", ["3", None]
    circuit.elmmdls.append(model)
    path: Path = tmp_path / "external_model.dgs"
    circuit.write_dgs(str(path))
    assert "external model binary data cannot be serialized" in str(circuit.logger)
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.elmmdls[0].arrayObject == model.arrayObject


def test_model_type_vectors_round_trip(tmp_path: Path) -> None:
    """Keep Modelica type vectors and their model-block references.

    :param tmp_path: Temporary DGS directory.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    model_type: dgs_dev.TypMdl = dgs_dev.TypMdl()
    model_type.ID = "1"
    model_type.loc_name = "Model"
    model_type.inputName = "a\nb"
    model_type.pfd_vectors["inputType"] = [1.0, 2.0]
    model_type.pfd_text_vectors["inputCond"] = ["x > 1", ""]
    model_type.applyLocalInit = [1]
    model_type.blockTypeRef = ["2", None, "3"]
    circuit.typmdls.append(model_type)
    path: Path = tmp_path / "model_type.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.typmdls[0].inputName == model_type.inputName
    assert restored.typmdls[0].pfd_vectors["inputType"] == [1.0, 2.0]
    assert restored.typmdls[0].pfd_text_vectors["inputCond"] == ["x > 1", ""]
    assert restored.typmdls[0].applyLocalInit == [1]
    assert restored.typmdls[0].blockTypeRef == ["2", None, "3"]


def test_frequency_command_references_round_trip(tmp_path: Path) -> None:
    """Keep frequency-analysis input result and element links aligned.

    :param tmp_path: Temporary DGS directory.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    command: dgs_dev.ComFrequency = dgs_dev.ComFrequency()
    command.ID = "1"
    command.inputVar = "s:ur\ns:ui"
    command.inputRes = ["2", "2"]
    command.inputElt = [None, "3"]
    circuit.comfrequencys.append(command)
    path: Path = tmp_path / "frequency.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.comfrequencys[0].inputVar == command.inputVar
    assert restored.comfrequencys[0].inputRes == command.inputRes
    assert restored.comfrequencys[0].inputElt == command.inputElt


def test_transformer_saturation_vectors_round_trip(tmp_path: Path) -> None:
    """Preserve both transformer type saturation curve encodings.

    :param tmp_path: Temporary DGS directory.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    two_winding: dgs_dev.TypTr2 = dgs_dev.TypTr2()
    two_winding.ID = "1"
    two_winding.pfd_vectors = {"satcur": [1.0, 2.0], "satflux": [3.0, 4.0]}
    three_winding: dgs_dev.TypTr3 = dgs_dev.TypTr3()
    three_winding.ID = "2"
    three_winding.pfd_vectors = {"satcue": [5.0, 6.0], "satvol": [7.0, 8.0]}
    circuit.typtr2s.append(two_winding)
    circuit.typtr3s.append(three_winding)
    machine: dgs_dev.TypSym = dgs_dev.TypSym()
    machine.ID = "3"
    machine.saturation_voltage_points = [0.5, 1.0]
    machine.saturation_excitation_points = [0.6, 1.2]
    circuit.typsyms.append(machine)
    path: Path = tmp_path / "transformer_saturation.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.typtr2s[0].pfd_vectors == two_winding.pfd_vectors
    assert restored.typtr3s[0].pfd_vectors == three_winding.pfd_vectors
    assert restored.typsyms[0].saturation_voltage_points == machine.saturation_voltage_points
    assert restored.typsyms[0].saturation_excitation_points == machine.saturation_excitation_points


def test_line_coordinates_round_trip(tmp_path: Path) -> None:
    """Preserve line coordinates and their matrix dimensions in DGS.

    :param tmp_path: Temporary DGS directory.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    line: dgs_dev.ElmLne = dgs_dev.ElmLne()
    line.ID = "1"
    line.GPScoords = [[-21.98404884, -68.72031403], [-21.98344994, -68.71671295]]
    line.pfd_vectors = {"pz1": [0.5, 0.25]}
    line.tmat = [[1.0, 0.0], [0.0, 1.0]]
    circuit.elmlnes.append(line)
    path: Path = tmp_path / "line_coordinates.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.elmlnes[0].GPScoords == line.GPScoords
    assert restored.elmlnes[0].GPScoords_SIZEROW == 2 and restored.elmlnes[0].GPScoords_SIZECOL == 2
    assert restored.elmlnes[0].pfd_vectors["pz1"] == line.pfd_vectors["pz1"]
    assert restored.elmlnes[0].tmat == line.tmat


def test_equipment_tap_matrices_round_trip(tmp_path: Path) -> None:
    """Preserve transformer and shunt tap matrices, including empty shapes.

    :param tmp_path: Temporary DGS directory.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    transformer: dgs_dev.ElmTr2 = dgs_dev.ElmTr2()
    transformer.ID = "1"
    transformer.mTaps = [[198.0, 0.0, 12.56], [200.2, 0.0, 12.56]]
    transformer.coldloadtab2 = [[2.0, 300.0], [3.0, 10.0]]
    shunt: dgs_dev.ElmShnt = dgs_dev.ElmShnt()
    shunt.ID = "2"
    shunt.mTaps = [[0.0, 0.0], [2.5, 0.0]]
    shunt.pfd_vectors = {"satcur": [1.0, 2.0], "satflux": [3.0, 4.0]}
    circuit.elmtr2s.append(transformer)
    empty_transformer: dgs_dev.ElmTr2 = dgs_dev.ElmTr2()
    empty_transformer.ID = "3"
    empty_transformer.pfd_matrix_columns["mTaps"] = 3
    circuit.elmtr2s.append(empty_transformer)
    circuit.elmshnts.append(shunt)
    path: Path = tmp_path / "tap_matrices.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.elmtr2s[0].mTaps == transformer.mTaps
    assert restored.elmtr2s[0].coldloadtab2 == transformer.coldloadtab2
    assert restored.elmtr2s[1].mTaps == list()
    assert restored.elmtr2s[1].pfd_matrix_columns["mTaps"] == 3
    assert restored.elmshnts[0].mTaps == shunt.mTaps
    assert restored.elmshnts[0].pfd_vectors == shunt.pfd_vectors


def test_generator_curves_and_references_round_trip(tmp_path: Path) -> None:
    """Preserve static and synchronous generator curve and reference vectors.

    :param tmp_path: Temporary DGS directory.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    static: dgs_dev.ElmGenstat = dgs_dev.ElmGenstat()
    static.ID = "1"
    static.pfd_vectors = {"cpower": [1.0, 2.0], "ccost": [3.0, 4.0]}
    static.pCharYrMW = ["10", None, "11"]
    static.pCharYrWS = ["12"]
    synchronous: dgs_dev.ElmSym = dgs_dev.ElmSym()
    synchronous.ID = "2"
    synchronous.pCharYrMW = ["13"]
    synchronous.pCharYrWS = [None, "14"]
    circuit.elmgenstats.append(static)
    circuit.elmsyms.append(synchronous)
    path: Path = tmp_path / "generator_curves.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.elmgenstats[0].pfd_vectors == static.pfd_vectors
    assert restored.elmgenstats[0].pCharYrMW == static.pCharYrMW
    assert restored.elmgenstats[0].pCharYrWS == static.pCharYrWS
    assert restored.elmsyms[0].pCharYrMW == synchronous.pCharYrMW
    assert restored.elmsyms[0].pCharYrWS == synchronous.pCharYrWS


def test_equipment_and_protection_references_round_trip(tmp_path: Path) -> None:
    """Keep decoded characteristic and root references in DGS.

    :param tmp_path: Temporary DGS directory.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    line_type: dgs_dev.TypLne = dgs_dev.TypLne()
    line_type.ID = "1"
    line_type.fcharL1 = "2"
    line_type.fcharR1 = "3"
    logic: dgs_dev.RelLslogic = dgs_dev.RelLslogic()
    logic.ID = "4"
    logic.root_id = "5"
    switch: dgs_dev.StaSwitch = dgs_dev.StaSwitch()
    switch.ID = "6"
    switch.root_id = "7"
    circuit.typlnes.append(line_type)
    circuit.rellslogics.append(logic)
    circuit.staswitchs.append(switch)
    path: Path = tmp_path / "equipment_references.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.typlnes[0].fcharL1 == "2" and restored.typlnes[0].fcharR1 == "3"
    assert restored.rellslogics[0].root_id == "5" and restored.staswitchs[0].root_id == "7"


def test_relay_and_boundary_vectors_round_trip(tmp_path: Path) -> None:
    """Preserve boundary orientations and ordered relay equipment links.

    :param tmp_path: Temporary DGS directory.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    boundary: dgs_dev.ElmBoundary = dgs_dev.ElmBoundary()
    boundary.ID = "1"
    boundary.iorient = [1.0, -1.0, 0.0]
    boundary.cubicles = ["2", None, "3"]
    relay: dgs_dev.ElmRelay = dgs_dev.ElmRelay()
    relay.ID = "4"
    relay.pelm = [None, "5", "6"]
    relay.pReference = "7"
    relay.desc = "Protection"
    circuit.elmboundaries.append(boundary)
    circuit.elmrelays.append(relay)
    path: Path = tmp_path / "relay_boundary.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.elmboundaries[0].iorient == boundary.iorient
    assert restored.elmboundaries[0].cubicles == boundary.cubicles
    assert restored.elmrelays[0].pelm == relay.pelm
    assert restored.elmrelays[0].pReference == "7" and restored.elmrelays[0].desc == "Protection"


def test_composite_references_round_trip(tmp_path: Path) -> None:
    """Keep aligned composite block and equipment references in DGS.

    :param tmp_path: Temporary DGS directory.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    composite: dgs_dev.ElmComp = dgs_dev.ElmComp()
    composite.ID = "1"
    composite.typ_id = "2"
    composite.root_id = "3"
    composite.pblk = ["4", None, "5"]
    composite.pelm = ["6", "7", None]
    circuit.elmcomps.append(composite)
    path: Path = tmp_path / "composite.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.elmcomps[0].pblk == composite.pblk and restored.elmcomps[0].pelm == composite.pelm
    assert restored.elmcomps[0].typ_id == "2" and restored.elmcomps[0].root_id == "3"


def test_tower_reference_arrays() -> None:
    """Decode tower pointers after variable-length numerical fields.

    :return: None.
    """
    vectors: tuple[str, ...] = ("ktrto", "nphas", "systpCct")
    matrices: tuple[str, ...] = ("xy_e", "xy_c", "R_c", "X_c", "R_c0", "X_c0", "R_c1", "X_c1",
                                 "L_c", "L_c0", "L_c1", "G_c", "B_c", "G_c0", "B_c0", "G_c1",
                                 "B_c1", "C_c", "C_c0", "C_c1")
    entries: list[tuple[str, int]] = [(name, 300) for name in vectors]
    entries.extend((name, 301) for name in matrices)
    entries.extend((name, 302) for name in ("typemetadata_version", "typemetadata_key", "typemetadata_changeLog", "desc"))
    entries.extend((("desc_c", 306), ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                    ("doc_id", 400), ("pStoch", 400), ("pcond_e", 401), ("pcond_c", 401), ("charact", 500)))
    schema: Schema = Schema("TypTow", [Field(name, kind, 0, 0) for name, kind in entries])
    data: bytes = struct.pack("<IdII", 1, 2.5, 0, 0)
    data += struct.pack("<IIdd", 1, 2, 3.5, 4.5) + bytes(8 * (len(matrices) - 1))
    data += struct.pack("<I", 2) + b"v1" + bytes(4 * 3)
    data += struct.pack("<II", 1, 4) + b"note" + struct.pack("<I", 2) + b"\x01\x02"
    data += struct.pack("<QQQIQQIQ", 9, 2, 0, 2, 3, 0, 1, 4)
    result: dict[str, Any] | None = read_tower_references(data, 0, len(data), schema, {2, 3, 4})
    assert result is not None
    assert result["ktrto"] == [2.5] and result["xy_e"] == [[3.5, 4.5]]
    assert result["typemetadata_version"] == "v1" and result["desc_c"] == ["note"]
    assert result["dataExtBlob"] == b"\x01\x02"
    assert result["root_id"] == "9" and result["doc_id"] == "2"
    assert result["pcond_e"] == ["3", None] and result["pcond_c"] == ["4"]
    assert read_tower_references(data[:-1], 0, len(data) - 1, schema, {2, 3, 4}) is None
    assert read_tower_references(data, 0, len(data), schema, {2, 3}) is None
    nonfinite: bytes = data[:4] + struct.pack("<d", float("nan")) + data[12:]
    assert read_tower_references(nonfinite, 0, len(nonfinite), schema, {2, 3, 4}) is None
    oversized_matrix: bytes = data[:20] + struct.pack("<II", 0xffffffff, 0) + data[28:]
    assert read_tower_references(oversized_matrix, 0, len(oversized_matrix), schema, {2, 3, 4}) is None

    # A decoded empty extension needs no opaque fallback; a nonempty one does.
    empty: bytes = bytes(3 * 4 + len(matrices) * 8 + 4 * 4 + 4)
    tail: bytes = bytes(3 * 8 + 2 * 4)
    records: list[dict[str, Any]] = [{"id": 1, "class_id": 1, "class_name": "TypTow", "offset": 4,
                                     "parent_id": 0, "attributes": {"loc_name": "tower"}}]
    for blob in (b"", b"extension"):
        record_payload: bytes = empty + struct.pack("<I", len(blob)) + blob + tail
        source_data: bytes = struct.pack("<I", len(record_payload)) + record_payload
        circuit: DgsCircuit = pfd_objects_to_dgs_circuit(source_data, {1: schema}, records, None)
        assert (circuit.typtows[0].raw_pfd_payload is not None) == bool(blob)
        assert circuit.typtows[0].pfd_data_ext_blob == blob
    unknown_fields: list[Field] = list(schema.fields)
    unknown_fields.insert(0, Field("unknown", 101, 0, 0))
    unknown_schema: Schema = Schema("TypTow", unknown_fields)
    record_payload = empty + struct.pack("<I", 0) + tail
    source_data = struct.pack("<I", len(record_payload)) + record_payload
    circuit = pfd_objects_to_dgs_circuit(source_data, {1: unknown_schema}, records, None)
    assert circuit.typtows[0].raw_pfd_payload == record_payload


def test_tower_fractional_phase_arrangement() -> None:
    """Reject a fractional phase code instead of silently rounding it.

    :return: None.
    """
    names: tuple[str, ...] = ("towdist", "sag_e", "dpolar", "sag_c", "transp", "dphasing", "pos1", "pos2",
                              "couplen", "pzs", "pys", "pa", "pTa", "grpPoles", "dtmp", "adcFR", "polesZ_Re",
                              "polesZ_Im", "resZ_Re", "resZ_Im", "polesY_Re", "polesY_Im", "resY_Re", "resY_Im",
                              "polesA_Re", "polesA_Im", "resA_Re", "resA_Im", "delayIdx", "summandDelayIdx", "adc")
    matrices: tuple[str, ...] = ("tmat", "polesZ", "zerosZ", "polesA", "zerosA", "Rsvec", "Lsvec")
    entries: list[tuple[str, int]] = [(name, 300) for name in names]
    entries.extend((name, 301) for name in matrices)
    entries.extend((("desc", 302), ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                    ("typ_id", 400), ("pRoute", 400), ("pGeo", 401), ("pCon_e", 401),
                    ("plines", 401), ("pCon_c", 401), ("charact", 500)))
    schema: Schema = Schema("ElmTow", [Field(name, kind, 0, 0) for name, kind in entries])
    prefix: bytes = bytes(5 * 4) + struct.pack("<I", 1)
    suffix: bytes = bytes((len(names) - 6) * 4 + len(matrices) * 8 + 8 + 3 * 8 + 4 * 4)
    valid: bytes = prefix + struct.pack("<d", 2.0) + suffix
    invalid: bytes = prefix + struct.pack("<d", 2.5) + suffix
    assert read_tower_references(valid, 0, len(valid), schema, set()) is not None
    assert read_tower_references(invalid, 0, len(invalid), schema, set()) is None


def test_tower_reference_round_trip(tmp_path: Path) -> None:
    """Preserve line, geometry and conductor pointers with differing vector sizes.

    :param tmp_path: Temporary DGS output directory.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    tower: dgs_dev.ElmTow = dgs_dev.ElmTow()
    tower.ID = "1"
    tower.pGeo = ["2", None]
    tower.pCon_e = [None, "3", "4"]
    tower.plines = ["5", "6"]
    tower.pCon_c = ["7"]
    tower.dpolar = [1.0, 0.0]
    tower.dphasing = [2, 3]
    tower.ctransp = [0.5]
    tower.pfd_description = "Tower; description\nSecond line"
    tower.pfd_vectors["towdist"] = [1.25, 2.5]
    tower.pfd_matrices["tmat"] = [[1.0, 0.0], [0.0, 1.0]]
    tower.pfd_matrices["polesZ"] = list()
    tower.pfd_matrix_columns["polesZ"] = 3
    circuit.elmtows.append(tower)
    tower_type: dgs_dev.TypTow = dgs_dev.TypTow()
    tower_type.ID = "2"
    tower_type.pcond_e = ["8", None, "9"]
    tower_type.pcond_c = ["10", "11", "12"]
    tower_type.nphas = [3.0, 3.0, 1.0]
    tower_type.ktrto = [0.0, 1.0, 2.0]
    tower_type.xy_c = [[1.0, 2.0, 3.0], [4.0, 5.0, 6.0], [7.0, 8.0, 9.0]]
    tower_type.pfd_description = "Type description\nSecond line"
    tower_type.pfd_metadata_version = "v1"
    tower_type.pfd_metadata_key = "key;quoted"
    tower_type.pfd_metadata_change_log = "change"
    tower_type.pfd_description_components = ["first\ncontinued", "", "third"]
    tower_type.pfd_vectors["systpCct"] = [1.0, 2.0, 3.0]
    tower_type.pfd_matrices["R_c"] = [[0.1, 0.2, 0.3]]
    tower_type.pfd_matrices["X_c"] = list()
    tower_type.pfd_matrix_columns["X_c"] = 4
    tower_type.xy_e_SIZECOL = 2
    circuit.typtows.append(tower_type)
    path: Path = tmp_path / "tower.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    result: dgs_dev.ElmTow = restored.elmtows[0]
    assert result.pGeo == tower.pGeo and result.plines == tower.plines
    assert result.pCon_e == tower.pCon_e and result.pCon_c == tower.pCon_c
    assert result.dpolar == tower.dpolar and result.dphasing == tower.dphasing and result.ctransp == tower.ctransp
    assert result.pfd_vectors["dpolar"] == tower.dpolar and result.pfd_vectors["dphasing"] == tower.dphasing
    assert result.pfd_description == tower.pfd_description
    assert result.pfd_vectors["towdist"] == tower.pfd_vectors["towdist"]
    assert result.pfd_matrices["tmat"] == tower.pfd_matrices["tmat"]
    assert result.pfd_matrices["polesZ"] == list() and result.pfd_matrix_columns["polesZ"] == 3
    restored_type: dgs_dev.TypTow = restored.typtows[0]
    assert restored_type.pcond_e == tower_type.pcond_e and restored_type.pcond_c == tower_type.pcond_c
    assert restored_type.nphas == tower_type.nphas and restored_type.ktrto == tower_type.ktrto
    assert restored_type.xy_c == tower_type.xy_c
    assert restored_type.pfd_vectors["nphas"] == tower_type.nphas
    assert restored_type.pfd_vectors["ktrto"] == tower_type.ktrto
    assert restored_type.pfd_matrices["xy_c"] == tower_type.xy_c
    assert restored_type.pfd_matrix_columns["xy_e"] == 2
    assert restored_type.pfd_description == tower_type.pfd_description
    assert restored_type.pfd_metadata_version == tower_type.pfd_metadata_version
    assert restored_type.pfd_metadata_key == tower_type.pfd_metadata_key
    assert restored_type.pfd_metadata_change_log == tower_type.pfd_metadata_change_log
    assert restored_type.pfd_description_components == tower_type.pfd_description_components
    assert restored_type.pfd_vectors["systpCct"] == tower_type.pfd_vectors["systpCct"]
    assert restored_type.pfd_matrices["R_c"] == tower_type.pfd_matrices["R_c"]
    assert restored_type.pfd_matrices["X_c"] == list() and restored_type.pfd_matrix_columns["X_c"] == 4
    assert restored_type.xy_e == list() and restored_type.xy_e_SIZECOL == 2


def test_external_data_manager_retention(tmp_path: Path) -> None:
    """Retain binary manager bytes and report their unsupported DGS export.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    entries: list[tuple[str, int]] = [("currentClassManager", 303), ("dataExtBlob", 303), ("root_id", 400),
                                     ("fold_id", 400), ("charact", 500), ("contents", 500)]
    schema: Schema = Schema("SetDataext", [Field(name, kind, 0, 0) for name, kind in entries])
    payload: bytes = struct.pack("<I", 4) + b"\x01\x00\x02\x00" + struct.pack("<IQ", 0, 7)
    assert read_external_data_manager(payload, 0, len(payload), schema) == (b"\x01\x00\x02\x00", "7")
    assert read_external_data_manager(payload[:-1], 0, len(payload) - 1, schema) is None
    circuit: DgsCircuit = DgsCircuit()
    settings: dgs_dev.SetDataext = dgs_dev.SetDataext()
    settings.ID, settings.currentClassManager = "1", b"\x01\x00\x02\x00"
    circuit.setdataexts.append(settings)
    path: Path = tmp_path / "external_data.dgs"
    circuit.write_dgs(str(path))
    assert "class-manager bytes cannot be serialized" in str(circuit.logger)
    assert settings.currentClassManager == b"\x01\x00\x02\x00"
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.setdataexts[0].ID == "1"


def test_reliability_command_round_trip(tmp_path: Path) -> None:
    """Keep reliability restoration flags and calculation references.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    entries: list[tuple[str, int]] = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                     ("p_event", 400), ("sel_grid", 400), ("sel_user", 400), ("sel_backwRec", 400),
                                     ("addObjs2Transfer", 400), ("p_resvar", 400), ("p_resenum", 400),
                                     ("totTariff", 400), ("loadTariff", 400), ("charact", 500), ("contents", 500)]
    schema: Schema = Schema("ComRel3", [Field(name, kind, 0, 0) for name, kind in entries])
    payload: bytes = struct.pack("<I10Q", 0, 7, 8, 0, 9, 0, 0, 0, 0, 0, 10)
    decoded: dict[str, Any] | None = read_electrical_matrix_data(payload, 0, len(payload), schema)
    assert decoded is not None and decoded["p_event"] == "8" and decoded["sel_user"] == "9" and decoded["loadTariff"] == "10"
    assert read_electrical_matrix_data(payload[:-1], 0, len(payload) - 1, schema) is None
    circuit: DgsCircuit = DgsCircuit()
    command: dgs_dev.ComRel3 = dgs_dev.ComRel3()
    command.ID, command.p_event, command.loadTariff = "1", "8", "10"
    command.restoration = [1, 0, 2]
    circuit.comrel3s.append(command)
    path: Path = tmp_path / "reliability.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.comrel3s[0].restoration == [1, 0, 2]
    assert restored.comrel3s[0].p_event == "8" and restored.comrel3s[0].loadTariff == "10"


def test_time_scale_utc_round_trip(tmp_path: Path) -> None:
    """Keep numerical time values, UTC labels and their format.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    entries: list[tuple[str, int]] = [("scale", 300), ("desc", 302), ("scaleUTC", 306),
                                     ("formatUTC", 307), ("dataExtBlob", 303), ("root_id", 400),
                                     ("fold_id", 400), ("charact", 500)]
    schema: Schema = Schema("TriTime", [Field(name, kind, 0, 0) for name, kind in entries])
    payload: bytes = (struct.pack("<IdI", 1, 0.25, 0) + struct.pack("<II", 2, 1) + b"a"
                      + struct.pack("<I", 0) + struct.pack("<I", 3) + b"fmt" + struct.pack("<IQ", 0, 7))
    decoded: dict[str, Any] | None = read_electrical_matrix_data(payload, 0, len(payload), schema)
    assert decoded is not None and decoded["scale"] == [0.25] and decoded["scaleUTC"] == ["a", ""]
    assert decoded["formatUTC"] == "fmt" and read_electrical_matrix_data(payload[:-1], 0, len(payload) - 1, schema) is None
    circuit: DgsCircuit = DgsCircuit()
    scale: dgs_dev.TriTime = dgs_dev.TriTime()
    scale.ID, scale.scale, scale.scaleUTC = "1", [0.25, 0.5], [" UTC; time ", ""]
    scale.desc, scale.formatUTC = " description;\n", " format;\n"
    circuit.tritimes.append(scale)
    path: Path = tmp_path / "time_scale.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.tritimes[0].scale == scale.scale and restored.tritimes[0].scaleUTC == scale.scaleUTC
    assert restored.tritimes[0].desc == scale.desc and restored.tritimes[0].formatUTC == scale.formatUTC


def test_file_visuals_round_trip(tmp_path: Path) -> None:
    """Keep visual file paths, fixed coordinate vectors and curve references.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    entries: list[tuple[str, int]] = [("FileName", 307), ("root_id", 400), ("fold_id", 400),
                                     ("typ_id", 400), ("Curves", 401), ("charact", 500), ("Utils", 500)]
    schema: Schema = Schema("VisDefcrv", [Field(name, kind, 0, 0) for name, kind in entries])
    payload: bytes = struct.pack("<I", 3) + b"a;b" + struct.pack("<2QI2Q", 7, 8, 2, 9, 0)
    decoded: dict[str, Any] | None = read_electrical_matrix_data(payload, 0, len(payload), schema)
    assert decoded is not None and decoded["FileName"] == "a;b" and decoded["Curves"] == ["9", None]
    assert read_electrical_matrix_data(payload[:-1], 0, len(payload) - 1, schema) is None
    circuit: DgsCircuit = DgsCircuit()
    bitmap: dgs_dev.VisBitmap = dgs_dev.VisBitmap()
    bitmap.ID, bitmap.FileName, bitmap.Position = "1", " image; name ", [1.0, 2.0, 3.0, 4.0]
    curve: dgs_dev.VisDefcrv = dgs_dev.VisDefcrv()
    curve.ID, curve.FileName, curve.typ_id, curve.Curves = "2", " curve; file ", "8", ["9", None]
    curve.Position, curve.x_end, curve.y_end, curve.xy_org = [5.0, 6.0, 7.0, 8.0], [1.0, 2.0], [3.0, 4.0], [5.0, 6.0]
    circuit.visbitmaps.append(bitmap)
    circuit.visdefcrvs.append(curve)
    path: Path = tmp_path / "file_visuals.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.visbitmaps[0].FileName == bitmap.FileName and restored.visbitmaps[0].Position == bitmap.Position
    assert restored.visdefcrvs[0].FileName == curve.FileName and restored.visdefcrvs[0].Position == curve.Position
    assert restored.visdefcrvs[0].Curves == ["9", None] and restored.visdefcrvs[0].typ_id == "8"
    assert restored.visdefcrvs[0].x_end == curve.x_end and restored.visdefcrvs[0].xy_org == curve.xy_org


def test_wecc_load_and_tap_event_round_trip(tmp_path: Path) -> None:
    """Keep composite-load vectors, time scales and tap-event references.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    entries: list[tuple[str, int]] = [(name, 300) for name in dgs_dev.TypLodwecc.numeric_names]
    entries.extend((("typemetadata_version", 302), ("typemetadata_key", 302), ("typemetadata_changeLog", 302),
                    ("desc", 302), ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                    ("doc_id", 400), ("charact", 500)))
    schema: Schema = Schema("TypLodwecc", [Field(name, kind, 0, 0) for name, kind in entries])
    payload: bytes = struct.pack("<Id", 1, 2.5) + bytes(4 * 15) + bytes(4 * 5) + struct.pack("<QQ", 7, 8)
    decoded: dict[str, Any] | None = read_electrical_matrix_data(payload, 0, len(payload), schema)
    assert decoded is not None and decoded["motor3phA"] == [2.5] and decoded["doc_id"] == "8"
    assert read_electrical_matrix_data(payload[:-1], 0, len(payload) - 1, schema) is None
    circuit: DgsCircuit = DgsCircuit()
    load: dgs_dev.TypLodwecc = dgs_dev.TypLodwecc()
    load.ID, load.motor3phA, load.TstallvecD, load.doc_id = "1", [2.5], [1.0, 2.0], "8"
    scale: dgs_dev.TriCont = dgs_dev.TriCont()
    scale.ID, scale.scale, scale.desc, scale.trival = "2", [0.0, 1.0], " scale;\n", "9"
    boundary: dgs_dev.ComBoundary = dgs_dev.ComBoundary()
    boundary.ID, boundary.pRegions, boundary.pBranches = "3", "10", "11"
    tap: dgs_dev.EvtTap = dgs_dev.EvtTap()
    tap.ID, tap.time, tap.ntap, tap.p_target = "4", 2.0, 3, "12"
    circuit.typlodweccs.append(load)
    circuit.triconts.append(scale)
    circuit.comboundarys.append(boundary)
    circuit.evttaps.append(tap)
    path: Path = tmp_path / "wecc_and_tap.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.typlodweccs[0].motor3phA == [2.5] and restored.typlodweccs[0].TstallvecD == [1.0, 2.0]
    assert restored.typlodweccs[0].doc_id == "8" and restored.triconts[0].desc == " scale;\n"
    assert restored.triconts[0].scale == [0.0, 1.0] and restored.comboundarys[0].pBranches == "11"
    assert restored.evttaps[0].time == 2.0 and restored.evttaps[0].ntap == 3 and restored.evttaps[0].p_target == "12"


def test_visual_vector_round_trip(tmp_path: Path) -> None:
    """Preserve visual geometry, curve vectors, descriptions and links.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    entries: list[tuple[str, int]] = [("gColor", 300), ("gStyle", 300), ("gWidth", 300), ("Variable", 302),
                                     ("root_id", 400), ("fold_id", 400), ("typ_id", 400), ("pSelect", 400),
                                     ("pStartNode", 400), ("feeder", 401), ("charact", 500), ("Utils", 500)]
    schema: Schema = Schema("VisPath", [Field(name, kind, 0, 0) for name, kind in entries])
    payload: bytes = (struct.pack("<IdII", 1, 3.0, 0, 0) + struct.pack("<I", 2) + b"V\n"
                      + struct.pack("<4QI2Q", 7, 8, 0, 9, 2, 10, 0))
    decoded: dict[str, Any] | None = read_electrical_matrix_data(payload, 0, len(payload), schema)
    assert decoded is not None and decoded["gColor"] == [3.0] and decoded["feeder"] == ["10", None]
    assert decoded["pStartNode"] == "9" and read_electrical_matrix_data(payload[:-1], 0, len(payload) - 1, schema) is None
    circuit: DgsCircuit = DgsCircuit()
    plot: dgs_dev.VisPath = dgs_dev.VisPath()
    plot.ID, plot.Variable, plot.gColor, plot.feeder = "1", " voltage;\n", [3.0], ["10", None]
    plot.Position = [1.0, 2.0, 3.0, 4.0]
    network: dgs_dev.VisGrfnet = dgs_dev.VisGrfnet()
    network.ID, network.sglGrf, network.Position = "2", "11", [5.0, 6.0, 7.0, 8.0]
    text: dgs_dev.VisText = dgs_dev.VisText()
    text.ID, text.Text, text.Position = "3", " note;\n", [9.0, 10.0, 11.0, 12.0]
    switch: dgs_dev.VisSwitch = dgs_dev.VisSwitch()
    switch.ID, switch.pObj, switch.Position = "4", "12", [13.0, 14.0, 15.0, 16.0]
    circuit.vispaths.append(plot)
    circuit.visgrfnets.append(network)
    circuit.vistexts.append(text)
    circuit.visswitchs.append(switch)
    path: Path = tmp_path / "visual_vectors.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.vispaths[0].Position == plot.Position and restored.vispaths[0].feeder == ["10", None]
    assert restored.vispaths[0].Variable == plot.Variable and restored.vispaths[0].gColor == [3.0]
    assert restored.visgrfnets[0].Position == network.Position and restored.visgrfnets[0].sglGrf == "11"
    assert restored.vistexts[0].Position == text.Position and restored.vistexts[0].Text == text.Text
    assert restored.visswitchs[0].Position == switch.Position and restored.visswitchs[0].pObj == "12"


def test_switching_matrix_round_trip(tmp_path: Path) -> None:
    """Keep switching matrix values and ordered switch and fault links.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    entries: list[tuple[str, int]] = [("MyMatrix", 301), ("desc", 302), ("dataExtBlob", 303),
                                     ("root_id", 400), ("fold_id", 400), ("Switches", 401),
                                     ("Faults", 401), ("charact", 500)]
    schema: Schema = Schema("IntSwitching", [Field(name, kind, 0, 0) for name, kind in entries])
    payload: bytes = (struct.pack("<II4d", 2, 2, 1.0, 2.0, 3.0, 4.0) + struct.pack("<I", 2) + b"x\n"
                      + struct.pack("<IQI2QIQ", 0, 7, 2, 8, 0, 1, 9))
    decoded: dict[str, Any] | None = read_electrical_matrix_data(payload, 0, len(payload), schema)
    assert decoded is not None and decoded["MyMatrix"] == [[1.0, 2.0], [3.0, 4.0]]
    assert decoded["MyMatrix:SIZECOL"] == 2 and decoded["Switches"] == ["8", None] and decoded["Faults"] == ["9"]
    assert read_electrical_matrix_data(payload[:-1], 0, len(payload) - 1, schema) is None
    switching: dgs_dev.IntSwitching = dgs_dev.IntSwitching()
    switching.ID, switching.desc = "1", " note;\n"
    switching.MyMatrix, switching.matrix_columns = [[1.0, 2.0], [3.0, 4.0]], 2
    switching.Switches, switching.Faults = ["8", None], ["9"]
    empty: dgs_dev.IntSwitching = dgs_dev.IntSwitching()
    empty.ID, empty.matrix_columns = "2", 3
    circuit: DgsCircuit = DgsCircuit()
    circuit.intswitchings.extend((switching, empty))
    path: Path = tmp_path / "switching.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.intswitchings[0].MyMatrix == switching.MyMatrix
    assert restored.intswitchings[0].Switches == ["8", None] and restored.intswitchings[0].Faults == ["9"]
    assert restored.intswitchings[0].desc == " note;\n" and restored.intswitchings[1].matrix_columns == 3


def test_plot_cursor_round_trip(tmp_path: Path) -> None:
    """Keep cursor geometry and its scalar display settings.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    entries: list[tuple[str, int]] = [("root_id", 400), ("fold_id", 400), ("charact", 500), ("Utils", 500)]
    schema: Schema = Schema("VisCursor", [Field(name, kind, 0, 0) for name, kind in entries])
    payload: bytes = struct.pack("<Q", 7)
    decoded: dict[str, Any] | None = read_electrical_matrix_data(payload, 0, len(payload), schema)
    assert decoded is not None and decoded["root_id"] == "7"
    assert read_electrical_matrix_data(payload[:-1], 0, len(payload) - 1, schema) is None
    cursor: dgs_dev.VisCursor = dgs_dev.VisCursor()
    cursor.ID, cursor.index, cursor.value = "1", 2, 0.25
    cursor.Position = [1.0, 2.0, 3.0, 4.0]
    circuit: DgsCircuit = DgsCircuit()
    circuit.viscursors.append(cursor)
    path: Path = tmp_path / "cursor.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.viscursors[0].Position == cursor.Position
    assert restored.viscursors[0].index == 2 and restored.viscursors[0].value == 0.25


def test_vector_settings_round_trip(tmp_path: Path) -> None:
    """Keep numeric settings and ordered references, including empty entries.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    entries: list[tuple[str, int]] = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                     ("selScenarios", 401), ("charact", 500), ("contents", 500)]
    schema: Schema = Schema("SetScenariosel", [Field(name, kind, 0, 0) for name, kind in entries])
    payload: bytes = struct.pack("<IQI3Q", 0, 7, 3, 8, 0, 9)
    decoded: dict[str, Any] | None = read_electrical_matrix_data(payload, 0, len(payload), schema)
    assert decoded is not None and decoded["selScenarios"] == ["8", None, "9"]
    assert read_electrical_matrix_data(payload[:-1], 0, len(payload) - 1, schema) is None
    circuit: DgsCircuit = DgsCircuit()
    arc: dgs_dev.ComArcreport = dgs_dev.ComArcreport()
    arc.ID, arc.resultFile, arc.reports = "1", "8", ["9", None]
    simulation: dgs_dev.ComStatsim = dgs_dev.ComStatsim()
    simulation.ID, simulation.vecTimes, simulation.caseNum = "2", [1.0, 2.0], " case;\n"
    random: dgs_dev.ComRndest = dgs_dev.ComRndest()
    random.ID, random.tmpVals, random.inputGA = "3", [3.5], "10"
    stochastic: dgs_dev.ComSto = dgs_dev.ComSto()
    stochastic.ID, stochastic.stopEstNiv, stochastic.est = "4", [1.0], ["11", None]
    audit: dgs_dev.ComAuditreport = dgs_dev.ComAuditreport()
    audit.ID, audit.trip3ph, audit.vecCritElm = "5", [4.0], ["12"]
    feeder: dgs_dev.SetFeedertools = dgs_dev.SetFeedertools()
    feeder.ID, feeder.newvolt, feeder.pTypOld = "6", [13.0], ["14", None]
    scenarios: dgs_dev.SetScenariosel = dgs_dev.SetScenariosel()
    scenarios.ID, scenarios.selScenarios = "7", ["8", None, "9"]
    circuit.comarcreports.append(arc)
    circuit.comstatsims.append(simulation)
    circuit.comrndests.append(random)
    circuit.comstos.append(stochastic)
    circuit.comauditreports.append(audit)
    circuit.setfeedertoolss.append(feeder)
    circuit.setscenariosels.append(scenarios)
    path: Path = tmp_path / "vector_settings.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.comarcreports[0].reports == ["9", None] and restored.comarcreports[0].resultFile == "8"
    assert restored.comstatsims[0].vecTimes == [1.0, 2.0] and restored.comstatsims[0].caseNum == " case;\n"
    assert restored.comrndests[0].tmpVals == [3.5] and restored.comstos[0].est == ["11", None]
    assert restored.comauditreports[0].vecCritElm == ["12"] and restored.setfeedertoolss[0].pTypOld == ["14", None]
    assert restored.setscenariosels[0].selScenarios == ["8", None, "9"]


def test_older_project_settings_round_trip(tmp_path: Path) -> None:
    """Preserve older project-settings text arrays and version-specific fields.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    texts: tuple[str, ...] = ("diagramSearchAttribs", "sSubstTyp", "sSymbol", "sBordSym", "sDefSym", "sSiteTypes",
                              "overviewDetails", "drawingToolbarStateSchematic", "drawingToolbarStateGeographic",
                              "drawingToolbarStateBlock", "drawingToolbarStatePlot", "drawingToolbarStateModelica", "fontsStr")
    entries: list[tuple[str, int]] = [(name, 302) for name in texts]
    entries.extend((("extDataDir", 307), ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                    ("defaultPlotColourPalette", 400), ("defaultPlotStyle", 400), ("charact", 500)))
    schema: Schema = Schema("SetPrj", [Field(name, kind, 0, 0) for name, kind in entries])
    payload: bytearray = bytearray()
    for name in texts:
        value: bytes = b"a\n\n" if name == "sSubstTyp" else (b" older;\n" if name == "drawingToolbarStateModelica" else bytes())
        payload.extend(struct.pack("<I", len(value)))
        payload.extend(value)
    payload.extend(struct.pack("<II3Q", 0, 0, 7, 8, 9))
    decoded: dict[str, Any] | None = read_electrical_matrix_data(bytes(payload), 0, len(payload), schema)
    assert decoded is not None and decoded["sSubstTyp"] == ["a", "", ""]
    assert decoded["drawingToolbarStateModelica"] == " older;\n" and decoded["defaultPlotStyle"] == "9"
    assert read_electrical_matrix_data(bytes(payload[:-1]), 0, len(payload) - 1, schema) is None
    circuit: DgsCircuit = DgsCircuit()
    settings: dgs_dev.SetPrj = dgs_dev.SetPrj()
    settings.ID, settings.useNewPlotFramework = "1", 1
    settings.drawingToolbarStateModelica = " older;\n"
    settings.sSubstTyp = ["a", "", ""]
    circuit.setprjs.append(settings)
    path: Path = tmp_path / "old_project_settings.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.setprjs[0].sSubstTyp == ["a", "", ""]
    assert restored.setprjs[0].drawingToolbarStateModelica == " older;\n" and restored.setprjs[0].useNewPlotFramework == 1
    assert restored.setprjs[0].drawingToolbarStateModelicaClocked is None
    assert restored.setprjs[0].drawingToolbarStateModelicaHybrid is None


def test_study_configuration_round_trip(tmp_path: Path) -> None:
    """Preserve training references, configuration text and CIM metadata.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    entries: list[tuple[str, int]] = [("newDataDir", 302), ("nnDir", 302), ("dataExtBlob", 303),
                                     ("root_id", 400), ("fold_id", 400), ("contDataset", 400),
                                     ("contNeurNet", 400), ("trainedDataset", 400), ("charact", 500), ("contents", 500)]
    schema: Schema = Schema("ComNntrain", [Field(name, kind, 0, 0) for name, kind in entries])
    payload: bytes = struct.pack("<I", 3) + b"a;\n" + struct.pack("<II4Q", 0, 0, 7, 8, 0, 9)
    decoded: dict[str, Any] | None = read_electrical_matrix_data(payload, 0, len(payload), schema)
    assert decoded is not None and decoded["newDataDir"] == "a;\n" and decoded["trainedDataset"] == "9"
    assert read_electrical_matrix_data(payload[:-1], 0, len(payload) - 1, schema) is None
    circuit: DgsCircuit = DgsCircuit()
    training: dgs_dev.ComNntrain = dgs_dev.ComNntrain()
    training.ID, training.contDataset, training.newDataDir = "1", "7", " dir;\n"
    display: dgs_dev.IntDislm = dgs_dev.IntDislm()
    display.ID, display.xDesc = "2", " display;\n"
    characteristic: dgs_dev.SetChavec = dgs_dev.SetChavec()
    characteristic.ID, characteristic.min, characteristic.max = "3", -1.0, 2.0
    variable: dgs_dev.SetVariable = dgs_dev.SetVariable()
    variable.ID, variable.filtclass = "4", " classes;\n"
    folder: dgs_dev.IntSsfolder = dgs_dev.IntSsfolder()
    folder.ID, folder.cimRdfId, folder.desc = "5", " cim;\n", " substation;\n"
    circuit.comnntrains.append(training)
    circuit.intdislms.append(display)
    circuit.setchavecs.append(characteristic)
    circuit.setvariables.append(variable)
    circuit.intssfolders.append(folder)
    path: Path = tmp_path / "configuration.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.comnntrains[0].contDataset == "7" and restored.comnntrains[0].newDataDir == " dir;\n"
    assert restored.intdislms[0].xDesc == " display;\n" and restored.setchavecs[0].min == -1.0
    assert restored.setvariables[0].filtclass == " classes;\n" and restored.intssfolders[0].cimRdfId == " cim;\n"
    assert restored.intssfolders[0].desc == " substation;\n"


def test_chile_analysis_commands_round_trip(tmp_path: Path) -> None:
    """Keep Chile analysis options and linked result objects.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    entries: list[tuple[str, int]] = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                     ("set", 400), ("p_rescnt", 400), ("charact", 500)]
    schema: Schema = Schema("ComCntreport", [Field(name, kind, 0, 0) for name, kind in entries])
    payload: bytes = struct.pack("<I3Q", 0, 7, 8, 9)
    decoded: dict[str, Any] | None = read_electrical_matrix_data(payload, 0, len(payload), schema)
    assert decoded is not None and decoded["set"] == "8" and decoded["p_rescnt"] == "9"
    assert read_electrical_matrix_data(payload[:-1], 0, len(payload) - 1, schema) is None
    circuit: DgsCircuit = DgsCircuit()
    label: dgs_dev.ComAddlabel = dgs_dev.ComAddlabel()
    label.ID, label.stepSizeDots = "1", 3
    addon: dgs_dev.ComAddon = dgs_dev.ComAddon()
    addon.ID, addon.key = "2", "plugin"
    report: dgs_dev.ComCntreport = dgs_dev.ComCntreport()
    report.ID, report.set, report.p_rescnt = "3", "8", "9"
    diff: dgs_dev.ComDiffoutage = dgs_dev.ComDiffoutage()
    diff.ID, diff.order = "4", 1.5
    evaluate: dgs_dev.ComSeteval = dgs_dev.ComSeteval()
    evaluate.ID, evaluate.signal = "5", "voltage"
    trace: dgs_dev.ComShctrace = dgs_dev.ComShctrace()
    trace.ID, trace.p_shc, trace.p_event = "6", "10", "11"
    sag: dgs_dev.ComVsag = dgs_dev.ComVsag()
    sag.ID, sag.sel_id, sag.p_resvar = "7", "12", "13"
    transform: dgs_dev.SetTransf = dgs_dev.SetTransf()
    transform.ID, transform.sampleRate = "14", 500.0
    circuit.comaddlabels.append(label)
    circuit.comaddons.append(addon)
    circuit.comcntreports.append(report)
    circuit.comdiffoutages.append(diff)
    circuit.comsetevals.append(evaluate)
    circuit.comshctraces.append(trace)
    circuit.comvsags.append(sag)
    circuit.settransfs.append(transform)
    path: Path = tmp_path / "chile_commands.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.comaddlabels[0].stepSizeDots == 3 and restored.comaddons[0].key == "plugin"
    assert restored.comcntreports[0].set == "8" and restored.comcntreports[0].p_rescnt == "9"
    assert restored.comdiffoutages[0].order == 1.5 and restored.comsetevals[0].signal == "voltage"
    assert restored.comshctraces[0].p_event == "11" and restored.comvsags[0].p_resvar == "13"
    assert restored.settransfs[0].sampleRate == 500.0


def test_flicker_type_round_trip(tmp_path: Path) -> None:
    """Keep flicker characteristics, metadata and document links.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    entries: list[tuple[str, int]] = [(name, 300) for name in dgs_dev.TypFlicker.vector_names]
    entries.extend((("typemetadata_version", 302), ("typemetadata_key", 302),
                    ("typemetadata_changeLog", 302), ("desc", 302), ("dataExtBlob", 303),
                    ("root_id", 400), ("fold_id", 400), ("doc_id", 400), ("charact", 500)))
    schema: Schema = Schema("TypFlicker", [Field(name, kind, 0, 0) for name, kind in entries])
    source: bytes = (struct.pack("<I2d", 2, 0.25, 0.5) + struct.pack("<Id", 1, 2.0)
                     + struct.pack("<II5I2Q", 0, 0, 0, 0, 0, 0, 0, 7, 8))
    decoded: dict[str, Any] | None = read_electrical_type_data(source, 0, len(source), schema)
    assert decoded is not None and decoded["psi:1"] == 0.5 and decoded["coeff:0"] == 2.0 and decoded["doc_id"] == "8"
    assert read_electrical_type_data(source[:-1], 0, len(source) - 1, schema) is None
    bad_source: bytes = source[:4] + struct.pack("<d", math.nan) + source[12:]
    assert read_electrical_type_data(bad_source, 0, len(bad_source), schema) is None
    item: dgs_dev.TypFlicker = dgs_dev.TypFlicker()
    item.ID, item.doc_id, item.n10, item.n120 = "1", "2", 10.0, 120.0
    item.desc, item.typemetadata_key = " note;\n", " key;\n"
    item.psi, item.coeff, item.kf, item.ku = [0.25, 0.5], [2.0], [3.0], [4.0, None]
    circuit: DgsCircuit = DgsCircuit()
    circuit.typflickers.append(item)
    path: Path = tmp_path / "flicker.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    parsed: dgs_dev.TypFlicker = restored.typflickers[0]
    assert parsed.doc_id == "2" and parsed.n10 == 10.0 and parsed.n120 == 120.0
    assert parsed.desc == item.desc and parsed.typemetadata_key == item.typemetadata_key
    assert parsed.curves() == item.curves()


def test_load_shedding_type_round_trip(tmp_path: Path) -> None:
    """Keep all load-shedding curves, metadata and document references.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    entries: list[tuple[str, int]] = [("typemetadata_version", 302), ("typemetadata_key", 302),
                                     ("typemetadata_changeLog", 302), ("desc", 302), ("dataExtBlob", 303),
                                     ("root_id", 400), ("fold_id", 400), ("doc_id", 400), ("charact", 500)]
    schema: Schema = Schema("TypFrl", [Field(name, kind, 0, 0) for name, kind in entries])
    payload: bytes = struct.pack("<I", 1) + b"v" + struct.pack("<IIIIQQ", 0, 0, 0, 0, 7, 8)
    decoded: dict[str, Any] | None = read_electrical_type_data(payload, 0, len(payload), schema)
    assert decoded is not None and decoded["typemetadata_version:0"] == "v" and decoded["doc_id"] == "8"
    assert read_electrical_type_data(payload[:-1], 0, len(payload) - 1, schema) is None
    fixed_names: list[str] = [prop.name for prop in dgs_dev.TypFrl.properties_list
                              if prop.name not in ("ID", "fold_id", "root_id", "doc_id")]
    fields: list[Field] = [Field(name, 101, 0, 0) for name in fixed_names]
    fields.extend(Field(name, 202, 5, index * 20) for index, name in enumerate(dgs_dev.TypFrl.vector_names))
    fields.extend(Field(name, kind, 0, 120) for name, kind in entries)
    full_schema: Schema = Schema("TypFrl", fields)
    source: bytes = struct.pack("<30f5I2Q", *range(30), 0, 0, 0, 0, 0, 7, 8)
    curves: dict[str, Any] | None = read_load_shedding_type(source, 0, len(source), full_schema)
    assert curves is not None and curves["stpfr:4"] == 4.0 and curves["dltgr:4"] == 29.0
    assert curves["doc_id"] == "8" and read_load_shedding_type(source[:-1], 0, len(source) - 1, full_schema) is None
    bad_source: bytes = struct.pack("<f", math.nan) + source[4:]
    assert read_load_shedding_type(bad_source, 0, len(bad_source), full_schema) is None
    item: dgs_dev.TypFrl = dgs_dev.TypFrl()
    item.ID, item.doc_id, item.locbr, item.ufrlm = "1", "2", "load", 49.5
    item.typemetadata_key, item.desc = " key;\n", " description;\n"
    item.stpfr, item.dltfr, item.dltbr = [1.0, None], [2.0], [3.0]
    item.shed, item.grdfr, item.dltgr = [4.0], [5.0], [6.0]
    circuit: DgsCircuit = DgsCircuit()
    circuit.typfrls.append(item)
    path: Path = tmp_path / "load_shedding.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    parsed: dgs_dev.TypFrl = restored.typfrls[0]
    assert parsed.doc_id == "2" and parsed.ufrlm == 49.5 and parsed.locbr == "load"
    assert parsed.typemetadata_key == " key;\n" and parsed.desc == " description;\n"
    assert parsed.curves() == item.curves()


def test_shared_analysis_commands_round_trip(tmp_path: Path) -> None:
    """Keep analysis command text, settings and linked objects.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    entries: list[tuple[str, int]] = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                     ("p_res", 400), ("p_pathCurr", 400), ("p_pathDist", 400), ("charact", 500)]
    schema: Schema = Schema("ComCoordreport", [Field(name, kind, 0, 0) for name, kind in entries])
    payload: bytes = struct.pack("<I4Q", 0, 7, 8, 0, 9)
    decoded: dict[str, Any] | None = read_electrical_matrix_data(payload, 0, len(payload), schema)
    assert decoded is not None and decoded["root_id"] == "7" and decoded["p_res"] == "8"
    assert decoded["p_pathDist"] == "9" and read_electrical_matrix_data(payload[:-1], 0, len(payload) - 1, schema) is None
    circuit: DgsCircuit = DgsCircuit()
    check: dgs_dev.ComCk = dgs_dev.ComCk()
    check.ID, check.iopt_pat = "1", 1
    report: dgs_dev.ComCoordreport = dgs_dev.ComCoordreport()
    report.ID, report.p_res, report.p_pathCurr = "2", "8", "9"
    feeder: dgs_dev.ComFeedertool = dgs_dev.ComFeedertool()
    feeder.ID, feeder.pStartElm = "3", "10"
    response: dgs_dev.ComFreqresp = dgs_dev.ComFreqresp()
    response.ID, response.pResults, response.freqFrom = "4", "11", 0.5
    protection: dgs_dev.ComProtreport = dgs_dev.ComProtreport()
    protection.ID, protection.p_selection, protection.info_select = "5", "12", " info;\n"
    sweep: dgs_dev.ComShcsweep = dgs_dev.ComShcsweep()
    sweep.ID, sweep.path, sweep.rels = "6", "13", "14"
    circuit.comcks.append(check)
    circuit.comcoordreports.append(report)
    circuit.comfeedertools.append(feeder)
    circuit.comfreqresps.append(response)
    circuit.comprotreports.append(protection)
    circuit.comshcsweeps.append(sweep)
    path: Path = tmp_path / "commands.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.comcks[0].iopt_pat == 1 and restored.comcoordreports[0].p_pathCurr == "9"
    assert restored.comfeedertools[0].pStartElm == "10" and restored.comfreqresps[0].pResults == "11"
    assert restored.comfreqresps[0].freqFrom == 0.5 and restored.comprotreports[0].info_select == " info;\n"
    assert restored.comprotreports[0].p_selection == "12" and restored.comshcsweeps[0].rels == "14"


def test_shared_hierarchy_folders_round_trip(tmp_path: Path) -> None:
    """Preserve shared hierarchy descriptions, references and sharing flags.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    entries: list[tuple[str, int]] = [("desc", 302), ("dataExtBlob", 303), ("root_id", 400),
                                     ("fold_id", 400), ("charact", 500), ("contents", 500)]
    schema: Schema = Schema("IntBbone", [Field(name, kind, 0, 0) for name, kind in entries])
    payload: bytes = struct.pack("<I", 3) + b"x;\n" + struct.pack("<IQ", 0, 7)
    decoded: dict[str, Any] | None = read_electrical_matrix_data(payload, 0, len(payload), schema)
    assert decoded is not None and decoded["desc"] == "x;\n" and decoded["root_id"] == "7"
    assert read_electrical_matrix_data(payload[:-1], 0, len(payload) - 1, schema) is None
    circuit: DgsCircuit = DgsCircuit()
    backbone: dgs_dev.IntBbone = dgs_dev.IntBbone()
    backbone.ID, backbone.fold_id, backbone.desc = "1", "8", " description;\n"
    cable: dgs_dev.IntCablay = dgs_dev.IntCablay()
    cable.ID, cable.desc = "2", "cable"
    dependency: dgs_dev.IntDependency = dgs_dev.IntDependency()
    dependency.ID, dependency.desc = "3", "dependency"
    events: dgs_dev.IntEvtqds = dgs_dev.IntEvtqds()
    events.ID, events.desc = "4", "events"
    ras: dgs_dev.IntRasfolder = dgs_dev.IntRasfolder()
    ras.ID, ras.share = "5", 2
    groups: dgs_dev.IntRasgroups = dgs_dev.IntRasgroups()
    groups.ID, groups.share = "6", 3
    bookmark: dgs_dev.SetViewbookmark = dgs_dev.SetViewbookmark()
    bookmark.ID = "7"
    filter_folder: dgs_dev.IntFiltset = dgs_dev.IntFiltset()
    filter_folder.ID, filter_folder.fold_id = "15", "8"
    plot_styles: dgs_dev.IntPlotstyles = dgs_dev.IntPlotstyles()
    plot_styles.ID, plot_styles.fold_id = "16", "8"
    scenarios: dgs_dev.SetScenario = dgs_dev.SetScenario()
    scenarios.ID, scenarios.fold_id = "17", "8"
    circuit.intbbones.append(backbone)
    circuit.intcablays.append(cable)
    circuit.intdependencys.append(dependency)
    circuit.intevtqdss.append(events)
    circuit.intrasfolders.append(ras)
    circuit.intrasgroupss.append(groups)
    circuit.setviewbookmarks.append(bookmark)
    circuit.intfiltsets.append(filter_folder)
    circuit.intplotstyless.append(plot_styles)
    circuit.setscenarios.append(scenarios)
    path: Path = tmp_path / "folders.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.intbbones[0].fold_id == "8" and restored.intbbones[0].desc == " description;\n"
    assert restored.intcablays[0].desc == "cable" and restored.intdependencys[0].desc == "dependency"
    assert restored.intevtqdss[0].desc == "events" and restored.intrasfolders[0].share == 2
    assert restored.intrasgroupss[0].share == 3 and restored.setviewbookmarks[0].ID == "7"
    assert restored.intfiltsets[0].fold_id == restored.intplotstyless[0].fold_id == "8"
    assert restored.setscenarios[0].fold_id == "8"


def test_generator_reference_vectors() -> None:
    """Decode variable generator vectors and reject a truncated record.

    :return: None.
    """
    schema: Schema = Schema("ElmSym", [Field("cap_P", 300, 0, 0), Field("desc", 302, 0, 8),
                                       Field("dataExtBlob", 303, 0, 16), Field("root_id", 400, 0, 24),
                                       Field("fold_id", 400, 0, 32), Field("typ_id", 400, 0, 40),
                                       Field("pQlimType", 400, 0, 48), Field("pCharYrMW", 401, 0, 56),
                                       Field("pCharYrWS", 401, 0, 64), Field("charact", 500, 0, 72)])
    payload: bytes = (struct.pack("<IdI", 1, 5.0, 3) + b"abc" + struct.pack("<IQQQI", 0, 10, 20, 30, 0)
                      + struct.pack("<IQ", 1, 42))
    assert read_generator_references(payload, 0, len(payload), schema) == {"root_id": "10", "typ_id": "20", "pQlimType": "30"}
    assert read_generator_references(payload, 0, len(payload) - 1, schema) is None
    pv_schema: Schema = Schema("ElmPvsys", [Field("root_id", 400, 0, 0), Field("fold_id", 400, 0, 0),
                                             Field("pStorage", 400, 0, 0), Field("pQPcurve", 400, 0, 0),
                                             Field("pOwner", 400, 0, 0), Field("charact", 500, 0, 0)])
    pv_payload: bytes = struct.pack("<4Q", 7, 8, 9, 10)
    assert read_generator_references(pv_payload, 0, len(pv_payload), pv_schema) == {
        "root_id": "7", "pStorage": "8", "pQPcurve": "9", "pOwner": "10"}
    assert read_generator_references(pv_payload[:-1], 0, len(pv_payload) - 1, pv_schema) is None


def test_file_input_variable_references() -> None:
    """Decode result and ordered object references in a file-backed input.

    :return: None.
    """
    entries: list[tuple[str, int]] = [("Variable", 302), ("desc", 302), ("dataExtBlob", 303),
                                     ("root_id", 400), ("fold_id", 400), ("results", 400),
                                     ("object", 401), ("charact", 500)]
    schema: Schema = Schema("ElmFile", [Field(name, kind, 0, 0) for name, kind in entries])
    payload: bytes = (struct.pack("<I", 2) + b"V\n" + struct.pack("<IIQQI2Q", 0, 0, 7, 11, 2, 12, 0))
    decoded: dict[str, Any] | None = read_electrical_matrix_data(payload, 0, len(payload), schema)
    assert decoded is not None and decoded["Variable"] == "V\n" and decoded["results"] == "11"
    assert decoded["object"] == ["12", None]
    assert read_electrical_matrix_data(payload[:-1], 0, len(payload) - 1, schema) is None


def test_signal_comparison_variable_values() -> None:
    """Decode comparison values and reject truncated variable data.

    :return: None.
    """
    entries: list[tuple[str, int]] = [("tmpVals", 300), ("desc", 302), ("dataExtBlob", 303),
                                     ("root_id", 400), ("fold_id", 400), ("charact", 500)]
    schema: Schema = Schema("ElmCompare", [Field(name, kind, 0, 0) for name, kind in entries])
    payload: bytes = struct.pack("<I2dIIQ", 2, 1.25, -2.5, 0, 0, 7)
    decoded: dict[str, Any] | None = read_electrical_matrix_data(payload, 0, len(payload), schema)
    assert decoded is not None and decoded["tmpVals"] == [1.25, -2.5] and decoded["root_id"] == "7"
    assert read_electrical_matrix_data(payload[:-1], 0, len(payload) - 1, schema) is None


def test_two_axis_plot_variable_data() -> None:
    """Decode a two-axis plot and reject truncated reference data.

    :return: None.
    """
    numeric: tuple[str, ...] = ("Color", "Style", "Width", "dIsNom", "dValNom", "cIdx", "iPlot")
    texts: tuple[str, ...] = ("Variable", "Variablex", "userdesc", "descx")
    fields: list[Field] = [Field("Position", 202, 4, 0)]
    fields.extend(Field(name, 300, 0, 16) for name in numeric)
    fields.extend(Field(name, 302, 0, 0) for name in texts)
    fields.extend(Field(name, 400, 0, 0) for name in ("root_id", "fold_id", "typ_id", "pObjx"))
    fields.extend(Field(name, 401, 0, 0) for name in ("ResFile", "pObjs"))
    fields.extend((Field("charact", 500, 0, 0), Field("Utils", 500, 0, 0)))
    schema: Schema = Schema("VisPlot2", fields)
    payload: bytes = struct.pack("<4fI2d", 1, 2, 3, 4, 2, 5, 6) + bytes(24)
    payload += struct.pack("<I", 3) + b"P\nQ" + bytes(12)
    payload += struct.pack("<QQQI2QI", 7, 8, 0, 2, 9, 0, 0)
    decoded: dict[str, Any] | None = read_plot_data(payload, 0, len(payload), schema)
    assert decoded is not None and decoded["Position:2"] == 3.0 and decoded["Color:1"] == 6.0
    assert decoded["Variable:1"] == "Q" and decoded["ResFile:0"] == "9"
    assert read_plot_data(payload[:-1], 0, len(payload) - 1, schema) is None


def test_plot_marker_reference_data() -> None:
    """Decode marker labels and an object link, rejecting truncated data.

    :return: None.
    """
    entries: list[tuple[str, int]] = [("top_txt", 302), ("bot_txt", 302), ("root_id", 400),
                                     ("fold_id", 400), ("refObj", 400), ("charact", 500), ("Utils", 500)]
    schema: Schema = Schema("VisValue", [Field(name, kind, 0, 0) for name, kind in entries])
    payload: bytes = struct.pack("<I", 2) + b"T\n" + struct.pack("<IQQ", 0, 7, 11)
    decoded: dict[str, Any] | None = read_electrical_matrix_data(payload, 0, len(payload), schema)
    assert decoded is not None and decoded["top_txt"] == "T\n" and decoded["refObj"] == "11"
    assert read_electrical_matrix_data(payload[:-1], 0, len(payload) - 1, schema) is None


def test_distribution_function_data_reference() -> None:
    """Decode distribution values and its data reference.

    :return: None.
    """
    entries: list[tuple[str, int]] = [("tmpVals", 300), ("dataExtBlob", 303), ("root_id", 400),
                                     ("fold_id", 400), ("data", 400), ("charact", 500)]
    schema: Schema = Schema("FunDistest", [Field(name, kind, 0, 0) for name, kind in entries])
    payload: bytes = struct.pack("<I2dIQQ", 2, 1.25, -2.0, 0, 7, 11)
    decoded: dict[str, Any] | None = read_electrical_matrix_data(payload, 0, len(payload), schema)
    assert decoded is not None and decoded["tmpVals"] == [1.25, -2.0] and decoded["data"] == "11"
    assert read_electrical_matrix_data(payload[:-1], 0, len(payload) - 1, schema) is None


def test_identification_parameter_references() -> None:
    """Decode identification vectors and reject a truncated selection.

    :return: None.
    """
    entries: list[tuple[str, int]] = [("tmpVals", 300), ("imode", 300), ("init", 300),
                                     ("imode_ldf", 300), ("init_ldf", 300), ("param", 302),
                                     ("param_ldf", 302), ("dataExtBlob", 303), ("root_id", 400),
                                     ("fold_id", 400), ("comOptimised", 400), ("comOptimised2", 400),
                                     ("resIter", 400), ("ptarget", 400), ("pelm", 401),
                                     ("pelm_ldf", 401), ("charact", 500), ("contents", 500)]
    schema: Schema = Schema("ComIdent", [Field(name, kind, 0, 0) for name, kind in entries])
    payload: bytes = struct.pack("<I2d4II", 2, 1.25, -2.0, 0, 0, 0, 0, 3) + b"x;\n"
    payload += struct.pack("<II5QI2QI", 0, 0, 7, 8, 0, 0, 9, 2, 10, 0, 0)
    decoded: dict[str, Any] | None = read_electrical_matrix_data(payload, 0, len(payload), schema)
    assert decoded is not None and decoded["tmpVals"] == [1.25, -2.0] and decoded["param"] == "x;\n"
    assert decoded["comOptimised"] == "8" and decoded["ptarget"] == "9" and decoded["pelm"] == ["10", None]
    assert read_electrical_matrix_data(payload[:-1], 0, len(payload) - 1, schema) is None


def test_colour_scheme_references() -> None:
    """Decode ordered custom-colouring references and reject truncation.

    :return: None.
    """
    entries: list[tuple[str, int]] = [("desc", 302), ("dataExtBlob", 303), ("root_id", 400),
                                     ("fold_id", 400), ("udefColouring", 401), ("charact", 500)]
    schema: Schema = Schema("SetColscheme", [Field(name, kind, 0, 0) for name, kind in entries])
    payload: bytes = struct.pack("<I", 2) + b"A\n" + struct.pack("<IQI2Q", 0, 7, 2, 11, 0)
    decoded: dict[str, Any] | None = read_electrical_matrix_data(payload, 0, len(payload), schema)
    assert decoded is not None and decoded["desc"] == "A\n" and decoded["udefColouring"] == ["11", None]
    assert read_electrical_matrix_data(payload[:-1], 0, len(payload) - 1, schema) is None


def test_diagram_colour_settings_references() -> None:
    """Decode colour thresholds and boundary links and reject truncation.

    :return: None.
    """
    entries: list[tuple[str, int]] = [(name, kind) for name, kind in dgs_dev.SetColours.pfd_field_kinds if kind >= 300]
    schema: Schema = Schema("SetColours", [Field(name, kind, 0, 0) for name, kind in entries])
    payload: bytes = struct.pack("<I2d", 2, 1.0, 0.95) + bytes(4 * 122)
    payload += struct.pack("<IQQQI2Q", 0, 7, 8, 9, 2, 10, 0)
    decoded: dict[str, Any] | None = read_electrical_matrix_data(payload, 0, len(payload), schema)
    assert decoded is not None and decoded["rLLVRanges"] == [1.0, 0.95]
    assert decoded["defCol"] == "8" and decoded["diagramDefaultPalette"] == "9"
    assert decoded["pBoundary"] == ["10", None]
    assert read_electrical_matrix_data(payload[:-1], 0, len(payload) - 1, schema) is None


def test_cosimulation_references() -> None:
    """Decode co-simulation selections and reject truncated references.

    :return: None.
    """
    entries: list[tuple[str, int]] = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                     ("results", 400), ("slackLocation", 400), ("bdyExclusionUser", 400),
                                     ("tempSetting", 400)]
    entries.extend((name, 401) for name in dgs_dev.ComCosim.reference_names)
    entries.extend((("charact", 500), ("contents", 500)))
    schema: Schema = Schema("ComCosim", [Field(name, kind, 0, 0) for name, kind in entries])
    payload: bytes = struct.pack("<I5QI2Q", 0, 7, 8, 0, 0, 0, 2, 9, 0) + bytes(28)
    decoded: dict[str, Any] | None = read_electrical_matrix_data(payload, 0, len(payload), schema)
    assert decoded is not None and decoded["results"] == "8" and decoded["pBounds"] == ["9", None]
    assert read_electrical_matrix_data(payload[:-1], 0, len(payload) - 1, schema) is None


def test_diagram_layout_references() -> None:
    """Decode diagram layout targets and reject truncated links.

    :return: None.
    """
    entries: list[tuple[str, int]] = [("others", 302), ("dataExtBlob", 303), ("root_id", 400),
                                     ("fold_id", 400), ("neighborStartElems", 400),
                                     ("interchangeStartNodes", 400), ("pGrids", 400),
                                     ("pShowCompElt", 400), ("pFeeders", 400), ("charact", 500)]
    schema: Schema = Schema("ComSgllayout", [Field(name, kind, 0, 0) for name, kind in entries])
    payload: bytes = struct.pack("<I", 3) + b"a;\n" + struct.pack("<I6Q", 0, 7, 8, 9, 10, 0, 0)
    decoded: dict[str, Any] | None = read_electrical_matrix_data(payload, 0, len(payload), schema)
    assert decoded is not None and decoded["others"] == "a;\n"
    assert decoded["neighborStartElems"] == "8" and decoded["interchangeStartNodes"] == "9"
    assert decoded["pGrids"] == "10" and read_electrical_matrix_data(payload[:-1], 0, len(payload) - 1, schema) is None


def test_pfd_export_variable_references() -> None:
    """Decode PFD export selections and reject truncated references.

    :return: None.
    """
    entries: list[tuple[str, int]] = [("versionExport", 300), ("codepage", 302), ("g_file", 307),
                                     ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                     ("g_objects", 401), ("versionVersion", 401), ("charact", 500)]
    schema: Schema = Schema("ComPfdexport", [Field(name, kind, 0, 0) for name, kind in entries])
    payload: bytes = (struct.pack("<IdII", 1, 1.0, 0, 4) + b"x.pf"
                      + struct.pack("<IQI2QIQ", 0, 7, 2, 11, 0, 1, 12))
    decoded: dict[str, Any] | None = read_electrical_matrix_data(payload, 0, len(payload), schema)
    assert decoded is not None and decoded["g_file"] == "x.pf" and decoded["versionExport"] == [1.0]
    assert decoded["g_objects"] == ["11", None] and decoded["versionVersion"] == ["12"]
    assert read_electrical_matrix_data(payload[:-1], 0, len(payload) - 1, schema) is None
    old_entries: list[tuple[str, int]] = [("versionExport", 300), ("cbFileExports", 300), ("fileNames", 306),
                                          ("g_file", 307), ("dataExtBlob", 303), ("root_id", 400),
                                          ("fold_id", 400), ("g_objects", 401), ("versionVersion", 401), ("charact", 500)]
    old_schema: Schema = Schema("ComPfdexport", [Field(name, kind, 0, 0) for name, kind in old_entries])
    old_payload: bytes = (struct.pack("<IdIdII", 1, 1.0, 1, 2.0, 1, 4) + b"a; b"
                          + struct.pack("<I", 4) + b"x.pf" + struct.pack("<IQII", 0, 7, 0, 0))
    old_decoded: dict[str, Any] | None = read_electrical_matrix_data(old_payload, 0, len(old_payload), old_schema)
    assert old_decoded is not None and old_decoded["cbFileExports"] == [2.0] and old_decoded["fileNames"] == ["a; b"]
    assert read_electrical_matrix_data(old_payload[:-1], 0, len(old_payload) - 1, old_schema) is None


def test_gb_reduced_model_generators(tmp_path: Path) -> None:
    """Verify generator links in the GB model's empty-vector encoding.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    source: Path = Path(__file__).parent / "GB Reduced Model.pfd"
    circuit: DgsCircuit = pfd_to_dgs_circuit(source)
    source_data: bytes = decode_pfd(source)
    source_schemas: dict[int, Schema] = read_schemas(source_data)
    records: list[dict[str, Any]] = read_objects(source_data, source_schemas)
    source_objects: dict[str, dict[str, Any]] = {str(record["id"]): record for record in records}
    source_records: dict[str, dict[str, Any]] = {str(record["id"]): record["attributes"] for record in records}
    source_parents: dict[str, int] = {str(record["id"]): record["parent_id"] for record in records}
    assert {item.ID: item.obj_id for item in circuit.intrefs} == {
        "1970549": "1955617", "1970554": "1957512", "1978243": "1957407"}
    assert {item.ID: item.pbusbar for item in circuit.elmphis} == {
        "1956443": "1956801", "1956527": "1956852"}
    measurements: DgsCircuit = DgsCircuit()
    measurements.intrefs.extend(circuit.intrefs)
    measurements.elmphis.extend(circuit.elmphis)
    measurement_path: Path = tmp_path / "gb_measurement_links.dgs"
    measurements.write_dgs(str(measurement_path))
    restored_measurements: DgsCircuit = DgsCircuit()
    restored_measurements.parse_dgs(str(measurement_path))
    assert {item.ID: item.obj_id for item in restored_measurements.intrefs} == {
        item.ID: item.obj_id for item in measurements.intrefs}
    assert {item.ID: item.pbusbar for item in restored_measurements.elmphis} == {
        item.ID: item.pbusbar for item in measurements.elmphis}
    assert len(circuit.intgrfnets) == 68
    for diagram in circuit.intgrfnets:
        assert diagram.sDefSym == source_records[diagram.ID]["sDefSym"]
        assert diagram.sDefSiteSym == source_records[diagram.ID]["sDefSiteSym"]
        assert diagram.sAttr == source_records[diagram.ID].get("sAttr", None)
        assert diagram.sSubstTyp == source_records[diagram.ID].get("sSubstTyp", None)
        assert diagram.sSymbol == source_records[diagram.ID].get("sSymbol", None)
    diagrams: DgsCircuit = DgsCircuit()
    diagrams.intgrfnets.extend(circuit.intgrfnets)
    diagram_path: Path = tmp_path / "gb_diagrams.dgs"
    diagrams.write_dgs(str(diagram_path))
    restored_diagrams: DgsCircuit = DgsCircuit()
    restored_diagrams.parse_dgs(str(diagram_path))
    assert [(item.ID, item.sDefSym, item.sDefSiteSym, item.sAttr, item.sSubstTyp, item.sSymbol)
            for item in restored_diagrams.intgrfnets] == [
        (item.ID, item.sDefSym, item.sDefSiteSym, item.sAttr, item.sSubstTyp, item.sSymbol)
        for item in diagrams.intgrfnets]
    assert sum(bool(route.signals) for route in circuit.blkfroms) == 38
    assert sum(bool(route.signals) for route in circuit.blkgotos) == 8
    for routes in (circuit.blkfroms, circuit.blkgotos):
        for route in routes:
            assert route.sSig_0 == source_records[route.ID].get("sSig", "")
    routing: DgsCircuit = DgsCircuit()
    routing.blkfroms.extend(circuit.blkfroms)
    routing.blkgotos.extend(circuit.blkgotos)
    routing_path: Path = tmp_path / "gb_routing.dgs"
    routing.write_dgs(str(routing_path))
    restored_routing: DgsCircuit = DgsCircuit()
    restored_routing.parse_dgs(str(routing_path))
    for original, restored in ((routing.blkfroms, restored_routing.blkfroms),
                               (routing.blkgotos, restored_routing.blkgotos)):
        assert {route.ID: route.signals for route in original} == {route.ID: route.signals for route in restored}
    composite: dgs_dev.ElmComp = next(item for item in circuit.elmcomps if item.ID == "1955625")
    assert composite.pblk[:3] == ["1955039", "1955032", "1955088"]
    assert composite.pelm[:3] == ["1955626", "1955627", "1955628"]
    assert next(item for item in circuit.elmboundaries if item.ID == "1979621").cubicles == ["1977898"]
    assert next(item for item in circuit.elmrelays if item.ID == "1981204").pelm[:4] == [None, "1981205", "1981206", "1981207"]
    assert all(switch.desc == source_records[switch.ID]["desc"] for switch in circuit.elmcoups)
    switch: dgs_dev.ElmCoup = next(item for item in circuit.elmcoups if item.ID == "1955936")
    assert switch.desc and '<Attribute Name="iSubset"' in switch.desc
    switch_circuit: DgsCircuit = DgsCircuit()
    switch_circuit.elmcoups.append(switch)
    switch_path: Path = tmp_path / "gb_switch.dgs"
    switch_circuit.write_dgs(str(switch_path))
    restored_switch: DgsCircuit = DgsCircuit()
    restored_switch.parse_dgs(str(switch_path))
    assert restored_switch.elmcoups[0].desc == switch.desc
    for group in (circuit.blkdefs, circuit.staswitchs, circuit.typcons, circuit.typlnes, circuit.inttemplates):
        for item in group:
            if "desc" in source_records[item.ID]:
                assert item.desc == source_records[item.ID]["desc"]
            else:
                pass
    assert next(item for item in circuit.blkdefs if item.ID == "1955064").desc == source_records["1955064"]["desc"]
    block_metadata: dgs_dev.BlkDef = next(item for item in circuit.blkdefs if item.ID == "1956774")
    assert block_metadata.sAuthor == "DIgSILENT GmbH" and block_metadata.sVersion == "001.2.0.0"
    assert next(item for item in circuit.blkdefs if item.ID == "1956773").sAddInter == (
        "freeze_Voltage_Dip,S,freeze_up_sig,freeze_low_sig")
    assert next(item for item in circuit.blkdefs if item.ID == "1955072").sPSSEParam == source_records["1955072"]["sPSSEParam"]
    assert next(item for item in circuit.typcons if item.ID == "1955863").desc == source_records["1955863"]["desc"]
    assert next(item for item in circuit.typtr2s if item.ID == "1955820").desc == (
        '11.Jan.2008\n<Attribute Name="AHR Family Type" Type="string">P32</>')
    assert next(item for item in circuit.typsyms if item.ID == "1955630").desc == (
        "$Comm-tqss,Sub had no entry. Estimated value.")
    machine_type: dgs_dev.TypSym = next(item for item in circuit.typsyms if item.ID == "1955630")
    assert machine_type.pfd_vectors["satv"][:4] == [0.5, 0.6, 0.7, 0.8]
    assert machine_type.pfd_vectors["satse"][:4] == [0.5, 0.605, 0.706, 0.8065]
    assert machine_type.saturation_voltage_points == machine_type.pfd_vectors["satv"]
    machine_circuit: DgsCircuit = DgsCircuit()
    machine_circuit.typsyms.append(machine_type)
    machine_path: Path = tmp_path / "gb_saturation.dgs"
    machine_circuit.write_dgs(str(machine_path))
    restored_machine: DgsCircuit = DgsCircuit()
    restored_machine.parse_dgs(str(machine_path))
    assert restored_machine.typsyms[0].pfd_vectors["satv"] == machine_type.pfd_vectors["satv"]
    assert restored_machine.typsyms[0].saturation_excitation_points == machine_type.pfd_vectors["satse"]
    generator: dgs_dev.ElmSym = next(item for item in circuit.elmsyms if item.ID == "1956726")
    assert generator.cap_P[:3] == [0.0, 23.5, 46.0]
    assert generator.cap_Qmn[:3] == [-55.82, -47.27, -39.08]
    assert generator.cap_Qmx[:3] == [104.1, 102.4, 97.28]
    controller: dgs_dev.ElmStactrl = next(item for item in circuit.elmstactrls if item.ID == "1959312")
    assert controller.vqq[:3] == [1.0, 1.0, 1.0]
    capability_circuit: DgsCircuit = DgsCircuit()
    capability_circuit.elmsyms.append(generator)
    capability_circuit.elmstactrls.append(controller)
    sparse_controller: dgs_dev.ElmStactrl = dgs_dev.ElmStactrl()
    sparse_controller.ID = "sparse"
    sparse_controller.psym = ["42", None, "44"]
    sparse_controller.pshunts = [None, "45", "46"]
    sparse_controller.vqq = [0.95, 1.05]
    capability_circuit.elmstactrls.append(sparse_controller)
    capability_path: Path = tmp_path / "gb_capability.dgs"
    capability_circuit.write_dgs(str(capability_path))
    restored_capability: DgsCircuit = DgsCircuit()
    restored_capability.parse_dgs(str(capability_path))
    assert restored_capability.elmsyms[0].cap_P == generator.cap_P
    assert restored_capability.elmsyms[0].cap_Qmn == generator.cap_Qmn
    assert restored_capability.elmsyms[0].cap_Qmx == generator.cap_Qmx
    assert restored_capability.elmstactrls[0].vqq == controller.vqq
    assert restored_capability.elmstactrls[0].psym == controller.psym
    assert restored_capability.elmstactrls[1].psym == sparse_controller.psym
    assert restored_capability.elmstactrls[1].pshunts == sparse_controller.pshunts
    assert restored_capability.elmstactrls[1].vqq == sparse_controller.vqq
    malformed_controller: dgs_dev.ElmStactrl = dgs_dev.ElmStactrl.parse_line("1;999999999;1;999999999;2", {
        "ID": 0, "psym:SIZEROW": 1, "psym:0": 2, "pshunts:SIZEROW": 3, "pshunts:0": 4})
    assert malformed_controller.psym == [] and malformed_controller.pshunts == []
    description_circuit: DgsCircuit = DgsCircuit()
    description_circuit.blkdefs.append(next(item for item in circuit.blkdefs if item.ID == "1955064"))
    description_circuit.blkdefs.append(block_metadata)
    description_circuit.staswitchs.append(next(item for item in circuit.staswitchs if item.ID == "1968470"))
    description_circuit.typcons.append(next(item for item in circuit.typcons if item.ID == "1955863"))
    description_circuit.typlnes.append(next(item for item in circuit.typlnes if item.ID == "1963198"))
    description_circuit.inttemplates.append(next(item for item in circuit.inttemplates if item.ID == "1982653"))
    description_circuit.blkslots.append(circuit.blkslots[0])
    description_circuit.blkrefs.append(circuit.blkrefs[0])
    description_path: Path = tmp_path / "gb_descriptions.dgs"
    description_circuit.write_dgs(str(description_path))
    restored_descriptions: DgsCircuit = DgsCircuit()
    restored_descriptions.parse_dgs(str(description_path))
    for group in (restored_descriptions.blkdefs, restored_descriptions.staswitchs, restored_descriptions.typcons,
                  restored_descriptions.typlnes, restored_descriptions.inttemplates):
        assert group[0].desc == source_records[group[0].ID]["desc"]
    assert restored_descriptions.blkdefs[1].sAuthor == block_metadata.sAuthor
    assert restored_descriptions.blkdefs[1].sVersion == block_metadata.sVersion
    assert restored_descriptions.blkdefs[0].pfd_equations == source_records["1955064"]["sAddEquat"]
    assert restored_descriptions.blkdefs[0].sParams == source_records["1955064"]["sParams"]
    assert restored_descriptions.blkslots[0].sInput == circuit.blkslots[0].sInput
    assert restored_descriptions.blkslots[0].sOutput == circuit.blkslots[0].sOutput
    assert restored_descriptions.blkrefs[0].sParams == circuit.blkrefs[0].sParams
    assert restored_descriptions.blkrefs[0].sStates == circuit.blkrefs[0].sStates
    for slot in circuit.blkslots:
        assert slot.sInput == source_records[slot.ID]["sInput"]
        assert slot.sOutput == source_records[slot.ID]["sOutput"]
    for reference in circuit.blkrefs:
        assert reference.sParams == source_records[reference.ID]["sParams"]
        assert reference.sStates == source_records[reference.ID]["sStates"]
    tower_type: dgs_dev.TypTow = next(item for item in circuit.typtows if item.ID == "1955862")
    assert tower_type.pcond_e == ["1955863"] and tower_type.pcond_c == ["1955864"]
    assert tower_type.nphas == [3.0] and tower_type.ktrto == [0.0]
    assert tower_type.xy_e == [[0.0, 44.04]]
    assert tower_type.xy_c == [[6.93, 10.16, 8.33, 33.49, 23.02, 14.18]]
    assert tower_type.raw_pfd_payload is None
    tower_circuit: DgsCircuit = DgsCircuit()
    tower_circuit.typtows.extend(circuit.typtows)
    tower_path: Path = tmp_path / "gb_tower_type.dgs"
    tower_circuit.write_dgs(str(tower_path))
    assert "tower source data cannot yet be fully serialized" not in str(tower_circuit.logger)
    restored_tower: DgsCircuit = DgsCircuit()
    restored_tower.parse_dgs(str(tower_path))
    assert len(restored_tower.typtows) == len(circuit.typtows) == 8
    for source_tower, parsed_tower in zip(circuit.typtows, restored_tower.typtows):
        assert parsed_tower.ID == source_tower.ID
        assert parsed_tower.pcond_e == source_tower.pcond_e
        assert parsed_tower.pcond_c == source_tower.pcond_c
        assert parsed_tower.pfd_vectors == source_tower.pfd_vectors
        assert parsed_tower.pfd_matrices == source_tower.pfd_matrices
        assert parsed_tower.pfd_matrix_columns == source_tower.pfd_matrix_columns
        assert parsed_tower.pfd_description == source_tower.pfd_description
        assert parsed_tower.pfd_description_components == source_tower.pfd_description_components
    for equipment in (circuit.elmterms, circuit.elmlnes, circuit.elmtr2s, circuit.elmlods, circuit.elmsyms):
        for element in equipment:
            source_fields: dict[str, Any] = source_records[element.ID]
            assert element.gnrl_modby == source_fields["gnrl_modby"]
            assert element.iSchemeStatus == source_fields["iSchemeStatus"]
            cells: list[str] = next(csv.reader(io.StringIO(element.to_dgs_line()), delimiter=";"))
            for prop, cell in zip(element.properties_list, cells):
                if prop.description.startswith("Stored ") and prop.name in source_fields:
                    assert prop.parse(cell) == source_fields[prop.name], (element.ID, prop.name)
                else:
                    pass
    for equipment in (circuit.elmgenstats, circuit.elmasms, circuit.elmxnets, circuit.elmtr3s, circuit.typtr2s,
                      circuit.typlnes, circuit.typsyms, circuit.typtr3s, circuit.elmshnts,
                      circuit.elmstactrls, circuit.comldfs, circuit.elmcoups, circuit.intgrfs,
                      circuit.intgrfcons, circuit.stacubics, circuit.staswitchs, circuit.blksigs,
                      circuit.blkdefs, circuit.blkslots, circuit.blkrefs, circuit.elmdsls, circuit.elmcomps,
                      circuit.blksums, circuit.blkmuls, circuit.blkdivs, circuit.blkfroms, circuit.intrefs,
                      circuit.intfolders, circuit.relfrqs, circuit.rellslogics, circuit.relulims,
                      circuit.relfmeas, circuit.typlogics, circuit.rellogics, circuit.charefs,
                      circuit.chavecs, circuit.typulims, circuit.elmsubstats, circuit.elmrelays,
                      circuit.typfuses, circuit.stacts, circuit.stavts, circuit.typcons,
                      circuit.typtows, circuit.elmbranches, circuit.elmvscs, circuit.elmvscmonos,
                      circuit.elmtr4s, circuit.typtr4s, circuit.elmnets, circuit.elmareas,
                      circuit.elmzones, circuit.elmsites, circuit.intgrfnets, circuit.elmlnesecs,
                      circuit.elmtows, circuit.elmsvss, circuit.elmsinds, circuit.elmscaps, circuit.elmzpus,
                      circuit.typlods, circuit.typasmos, circuit.typswitches, circuit.stavmeas,
                      circuit.staimeas, circuit.stapqmeas, circuit.intqlims, circuit.elmboundaries,
                      circuit.elmfeeders, circuit.typgeos, circuit.elmnecs, circuit.elmowners,
                      circuit.relfuses, circuit.typvts, circuit.typcts, circuit.elmgndswts,
                      circuit.typfrqs, circuit.intmats, circuit.blkswts, circuit.blkgotos,
                      circuit.typfmeas, circuit.inttemplates, circuit.intthratings, circuit.intqpcurves):
        for element in equipment:
            source_fields = source_records[element.ID]
            cells = next(csv.reader(io.StringIO(element.to_dgs_line()), delimiter=";"))
            for prop, cell in zip(element.properties_list, cells):
                if prop.description.startswith("Stored ") and prop.name in source_fields:
                    assert prop.parse(cell) == source_fields[prop.name], (element.ID, prop.name)
                else:
                    pass
    for nodes in (circuit.blkdivs, circuit.blkmuls, circuit.blkswts):
        for node in nodes:
            assert node.fold_id == (str(source_parents[node.ID]) if source_parents[node.ID] else None)
    for generators in (circuit.elmgenstats, circuit.elmsyms):
        for generator in generators:
            source_record: dict[str, Any] = source_objects[generator.ID]
            source_offset: int = source_record["offset"]
            source_size: int = struct.unpack_from("<I", source_data, source_offset - 4)[0]
            references: dict[str, str] | None = read_generator_references(
                source_data, source_offset, source_size, source_schemas[source_record["class_id"]])
            assert references is not None
            cells = next(csv.reader(io.StringIO(generator.to_dgs_line()), delimiter=";"))
            for prop, cell in zip(generator.properties_list, cells):
                if prop.description.startswith("Stored ") and " reference " in prop.description:
                    assert prop.parse(cell) == references.get(prop.name, None), (generator.ID, prop.name)
                else:
                    pass
    known_ids: set[int] = {record["id"] for record in records}
    known_ids.update(int(reference) for reference in circuit.pfd_external_references if reference.isdecimal())
    validated_reference_records: int = 0
    for equipment in (circuit.elmlnes, circuit.elmlods, circuit.elmtr2s, circuit.elmterms,
                      circuit.elmsubstats, circuit.elmshnts, circuit.stavmeas, circuit.stapqmeas,
                      circuit.staimeas, circuit.intgrfnets, circuit.blkdefs, circuit.stavts,
                      circuit.elmcoups, circuit.elmscaps, circuit.typtr2s, circuit.typsyms, circuit.elmnets,
                      circuit.comldfs, circuit.elmfeeders, circuit.elmlnesecs, circuit.elmnecs,
                      circuit.elmsinds, circuit.elmsites, circuit.elmsvss, circuit.elmtr4s,
                      circuit.elmvscmonos, circuit.elmvscs, circuit.relfuses, circuit.typasmos,
                      circuit.typcons, circuit.typcts, circuit.typgeos, circuit.typlods, circuit.typtr4s,
                      circuit.typvts, circuit.typswitches, circuit.elmzpus):
        for element in equipment:
            source_record = source_objects[element.ID]
            source_offset = source_record["offset"]
            source_size = struct.unpack_from("<I", source_data, source_offset - 4)[0]
            references = read_pfd_reference_tail(source_data, source_offset, source_size,
                                                 source_schemas[source_record["class_id"]], known_ids)
            if references is not None:
                validated_reference_records += 1
                cells = next(csv.reader(io.StringIO(element.to_dgs_line()), delimiter=";"))
                for prop, cell in zip(element.properties_list, cells):
                    if prop.description.startswith("Stored ") and " reference " in prop.description:
                        assert prop.parse(cell) == references.get(prop.name, None), (element.ID, prop.name)
                    elif prop.name in references and prop.dgs_type.startswith("p"):
                        assert prop.parse(cell) == references[prop.name], (element.ID, prop.name)
                    else:
                        pass
            else:
                pass
    assert validated_reference_records > 0
    assert sum(bool(block.configScript) for block in circuit.blkdefs) == 4
    assert sum(bool(transformer.pbusbar) for transformer in circuit.stavts) == 1
    assert len(circuit.comdpls) == 303 and all(item.raw_pfd_payload is None for item in circuit.comdpls)
    script: dgs_dev.ComDpl = next(item for item in circuit.comdpls if item.ID == "1957004")
    assert len(script.xScript) == 7491 and len(script.IntName) == 2
    # Verify each newly recognized GB record has a decoded payload.
    for objects in (circuit.pltvectorplots, circuit.plteigenmodes, circuit.pltcomplexdatas,
                    circuit.plteigenvaluess, circuit.intversions):
        assert objects and all(item.raw_pfd_payload is None for item in objects)
    assert len(circuit.pltvectorplots) == len(circuit.plteigenmodes) == 2
    assert len(circuit.pltcomplexdatas) == len(circuit.plteigenvaluess) == len(circuit.intversions) == 1
    assert circuit.intversions[0].ID == "1984929"
    assert not circuit.unmapped_objects
    plot_circuit: DgsCircuit = DgsCircuit()
    plot_circuit.pltvectorplots.extend(circuit.pltvectorplots)
    plot_circuit.plteigenmodes.extend(circuit.plteigenmodes)
    plot_circuit.pltcomplexdatas.extend(circuit.pltcomplexdatas)
    plot_circuit.plteigenvaluess.extend(circuit.plteigenvaluess)
    plot_circuit.intversions.extend(circuit.intversions)
    plot_file: Path = tmp_path / "gb_special_plots.dgs"
    plot_circuit.write_dgs(str(plot_file))
    restored_plots: DgsCircuit = DgsCircuit()
    restored_plots.parse_dgs(str(plot_file))
    for originals, restored in ((plot_circuit.pltvectorplots, restored_plots.pltvectorplots),
                                (plot_circuit.plteigenmodes, restored_plots.plteigenmodes),
                                (plot_circuit.pltcomplexdatas, restored_plots.pltcomplexdatas),
                                (plot_circuit.plteigenvaluess, restored_plots.plteigenvaluess)):
        assert len(originals) == len(restored)
        for original, copy in zip(originals, restored):
            assert original.ID == copy.ID
            assert original.numeric_vectors() == copy.numeric_vectors()
            assert original.reference_vectors() == copy.reference_vectors()
    assert restored_plots.intversions[0].ID == plot_circuit.intversions[0].ID
    assert restored_plots.intversions[0].desc == plot_circuit.intversions[0].desc
    for commands in (circuit.comgrps, circuit.comheatmaps, circuit.cominterfconfs, circuit.comloadsnapshots,
                     circuit.commodress, circuit.comsgllayouts):
        assert len(commands) == 1 and commands[0].raw_pfd_payload is None
    assert circuit.comsgllayouts[0].neighborStartElems == "1977549"
    assert circuit.comsgllayouts[0].interchangeStartNodes == "1977550"
    assert circuit.comsgllayouts[0].useCustomTargLayProt is None
    assert len(circuit.setprjs) == 1 and circuit.setprjs[0].raw_pfd_payload is None
    assert circuit.setprjs[0].ID == "1955855" and circuit.setprjs[0].useNewPlotFramework == 1
    assert circuit.setprjs[0].drawingToolbarStateModelicaClocked is None
    assert circuit.setprjs[0].drawingToolbarStateModelicaHybrid is None
    assert len(circuit.compfdimports) == 1 and circuit.compfdimports[0].raw_pfd_payload is None
    assert circuit.compfdimports[0].ID == "1977453" and circuit.compfdimports[0].g_selectedFiles is None
    assert circuit.compfdimports[0].cbFileImports is None and circuit.compfdimports[0].fileNames is None
    assert len(circuit.intprjs) == 1 and circuit.intprjs[0].raw_pfd_payload is None
    assert circuit.intprjs[0].ID == "1955001" and circuit.intprjs[0].customPrjDir is None
    assert circuit.intprjs[0].deletionBehaviour is None
    assert len(circuit.comimports) == len(circuit.comexports) == 1
    assert circuit.comimports[0].raw_pfd_payload is None and circuit.comexports[0].raw_pfd_payload is None
    assert circuit.comimports[0].ID == "1973397" and circuit.comexports[0].ID == "1976804"
    for commands in (circuit.comnews, circuit.comopfs, circuit.comsimoutages, circuit.comwrs):
        assert len(commands) == 1 and commands[0].raw_pfd_payload is None
    assert circuit.comnews[0].mdlType is None and circuit.comopfs[0].showFullLdfOutput is None
    assert circuit.comwrs[0].copyToClipboard is None and circuit.comsimoutages[0].calcPeriod is None
    assert len(circuit.settabgroups) == 4 and all(item.raw_pfd_payload is None for item in circuit.settabgroups)
    assert all(item.principalIndex is None and item.orthoIndex is None and item.orthoExtent is None
               for item in circuit.settabgroups)
    assert sorted(len(item.tabSet) for item in circuit.settabgroups) == [0, 0, 11, 17]
    tab_circuit: DgsCircuit = DgsCircuit()
    tab_circuit.settabgroups.extend(circuit.settabgroups)
    tab_file: Path = tmp_path / "gb_tabs.dgs"
    tab_circuit.write_dgs(str(tab_file))
    restored_tabs: DgsCircuit = DgsCircuit()
    restored_tabs.parse_dgs(str(tab_file))
    assert [item.tabSet for item in restored_tabs.settabgroups] == [item.tabSet for item in circuit.settabgroups]
    assert all(item.principalIndex is None and item.orthoIndex is None and item.orthoExtent is None
               for item in restored_tabs.settabgroups)
    assert "PFD plot layouts could not be validated" not in str(circuit.logger)
    assert len(circuit.pltdataseries) == 18 and sum(len(item.curveTableElement) for item in circuit.pltdataseries) == 365
    series_circuit: DgsCircuit = DgsCircuit()
    series_circuit.pltdataseries.extend(circuit.pltdataseries)
    series_file: Path = tmp_path / "gb_series.dgs"
    series_circuit.write_dgs(str(series_file))
    restored_series: DgsCircuit = DgsCircuit()
    restored_series.parse_dgs(str(series_file))
    assert len(restored_series.pltdataseries) == 18
    for original, restored in zip(circuit.pltdataseries, restored_series.pltdataseries):
        assert restored.curveVariableStore == original.curveVariableStore
        assert restored.curveTableElement == original.curveTableElement
        assert restored.curveTableResultFile == original.curveTableResultFile
    assert "PFD result layouts could not be validated" not in str(circuit.logger)
    assert "PFD relay type layouts could not be validated" not in str(circuit.logger)
    assert "PFD selection or filter layouts could not be validated" not in str(circuit.logger)
    assert len(circuit.setfilts) == 2 and all(item.ptrName is None for item in circuit.setfilts)
    assert len(circuit.typrelays) == 2 and all(item.sCopyright is None for item in circuit.typrelays)
    relay_circuit: DgsCircuit = DgsCircuit()
    relay_circuit.typrelays.extend(circuit.typrelays)
    relay_file: Path = tmp_path / "gb_relay_types.dgs"
    relay_circuit.write_dgs(str(relay_file))
    restored_relay_types: DgsCircuit = DgsCircuit()
    restored_relay_types.parse_dgs(str(relay_file))
    assert all(item.sCopyright is None for item in restored_relay_types.typrelays)
    assert [item.pblk for item in restored_relay_types.typrelays] == [item.pblk for item in circuit.typrelays]
    assert len(circuit.intgrflayers) == 737
    assert all(len(item.loadGenPrioColsR) == 3 for item in circuit.intgrflayers)
    assert "diagram layer layouts could not be validated" not in str(circuit.logger)
    assert len(circuit.comcosims) == len(circuit.comcosimsetups) == 1
    assert circuit.comcosims[0].raw_pfd_payload is None and circuit.comcosimsetups[0].raw_pfd_payload is None
    assert circuit.comcosims[0].keepLdfMeth is None and circuit.comcosimsetups[0].doNotExeInc is None
    assert circuit.comcosims[0].results == "1957516" and circuit.comcosims[0].pBounds == [None]
    assert len(circuit.comshcs) == 1 and circuit.comshcs[0].raw_pfd_payload is None
    assert circuit.comshcs[0].ID == "1966969" and circuit.comshcs[0].calcCont is None
    assert circuit.comshcs[0].IchgThrsh is None
    assert len(circuit.setcolschemes) == 1 and circuit.setcolschemes[0].raw_pfd_payload is None
    assert circuit.setcolschemes[0].ID == "1976904" and len(circuit.setcolschemes[0].energizing) == 42
    assert len(circuit.setcolschemes[0].alarm) == len(circuit.setcolschemes[0].colouring) == 42
    colour_circuit: DgsCircuit = DgsCircuit()
    colour_circuit.setcolschemes.extend(circuit.setcolschemes)
    colour_file: Path = tmp_path / "gb_colours.dgs"
    colour_circuit.write_dgs(str(colour_file))
    restored_colours: DgsCircuit = DgsCircuit()
    restored_colours.parse_dgs(str(colour_file))
    assert restored_colours.setcolschemes[0].energizing == circuit.setcolschemes[0].energizing
    assert restored_colours.setcolschemes[0].udefColouring == circuit.setcolschemes[0].udefColouring
    assert len(circuit.setcolourss) == 1 and circuit.setcolourss[0].raw_pfd_payload is None
    assert circuit.setcolourss[0].colPerfRest is None and len(circuit.setcolourss[0].rLLVRanges) == 3
    assert len(circuit.compfdexports) == len(circuit.comexppsses) == 1
    pfd_export: dgs_dev.ComPfdexport = circuit.compfdexports[0]
    psse_export: dgs_dev.ComExppsse = circuit.comexppsses[0]
    assert pfd_export.raw_pfd_payload is None and psse_export.raw_pfd_payload is None
    assert pfd_export.cbExportPrjData is None and pfd_export.cbAskForFiles is None
    assert pfd_export.cbFileExports is None and pfd_export.fileNames is None
    assert pfd_export.versionExport == [1.0] and pfd_export.g_objects == ["1955001"]
    assert pfd_export.versionVersion == ["1984929"] and pfd_export.g_file.endswith("GB Reduced Model.pfd")
    assert psse_export.frawFile.endswith("Reduced.raw") and psse_export.fseqFile.endswith("Reduced.seq")
    assert psse_export.fdynFile.endswith("Reduced.dyr")
    source_options: list[dgs_dev.DgsOption] = [item for item in circuit.get_all_elements_iter() if isinstance(item, dgs_dev.DgsOption)]
    assert len(source_options) == 15 and all(item.raw_pfd_payload is None for item in source_options)
    assert len(circuit.optelmlods) == len(circuit.opttyptr2s) == 1 and len(circuit.opttyplnes) == 2
    assert all(item.raw_pfd_payload is None for item in circuit.optelmlods)
    assert all(item.raw_pfd_payload is None for item in circuit.opttyptr2s)
    assert all(item.raw_pfd_payload is None for item in circuit.opttyplnes)
    assert len(circuit.intprjfolders) == 36
    folder: dgs_dev.IntPrjfolder = next(item for item in circuit.intprjfolders if item.ID == "1955004")
    assert folder.loc_name == "Study Cases" and folder.iopt_typ == "study" and folder.fold_id == "1955001"
    assert len(circuit.intsyms) == 21 and all(item.raw_pfd_payload is None for item in circuit.intsyms)
    symbol: dgs_dev.IntSym = next(item for item in circuit.intsyms if item.ID == "1962589")
    assert symbol.sGeos.startswith("Icon(\ncoordinateSystem(")
    assert len(symbol.rX) == len(symbol.rY) == 15 and symbol.raw_pfd_payload is None
    symbols: DgsCircuit = DgsCircuit()
    symbols.intsyms.extend(circuit.intsyms)
    symbol_file: Path = tmp_path / "gb_symbols.dgs"
    symbols.write_dgs(str(symbol_file))
    restored_symbols: DgsCircuit = DgsCircuit()
    restored_symbols.parse_dgs(str(symbol_file))
    assert len(restored_symbols.intsyms) == len(circuit.intsyms)
    for original_symbol, restored_symbol in zip(circuit.intsyms, restored_symbols.intsyms):
        assert restored_symbol.ID == original_symbol.ID and restored_symbol.sGeos == original_symbol.sGeos
        assert restored_symbol.rX == original_symbol.rX and restored_symbol.rY == original_symbol.rY
        assert restored_symbol.to_dgs_line() == original_symbol.to_dgs_line()
    assert len(circuit.elmterms) == 1414
    assert len(circuit.elmsyms) == 174
    assert len(circuit.elmtr2s) == 318
    assert all(generator.typ_id for generator in circuit.elmsyms)
    assert any(generator.ID == "1955626" and generator.typ_id == "1955630" and
               generator.pQlimType == "1955631" for generator in circuit.elmsyms)
    assert any(generator.ID == "1956425" and "\u00a0" in generator.loc_name for generator in circuit.elmsyms)
    assert any(cubicle.ID == "1978125" and cubicle.obj_id == "1956425" for cubicle in circuit.stacubics)
    assert any(cubicle.ID == "1978124" and cubicle.obj_id == "1978121" for cubicle in circuit.stacubics)
    assert any(dsl.ID == "1956417" for dsl in circuit.elmdsls)
    external_dsl: dgs_dev.ElmDsl = next(dsl for dsl in circuit.elmdsls if dsl.ID == "1981401")
    assert external_dsl.typ_id == "835593" and external_dsl.typ_id in circuit.pfd_external_references
    assert len(external_dsl.params) == len(external_dsl.parameter_names) == 33
    assert len(external_dsl.signal) == len(external_dsl.pelm) == 2
    assert len(external_dsl.matrix) == 3
    assert any(graphic.ID == "1955883" for graphic in circuit.intgrfnets)
    assert any(script.ID == "1984801" for script in circuit.comdpls)
    assert len(circuit.intthratings) == 50
    rating: dgs_dev.IntThrating = next(item for item in circuit.intthratings if item.ID == "1955842")
    assert rating.raw_pfd_payload is None
    assert len(rating.preload) == 18 and len(rating.duration) == 5
    assert len(rating.MyMatrix) == 18 and all(len(row) == 5 for row in rating.MyMatrix)
    assert rating.preload[:3] == [0.0, 5.0, 10.0]
    rating_circuit: DgsCircuit = DgsCircuit()
    rating_circuit.intthratings.append(rating)
    rating_file: Path = tmp_path / "gb_rating.dgs"
    rating_circuit.write_dgs(str(rating_file))
    restored_rating_circuit: DgsCircuit = DgsCircuit()
    restored_rating_circuit.parse_dgs(str(rating_file))
    assert restored_rating_circuit.intthratings[0].preload == rating.preload
    assert restored_rating_circuit.intthratings[0].MyMatrix == rating.MyMatrix
    assert restored_rating_circuit.intthratings[0].duration == rating.duration
    assert sum(bool(line.pRating) for line in circuit.elmlnes) == 46
    assert any(line.ID == "1955838" and line.pRating == "1955840" for line in circuit.elmlnes)
    assert sum(bool(generator.pQlimType) for generator in circuit.elmgenstats) == 153
    assert sum(bool(generator.pQPcurve) for generator in circuit.elmgenstats) == 2
    assert len(circuit.intqpcurves) == 1
    qp_curve: dgs_dev.IntQpcurve = circuit.intqpcurves[0]
    assert qp_curve.ID == "1957544" and qp_curve.P == [-3000.0, 0.0, 3000.0]
    assert qp_curve.Q == [-1200.0, 0.0, -1200.0]
    assert all(generator.pQPcurve == qp_curve.ID for generator in circuit.elmgenstats if generator.pQPcurve)
    qp_circuit: DgsCircuit = DgsCircuit()
    qp_circuit.intqpcurves.append(qp_curve)
    qp_file: Path = tmp_path / "gb_qpcurve.dgs"
    qp_circuit.write_dgs(str(qp_file))
    restored_qp_circuit: DgsCircuit = DgsCircuit()
    restored_qp_circuit.parse_dgs(str(qp_file))
    assert restored_qp_circuit.intqpcurves[0].P == qp_curve.P
    assert restored_qp_circuit.intqpcurves[0].Q == qp_curve.Q
    assert restored_qp_circuit.intqpcurves[0].to_dgs_line() == qp_curve.to_dgs_line()
    assert any(generator.ID == "1955890" and generator.pQlimType == "1955892"
               for generator in circuit.elmgenstats)
    assert any(generator.ID == "1955890" and generator.costCurtailment == 150.0 and generator.lambda_ == 10.0
               for generator in circuit.elmgenstats)
    assert any(generator.loc_name == "Z04 Wind" and generator.iv_mode == 2 and generator.aCategory == "wgen"
               and generator.nphase == 3 for generator in circuit.elmgenstats)
    assert all(generator.costCurtailment is not None and generator.lambda_ is not None for generator in circuit.elmgenstats)
    assert any(generator.ID == "1955626" and generator.aCategory == "hydr" and generator.mode_inp == "DEF"
               for generator in circuit.elmsyms)
    native: DgsCircuit = DgsCircuit()
    native_file: Path = Path(__file__).parents[2] / "src/tests/data/grids/DGS/gb_reduced_complete_static_dynamic.dgs"
    native.parse_dgs(str(native_file))
    source_counts: Counter[str] = Counter(generator.loc_name for generator in circuit.elmgenstats)
    native_counts: Counter[str] = Counter(generator.loc_name for generator in native.elmgenstats)
    native_generators: dict[str, dgs_dev.ElmGenstat] = {generator.loc_name: generator for generator in native.elmgenstats
                                               if native_counts[generator.loc_name] == 1}
    source_curves: dict[str, str] = {curve.ID: curve.loc_name for curve in circuit.intqlims}
    native_curves: dict[str, str] = {curve.ID: curve.loc_name for curve in native.intqlims}
    compared: int = 0
    for generator in circuit.elmgenstats:
        native_generator: dgs_dev.ElmGenstat | None = native_generators.get(generator.loc_name, None)
        if source_counts[generator.loc_name] == 1 and native_generator is not None:
            assert generator.q_min is not None and native_generator.q_min is not None
            assert generator.q_max is not None and native_generator.q_max is not None
            assert math.isclose(generator.q_min, native_generator.q_min, rel_tol=1e-5, abs_tol=1e-5)
            assert math.isclose(generator.q_max, native_generator.q_max, rel_tol=1e-5, abs_tol=1e-5)
            if generator.phiini is not None and native_generator.phiini is not None:
                assert math.isclose(generator.phiini, native_generator.phiini, rel_tol=1e-5, abs_tol=1e-5)
            else:
                pass
            source_curve: str | None = source_curves.get(generator.pQlimType, None)
            native_curve: str | None = native_curves.get(native_generator.pQlimType, None)
            if source_curve is not None and native_curve is not None:
                assert source_curve == native_curve
                compared += 1
            else:
                pass
        else:
            pass
    assert compared >= 140
    assert sum(bool(terminal.cpSubstat) for terminal in circuit.elmterms) == 1412
    source_terminal_counts: Counter[str] = Counter(terminal.loc_name for terminal in circuit.elmterms)
    native_terminal_counts: Counter[str] = Counter(terminal.loc_name for terminal in native.elmterms)
    native_terminals: dict[str, dgs_dev.ElmTerm] = {terminal.loc_name: terminal for terminal in native.elmterms
                                          if native_terminal_counts[terminal.loc_name] == 1}
    source_substations: dict[str, str] = {station.ID: station.loc_name for station in circuit.elmsubstats}
    native_substations: dict[str, str] = {station.ID: station.loc_name for station in native.elmsubstats}
    compared_substations: int = 0
    for terminal in circuit.elmterms:
        native_terminal: dgs_dev.ElmTerm | None = native_terminals.get(terminal.loc_name, None)
        if source_terminal_counts[terminal.loc_name] == 1 and native_terminal is not None:
            source_substation: str | None = source_substations.get(terminal.cpSubstat, None)
            native_substation: str | None = native_substations.get(native_terminal.cpSubstat, None)
            if source_substation is not None and native_substation is not None:
                assert source_substation == native_substation
                compared_substations += 1
            else:
                pass
        else:
            pass
    assert compared_substations >= 12
    assert sum(bool(terminal.cpZone) for terminal in circuit.elmterms) == 1412
    source_zones: dict[str, str] = {zone.ID: zone.loc_name for zone in circuit.elmzones}
    native_zones: dict[str, str] = {zone.ID: zone.loc_name for zone in native.elmzones}
    native_by_station_name: dict[tuple[str | None, str], dgs_dev.ElmTerm] = {
        (native_substations.get(terminal.cpSubstat, None), terminal.loc_name): terminal for terminal in native.elmterms
    }
    compared_zones: int = 0
    for terminal in circuit.elmterms:
        key: tuple[str | None, str] = (source_substations.get(terminal.cpSubstat, None), terminal.loc_name)
        native_terminal = native_by_station_name.get(key, None)
        if native_terminal is not None and terminal.cpZone and native_terminal.cpZone:
            assert source_zones.get(terminal.cpZone, None) == native_zones.get(native_terminal.cpZone, None)
            assert terminal.nphase == 3 and terminal.nneutral == 0
            assert math.isclose(terminal.unknom, native_terminal.unknom, rel_tol=1e-5, abs_tol=1e-4)
            compared_zones += 1
        else:
            pass
    assert compared_zones == 1412
    native_shunts: dict[tuple[str | None, str], dgs_dev.ElmShnt] = {
        (native_substations.get(shunt.fold_id, None), shunt.loc_name): shunt for shunt in native.elmshnts
    }
    compared_shunts: int = 0
    for shunt in circuit.elmshnts:
        shunt_key: tuple[str | None, str] = (source_substations.get(shunt.fold_id, None), shunt.loc_name)
        native_shunt: dgs_dev.ElmShnt | None = native_shunts.get(shunt_key, None)
        if native_shunt is not None:
            assert shunt.ctech == native_shunt.ctech
            source_g: float
            source_b: float
            native_g: float
            native_b: float
            source_g, source_b = extract_shunt_gb(shunt, 50.0, Logger())
            native_g, native_b = extract_shunt_gb(native_shunt, 50.0, Logger())
            assert math.isclose(source_g, native_g, rel_tol=1e-4, abs_tol=1e-4)
            assert math.isclose(source_b, native_b, rel_tol=1e-4, abs_tol=1e-4)
            compared_shunts += 1
        else:
            pass
    assert compared_shunts == 10
    assert len(circuit.elmpvsyss) == 1
    pv: dgs_dev.ElmPvsys = circuit.elmpvsyss[0]
    assert pv.ID == "1982658" and pv.sgn == 110000.0 and pv.pini == 100000.0
    assert pv.raw_pfd_payload is None and pv.pfd_source_attributes["npnum"] == 1
    assert "photovoltaic source fields are retained as raw PFD data" not in str(circuit.logger)
    assert pv.nphase == 3 and pv.availFactor == 100.0 and pv.chr_name == ""
    photovoltaic_circuit: DgsCircuit = DgsCircuit()
    photovoltaic_circuit.elmpvsyss.append(pv)
    photovoltaic_file: Path = tmp_path / "gb_photovoltaic.dgs"
    photovoltaic_circuit.write_dgs(str(photovoltaic_file))
    restored_photovoltaic: DgsCircuit = DgsCircuit()
    restored_photovoltaic.parse_dgs(str(photovoltaic_file))
    assert restored_photovoltaic.elmpvsyss[0].to_dgs_line() == pv.to_dgs_line()
    assert restored_photovoltaic.elmpvsyss[0].numeric_vectors() == pv.numeric_vectors()
    assert restored_photovoltaic.elmpvsyss[0].chr_name == ""


def test_sein_external_block_references(tmp_path: Path) -> None:
    """Retain block references to definitions outside the exported project.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    source: Path = Path(__file__).parent / "Modelo del SEIN 2026.pfd"
    circuit: DgsCircuit = pfd_to_dgs_circuit(source)
    capacitor: dgs_dev.ElmScap = next(item for item in circuit.elmscaps if item.ID == "5161348")
    assert capacitor.pfd_vectors["Im"][:3] == [0.0, 0.0, 0.0]
    assert capacitor.pfd_vectors["Vm"][:3] == [0.0, 0.0, 0.0]
    voltage_type: dgs_dev.TypVt = next(item for item in circuit.typvts if item.ID == "5174571")
    current_type: dgs_dev.TypCt = next(item for item in circuit.typcts if item.ID == "4973040")
    assert voltage_type.primtaps[:3] == [230.0, 240.0, 260.0]
    assert current_type.primtaps == [200.0] and current_type.sectaps == [1.0]
    protection_curve: dgs_dev.TypChatoc = next(item for item in circuit.typchatocs if item.ID == "4540120")
    assert len(protection_curve.vmat) == 4 and protection_curve.vmat_SIZECOL == 1
    assert protection_curve.vmat[0] == [28.27]
    protection_circuit: DgsCircuit = DgsCircuit()
    protection_circuit.typchatocs.append(protection_curve)
    protection_path: Path = tmp_path / "sein_protection_curve.dgs"
    protection_circuit.write_dgs(str(protection_path))
    restored_protection: DgsCircuit = DgsCircuit()
    restored_protection.parse_dgs(str(protection_path))
    assert restored_protection.typchatocs[0].vmat == protection_curve.vmat
    assert restored_protection.typchatocs[0].vmat_SIZECOL == 1
    characteristic: dgs_dev.ChaVec = next(item for item in circuit.chavecs if item.ID == "4500057")
    assert characteristic.scale == "4500059" and len(characteristic.vector) == 33
    assert characteristic.vector[:5] == [1.0025, 1.0, 0.972, 0.9616, 0.9534]
    frequency_scale: dgs_dev.TriFreq = next(item for item in circuit.trifreqs if item.ID == characteristic.scale)
    assert len(frequency_scale.scale) == 33 and frequency_scale.scale[:5] == [50.0, 60.0, 240.0, 360.0, 600.0]
    characteristic_circuit: DgsCircuit = DgsCircuit()
    characteristic_circuit.chavecs.append(characteristic)
    characteristic_circuit.trifreqs.append(frequency_scale)
    characteristic_path: Path = tmp_path / "sein_characteristic.dgs"
    characteristic_circuit.write_dgs(str(characteristic_path))
    restored_characteristic: DgsCircuit = DgsCircuit()
    restored_characteristic.parse_dgs(str(characteristic_path))
    assert restored_characteristic.chavecs[0].scale == characteristic.scale
    assert restored_characteristic.chavecs[0].vector == characteristic.vector
    assert restored_characteristic.trifreqs[0].ID == restored_characteristic.chavecs[0].scale
    assert restored_characteristic.trifreqs[0].scale == frequency_scale.scale
    time_characteristic: dgs_dev.ChaVec = next(item for item in circuit.chavecs if item.ID == "4539292")
    time_scale: dgs_dev.TriTime = next(item for item in circuit.tritimes if item.ID == time_characteristic.scale)
    assert len(time_characteristic.vector) == len(time_scale.scale) == 96
    assert time_characteristic.vector[:4] == [0.962668518, 0.963685409, 0.972287209, 0.980930337]
    assert time_scale.scale[:4] == [0.25, 0.5, 0.75, 1.0]
    characteristic_circuit.chavecs.append(time_characteristic)
    characteristic_circuit.tritimes.append(time_scale)
    described_characteristic: dgs_dev.ChaVec = next(item for item in circuit.chavecs if item.ID == "4682700")
    assert described_characteristic.desc == "2022_11_LT 220kV Tintaya Nueva - Pumiri"
    characteristic_circuit.chavecs.append(described_characteristic)
    characteristic_circuit.write_dgs(str(characteristic_path))
    restored_characteristic = DgsCircuit()
    restored_characteristic.parse_dgs(str(characteristic_path))
    assert restored_characteristic.chavecs[1].vector == time_characteristic.vector
    assert restored_characteristic.chavecs[1].scale == restored_characteristic.tritimes[0].ID
    assert restored_characteristic.tritimes[0].scale == time_scale.scale
    assert restored_characteristic.chavecs[2].desc == described_characteristic.desc
    sein_composite: dgs_dev.ElmComp = next(item for item in circuit.elmcomps if item.ID == "4501331")
    assert sein_composite.pblk[:2] == ["4500086", "4500087"]
    assert sein_composite.pelm[:2] == ["4501334", "4501330"]
    assert next(item for item in circuit.elmrelays if item.ID == "4502517").pelm[:4] == ["4502519", "4502520", "4502521", "4502522"]
    assert next(item for item in circuit.elmboundaries if item.ID == "4699911").cubicles == ["4507897", "4512815"]
    assert next(item for item in circuit.rellslogics if item.ID == "4566970").root_id == "4566847"
    assert next(item for item in circuit.staswitchs if item.ID == "4548883").root_id == "4547731"
    assert next(item for item in circuit.typfuses if item.ID == "4553162").pmelt == "4553164"
    current_transformer: dgs_dev.StaCt = next(item for item in circuit.stacts if item.ID == "4544537")
    assert current_transformer.typ_id == "4544538"
    transformer_circuit: DgsCircuit = DgsCircuit()
    transformer_circuit.stacts.append(current_transformer)
    transformer_path: Path = tmp_path / "sein_current_transformer.dgs"
    transformer_circuit.write_dgs(str(transformer_path))
    restored_transformer: DgsCircuit = DgsCircuit()
    restored_transformer.parse_dgs(str(transformer_path))
    assert restored_transformer.stacts[0].typ_id == "4544538"
    assert next(item for item in circuit.typlnes if item.ID == "4500210").fcharL1 == "4500212"
    assert next(item for item in circuit.charefs if item.ID == "4500153").typ_id == "4500155"
    assert next(item for item in circuit.typtr3s if item.ID == "4500227").fcharl1_h == "4500057"
    assert next(item for item in circuit.blkslots if item.ID == "4534750").pDsl == "4534776"
    assert next(item for item in circuit.blkslots if item.ID == "5201444").root_id == "5201406"
    assert next(item for item in circuit.blkdefs if item.ID == "4677263").sAuthor == "fmuino"
    assert next(item for item in circuit.blkdefs if item.ID == "4678904").autoCompCheckSum == "B7BB-F122-695C-0801|24-0-5"
    assert next(item for item in circuit.elmdsls if item.ID == "4677234").desc == "Homologado"
    assert next(item for item in circuit.elmshnts if item.ID == "4533465").mTaps[:3] == [[0.0, 0.0], [2.5, 0.0], [5.0, 0.0]]
    assert next(item for item in circuit.elmtr2s if item.ID == "4677357").mTaps[0][:2] == [198.00000049173832, 0.0]
    assert next(item for item in circuit.elmterms if item.ID == "4500070").cimRdfId == "Pando"
    assert next(item for item in circuit.elmcomps if item.ID == "4501587").desc == "Modelo Estandar"
    assert next(item for item in circuit.intfolders if item.ID == "4500084").desc == "Esto NO ELIMINAR"
    assert next(item for item in circuit.blkrefs if item.ID == "4700916").desc == "CH Zaña"
    assert next(item for item in circuit.elmsvss if item.ID == "4677419").desc == "Homologado"
    tower: dgs_dev.ElmTow = next(item for item in circuit.elmtows if item.ID == "4553016")
    assert tower.pGeo == ["4553017"] and tower.plines == ["4552917", "4552991"]
    assert tower.pCon_e == [None, None] and tower.pCon_c == [None, None]
    assert tower.pfd_vectors["towdist"] == [0.0] and tower.pfd_matrices["tmat"] == [[]]
    tower_type: dgs_dev.TypTow = next(item for item in circuit.typtows if item.ID == "4500641")
    assert tower_type.pcond_e == ["4500643", "4500643"] and tower_type.pcond_c == ["4500644"]
    assert tower_type.xy_c == [[-3.2, 0.0, 3.2, 11.51, 11.51, 11.51]]
    assert all(item.raw_pfd_payload is None for item in circuit.elmtows)
    assert all(item.raw_pfd_payload is None for item in circuit.typtows)
    tower_circuit: DgsCircuit = DgsCircuit()
    tower_circuit.elmtows.extend(circuit.elmtows)
    tower_circuit.typtows.extend(circuit.typtows)
    tower_path: Path = tmp_path / "sein_tower.dgs"
    tower_circuit.write_dgs(str(tower_path))
    restored_towers: DgsCircuit = DgsCircuit()
    restored_towers.parse_dgs(str(tower_path))
    assert len(restored_towers.elmtows) == len(circuit.elmtows)
    assert len(restored_towers.typtows) == len(circuit.typtows)
    for original_group, restored_group in ((circuit.elmtows, restored_towers.elmtows),
                                           (circuit.typtows, restored_towers.typtows)):
        for original, restored in zip(original_group, restored_group):
            assert restored.ID == original.ID
            for name, values in original.pfd_vectors.items():
                assert restored.pfd_vectors.get(name, list()) == values
            for name, values in original.pfd_matrices.items():
                assert restored.pfd_matrices.get(name, list()) == values
                assert restored.pfd_matrix_columns.get(name, 0) == original.pfd_matrix_columns[name]
    for original, restored in zip(circuit.elmtows, restored_towers.elmtows):
        assert (restored.plines, restored.pGeo, restored.pCon_e, restored.pCon_c) == (
            original.plines, original.pGeo, original.pCon_e, original.pCon_c)
    for original, restored in zip(circuit.typtows, restored_towers.typtows):
        assert (restored.pcond_e, restored.pcond_c) == (original.pcond_e, original.pcond_c)
    assert next(item for item in circuit.elmlnesecs if item.ID == "4641807").typ_id == "4641808"
    assert next(item for item in circuit.elmtr4s if item.ID == "4679931").typ_id == "4679933"
    assert next(item for item in circuit.elmvscmonos if item.ID == "4685250").p_pctrl == "4685236"
    assert next(item for item in circuit.elmfeeders if item.ID == "4699914").obj_id == "4699915"
    assert len(circuit.compfdexports) == 1 and circuit.compfdexports[0].raw_pfd_payload is None
    assert circuit.compfdexports[0].cbExportPrjData is not None and circuit.compfdexports[0].cbAskForFiles is not None
    for folders in (circuit.intbbones, circuit.intcablays, circuit.intdependencys, circuit.intevtqdss,
                    circuit.intrasfolders, circuit.intrasgroupss, circuit.setviewbookmarks):
        assert len(folders) == 1 and folders[0].raw_pfd_payload is None
    assert not circuit.unmapped_objects
    assert len(circuit.setdataexts) == 1 and circuit.setdataexts[0].raw_pfd_payload is None
    assert circuit.setdataexts[0].ID == "5206592" and circuit.setdataexts[0].currentClassManager == bytes(4)
    assert len(circuit.tritimes) == 1 and circuit.tritimes[0].raw_pfd_payload is None
    assert circuit.tritimes[0].ID == "4537672" and len(circuit.tritimes[0].scale) == 96
    assert len(circuit.comrel3s) == 2 and all(item.raw_pfd_payload is None and item.restoration == [3, 3, 3]
                                              for item in circuit.comrel3s)
    for settings in (circuit.typlodweccs, circuit.triconts, circuit.comboundarys, circuit.evttaps):
        assert len(settings) == 1 and settings[0].raw_pfd_payload is None
    assert len(circuit.visbitmaps) == len(circuit.visdefcrvs) == 1
    assert circuit.visbitmaps[0].raw_pfd_payload is None and circuit.visdefcrvs[0].raw_pfd_payload is None
    assert circuit.visbitmaps[0].ID == "5225225" and circuit.visdefcrvs[0].ID == "5225227"
    for visuals in (circuit.visbdias, circuit.visdraws, circuit.visdrawpqs, circuit.viseigens, circuit.visffts,
                    circuit.visgrfnets, circuit.vishrms, circuit.vismagndiffplts, circuit.vismodbars,
                    circuit.vismodphasors, circuit.visocplots, circuit.vispaths, circuit.vispcompdiffplts,
                    circuit.vispdcs, circuit.visplottzs, circuit.vissweepplots, circuit.visswitchs,
                    circuit.vistexts, circuit.visvecs, circuit.visvsags):
        assert visuals and all(item.raw_pfd_payload is None and len(item.Position) == 4 for item in visuals)
    for settings in (circuit.comarcreports, circuit.comstatsims, circuit.comrndests, circuit.comstos,
                     circuit.comauditreports, circuit.setfeedertoolss):
        assert settings and all(item.raw_pfd_payload is None for item in settings)
    for commands in (circuit.comcks, circuit.comcoordreports, circuit.comfeedertools,
                     circuit.comfreqresps, circuit.comprotreports, circuit.comshcsweeps):
        assert commands and all(item.raw_pfd_payload is None for item in commands)
    assert len(circuit.comsgllayouts) == 3
    assert all(item.raw_pfd_payload is None and item.useCustomTargLayProt is not None for item in circuit.comsgllayouts)
    assert len(circuit.comidents) == 4 and all(item.raw_pfd_payload is None for item in circuit.comidents)
    identification: dgs_dev.ComIdent = next(item for item in circuit.comidents if item.ID == "5216199")
    assert identification.imode == [0.0, 0.0] and identification.pelm == [None, None]
    assert len(circuit.fundistests) == 5 and len(circuit.inttriggers) == 2
    assert all(item.raw_pfd_payload is None and item.tmpVals == [] for item in circuit.fundistests)
    assert all(item.raw_pfd_payload is None for item in circuit.inttriggers)
    assert len(circuit.vismeass) == 4 and len(circuit.visvalues) == len(circuit.visxvalues) == 3
    assert all(item.raw_pfd_payload is None and len(item.Position) == 4 for item in circuit.vismeass)
    assert all(item.raw_pfd_payload is None and len(item.Position) == 4 for item in circuit.visvalues)
    assert all(item.raw_pfd_payload is None and len(item.Position) == 4 for item in circuit.visxvalues)
    value_display: dgs_dev.VisValue = next(item for item in circuit.visvalues if item.ID == "5225300")
    assert value_display.top_txt == "-0.100 kW" and value_display.bot_txt == "46.981 kW"
    assert len(circuit.visplot2s) == 6
    assert all(item.raw_pfd_payload is None for item in circuit.visplot2s)
    two_axis_plot: dgs_dev.VisPlot2 = next(item for item in circuit.visplot2s if item.ID == "5225282")
    assert two_axis_plot.Color == [2.0, 4.0] and two_axis_plot.Style == [1.0, 1.0]
    assert two_axis_plot.iPlot == [0.0, 1.0] and two_axis_plot.ResFile == [None, None]
    source_options: list[dgs_dev.DgsOption] = [item for item in circuit.get_all_elements_iter() if isinstance(item, dgs_dev.DgsOption)]
    assert source_options and all(item.raw_pfd_payload is None for item in source_options)
    assert len(circuit.elmfrls) == 1 and circuit.elmfrls[0].ID == "4516010"
    assert circuit.elmfrls[0].raw_pfd_payload is None
    assert len(circuit.elmfiles) == 4
    assert all(item.raw_pfd_payload is None for item in circuit.elmfiles)
    measurement: dgs_dev.ElmFile = next(item for item in circuit.elmfiles if item.ID == "5216081")
    assert measurement.icol == list(range(1, 25)) and measurement.afac == [1.0] * 24
    assert measurement.bfac == [0.0] * 24 and measurement.object == [None] * 24
    assert measurement.f_name.endswith("mantaro.txt")
    assert len(circuit.comprjdiffs) == 6 and len(circuit.comdsl2mods) == 5
    assert all(item.raw_pfd_payload is None for item in circuit.comprjdiffs)
    assert all(item.raw_pfd_payload is None for item in circuit.comdsl2mods)
    assert len(circuit.setprjs) == 2
    assert all(item.raw_pfd_payload is None for item in circuit.setprjs)
    settings: dgs_dev.SetPrj = next(item for item in circuit.setprjs if item.ID == "5184370")
    assert settings.sSubstTyp[0] == "Primary Substation" and len(settings.sSubstTyp) == 11
    assert len(circuit.intcmpfolds) == len(circuit.intfilts) == len(circuit.intversionmans) == len(circuit.setfolds) == 1
    assert len(circuit.setfoldflexs) == 4
    assert all(item.raw_pfd_payload is None for item in circuit.setfoldflexs)
    assert circuit.intfilts[0].ID == "4500807" and circuit.intfilts[0].fold_id == "4500808"
    for folders in (circuit.intareas, circuit.intbmus, circuit.intboundarys, circuit.intcircuits,
                    circuit.intfeeders, circuit.intoperators, circuit.intowners, circuit.intpaths,
                    circuit.introutes, circuit.intzones):
        assert len(folders) == 1 and folders[0].raw_pfd_payload is None
    assert len(circuit.intbmus) == len(circuit.intboundarys) == 1
    assert circuit.intbmus[0].ID == "4512231" and circuit.intbmus[0].fold_id == "4500013"
    assert circuit.intboundarys[0].ID == "4512232" and circuit.intboundarys[0].raw_pfd_payload is None
    assert len(circuit.typasms) == 1
    motor_type: dgs_dev.TypAsm = circuit.typasms[0]
    assert motor_type.ID == "4500889" and motor_type.raw_pfd_payload is None
    assert len(motor_type.rrttb) == len(motor_type.x1stb) == len(motor_type.x2stb) == 8
    assert len(circuit.elmshntctrls) == 2
    assert all(item.raw_pfd_payload is None for item in circuit.elmshntctrls)
    shunt_controller: dgs_dev.ElmShntctrl = next(item for item in circuit.elmshntctrls if item.ID == "5098243")
    assert shunt_controller.rembar is None and shunt_controller.p_cub == "4993236"
    assert shunt_controller.pcap == ["4993250", "4993256", "4993262", "4993268", "4993275", "4993281", "4993287", "4993293"]
    assert len(circuit.comshs) == 7
    assert all(item.raw_pfd_payload is None for item in circuit.comshs)
    results: dgs_dev.ComSh = next(item for item in circuit.comshs if item.ID == "4985057")
    assert results.p_resEig == "4984939" and results.pSelGen == [None]
    assert len(circuit.settabgroups) == 7
    assert all(item.raw_pfd_payload is None for item in circuit.settabgroups)
    tab_group: dgs_dev.SetTabgroup = next(item for item in circuit.settabgroups if item.ID == "5175350")
    assert tab_group.tabSet == ["5164151", "5164160", "5164159", "5175351"]
    assert len(circuit.setdesktops) == 7
    assert all(item.raw_pfd_payload is None for item in circuit.setdesktops)
    desktop: dgs_dev.SetDesktop = next(item for item in circuit.setdesktops if item.ID == "4985071")
    assert desktop.PlotTyp == "4985072"
    assert len(circuit.comdocus) == 7
    assert all(item.raw_pfd_payload is None for item in circuit.comdocus)
    documentation: dgs_dev.ComDocu = next(item for item in circuit.comdocus if item.ID == "4568090")
    assert len(documentation.shw_elm) > 5000 and documentation.shw_elm.startswith("ElmNet ")
    assert documentation.shw_mod.startswith("sh_basic\nsh_ldf\n")
    assert len(circuit.comdiffs) == 7
    assert all(item.raw_pfd_payload is None for item in circuit.comdiffs)
    comparison: dgs_dev.ComDiff = next(item for item in circuit.comdiffs if item.ID == "4547496")
    assert comparison.deltaval == [-20.0, -10.0, -5.0, -2.0, 2.0, 5.0, 10.0, 20.0, 100.0]
    assert comparison.deltacol == [2.0, 11.0, 4.0, 12.0, 1.0, 12.0, 4.0, 11.0, 2.0]
    assert len(circuit.comstepress) == 7
    assert all(item.raw_pfd_payload is None for item in circuit.comstepress)
    step_response: dgs_dev.ComStepres = next(item for item in circuit.comstepress if item.ID == "4628000")
    assert step_response.ptarget == "4628001" and step_response.ptemplat == "10315"
    assert len(circuit.comnews) == len(circuit.comresets) == len(circuit.comeds) == len(circuit.settimes) == 7
    assert all(item.raw_pfd_payload is None for item in circuit.comnews)
    assert all(item.raw_pfd_payload is None for item in circuit.comresets)
    assert all(item.raw_pfd_payload is None for item in circuit.comeds)
    assert all(item.raw_pfd_payload is None for item in circuit.settimes)
    create: dgs_dev.ComNew = next(item for item in circuit.comnews if item.ID == "4534822")
    assert create.pTarPrj == "1499002" and create.pTarSgl == "4500013"
    assert len(circuit.compfdimports) == 4 and len(circuit.comwrs) == 8
    assert all(item.raw_pfd_payload is None for item in circuit.compfdimports)
    assert all(item.raw_pfd_payload is None for item in circuit.comwrs)
    import_command: dgs_dev.ComPfdimport = next(item for item in circuit.compfdimports if item.ID == "4781156")
    assert import_command.g_target == "1499002" and import_command.g_file.lower().endswith(".pfd")
    assert import_command.g_contents == "PV_Matarani.IntTemplate"
    save_command: dgs_dev.ComWr = next(item for item in circuit.comwrs if item.ID == "4519196")
    assert save_command.f.lower().endswith(".pdf")
    assert len(circuit.comhldfs) == 3 and len(circuit.commods) == 6
    assert all(item.raw_pfd_payload is None for item in circuit.comhldfs)
    assert all(item.raw_pfd_payload is None for item in circuit.commods)
    harmonic: dgs_dev.ComHldf = next(item for item in circuit.comhldfs if item.ID == "4984817")
    assert harmonic.p_resvar == "4984818" and harmonic.hrm_userdef1 == [1.0]
    assert harmonic.alpha_userdef1 == [0.0] and harmonic.hrm_userdef2 == [1.0]
    modal: dgs_dev.ComMod = next(item for item in circuit.commods if item.ID == "4984938")
    assert modal.ResultFile == "4984939"
    assert len(circuit.intvecs) == 10
    assert len(circuit.comnminks) == len(circuit.comdbupds) == len(circuit.comhists) == 6
    assert all(item.raw_pfd_payload is None for item in circuit.intvecs)
    assert all(item.raw_pfd_payload is None for item in circuit.comnminks)
    assert all(item.raw_pfd_payload is None for item in circuit.comdbupds)
    assert all(item.raw_pfd_payload is None for item in circuit.comhists)
    load_vector: dgs_dev.IntVec = next(item for item in circuit.intvecs if item.ID == "4531788")
    assert len(load_vector.V) == 11 and load_vector.V[0] == 0.0
    assert load_vector.V[1] is not None and math.isclose(load_vector.V[1], 0.03)
    assert len(circuit.comfsweeps) == len(circuit.comvstabs) == len(circuit.comopfs) == 6
    assert len(circuit.comsimoutages) == 7
    assert all(item.raw_pfd_payload is None for item in circuit.comfsweeps)
    assert all(item.raw_pfd_payload is None for item in circuit.comvstabs)
    assert all(item.raw_pfd_payload is None for item in circuit.comopfs)
    assert all(item.raw_pfd_payload is None for item in circuit.comsimoutages)
    sweep: dgs_dev.ComFsweep = next(item for item in circuit.comfsweeps if item.ID == "4984814")
    assert sweep.p_resvar == "4984815"
    opf: dgs_dev.ComOpf = next(item for item in circuit.comopfs if item.ID == "4985051")
    assert opf.pResNonOpt == "4985052" and opf.pResOpt == "4985053"
    assert len(opf.solverParameterNames.splitlines()) == len(opf.solverParameterValues.splitlines()) == 6
    assert len(circuit.comimports) == len(circuit.comchecks) == len(circuit.comcheckctrls) == 7
    assert len(circuit.comsets) == 12
    assert all(item.raw_pfd_payload is None for item in circuit.comimports)
    assert all(item.raw_pfd_payload is None for item in circuit.comchecks)
    assert all(item.raw_pfd_payload is None for item in circuit.comcheckctrls)
    assert all(item.raw_pfd_payload is None for item in circuit.comsets)
    import_command: dgs_dev.ComImport = next(item for item in circuit.comimports if item.ID == "4548939")
    assert import_command.fFile.upper().endswith(".DGS")
    assert len(circuit.comexports) == 7
    export_command: dgs_dev.ComExport = next(item for item in circuit.comexports if item.ID == "4519638")
    assert export_command.raw_pfd_payload is None and export_command.fFile.endswith(".dgs")
    assert len(circuit.comreports) == 7
    assert all(item.raw_pfd_payload is None for item in circuit.comreports)
    report: dgs_dev.ComReport = next(item for item in circuit.comreports if item.ID == "5175341")
    assert len(report.vecReports) == 3 and len(report.paramsReport) == 2
    assert report.vecReports[1] == report.vecReports[2]
    assert len(circuit.comress) == 7
    assert all(item.raw_pfd_payload is None for item in circuit.comress)
    result_export: dgs_dev.ComRes = next(item for item in circuit.comress if item.ID == "5019776")
    assert len(result_export.variable.split("\n")) == len(result_export.element) == len(result_export.resultobj) == 32
    assert result_export.element[-1] is None and result_export.resultobj[-1] is None
    assert len(circuit.intcases) == 7
    assert len(circuit.intacschemes) == len(circuit.intevtshcs) == len(circuit.intscns) == 7
    assert all(item.raw_pfd_payload is None for item in circuit.intacschemes)
    assert all(item.raw_pfd_payload is None for item in circuit.intevtshcs)
    assert all(item.raw_pfd_payload is None for item in circuit.intscns)
    assert next(item for item in circuit.intscns if item.ID == "4539455").fold_id == "4500002"
    assert all(item.raw_pfd_payload is None for item in circuit.intcases)
    study_case: dgs_dev.IntCase = next(item for item in circuit.intcases if item.ID == "4500002")
    assert study_case.pRecSstage == "4500004" and study_case.toolbars == ["219"]
    assert study_case.toolboxgroups == ["221"] and study_case.toolboxes == ["224"]
    assert len(circuit.elmsecctrls) == 6
    assert all(item.raw_pfd_payload is None for item in circuit.elmsecctrls)
    secondary: dgs_dev.ElmSecctrl = next(item for item in circuit.elmsecctrls if item.ID == "4683741")
    assert len(secondary.vpp) == 9 and len(secondary.psym) == 9
    assert secondary.psym[:6] == [None] * 6 and all(secondary.psym[6:])
    assert len(circuit.comshcs) == 7 and len(circuit.comsims) == 7
    assert len(circuit.comincs) == 7 and len(circuit.comsteps) == 10 and len(circuit.comechos) == 14
    assert len(circuit.intplots) == 27 and len(circuit.setdeskpages) == 25
    assert all(item.raw_pfd_payload is None for item in circuit.intplots)
    assert all(item.raw_pfd_payload is None for item in circuit.setdeskpages)
    assert next(item for item in circuit.setdeskpages if item.ID == "5145490").pGrph == "5089517"
    assert all(item.raw_pfd_payload is None for item in circuit.comincs)
    initial: dgs_dev.ComInc = next(item for item in circuit.comincs if item.ID == "4539454")
    assert (initial.p_resvar, initial.p_event, initial.p_simscn) == ("4519782", "4519184", "4539455")
    assert all(item.raw_pfd_payload is None for item in circuit.comshcs)
    assert all(item.raw_pfd_payload is None for item in circuit.comsims)
    assert next(item for item in circuit.comshcs if item.ID == "4545854").shcobj == "4504450"
    expected: dict[str, str] = {"4630272": "22129", "4630554": "22129", "4630555": "22215",
                                 "4630559": "22129", "4638547": "22286"}
    matched: dict[str, str] = {block.ID: block.typ_id for block in circuit.blkrefs if block.ID in expected}
    assert matched == expected
    assert all(reference in circuit.pfd_external_references for reference in matched.values())
    terminal: dgs_dev.ElmTerm = next(item for item in circuit.elmterms if item.ID == "4500070")
    assert terminal.pZone == terminal.cpZone == "4500053"
    assert terminal.pArea == terminal.cpArea == "4500055"
    dc_terminal: dgs_dev.ElmTerm = next(item for item in circuit.elmterms if item.systype == 1)
    assert dc_terminal.unknom is None
    delta_shunt: dgs_dev.ElmShnt = next(item for item in circuit.elmshnts if item.ID == "4699732")
    assert delta_shunt.ctech == int(dgs_dev.DgsShuntConnection.ThreePhaseDelta)
    delta_g: float
    delta_b: float
    delta_g, delta_b = extract_shunt_gb(delta_shunt, 60.0, Logger())
    assert math.isclose(delta_b, delta_shunt.qcapn, rel_tol=1e-5, abs_tol=1e-5)
    assert len(circuit.elmgndswts) == 8
    ground_switch: dgs_dev.ElmGndswt = next(item for item in circuit.elmgndswts if item.ID == "4547846")
    assert ground_switch.loc_name == "ST-3" and ground_switch.fold_id == "4547799"
    assert len(circuit.intprjfolders) == 30
    assert any(folder.desc == "Sin Uso actual" for folder in circuit.intprjfolders)
    assert len(circuit.elmclocks) == 11
    assert any(clock.ID == "4534747" and clock.fold_id == "4534748" and clock.raw_pfd_payload is None
               for clock in circuit.elmclocks)
    assert len(circuit.elmcabsyss) == 7
    assert all(cable.raw_pfd_payload is None for cable in circuit.elmcabsyss)
    assert len(circuit.intsyms) == 15
    assert len(circuit.elmfolders) == 28
    equipment_folder: dgs_dev.ElmFolder = next(item for item in circuit.elmfolders if item.ID == "4651731")
    assert equipment_folder.p_conn1 == "4651732" and equipment_folder.raw_pfd_payload is None
    folders: DgsCircuit = DgsCircuit()
    folders.elmfolders.extend(circuit.elmfolders)
    folders_path: Path = tmp_path / "sein_equipment_folders.dgs"
    folders.write_dgs(str(folders_path))
    restored_folders: DgsCircuit = DgsCircuit()
    restored_folders.parse_dgs(str(folders_path))
    assert len(restored_folders.elmfolders) == 28
    for original, restored in zip(circuit.elmfolders, restored_folders.elmfolders):
        assert restored.ID == original.ID and restored.p_conn1 == original.p_conn1
        assert (restored.iDatCon0, restored.iDatCon1, restored.iDatCon2, restored.iDatCon3) == (
            original.iDatCon0, original.iDatCon1, original.iDatCon2, original.iDatCon3)
    assert all(symbol.sGeos and len(symbol.rX) == 15 and len(symbol.rY) == 15 for symbol in circuit.intsyms)
    assert len(circuit.typhmccurs) == 31
    assert len(circuit.trifreqs) == 15
    frequency: dgs_dev.TriFreq = next(item for item in circuit.trifreqs if item.ID == "4500059")
    assert frequency.scale[:3] == [50.0, 60.0, 240.0] and len(frequency.scale) == 33
    assert all(item.raw_pfd_payload is None for item in circuit.trifreqs)
    scales: DgsCircuit = DgsCircuit()
    scales.trifreqs.extend(circuit.trifreqs)
    scale_path: Path = tmp_path / "sein_frequency_scales.dgs"
    scales.write_dgs(str(scale_path))
    restored_scales: DgsCircuit = DgsCircuit()
    restored_scales.parse_dgs(str(scale_path))
    assert len(restored_scales.trifreqs) == 15
    for original_scale, restored_scale in zip(circuit.trifreqs, restored_scales.trifreqs):
        assert restored_scale.ID == original_scale.ID and restored_scale.scale == original_scale.scale
        assert restored_scale.desc == original_scale.desc and restored_scale.root_id == original_scale.root_id
    harmonic: dgs_dev.TypHmccur = next(item for item in circuit.typhmccurs if item.ID == "4500528")
    assert harmonic.ifreqs == [1.0, 3.0, 5.0] and harmonic.k012mat == [] and harmonic.k012mat_columns == 7
    assert all(item.raw_pfd_payload is None for item in circuit.typhmccurs)
    harmonics: DgsCircuit = DgsCircuit()
    harmonics.typhmccurs.extend(circuit.typhmccurs)
    harmonic_path: Path = tmp_path / "sein_harmonics.dgs"
    harmonics.write_dgs(str(harmonic_path))
    restored_harmonics: DgsCircuit = DgsCircuit()
    restored_harmonics.parse_dgs(str(harmonic_path))
    assert len(restored_harmonics.typhmccurs) == 31
    for original, restored in zip(circuit.typhmccurs, restored_harmonics.typhmccurs):
        assert restored.ID == original.ID and restored.vectors() == original.vectors()
        assert restored.to_dgs_line() == original.to_dgs_line()
        assert restored.k012mat == original.k012mat and restored.k012mat_columns == original.k012mat_columns
        assert restored.texts() == original.texts() and restored.doc_id == original.doc_id


def test_clock_reference_and_round_trip(tmp_path: Path) -> None:
    """Preserve clock timing and type references, rejecting malformed tails.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    fields: list[Field] = [Field("dataExtBlob", 303, 0, 0), Field("root_id", 400, 0, 32),
                           Field("fold_id", 400, 0, 40), Field("typ_id", 400, 0, 48),
                           Field("charact", 500, 0, 56)]
    schema: Schema = Schema("ElmClock", fields)
    data: bytes = struct.pack("<IQQ", 0, 2, 3)
    assert read_relay_references(data, 0, len(data), schema, {2, 3}) == {"root_id": "2", "typ_id": "3"}
    assert read_relay_references(data, 0, len(data) - 1, schema, {2, 3}) is None
    circuit: DgsCircuit = DgsCircuit()
    clock: dgs_dev.ElmClock = dgs_dev.ElmClock()
    clock.ID = "1"
    clock.fold_id = "4"
    clock.root_id = "2"
    clock.typ_id = "3"
    clock.Tp = 0.25
    clock.tonTp = 0.75
    clock.iopt_meas = 1
    circuit.elmclocks.append(clock)
    path: Path = tmp_path / "clock.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert len(restored.elmclocks) == 1
    assert restored.elmclocks[0].Tp == 0.25 and restored.elmclocks[0].tonTp == 0.75
    assert restored.elmclocks[0].root_id == "2" and restored.elmclocks[0].typ_id == "3"


def test_cable_system_vectors_and_line_references() -> None:
    """Decode cable frequency arrays and preserve empty line-reference slots.

    :return: None.
    """
    vectors: tuple[str, ...] = ("dpolar", "pzs", "pys", "pa", "pTa", "polesZ_Re", "polesZ_Im", "resZ_Re",
                                "resZ_Im", "polesY_Re", "polesY_Im", "resY_Re", "resY_Im", "polesA_Re",
                                "polesA_Im", "resA_Re", "resA_Im", "delayIdx", "summandDelayIdx", "adcFR",
                                "adc", "grpPoles", "dtmp")
    matrices: tuple[str, ...] = ("tmat", "polesA", "zerosA", "Rsvec", "Lsvec")
    fields: list[Field] = [Field(name, 300, 0, 0) for name in vectors]
    fields.extend(Field(name, 301, 0, 0) for name in matrices)
    fields.extend(Field(name, kind, 0, 0) for name, kind in (("desc", 302), ("dataExtBlob", 303),
                  ("root_id", 400), ("fold_id", 400), ("typ_id", 400), ("pRoute", 400),
                  ("plines", 401), ("charact", 500)))
    schema: Schema = Schema("ElmCabsys", fields)
    data: bytes = struct.pack("<Id", 1, 2.5) + bytes(4 * (len(vectors) - 1))
    data += struct.pack("<IIdd", 1, 2, 1.0, 3.0) + bytes(8 * (len(matrices) - 1))
    data += struct.pack("<I", 4) + b"note" + struct.pack("<IQQQIQQ", 0, 0, 10, 11, 2, 12, 0)
    values: dict[str, Any] | None = read_electrical_matrix_data(data, 0, len(data), schema)
    assert values is not None
    assert values["dpolar"] == [2.5] and values["tmat"] == [[1.0, 3.0]]
    assert values["desc"] == "note" and values["typ_id"] == "10" and values["pRoute"] == "11"
    assert values["plines"] == ["12", None]
    assert read_electrical_matrix_data(data[:-1], 0, len(data) - 1, schema) is None


def test_cable_system_dgs_round_trip(tmp_path: Path) -> None:
    """Preserve differently sized cable vectors, matrices and line links.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    cable: dgs_dev.ElmCabsys = dgs_dev.ElmCabsys()
    cable.ID = "1"
    cable.typ_id = "10"
    cable.pRoute = "11"
    cable.dpolar = [2.5, None, 4.0]
    cable.pzs = [3.0]
    cable.tmat = [[1.0, None], [2.0, 3.0]]
    cable.plines = ["12", None, "13"]
    cable.desc = " first; row\nsecond "
    circuit.elmcabsyss.append(cable)
    other: dgs_dev.ElmCabsys = dgs_dev.ElmCabsys()
    other.ID = "2"
    other.dpolar = [7.0]
    other.tmat = [[8.0]]
    circuit.elmcabsyss.append(other)
    path: Path = tmp_path / "cable_systems.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert len(restored.elmcabsyss) == 2
    assert restored.elmcabsyss[0].dpolar == cable.dpolar and restored.elmcabsyss[1].dpolar == [7.0]
    assert restored.elmcabsyss[0].tmat == cable.tmat and restored.elmcabsyss[1].tmat == [[8.0]]
    assert restored.elmcabsyss[0].plines == cable.plines and restored.elmcabsyss[0].desc == cable.desc
    assert restored.elmcabsyss[0].typ_id == "10" and restored.elmcabsyss[0].pRoute == "11"


def test_cable_system_type_round_trip(tmp_path: Path) -> None:
    """Preserve multi-circuit cable types and both geometry matrices.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    cable: dgs_dev.TypCabsys = dgs_dev.TypCabsys()
    cable.ID = "1"
    cable.loc_name = "Cable type"
    cable.nlcir = 2
    cable.iopt_bur = "gnd"
    cable.pcab_c = ["10", None, "11"]
    cable.nphas = [3.0, 1.0]
    cable.dInom = [0.5, 0.7]
    cable.systpCct = [0.0, 1.0]
    cable.xy_c = [[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]]
    cable.Polar_c = [[7.0, 8.0]]
    cable.desc = "first; row\n last "
    circuit.typcabsys.append(cable)
    other: dgs_dev.TypCabsys = dgs_dev.TypCabsys()
    other.ID = "2"
    other.pcab_c = ["12"]
    other.nphas = [3.0]
    other.xy_c = [[9.0]]
    circuit.typcabsys.append(other)
    legacy: dgs_dev.TypCabsys = dgs_dev.TypCabsys()
    legacy.ID = "3"
    legacy.pcab_c_SIZEROW = 1
    legacy.pcab_c_0 = "13"
    legacy.nphas_SIZEROW = 1
    legacy.nphas_0 = 3.0
    legacy.xy_c_SIZEROW = 1
    legacy.xy_c_SIZECOL = 2
    legacy.xy_c_0_0 = 1.5
    legacy.xy_c_0_1 = 2.5
    circuit.typcabsys.append(legacy)
    path: Path = tmp_path / "cable_types.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert len(restored.typcabsys) == 3
    assert restored.typcabsys[0].pcab_c == cable.pcab_c
    assert restored.typcabsys[0].vectors() == cable.vectors()
    assert restored.typcabsys[0].xy_c == cable.xy_c and restored.typcabsys[0].Polar_c == cable.Polar_c
    assert restored.typcabsys[0].desc == cable.desc and restored.typcabsys[0].nlcir == 2
    assert restored.typcabsys[1].pcab_c == ["12"] and restored.typcabsys[1].xy_c == [[9.0]]
    assert restored.typcabsys[2].pcab_c == ["13"] and restored.typcabsys[2].nphas == [3.0]
    assert restored.typcabsys[2].xy_c == [[1.5, 2.5]]


def test_cable_system_type_pfd_arrays() -> None:
    """Decode cable-type geometry and reject a truncated pointer vector.

    :return: None.
    """
    fields: list[Field] = [Field(name, 300, 0, 0) for name in dgs_dev.TypCabsys.vector_names]
    fields.extend(Field(name, 301, 0, 0) for name in dgs_dev.TypCabsys.matrix_names)
    fields.extend(Field(name, kind, 0, 0) for name, kind in (("desc", 302), ("dataExtBlob", 303),
                  ("root_id", 400), ("fold_id", 400), ("doc_id", 400), ("pcab_c", 401), ("charact", 500)))
    schema: Schema = Schema("TypCabsys", fields)
    assert dgs_dev.TypCabsys.parse_line("17", {"ID": 0}).ID == "17"
    assert dgs_dev.TypCab.parse_line("18", {"ID": 0}).ID == "18"
    data: bytes = struct.pack("<Id", 1, 3.0) + bytes(4 * (len(dgs_dev.TypCabsys.vector_names) - 1))
    data += struct.pack("<IIddII", 1, 2, 0.1, 0.2, 0, 0)
    data += struct.pack("<I", 4) + b"note" + struct.pack("<IQQIQQ", 0, 0, 11, 2, 12, 0)
    values: dict[str, Any] | None = read_electrical_matrix_data(data, 0, len(data), schema)
    assert values is not None
    assert values["nphas"] == [3.0] and values["xy_c"] == [[0.1, 0.2]]
    assert values["doc_id"] == "11" and values["pcab_c"] == ["12", None]
    assert read_electrical_matrix_data(data[:-1], 0, len(data) - 1, schema) is None


def test_frequency_scale_layout_and_round_trip(tmp_path: Path) -> None:
    """Preserve ordered frequencies, missing values and descriptions.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    fields: list[Field] = [Field("scale", 300, 0, 0), Field("desc", 302, 0, 8),
                           Field("dataExtBlob", 303, 0, 16), Field("root_id", 400, 0, 48),
                           Field("fold_id", 400, 0, 56), Field("charact", 500, 0, 64)]
    schema: Schema = Schema("TriFreq", fields)
    data: bytes = struct.pack("<IdI", 1, 50.0, 4) + b"note" + struct.pack("<IQ", 0, 7)
    values: dict[str, Any] | None = read_electrical_matrix_data(data, 0, len(data), schema)
    assert values is not None and values["scale"] == [50.0] and values["root_id"] == "7"
    assert read_electrical_matrix_data(data[:-1], 0, len(data) - 1, schema) is None
    circuit: DgsCircuit = DgsCircuit()
    frequency: dgs_dev.TriFreq = dgs_dev.TriFreq()
    frequency.ID = "1"
    frequency.scale = [50.0, None, 150.0]
    frequency.desc = " first; line\nsecond "
    circuit.trifreqs.append(frequency)
    path: Path = tmp_path / "frequency.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.trifreqs[0].scale == frequency.scale and restored.trifreqs[0].desc == frequency.desc


def test_mutual_measurement_layout_and_round_trip(tmp_path: Path) -> None:
    """Preserve mutual measurement node references and reject incomplete records.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    fields: list[Field] = [Field("desc", 302, 0, 0), Field("dataExtBlob", 303, 0, 8),
                           Field("root_id", 400, 0, 40), Field("fold_id", 400, 0, 48),
                           Field("bus1", 400, 0, 56), Field("bus2", 400, 0, 64),
                           Field("doc_id", 400, 0, 72), Field("pOwner", 400, 0, 80),
                           Field("pOperator", 400, 0, 88), Field("charact", 500, 0, 96)]
    schema: Schema = Schema("ElmMut", fields)
    data: bytes = struct.pack("<I", 4) + b"note" + struct.pack("<I6Q", 0, 7, 11, 12, 0, 0, 0)
    values: dict[str, Any] | None = read_electrical_matrix_data(data, 0, len(data), schema)
    assert values == {"desc": "note", "root_id": "7", "bus1": "11", "bus2": "12"}
    assert read_electrical_matrix_data(data[:-1], 0, len(data) - 1, schema) is None
    circuit: DgsCircuit = DgsCircuit()
    mutual: dgs_dev.ElmMut = dgs_dev.ElmMut()
    mutual.ID = "1"
    mutual.bus1 = "11"
    mutual.bus2 = "12"
    mutual.desc = "first; line\nsecond"
    circuit.elmmuts.append(mutual)
    path: Path = tmp_path / "mutual.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert len(restored.elmmuts) == 1
    assert restored.elmmuts[0].bus1 == "11" and restored.elmmuts[0].bus2 == "12"
    assert restored.elmmuts[0].desc == mutual.desc


def test_operator_bookmark_and_filter_layouts(tmp_path: Path) -> None:
    """Preserve filter text and bookmark references through DGS serialization.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    cases: list[tuple[str, list[tuple[str, int]], bytes, dict[str, str]]] = [
        ("ElmOperator", [("desc", 302), ("dataExtBlob", 303), ("root_id", 400),
                         ("fold_id", 400), ("charact", 500)],
         struct.pack("<I", 4) + b"note" + struct.pack("<IQ", 0, 7), {"desc": "note", "root_id": "7"}),
        ("IntViewbookmark", [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                             ("pDiagram", 400), ("charact", 500)],
         struct.pack("<I2Q", 0, 7, 11), {"root_id": "7", "pDiagram": "11"}),
        ("SetAutofilter", [("sValue1", 302), ("columnVariable", 302), ("dataExtBlob", 303),
                           ("root_id", 400), ("fold_id", 400), ("colObject", 400), ("charact", 500)],
         struct.pack("<I", 3) + b"sum" + struct.pack("<I", 4) + b"name" + struct.pack("<I2Q", 0, 7, 12),
         {"sValue1": "sum", "columnVariable": "name", "root_id": "7", "colObject": "12"}),
    ]
    for name, entries, data, expected in cases:
        fields: list[Field] = [Field(field_name, kind, 0, 0) for field_name, kind in entries]
        schema: Schema = Schema(name, fields)
        assert read_electrical_matrix_data(data, 0, len(data), schema) == expected
        assert read_electrical_matrix_data(data[:-1], 0, len(data) - 1, schema) is None
    circuit: DgsCircuit = DgsCircuit()
    operator: dgs_dev.ElmOperator = dgs_dev.ElmOperator()
    operator.ID = "1"
    operator.desc = "operator note"
    bookmark: dgs_dev.IntViewbookmark = dgs_dev.IntViewbookmark()
    bookmark.ID = "2"
    bookmark.pDiagram = "11"
    bookmark.viewAreaLeft = -12.5
    autofilter: dgs_dev.SetAutofilter = dgs_dev.SetAutofilter()
    autofilter.ID = "3"
    autofilter.sValue1 = "first; line\nsecond"
    autofilter.columnVariable = "e:loc_name"
    autofilter.colObject = "12"
    circuit.elmoperators.append(operator)
    circuit.intviewbookmarks.append(bookmark)
    circuit.setautofilters.append(autofilter)
    path: Path = tmp_path / "settings.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.elmoperators[0].desc == operator.desc
    assert restored.intviewbookmarks[0].pDiagram == "11"
    assert restored.intviewbookmarks[0].viewAreaLeft == -12.5
    assert restored.setautofilters[0].sValue1 == autofilter.sValue1
    assert restored.setautofilters[0].columnVariable == "e:loc_name"
    assert restored.setautofilters[0].colObject == "12"


def test_study_time_and_lifecycle_commands_round_trip(tmp_path: Path) -> None:
    """Preserve study timestamps, symbol paths and command target links.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    entries: list[tuple[str, int]] = [("sSymFile", 307), ("dataExtBlob", 303), ("root_id", 400),
                                     ("fold_id", 400), ("pTarget", 400), ("pTarPrj", 400), ("pTarSgl", 400),
                                     ("pTarBlk", 400), ("pTarVis", 400), ("pTarGrp", 400), ("charact", 500)]
    schema: Schema = Schema("ComNew", [Field(name, kind, 0, 0) for name, kind in entries])
    data: bytes = struct.pack("<I", 5) + b"dir;\n" + struct.pack("<I7Q", 0, 7, 0, 11, 12, 0, 0, 0)
    decoded: dict[str, Any] | None = read_electrical_matrix_data(data, 0, len(data), schema)
    assert decoded is not None and decoded["sSymFile"] == "dir;\n" and decoded["pTarPrj"] == "11"
    assert decoded["pTarSgl"] == "12" and read_electrical_matrix_data(data[:-1], 0, len(data) - 1, schema) is None
    circuit: DgsCircuit = DgsCircuit()
    create: dgs_dev.ComNew = dgs_dev.ComNew()
    create.ID, create.pTarPrj, create.sSymFile = "1", "11", "dir;\n"
    reset: dgs_dev.ComReset = dgs_dev.ComReset()
    reset.ID, reset.iopt_calc = "2", 1
    edit: dgs_dev.ComEd = dgs_dev.ComEd()
    edit.ID, edit.obj = "3", "ElmTerm"
    study_time: dgs_dev.SetTime = dgs_dev.SetTime()
    study_time.ID, study_time.datetime, study_time.desc = "4", 1099511627776, " when\n"
    response: dgs_dev.ComStepres = dgs_dev.ComStepres()
    response.ID, response.ptarget, response.ptrgpath, response.ptemplat = "5", "11", "12", "13"
    comparison: dgs_dev.ComDiff = dgs_dev.ComDiff()
    comparison.ID, comparison.sname = "6", "  comparison;\n"
    comparison.deltaval, comparison.deltacol = [-20.0, 2.0], [11.0]
    documentation: dgs_dev.ComDocu = dgs_dev.ComDocu()
    documentation.ID, documentation.set, documentation.pSelObj = "7", "14", "15"
    documentation.shw_elm, documentation.shw_mod = " ElmNet  \n" * 600, " one;\ntwo "
    desktop: dgs_dev.SetDesktop = dgs_dev.SetDesktop()
    desktop.ID, desktop.PlotTyp, desktop.pObjx, desktop.pRes = "8", "16", "17", "18"
    desktop.Objectx, desktop.Variablex, desktop.descx, desktop.pfm_type = " a;\n", " b ", " c\n", " d "
    tab_group: dgs_dev.SetTabgroup = dgs_dev.SetTabgroup()
    tab_group.ID, tab_group.tabSet = "9", ["20", None, "22"]
    results: dgs_dev.ComSh = dgs_dev.ComSh()
    results.ID, results.p_resEig, results.pSelGen = "10", "23", ["24", None, "26"]
    results.shw_elm, results.shw_mod, results.pSelSig = " Elm;\n", " mode ", " sig\n"
    shunt_controller: dgs_dev.ElmShntctrl = dgs_dev.ElmShntctrl()
    shunt_controller.ID, shunt_controller.rembar, shunt_controller.pcap = "11", "30", ["31", None, "33"]
    shunt_controller.sOpComment, shunt_controller.desc = " comment \n", " description;\n"
    motor_type: dgs_dev.TypAsm = dgs_dev.TypAsm()
    motor_type.ID, motor_type.fcharrstr, motor_type.desc = "12", "34", " motor;\n"
    motor_type.rrttb, motor_type.x1stb, motor_type.x2stb = [0.25, 0.5], [1.25], [3.0, None]
    network_folder: dgs_dev.IntBmu = dgs_dev.IntBmu()
    network_folder.ID, network_folder.fold_id, network_folder.desc = "13", "45", " network;\n"
    boundary_folder: dgs_dev.IntBoundary = dgs_dev.IntBoundary()
    boundary_folder.ID, boundary_folder.fold_id = "14", "45"
    flex_folder: dgs_dev.SetFoldflex = dgs_dev.SetFoldflex()
    flex_folder.ID, flex_folder.fold_id, flex_folder.iTabPos = "15", "45", 3
    settings: dgs_dev.SetPrj = dgs_dev.SetPrj()
    settings.ID, settings.Sbase, settings.frnom = "16", 250.0, 60.0
    settings.sSubstTyp, settings.sSiteTypes = [" sub;\n", ""], [" site "]
    settings.extDataDir, settings.odbcSettings = " directory;\n", "50"
    project_compare: dgs_dev.ComPrjdiff = dgs_dev.ComPrjdiff()
    project_compare.ID, project_compare.baseprj_id, project_compare.diffprj_id = "17", "51", "52"
    dsl_export: dgs_dev.ComDsl2mod = dgs_dev.ComDsl2mod()
    dsl_export.ID, dsl_export.blkobj, dsl_export.dllName = "18", "53", " library;\n"
    measurement: dgs_dev.ElmFile = dgs_dev.ElmFile()
    measurement.ID, measurement.f_name, measurement.results = "19", "input.txt", "54"
    measurement.icol, measurement.afac, measurement.bfac = [1, 2], [0.5, None], [1.0, -2.0]
    measurement.object, measurement.Variable, measurement.desc = ["55", None], " V;\n", " note \n"
    fault_start: dgs_dev.RelFdetalst = dgs_dev.RelFdetalst()
    fault_start.ID, fault_start.typ_id, fault_start.linelen = "20", "56", 12.5
    fault_type: dgs_dev.TypFdetalst = dgs_dev.TypFdetalst()
    fault_type.ID, fault_type.pz01refblock, fault_type.pz02refblock = "56", "57", "58"
    stage_change: dgs_dev.IntDvar = dgs_dev.IntDvar()
    stage_change.ID, stage_change.obj_id, stage_change.ptr_to = "21", "59", "60"
    stage_change.strval = " dline=3.62e+001k;\n"
    frl: dgs_dev.ElmFrl = dgs_dev.ElmFrl()
    frl.ID, frl.typ_id, frl.plocbr, frl.pload, frl.desc = "22", "61", "62", "63", " description \n"
    signal_compare: dgs_dev.ElmCompare = dgs_dev.ElmCompare()
    signal_compare.ID, signal_compare.qz, signal_compare.tmpVals = "23", [0.25, None], [1.5, -3.0]
    signal_compare.desc = " compare;\n"
    page_layout: dgs_dev.SetVilytpage = dgs_dev.SetVilytpage()
    page_layout.ID, page_layout.fold_id, page_layout.WidthTit = "24", "70", 123
    font: dgs_dev.IntFont = dgs_dev.IntFont()
    font.ID, font.fontnme, font.fheight = "25", "Arial", 12
    palette: dgs_dev.IntColpalette = dgs_dev.IntColpalette()
    palette.ID, palette.colours = "26", [-16777216.0, None, -255.0]
    load_options: dgs_dev.OptElmlod = dgs_dev.OptElmlod()
    load_options.ID, load_options.iopt_p, load_options.fold_id = "27", 1, "71"
    transformer_options: dgs_dev.OptTyptr2 = dgs_dev.OptTyptr2()
    transformer_options.ID, transformer_options.iopt_uk = "28", "pct"
    line_options: dgs_dev.OptTyplne = dgs_dev.OptTyplne()
    line_options.ID, line_options.typemetadata_key = "29", " metadata;\n"
    pfd_export: dgs_dev.ComPfdexport = dgs_dev.ComPfdexport()
    pfd_export.ID, pfd_export.g_file, pfd_export.codepage = "30", " file;\n", " UTF-8 "
    pfd_export.versionExport, pfd_export.g_objects, pfd_export.versionVersion = [1.0], ["72", None], ["73"]
    pfd_export.cbExportPrjData, pfd_export.cbAskForFiles = 1, 0
    pfd_export.cbFileExports, pfd_export.fileNames = [1.0, None], [" one;\ntwo ", ""]
    psse_export: dgs_dev.ComExppsse = dgs_dev.ComExppsse()
    psse_export.ID, psse_export.frawFile, psse_export.fseqFile, psse_export.fdynFile = "31", " raw;\n", " seq ", " dyr "
    two_axis_plot: dgs_dev.VisPlot2 = dgs_dev.VisPlot2()
    two_axis_plot.ID, two_axis_plot.Position, two_axis_plot.Color = "32", [1.0, 2.0, 3.0, 4.0], [2.0, 4.0]
    two_axis_plot.iPlot, two_axis_plot.Variable, two_axis_plot.ResFile = [0.0, 1.0], " A;\nB ", ["74", None]
    display: dgs_dev.VisMeas = dgs_dev.VisMeas()
    display.ID, display.pObj, display.Position = "33", "75", [1.0, 2.0, 3.0, 4.0]
    value_display: dgs_dev.VisValue = dgs_dev.VisValue()
    value_display.ID, value_display.tpe, value_display.refObj = "34", 2, "76"
    value_display.Position, value_display.top_txt, value_display.bot_txt = [5.0, 6.0, 7.0, 8.0], " top;\n", " bottom "
    x_display: dgs_dev.VisXvalue = dgs_dev.VisXvalue()
    x_display.ID, x_display.Position, x_display.lab_text = "35", [9.0, 10.0, 11.0, 12.0], " label \n"
    distribution: dgs_dev.FunDistest = dgs_dev.FunDistest()
    distribution.ID, distribution.data, distribution.tmpVals = "36", "77", [1.25, None, -2.0]
    trigger_folder: dgs_dev.IntTrigger = dgs_dev.IntTrigger()
    trigger_folder.ID, trigger_folder.fold_id = "37", "78"
    identification: dgs_dev.ComIdent = dgs_dev.ComIdent()
    identification.ID, identification.param, identification.ptarget = "38", " parameter;\n", "79"
    identification.imode, identification.init, identification.pelm = [1.0, 2.0], [0.5, None], ["80", None]
    fault_cases: dgs_dev.IntFltcases = dgs_dev.IntFltcases()
    fault_cases.ID, fault_cases.fold_id, fault_cases.share = "39", "81", 1
    fault_groups: dgs_dev.IntFltgroups = dgs_dev.IntFltgroups()
    fault_groups.ID, fault_groups.share = "40", 2
    meteo_folder: dgs_dev.IntMeteostat = dgs_dev.IntMeteostat()
    meteo_folder.ID, meteo_folder.desc = "41", " meteo;\n"
    colour_scheme: dgs_dev.SetColscheme = dgs_dev.SetColscheme()
    colour_scheme.ID, colour_scheme.desc = "42", " scheme;\n"
    colour_scheme.energizing, colour_scheme.alarm, colour_scheme.colouring = [1, None, -1], [2], [3, 4]
    colour_scheme.udefColouring = ["82", None]
    colour_settings: dgs_dev.SetColours = dgs_dev.SetColours()
    colour_settings.ID, colour_settings.defCol = "43", "83"
    colour_settings.tripcol, colour_settings.iBBCol, colour_settings.triprg = [1, None], [2, 3], [0.5, 0.75]
    colour_settings.rLLVRanges, colour_settings.rLLVCols = [0.9, 1.0], [2.0, None]
    colour_settings.pBoundary = ["84", None]
    cosim: dgs_dev.ComCosim = dgs_dev.ComCosim()
    cosim.ID, cosim.results, cosim.pBounds = "44", "85", ["86", None]
    cosim.keepLdfMeth, cosim.doNotExeInc = 1, 0
    cosim_setup: dgs_dev.ComCosimsetup = dgs_dev.ComCosimsetup()
    cosim_setup.ID, cosim_setup.boundary, cosim_setup.fmuLocation = "45", "87", " file;\n"
    cosim_setup.keepLdfMeth, cosim_setup.doNotExeInc = 0, 1
    cosim_setup.active, cosim_setup.pBounds = [1.0, 0.0], [None, "88"]
    graphic_command: dgs_dev.ComGrp = dgs_dev.ComGrp()
    graphic_command.ID, graphic_command.sAttr = "46", " attr;\n"
    heatmap: dgs_dev.ComHeatmap = dgs_dev.ComHeatmap()
    heatmap.ID, heatmap.iResol = "47", 123
    interface: dgs_dev.ComInterfconf = dgs_dev.ComInterfconf()
    interface.ID = "48"
    snapshot: dgs_dev.ComLoadsnapshot = dgs_dev.ComLoadsnapshot()
    snapshot.ID, snapshot.snapFile = "49", "snapshot.bin"
    modal_result: dgs_dev.ComModres = dgs_dev.ComModres()
    modal_result.ID, modal_result.pRes_user, modal_result.selIndices = "50", "89", " 1;2\n"
    layout: dgs_dev.ComSgllayout = dgs_dev.ComSgllayout()
    layout.ID, layout.neighborStartElems, layout.pGrids = "51", "90", "91"
    layout.useCustomTargLayProt, layout.adjustNodeDensityStrength = 1, 0.75
    circuit.comnews.append(create)
    circuit.comresets.append(reset)
    circuit.comeds.append(edit)
    circuit.settimes.append(study_time)
    circuit.comstepress.append(response)
    circuit.comdiffs.append(comparison)
    circuit.comdocus.append(documentation)
    circuit.setdesktops.append(desktop)
    circuit.settabgroups.append(tab_group)
    circuit.comshs.append(results)
    circuit.elmshntctrls.append(shunt_controller)
    circuit.typasms.append(motor_type)
    circuit.intbmus.append(network_folder)
    circuit.intboundarys.append(boundary_folder)
    circuit.setfoldflexs.append(flex_folder)
    circuit.setprjs.append(settings)
    circuit.comprjdiffs.append(project_compare)
    circuit.comdsl2mods.append(dsl_export)
    circuit.elmfiles.append(measurement)
    circuit.relfdetalsts.append(fault_start)
    circuit.typfdetalsts.append(fault_type)
    circuit.intdvars.append(stage_change)
    circuit.elmfrls.append(frl)
    circuit.elmcompares.append(signal_compare)
    circuit.setvilytpages.append(page_layout)
    circuit.intfonts.append(font)
    circuit.intcolpalettes.append(palette)
    circuit.optelmlods.append(load_options)
    circuit.opttyptr2s.append(transformer_options)
    circuit.opttyplnes.append(line_options)
    circuit.compfdexports.append(pfd_export)
    circuit.comexppsses.append(psse_export)
    circuit.visplot2s.append(two_axis_plot)
    circuit.vismeass.append(display)
    circuit.visvalues.append(value_display)
    circuit.visxvalues.append(x_display)
    circuit.fundistests.append(distribution)
    circuit.inttriggers.append(trigger_folder)
    circuit.comidents.append(identification)
    circuit.intfltcasess.append(fault_cases)
    circuit.intfltgroupss.append(fault_groups)
    circuit.intmeteostats.append(meteo_folder)
    circuit.setcolschemes.append(colour_scheme)
    circuit.setcolourss.append(colour_settings)
    circuit.comcosims.append(cosim)
    circuit.comcosimsetups.append(cosim_setup)
    circuit.comgrps.append(graphic_command)
    circuit.comheatmaps.append(heatmap)
    circuit.cominterfconfs.append(interface)
    circuit.comloadsnapshots.append(snapshot)
    circuit.commodress.append(modal_result)
    circuit.comsgllayouts.append(layout)
    path: Path = tmp_path / "study-lifecycle.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.comnews[0].pTarPrj == "11" and restored.comnews[0].sSymFile == "dir;\n"
    assert restored.comresets[0].iopt_calc == 1 and restored.comeds[0].obj == "ElmTerm"
    assert restored.settimes[0].datetime == 1099511627776 and restored.settimes[0].desc == " when\n"
    assert (restored.comstepress[0].ptarget, restored.comstepress[0].ptrgpath,
            restored.comstepress[0].ptemplat) == ("11", "12", "13")
    assert restored.comdiffs[0].deltaval == [-20.0, 2.0] and restored.comdiffs[0].deltacol == [11.0]
    assert restored.comdiffs[0].sname == "  comparison;\n"
    assert restored.comdocus[0].shw_elm == documentation.shw_elm
    assert restored.comdocus[0].shw_mod == documentation.shw_mod
    assert restored.comdocus[0].set == "14" and restored.comdocus[0].pSelObj == "15"
    assert (restored.setdesktops[0].PlotTyp, restored.setdesktops[0].pObjx,
            restored.setdesktops[0].pRes) == ("16", "17", "18")
    assert (restored.setdesktops[0].Objectx, restored.setdesktops[0].Variablex,
            restored.setdesktops[0].descx, restored.setdesktops[0].pfm_type) == (" a;\n", " b ", " c\n", " d ")
    assert restored.settabgroups[0].tabSet == ["20", None, "22"]
    assert restored.comshs[0].p_resEig == "23" and restored.comshs[0].pSelGen == ["24", None, "26"]
    assert (restored.comshs[0].shw_elm, restored.comshs[0].shw_mod,
            restored.comshs[0].pSelSig) == (" Elm;\n", " mode ", " sig\n")
    assert restored.elmshntctrls[0].rembar == "30" and restored.elmshntctrls[0].pcap == ["31", None, "33"]
    assert (restored.elmshntctrls[0].sOpComment, restored.elmshntctrls[0].desc) == (" comment \n", " description;\n")
    assert restored.typasms[0].rrttb == [0.25, 0.5] and restored.typasms[0].x1stb == [1.25]
    assert restored.typasms[0].x2stb == [3.0, None]
    assert restored.typasms[0].fcharrstr == "34" and restored.typasms[0].desc == " motor;\n"
    assert restored.intbmus[0].fold_id == "45" and restored.intbmus[0].desc == " network;\n"
    assert restored.intboundarys[0].fold_id == "45"
    assert restored.setfoldflexs[0].fold_id == "45" and restored.setfoldflexs[0].iTabPos == 3
    assert restored.setprjs[0].Sbase == 250.0 and restored.setprjs[0].frnom == 60.0
    assert restored.setprjs[0].sSubstTyp == [" sub;\n", ""] and restored.setprjs[0].sSiteTypes == [" site "]
    assert restored.setprjs[0].extDataDir == " directory;\n" and restored.setprjs[0].odbcSettings == "50"
    assert (restored.comprjdiffs[0].baseprj_id, restored.comprjdiffs[0].diffprj_id) == ("51", "52")
    assert restored.comdsl2mods[0].blkobj == "53" and restored.comdsl2mods[0].dllName == " library;\n"
    assert restored.elmfiles[0].icol == [1, 2] and restored.elmfiles[0].afac == [0.5, None]
    assert restored.elmfiles[0].bfac == [1.0, -2.0] and restored.elmfiles[0].object == ["55", None]
    assert restored.elmfiles[0].results == "54" and restored.elmfiles[0].Variable == " V;\n"
    assert restored.relfdetalsts[0].typ_id == "56" and restored.relfdetalsts[0].linelen == 12.5
    assert (restored.typfdetalsts[0].pz01refblock, restored.typfdetalsts[0].pz02refblock) == ("57", "58")
    assert (restored.intdvars[0].obj_id, restored.intdvars[0].ptr_to) == ("59", "60")
    assert restored.intdvars[0].strval == " dline=3.62e+001k;\n"
    assert (restored.elmfrls[0].typ_id, restored.elmfrls[0].plocbr, restored.elmfrls[0].pload) == ("61", "62", "63")
    assert restored.elmfrls[0].desc == " description \n"
    assert restored.elmcompares[0].qz == [0.25, None] and restored.elmcompares[0].tmpVals == [1.5, -3.0]
    assert restored.elmcompares[0].desc == " compare;\n"
    assert restored.setvilytpages[0].WidthTit == 123 and restored.setvilytpages[0].fold_id == "70"
    assert restored.intfonts[0].fontnme == "Arial" and restored.intfonts[0].fheight == 12
    assert restored.intcolpalettes[0].colours == [-16777216.0, None, -255.0]
    assert restored.optelmlods[0].iopt_p == 1 and restored.optelmlods[0].fold_id == "71"
    assert restored.opttyptr2s[0].iopt_uk == "pct"
    assert restored.opttyplnes[0].typemetadata_key == " metadata;\n"
    assert restored.compfdexports[0].g_file == " file;\n" and restored.compfdexports[0].codepage == " UTF-8 "
    assert restored.compfdexports[0].versionExport == [1.0] and restored.compfdexports[0].g_objects == ["72", None]
    assert restored.compfdexports[0].versionVersion == ["73"]
    assert (restored.compfdexports[0].cbExportPrjData, restored.compfdexports[0].cbAskForFiles) == (1, 0)
    assert restored.compfdexports[0].cbFileExports == [1.0, None]
    assert restored.compfdexports[0].fileNames == [" one;\ntwo ", ""]
    assert (restored.comexppsses[0].frawFile, restored.comexppsses[0].fseqFile,
            restored.comexppsses[0].fdynFile) == (" raw;\n", " seq ", " dyr ")
    assert restored.visplot2s[0].Position == [1.0, 2.0, 3.0, 4.0]
    assert restored.visplot2s[0].Color == [2.0, 4.0] and restored.visplot2s[0].iPlot == [0.0, 1.0]
    assert restored.visplot2s[0].Variable == " A;\nB " and restored.visplot2s[0].ResFile == ["74", None]
    assert restored.vismeass[0].Position == [1.0, 2.0, 3.0, 4.0] and restored.vismeass[0].pObj == "75"
    assert restored.visvalues[0].tpe == 2 and restored.visvalues[0].refObj == "76"
    assert restored.visvalues[0].top_txt == " top;\n" and restored.visvalues[0].bot_txt == " bottom "
    assert restored.visxvalues[0].Position == [9.0, 10.0, 11.0, 12.0] and restored.visxvalues[0].lab_text == " label \n"
    assert restored.fundistests[0].data == "77" and restored.fundistests[0].tmpVals == [1.25, None, -2.0]
    assert restored.inttriggers[0].fold_id == "78"
    assert restored.comidents[0].param == " parameter;\n" and restored.comidents[0].ptarget == "79"
    assert restored.comidents[0].imode == [1.0, 2.0] and restored.comidents[0].init == [0.5, None]
    assert restored.comidents[0].pelm == ["80", None]
    assert restored.intfltcasess[0].fold_id == "81" and restored.intfltcasess[0].share == 1
    assert restored.intfltgroupss[0].share == 2 and restored.intmeteostats[0].desc == " meteo;\n"
    assert restored.setcolschemes[0].energizing == [1, None, -1]
    assert restored.setcolschemes[0].alarm == [2] and restored.setcolschemes[0].colouring == [3, 4]
    assert restored.setcolschemes[0].udefColouring == ["82", None] and restored.setcolschemes[0].desc == " scheme;\n"
    assert restored.setcolourss[0].tripcol == [1, None] and restored.setcolourss[0].iBBCol == [2, 3]
    assert restored.setcolourss[0].triprg == [0.5, 0.75] and restored.setcolourss[0].rLLVRanges == [0.9, 1.0]
    assert restored.setcolourss[0].rLLVCols == [2.0, None] and restored.setcolourss[0].pBoundary == ["84", None]
    assert restored.setcolourss[0].defCol == "83" and restored.setcolourss[0].colPerfRest is None
    assert restored.comcosims[0].results == "85" and restored.comcosims[0].pBounds == ["86", None]
    assert (restored.comcosims[0].keepLdfMeth, restored.comcosims[0].doNotExeInc) == (1, 0)
    assert restored.comcosimsetups[0].boundary == "87" and restored.comcosimsetups[0].fmuLocation == " file;\n"
    assert (restored.comcosimsetups[0].keepLdfMeth, restored.comcosimsetups[0].doNotExeInc) == (0, 1)
    assert restored.comcosimsetups[0].active == [1.0, 0.0] and restored.comcosimsetups[0].pBounds == [None, "88"]
    assert restored.comgrps[0].sAttr == " attr;\n" and restored.comheatmaps[0].iResol == 123
    assert restored.comloadsnapshots[0].snapFile == "snapshot.bin" and restored.cominterfconfs[0].ID == "48"
    assert restored.commodress[0].pRes_user == "89" and restored.commodress[0].selIndices == " 1;2\n"
    assert restored.comsgllayouts[0].neighborStartElems == "90" and restored.comsgllayouts[0].pGrids == "91"
    assert restored.comsgllayouts[0].useCustomTargLayProt == 1
    assert restored.comsgllayouts[0].adjustNodeDensityStrength == 0.75


def test_pfd_import_and_file_save_round_trip(tmp_path: Path) -> None:
    """Preserve PFD file selections, legacy text and target references.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    entries: list[tuple[str, int]] = [("cbFileImports", 300), ("g_contents", 302), ("g_path", 302),
                                     ("g_selectedFiles", 302), ("codepage", 302), ("g_refs", 302), ("g_licinfo", 302),
                                     ("fileNames", 306), ("g_file", 307), ("dataExtBlob", 303),
                                     ("root_id", 400), ("fold_id", 400), ("g_target", 400), ("charact", 500)]
    schema: Schema = Schema("ComPfdimport", [Field(name, kind, 0, 0) for name, kind in entries])
    data: bytes = (struct.pack("<I2d", 2, 1.0, 0.0) + struct.pack("<I", 1) + b"A" + struct.pack("<5I", 0, 0, 0, 0, 0)
                   + struct.pack("<II", 2, 3) + b"one" + struct.pack("<I", 5) + b"two;\n"
                   + struct.pack("<I", 8) + b"caf\xe9.pfd" + struct.pack("<I2Q", 0, 7, 11))
    decoded: dict[str, Any] | None = read_electrical_matrix_data(data, 0, len(data), schema)
    assert decoded is not None and decoded["cbFileImports"] == [1.0, 0.0] and decoded["g_contents"] == "A"
    assert decoded["fileNames"] == ["one", "two;\n"] and decoded["g_file"] == "café.pfd"
    assert decoded["g_target"] == "11" and read_electrical_matrix_data(data[:-1], 0, len(data) - 1, schema) is None
    older_entries: list[tuple[str, int]] = [("g_contents", 302), ("g_path", 302), ("g_refs", 302),
                                           ("codepage", 302), ("g_licinfo", 302), ("g_file", 307),
                                           ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                           ("g_target", 400), ("charact", 500)]
    older_schema: Schema = Schema("ComPfdimport", [Field(name, kind, 0, 0) for name, kind in older_entries])
    older_data: bytes = (struct.pack("<I", 1) + b"A" + bytes(4 * 4) + struct.pack("<I", 4) + b"file"
                         + struct.pack("<I2Q", 0, 7, 11))
    older: dict[str, Any] | None = read_electrical_matrix_data(older_data, 0, len(older_data), older_schema)
    assert older is not None and older["g_contents"] == "A" and older["g_target"] == "11"
    assert "cbFileImports" not in older and "fileNames" not in older and "g_selectedFiles" not in older
    assert read_electrical_matrix_data(older_data[:-1], 0, len(older_data) - 1, older_schema) is None
    circuit: DgsCircuit = DgsCircuit()
    import_command: dgs_dev.ComPfdimport = dgs_dev.ComPfdimport()
    import_command.ID, import_command.g_target, import_command.g_file = "1", "11", "café;\n.pfd"
    import_command.cbFileImports, import_command.fileNames = [1.0, None], ["one", "two;\n"]
    import_command.g_contents = " A\n"
    save_command: dgs_dev.ComWr = dgs_dev.ComWr()
    save_command.ID, save_command.pExpObj, save_command.f = "2", "12", "out;\n.pdf"
    circuit.compfdimports.append(import_command)
    older_import: dgs_dev.ComPfdimport = dgs_dev.ComPfdimport()
    older_import.ID, older_import.cbFileImports, older_import.fileNames = "3", None, None
    circuit.compfdimports.append(older_import)
    circuit.comwrs.append(save_command)
    path: Path = tmp_path / "file-commands.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.compfdimports[0].cbFileImports == [1.0, None]
    assert restored.compfdimports[0].fileNames == ["one", "two;\n"]
    assert restored.compfdimports[0].g_file == import_command.g_file and restored.compfdimports[0].g_target == "11"
    assert restored.compfdimports[0].g_contents == " A\n"
    assert restored.compfdimports[1].cbFileImports is None and restored.compfdimports[1].fileNames is None
    assert restored.compfdimports[1].g_selectedFiles is None
    unsized: dgs_dev.ComPfdimport = dgs_dev.ComPfdimport.parse_line('"4";"0.5";"input.pfd"',
                                                  {"ID": 0, "cbFileImports:0": 1, "fileNames:0": 2})
    assert unsized.cbFileImports == [0.5] and unsized.fileNames == ["input.pfd"]
    assert restored.comwrs[0].f == "out;\n.pdf" and restored.comwrs[0].pExpObj == "12"


def test_harmonic_and_modal_commands_round_trip(tmp_path: Path) -> None:
    """Preserve harmonic vectors, modal paths and result references.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    entries: list[tuple[str, int]] = [("hrm_userdef1", 300), ("alpha_userdef1", 300),
                                     ("hrm_userdef2", 300), ("alpha_userdef2", 300), ("dataExtBlob", 303),
                                     ("root_id", 400), ("fold_id", 400), ("p_resvar", 400),
                                     ("pInputCont", 400), ("charact", 500), ("contents", 500)]
    schema: Schema = Schema("ComHldf", [Field(name, kind, 0, 0) for name, kind in entries])
    data: bytes = struct.pack("<IdIdIdIdI3Q", 1, 1.0, 1, 0.0, 1, 5.0, 1, 90.0, 0, 7, 11, 12)
    decoded: dict[str, Any] | None = read_electrical_matrix_data(data, 0, len(data), schema)
    assert decoded is not None and decoded["hrm_userdef2"] == [5.0] and decoded["alpha_userdef2"] == [90.0]
    assert decoded["p_resvar"] == "11" and decoded["pInputCont"] == "12"
    assert read_electrical_matrix_data(data[:-1], 0, len(data) - 1, schema) is None
    circuit: DgsCircuit = DgsCircuit()
    harmonic: dgs_dev.ComHldf = dgs_dev.ComHldf()
    harmonic.ID, harmonic.p_resvar = "1", "11"
    harmonic.hrm_userdef1, harmonic.alpha_userdef1 = [1.0, None], [0.0, 90.0]
    harmonic.hrm_userdef2, harmonic.alpha_userdef2 = [5.0], [45.0]
    modal: dgs_dev.ComMod = dgs_dev.ComMod()
    modal.ID, modal.ResultFile, modal.dirMatl = "2", "12", "dir;\n"
    circuit.comhldfs.append(harmonic)
    circuit.commods.append(modal)
    path: Path = tmp_path / "harmonic-modal.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.comhldfs[0].hrm_userdef1 == [1.0, None]
    assert restored.comhldfs[0].alpha_userdef1 == [0.0, 90.0] and restored.comhldfs[0].p_resvar == "11"
    assert restored.comhldfs[0].hrm_userdef2 == [5.0] and restored.comhldfs[0].alpha_userdef2 == [45.0]
    assert restored.commods[0].ResultFile == "12" and restored.commods[0].dirMatl == "dir;\n"


def test_vector_and_contingency_definition_round_trip(tmp_path: Path) -> None:
    """Preserve vector values and contingency-selection links.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    fields: list[Field] = [Field("V", 300, 0, 0), Field("dataExtBlob", 303, 0, 8),
                           Field("root_id", 400, 0, 40), Field("fold_id", 400, 0, 48),
                           Field("charact", 500, 0, 56)]
    schema: Schema = Schema("IntVec", fields)
    data: bytes = struct.pack("<I3dIQ", 3, 0.0, 0.03, -0.5, 0, 7)
    decoded: dict[str, Any] | None = read_electrical_matrix_data(data, 0, len(data), schema)
    assert decoded is not None and decoded["V"] == [0.0, 0.03, -0.5] and decoded["root_id"] == "7"
    assert read_electrical_matrix_data(data[:-1], 0, len(data) - 1, schema) is None
    circuit: DgsCircuit = DgsCircuit()
    vector: dgs_dev.IntVec = dgs_dev.IntVec()
    vector.ID, vector.V = "1", [0.0, None, -0.5]
    definition: dgs_dev.ComNmink = dgs_dev.ComNmink()
    definition.ID, definition.sel_user, definition.sel_folder = "2", "11", "12"
    definition.iopt_n2 = 1
    update: dgs_dev.ComDbupd = dgs_dev.ComDbupd()
    update.ID, update.sel_filter = "3", "13"
    history: dgs_dev.ComHist = dgs_dev.ComHist()
    history.ID, history.iopt_all = "4", 1
    circuit.intvecs.append(vector)
    circuit.comnminks.append(definition)
    circuit.comdbupds.append(update)
    circuit.comhists.append(history)
    path: Path = tmp_path / "contingency.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.intvecs[0].V == vector.V
    assert restored.comnminks[0].sel_user == "11" and restored.comnminks[0].sel_folder == "12"
    assert restored.comnminks[0].iopt_n2 == 1 and restored.comdbupds[0].sel_filter == "13"
    assert restored.comhists[0].iopt_all == 1


def test_analysis_commands_and_round_trip(tmp_path: Path) -> None:
    """Preserve study vectors, solver text and analysis references.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    entries: list[tuple[str, int]] = [("studyTime", 300), ("bIgnoreTime", 300), ("timePhases", 300),
                                     ("caseNum", 302), ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                     ("setExclude", 400), ("addObjs2Transfer", 400), ("pRegion", 400),
                                     ("pFilter", 400), ("p_rescnt", 400), ("p_rescntDC", 400),
                                     ("charact", 500), ("contents", 500)]
    schema: Schema = Schema("ComSimoutage", [Field(name, kind, 0, 0) for name, kind in entries])
    data: bytes = (struct.pack("<IdIdIdI", 1, 10.0, 1, 0.0, 1, 3.0, 4) + b"case"
                   + struct.pack("<I7Q", 0, 7, 11, 0, 0, 0, 0, 0))
    decoded: dict[str, Any] | None = read_electrical_matrix_data(data, 0, len(data), schema)
    assert decoded is not None and decoded["studyTime"] == [10.0] and decoded["timePhases"] == [3.0]
    assert decoded["caseNum"] == "case" and decoded["setExclude"] == "11"
    assert read_electrical_matrix_data(data[:-1], 0, len(data) - 1, schema) is None
    circuit: DgsCircuit = DgsCircuit()
    contingency: dgs_dev.ComSimoutage = dgs_dev.ComSimoutage()
    contingency.ID, contingency.setExclude = "1", "11"
    contingency.studyTime, contingency.bIgnoreTime, contingency.timePhases = [10.0, None], [0.0], [3.0]
    opf: dgs_dev.ComOpf = dgs_dev.ComOpf()
    opf.ID, opf.pResOpt = "2", "12"
    opf.solverParameterNames, opf.solverParameterValues = "x\ny\n", "0;1\n0;2\n"
    sweep: dgs_dev.ComFsweep = dgs_dev.ComFsweep()
    sweep.ID, sweep.p_resvar, sweep.fstop = "3", "13", 100.0
    sensitivity: dgs_dev.ComVstab = dgs_dev.ComVstab()
    sensitivity.ID, sensitivity.filename = "4", "path;\n"
    circuit.comsimoutages.append(contingency)
    circuit.comopfs.append(opf)
    circuit.comfsweeps.append(sweep)
    circuit.comvstabs.append(sensitivity)
    path: Path = tmp_path / "analysis.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.comsimoutages[0].studyTime == [10.0, None]
    assert restored.comsimoutages[0].setExclude == "11" and restored.comsimoutages[0].timePhases == [3.0]
    assert restored.comopfs[0].solverParameterNames == opf.solverParameterNames
    assert restored.comopfs[0].solverParameterValues == opf.solverParameterValues and restored.comopfs[0].pResOpt == "12"
    assert restored.comfsweeps[0].p_resvar == "13" and restored.comfsweeps[0].fstop == 100.0
    assert restored.comvstabs[0].filename == "path;\n"


def test_motor_load_and_scalar_characteristic_round_trip(tmp_path: Path) -> None:
    """Preserve mixed-load parameters and characteristic references.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    entries: list[tuple[str, int]] = [("typemetadata_version", 302), ("typemetadata_key", 302),
                                     ("typemetadata_changeLog", 302), ("desc", 302), ("dataExtBlob", 303),
                                     ("root_id", 400), ("fold_id", 400), ("fcharrs", 400), ("fcharls", 400),
                                     ("fcharrd", 400), ("fcharld", 400), ("doc_id", 400), ("charact", 500)]
    schema: Schema = Schema("TypLodind", [Field(name, kind, 0, 0) for name, kind in entries])
    data: bytes = struct.pack("<5I6Q", 0, 0, 0, 0, 0, 7, 11, 0, 0, 0, 0)
    decoded: dict[str, Any] | None = read_electrical_matrix_data(data, 0, len(data), schema)
    assert decoded is not None and decoded["root_id"] == "7" and decoded["fcharrs"] == "11"
    assert read_electrical_matrix_data(data[:-1], 0, len(data) - 1, schema) is None
    circuit: DgsCircuit = DgsCircuit()
    load_type: dgs_dev.TypLodind = dgs_dev.TypLodind()
    load_type.ID, load_type.fcharrs, load_type.pgrd = "1", "11", 0.4
    load_type.desc = " mixed load\n"
    characteristic: dgs_dev.ChaScalar = dgs_dev.ChaScalar()
    characteristic.ID, characteristic.scale, characteristic.f_lin = "2", "12", 0.75
    characteristic.desc = " factor\n"
    group: dgs_dev.IntFaultgrp = dgs_dev.IntFaultgrp()
    group.ID, group.fold_id = "3", "13"
    circuit.typlodinds.append(load_type)
    circuit.chascalars.append(characteristic)
    circuit.intfaultgrps.append(group)
    path: Path = tmp_path / "motor-load.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.typlodinds[0].fcharrs == "11" and restored.typlodinds[0].pgrd == 0.4
    assert restored.typlodinds[0].desc == " mixed load\n"
    assert restored.chascalars[0].scale == "12" and restored.chascalars[0].f_lin == 0.75
    assert restored.chascalars[0].desc == " factor\n" and restored.intfaultgrps[0].fold_id == "13"


def test_fault_start_and_trigger_round_trip(tmp_path: Path) -> None:
    """Preserve starting-block settings and their type or trigger links.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    data: bytes = struct.pack("<I2Q", 0, 7, 11)
    for name, reference in (("RelFdetaegalst", "typ_id"), ("SetTrigger", "ptrigger")):
        fields: list[Field] = [Field("dataExtBlob", 303, 0, 0), Field("root_id", 400, 0, 32),
                               Field("fold_id", 400, 0, 40), Field(reference, 400, 0, 48),
                               Field("charact", 500, 0, 56)]
        schema: Schema = Schema(name, fields)
        assert read_electrical_matrix_data(data, 0, len(data), schema) == {"root_id": "7", reference: "11"}
        assert read_electrical_matrix_data(data[:-1], 0, len(data) - 1, schema) is None
    circuit: DgsCircuit = DgsCircuit()
    relay_type: dgs_dev.TypFdetaegalst = dgs_dev.TypFdetaegalst()
    relay_type.ID, relay_type.Ts = "1", 0.25
    relay: dgs_dev.RelFdetaegalst = dgs_dev.RelFdetaegalst()
    relay.ID, relay.typ_id, relay.IMM = "2", "1", 1.5
    trigger: dgs_dev.SetTrigger = dgs_dev.SetTrigger()
    trigger.ID, trigger.ptrigger, trigger.ftrigger = "3", "11", 2.5
    circuit.typfdetaegalsts.append(relay_type)
    circuit.relfdetaegalsts.append(relay)
    circuit.settriggers.append(trigger)
    path: Path = tmp_path / "fault-start.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.typfdetaegalsts[0].Ts == 0.25
    assert restored.relfdetaegalsts[0].typ_id == "1" and restored.relfdetaegalsts[0].IMM == 1.5
    assert restored.settriggers[0].ptrigger == "11" and restored.settriggers[0].ftrigger == 2.5


def test_rectifier_data_and_round_trip(tmp_path: Path) -> None:
    """Preserve rectifier type curves, controller and terminal references.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    entries: list[tuple[str, int]] = [("Im_iv", 300), ("Vm_iv", 300), ("typemetadata_version", 302),
                                     ("typemetadata_key", 302), ("typemetadata_changeLog", 302), ("desc", 302),
                                     ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                     ("doc_id", 400), ("charact", 500)]
    schema: Schema = Schema("TypRec", [Field(name, kind, 0, 0) for name, kind in entries])
    data: bytes = (struct.pack("<I2dI2d", 2, 1.0, 2.0, 2, 3.0, 4.0)
                   + struct.pack("<5I2Q", 0, 0, 0, 0, 0, 7, 11))
    decoded: dict[str, Any] | None = read_electrical_matrix_data(data, 0, len(data), schema)
    assert decoded is not None and decoded["Im_iv"] == [1.0, 2.0] and decoded["Vm_iv"] == [3.0, 4.0]
    assert decoded["root_id"] == "7" and decoded["doc_id"] == "11"
    assert read_electrical_matrix_data(data[:-1], 0, len(data) - 1, schema) is None
    circuit: DgsCircuit = DgsCircuit()
    rectifier_type: dgs_dev.TypRec = dgs_dev.TypRec()
    rectifier_type.ID = "1"
    rectifier_type.Im_iv, rectifier_type.Vm_iv = [1.0, None, 2.0], [3.0, None, 4.0]
    rectifier: dgs_dev.ElmRec = dgs_dev.ElmRec()
    rectifier.ID, rectifier.typ_id, rectifier.busac, rectifier.pctrl = "2", "1", "11", "12"
    rectifier.Pset = 125.0
    dc_unit: dgs_dev.ElmDcu = dgs_dev.ElmDcu()
    dc_unit.ID, dc_unit.bus1, dc_unit.Unom = "3", "13", 320.0
    circuit.typrecs.append(rectifier_type)
    circuit.elmrecs.append(rectifier)
    circuit.elmdcus.append(dc_unit)
    path: Path = tmp_path / "rectifier.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.typrecs[0].Im_iv == rectifier_type.Im_iv and restored.typrecs[0].Vm_iv == rectifier_type.Vm_iv
    assert restored.elmrecs[0].typ_id == "1" and restored.elmrecs[0].busac == "11"
    assert restored.elmrecs[0].pctrl == "12" and restored.elmrecs[0].Pset == 125.0
    assert restored.elmdcus[0].bus1 == "13" and restored.elmdcus[0].Unom == 320.0


def test_legacy_dynamic_model_parameters_round_trip(tmp_path: Path) -> None:
    """Preserve the individual legacy subtype names and parameters.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    fields: list[Field] = [Field("dataExtBlob", 303, 0, 0), Field("root_id", 400, 0, 32),
                           Field("fold_id", 400, 0, 40), Field("typ_id", 400, 0, 48),
                           Field("charact", 500, 0, 56)]
    data: bytes = struct.pack("<I2Q", 0, 7, 11)
    for name in ("ElmPco__4", "ElmPco__17", "ElmPmu__6", "ElmVco__1", "ElmPco__2", "ElmPmu__1", "ElmPmu__17"):
        schema: Schema = Schema(name, fields)
        assert read_electrical_matrix_data(data, 0, len(data), schema) == {"root_id": "7", "typ_id": "11"}
        assert read_electrical_matrix_data(data[:-1], 0, len(data) - 1, schema) is None
    circuit: DgsCircuit = DgsCircuit()
    governor: dgs_dev.ElmPco__4 = dgs_dev.ElmPco__4()
    governor.ID, governor.bp, governor.typ_id = "1", 0.125, "11"
    governor_17: dgs_dev.ElmPco__17 = dgs_dev.ElmPco__17()
    governor_17.ID, governor_17.k3 = "2", 2.5
    turbine: dgs_dev.ElmPmu__6 = dgs_dev.ElmPmu__6()
    turbine.ID, turbine.tw = "3", 3.5
    exciter: dgs_dev.ElmVco__1 = dgs_dev.ElmVco__1()
    exciter.ID, exciter.tvm = "4", 0.05
    governor_2: dgs_dev.ElmPco__2 = dgs_dev.ElmPco__2()
    governor_2.ID, governor_2.tp = "5", 1.25
    turbine_1: dgs_dev.ElmPmu__1 = dgs_dev.ElmPmu__1()
    turbine_1.ID, turbine_1.thd = "6", 2.25
    turbine_17: dgs_dev.ElmPmu__17 = dgs_dev.ElmPmu__17()
    turbine_17.ID, turbine_17.tcd = "7", 3.25
    circuit.elmpco__2s.append(governor_2)
    circuit.elmpmu__1s.append(turbine_1)
    circuit.elmpmu__17s.append(turbine_17)
    circuit.elmpco__4s.append(governor)
    circuit.elmpco__17s.append(governor_17)
    circuit.elmpmu__6s.append(turbine)
    circuit.elmvco__1s.append(exciter)
    path: Path = tmp_path / "legacy.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.elmpco__4s[0].bp == 0.125 and restored.elmpco__4s[0].typ_id == "11"
    assert restored.elmpco__17s[0].k3 == 2.5 and restored.elmpmu__6s[0].tw == 3.5
    assert restored.elmvco__1s[0].tvm == 0.05
    assert restored.elmpco__2s[0].tp == 1.25 and restored.elmpmu__1s[0].thd == 2.25
    assert restored.elmpmu__17s[0].tcd == 3.25


def test_import_and_check_commands_round_trip(tmp_path: Path) -> None:
    """Preserve import selections, paths and check or assignment settings.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    entries: list[tuple[str, int]] = [("datapartLabels", 302), ("generalKey", 306), ("generalValue", 306),
                                     ("fFile", 307), ("dbPasswordEnc", 303), ("dataExtBlob", 303),
                                     ("root_id", 400), ("fold_id", 400), ("targpath", 400),
                                     ("prjTemplate", 400), ("pAddPrj", 400), ("pDatabase", 400),
                                     ("predeflib", 400), ("globTypeLib", 400), ("charact", 500), ("contents", 500)]
    schema: Schema = Schema("ComImport", [Field(name, kind, 0, 0) for name, kind in entries])
    prefix: bytes = (struct.pack("<I", 2) + b"d\n" + struct.pack("<II", 1, 1) + b"k"
                     + struct.pack("<II", 1, 1) + b"v" + struct.pack("<I", 6) + b"path;\n")
    suffix: bytes = struct.pack("<I7Q", 0, 7, 11, 0, 0, 0, 0, 0)
    data: bytes = prefix + struct.pack("<I", 0) + suffix
    decoded: dict[str, Any] | None = read_electrical_matrix_data(data, 0, len(data), schema)
    assert decoded is not None and decoded["datapartLabels"] == "d\n" and decoded["fFile"] == "path;\n"
    assert decoded["generalKey"] == ["k"] and decoded["generalValue"] == ["v"] and decoded["targpath"] == "11"
    modern_entries: list[tuple[str, int]] = [(name, 302 if name in ("generalKey", "generalValue") else kind)
                                            for name, kind in entries]
    modern_schema: Schema = Schema("ComImport", [Field(name, kind, 0, 0) for name, kind in modern_entries])
    modern_data: bytes = (struct.pack("<I", 2) + b"d\n" + struct.pack("<I", 3) + b"k\n\n"
                          + struct.pack("<I", 3) + b"v\nx" + struct.pack("<I", 6) + b"path;\n"
                          + bytes(4) + suffix)
    modern: dict[str, Any] | None = read_electrical_matrix_data(modern_data, 0, len(modern_data), modern_schema)
    assert modern is not None and modern["generalKey"] == ["k", "", ""] and modern["generalValue"] == ["v", "x"]
    assert read_electrical_matrix_data(modern_data[:-1], 0, len(modern_data) - 1, modern_schema) is None
    assert read_electrical_matrix_data(data[:-1], 0, len(data) - 1, schema) is None
    encrypted: bytes = prefix + struct.pack("<I", 1) + b"x" + suffix
    assert read_electrical_matrix_data(encrypted, 0, len(encrypted), schema) is None
    circuit: DgsCircuit = DgsCircuit()
    command: dgs_dev.ComImport = dgs_dev.ComImport()
    command.ID, command.fFile, command.datapartLabels, command.targpath = "1", "path;\n", "d\n", "11"
    command.generalKey, command.generalValue = ["k", ""], ["v", "a;\n"]
    assignment: dgs_dev.ComSet = dgs_dev.ComSet()
    assignment.ID, assignment.var, assignment.val = "2", "x\n", " y; "
    check: dgs_dev.ComCheck = dgs_dev.ComCheck()
    check.ID, check.ImpThresh = "3", 0.25
    controls: dgs_dev.ComCheckctrl = dgs_dev.ComCheckctrl()
    controls.ID, controls.Vthresh = "4", 0.5
    circuit.comimports.append(command)
    circuit.comsets.append(assignment)
    circuit.comchecks.append(check)
    circuit.comcheckctrls.append(controls)
    path: Path = tmp_path / "commands.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.comimports[0].fFile == command.fFile and restored.comimports[0].targpath == "11"
    assert restored.comimports[0].generalKey == command.generalKey and restored.comimports[0].generalValue == command.generalValue
    assert restored.comsets[0].var == "x\n" and restored.comsets[0].val == " y; "
    assert restored.comchecks[0].ImpThresh == 0.25 and restored.comcheckctrls[0].Vthresh == 0.5


def test_export_command_strings_and_round_trip(tmp_path: Path) -> None:
    """Preserve DGS export paths, string arrays and references.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    entries: list[tuple[str, int]] = [("generalKey", 306), ("generalValue", 306), ("fFile", 307),
                                     ("dbPasswordEnc", 303), ("dataExtBlob", 303), ("root_id", 400),
                                     ("fold_id", 400), ("pDatabase", 400), ("pRes", 400), ("pWhitelist", 400),
                                     ("pBlacklist", 400), ("pPer", 400), ("pOp", 400), ("pDpl", 400),
                                     ("globTypeLib", 400), ("charact", 500), ("contents", 500)]
    schema: Schema = Schema("ComExport", [Field(name, kind, 0, 0) for name, kind in entries])
    prefix: bytes = (struct.pack("<II", 2, 1) + b"k" + struct.pack("<I", 0)
                     + struct.pack("<II", 2, 1) + b"v" + struct.pack("<I", 3) + b"a;\n"
                     + struct.pack("<I", 6) + b"path;\n")
    suffix: bytes = struct.pack("<I9Q", 0, 7, 11, 0, 0, 0, 0, 0, 0, 0)
    data: bytes = prefix + struct.pack("<I", 0) + suffix
    decoded: dict[str, Any] | None = read_electrical_matrix_data(data, 0, len(data), schema)
    assert decoded is not None and decoded["generalKey"] == ["k", ""]
    assert decoded["generalValue"] == ["v", "a;\n"] and decoded["fFile"] == "path;\n"
    modern_entries: list[tuple[str, int]] = [(name, 302 if name in ("generalKey", "generalValue") else kind)
                                            for name, kind in entries]
    modern_schema: Schema = Schema("ComExport", [Field(name, kind, 0, 0) for name, kind in modern_entries])
    modern_data: bytes = (struct.pack("<I", 2) + b"k\n" + struct.pack("<I", 3) + b"v\nx"
                          + struct.pack("<I", 6) + b"path;\n" + bytes(4) + suffix)
    modern: dict[str, Any] | None = read_electrical_matrix_data(modern_data, 0, len(modern_data), modern_schema)
    assert modern is not None and modern["generalKey"] == ["k", ""] and modern["generalValue"] == ["v", "x"]
    assert read_electrical_matrix_data(modern_data[:-1], 0, len(modern_data) - 1, modern_schema) is None
    assert decoded["root_id"] == "7" and decoded["pDatabase"] == "11"
    assert read_electrical_matrix_data(data[:-1], 0, len(data) - 1, schema) is None
    encrypted: bytes = prefix + struct.pack("<I", 1) + b"x" + suffix
    assert read_electrical_matrix_data(encrypted, 0, len(encrypted), schema) is None
    circuit: DgsCircuit = DgsCircuit()
    export: dgs_dev.ComExport = dgs_dev.ComExport()
    export.ID, export.fFile, export.pDatabase = "1", "path;\n", "11"
    export.generalKey, export.generalValue = ["k", ""], ["v", "a;\n"]
    circuit.comexports.append(export)
    path: Path = tmp_path / "export-command.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.comexports[0].fFile == export.fFile and restored.comexports[0].pDatabase == "11"
    assert restored.comexports[0].generalKey == export.generalKey
    assert restored.comexports[0].generalValue == export.generalValue


def test_project_reference_vectors_and_round_trip(tmp_path: Path) -> None:
    """Preserve project base power and ordered version references.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    entries: list[tuple[str, int]] = [("share_a", 300), ("desc", 302), ("archivingComments", 302),
                                     ("archivedBy", 302), ("project_mapped", 306), ("fkey_prefix", 306),
                                     ("customPrjDir", 307), ("pfm_files", 307), ("dataExtBlob", 303),
                                     ("root_id", 400), ("fold_id", 400), ("pCase", 400), ("pfm_data_path", 400),
                                     ("pfm_plots_path", 400), ("pfm_func_path", 400), ("pfm_online", 400),
                                     ("pfm_onlineDig", 400), ("pfm_auto_path", 400), ("pMigrPrj", 400),
                                     ("share_g", 401), ("project_id", 401), ("version_id", 401),
                                     ("charact", 500), ("contents", 500)]
    schema: Schema = Schema("IntPrj", [Field(name, kind, 0, 0) for name, kind in entries])
    data: bytes = (struct.pack("<I2d", 2, 0.25, 0.75) + struct.pack("<3I", 0, 0, 0)
                   + struct.pack("<II", 2, 4) + b" a; " + struct.pack("<I", 0)
                   + struct.pack("<II", 1, 3) + b"key"
                   + struct.pack("<I", 6) + b"dir; \n" + struct.pack("<I", 4) + b"file"
                   + struct.pack("<I9Q", 0, 7, 11, 0, 0, 0, 0, 0, 0, 0)
                   + struct.pack("<I2Q", 2, 12, 0) + struct.pack("<IQ", 1, 13) + struct.pack("<I", 0))
    decoded: dict[str, Any] | None = read_electrical_matrix_data(data, 0, len(data), schema)
    assert decoded is not None and decoded["share_a"] == [0.25, 0.75] and decoded["pCase"] == "11"
    assert decoded["share_g"] == ["12", None] and decoded["project_id"] == ["13"]
    assert decoded["project_mapped"] == [" a; ", ""] and decoded["fkey_prefix"] == ["key"]
    assert decoded["customPrjDir"] == "dir; \n" and decoded["pfm_files"] == "file"
    older_entries: list[tuple[str, int]] = [("share_a", 300), ("desc", 302), ("project_mapped", 302),
                                           ("fkey_prefix", 302), ("archivingComments", 302), ("archivedBy", 302),
                                           ("pfm_files", 307), ("dataExtBlob", 303), ("root_id", 400),
                                           ("fold_id", 400), ("pCase", 400), ("pfm_data_path", 400),
                                           ("pfm_plots_path", 400), ("pfm_func_path", 400), ("pfm_online", 400),
                                           ("pfm_onlineDig", 400), ("pfm_auto_path", 400), ("pMigrPrj", 400),
                                           ("share_g", 401), ("project_id", 401), ("version_id", 401),
                                           ("charact", 500), ("contents", 500)]
    older_schema: Schema = Schema("IntPrj", [Field(name, kind, 0, 0) for name, kind in older_entries])
    older_data: bytes = (struct.pack("<IdI", 1, 0.25, 0) + struct.pack("<I", 3) + b"a\n\n"
                         + struct.pack("<I", 3) + b"key" + bytes(8) + struct.pack("<I", 4) + b"file"
                         + struct.pack("<I9Q", 0, 7, 11, 0, 0, 0, 0, 0, 0, 0)
                         + struct.pack("<I2Q", 2, 12, 0) + struct.pack("<IQ", 1, 13) + struct.pack("<I", 0))
    older: dict[str, Any] | None = read_electrical_matrix_data(older_data, 0, len(older_data), older_schema)
    assert older is not None and older["project_mapped"] == ["a", "", ""] and older["fkey_prefix"] == ["key"]
    assert older["share_g"] == ["12", None] and "customPrjDir" not in older
    assert read_electrical_matrix_data(older_data[:-1], 0, len(older_data) - 1, older_schema) is None
    assert read_electrical_matrix_data(data[:-1], 0, len(data) - 1, schema) is None
    circuit: DgsCircuit = DgsCircuit()
    project: dgs_dev.IntPrj = dgs_dev.IntPrj()
    project.ID, project.pCase, project.Sbase = "1", "11", 250.0
    project.share_a, project.share_g, project.project_id = [0.25, 0.75], ["12", None], ["13"]
    project.project_mapped, project.fkey_prefix = [" a; ", ""], ["key"]
    project.customPrjDir, project.pfm_files = "dir; \n", "file"
    scenario: dgs_dev.IntScenario = dgs_dev.IntScenario()
    scenario.ID, scenario.fold_id, scenario.desc = "2", "1", " peak load\n"
    circuit.intprjs.append(project)
    circuit.intscenarios.append(scenario)
    path: Path = tmp_path / "project.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.intprjs[0].Sbase == 250.0 and restored.intprjs[0].pCase == "11"
    assert restored.intprjs[0].share_a == project.share_a and restored.intprjs[0].share_g == project.share_g
    assert restored.intprjs[0].project_id == ["13"] and restored.intscenarios[0].desc == " peak load\n"
    assert restored.intprjs[0].project_mapped == [" a; ", ""] and restored.intprjs[0].fkey_prefix == ["key"]
    assert restored.intprjs[0].customPrjDir == "dir; \n" and restored.intprjs[0].pfm_files == "file"
    grid: MultiCircuit = dgs_to_circuit(str(path))
    assert grid.Sbase == 250.0

    # Only the settings folder owned by this project is relevant to its calculation base.
    settings_folder: dgs_dev.SetFold = dgs_dev.SetFold()
    settings_folder.ID, settings_folder.fold_id = "20", "1"
    project_settings: dgs_dev.SetPrj = dgs_dev.SetPrj()
    project_settings.ID, project_settings.fold_id, project_settings.Sbase = "21", "20", 100.0
    foreign_settings: dgs_dev.SetPrj = dgs_dev.SetPrj()
    foreign_settings.ID, foreign_settings.fold_id, foreign_settings.Sbase = "22", "99", 50.0
    circuit.setfolds.append(settings_folder)
    circuit.setprjs.append(project_settings)
    circuit.setprjs.append(foreign_settings)
    circuit.write_dgs(str(path))
    conversion_logger: Logger = Logger()
    grid = dgs_to_circuit(str(path), logger_=conversion_logger)
    assert grid.Sbase == 250.0
    assert sum(entry.msg == "Project and calculation settings specify different base powers"
               for entry in conversion_logger.entries) == 1


def test_report_selections_round_trip(tmp_path: Path) -> None:
    """Preserve report parameter text and ordered nullable references.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    entries: list[tuple[str, int]] = [("vecCategories", 302), ("paramsId", 302), ("paramsValue", 302),
                                     ("dependencyIds", 302), ("dataExtBlob", 303), ("root_id", 400),
                                     ("fold_id", 400), ("fmTemplate", 400), ("hfTemplate", 400),
                                     ("selFltPtr", 400), ("styleGeneral", 400), ("styleToc", 400),
                                     ("pgeFormat", 400), ("vecReports", 401), ("fltGroupings", 401),
                                     ("custFilters", 401), ("paramsReport", 401), ("dependencyObj", 401),
                                     ("charact", 500), ("contents", 500)]
    schema: Schema = Schema("ComReport", [Field(name, kind, 0, 0) for name, kind in entries])
    data: bytes = (struct.pack("<I", 3) + b"a\nb" + struct.pack("<IIII7Q", 0, 0, 0, 0, 7, 11, 0, 0, 0, 0, 0)
                   + struct.pack("<I2Q", 2, 12, 0) + struct.pack("<I", 0) + struct.pack("<I", 0)
                   + struct.pack("<IQ", 1, 13) + struct.pack("<I", 0))
    decoded: dict[str, Any] | None = read_electrical_matrix_data(data, 0, len(data), schema)
    assert decoded is not None and decoded["vecCategories"] == "a\nb" and decoded["fmTemplate"] == "11"
    assert decoded["vecReports"] == ["12", None] and decoded["paramsReport"] == ["13"]
    assert read_electrical_matrix_data(data[:-1], 0, len(data) - 1, schema) is None
    circuit: DgsCircuit = DgsCircuit()
    report: dgs_dev.ComReport = dgs_dev.ComReport()
    report.ID = "1"
    report.paramsId = "first\nsecond\n"
    report.vecReports = ["12", None]
    report.paramsReport = ["13"]
    report.fmTemplate = "11"
    circuit.comreports.append(report)
    path: Path = tmp_path / "report.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.comreports[0].paramsId == report.paramsId
    assert restored.comreports[0].vecReports == report.vecReports and restored.comreports[0].paramsReport == ["13"]
    assert restored.comreports[0].fmTemplate == "11"


def test_result_export_selection_round_trip(tmp_path: Path) -> None:
    """Preserve selected result variables and ordered object references.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    entries: list[tuple[str, int]] = [("tablename", 302), ("variable", 302), ("dataExtBlob", 303),
                                     ("root_id", 400), ("fold_id", 400), ("pResult", 400), ("database", 400),
                                     ("timeSclObj", 400), ("timeRefObj", 400), ("element", 401),
                                     ("resultobj", 401), ("charact", 500), ("filter", 500)]
    fields: list[Field] = [Field(name, kind, 0, 0) for name, kind in entries]
    schema: Schema = Schema("ComRes", fields)
    data: bytes = (struct.pack("<I", 0) + struct.pack("<I", 7) + b"m:u\ns:p" + struct.pack("<I5Q", 0, 7, 11, 0, 0, 0)
                   + struct.pack("<I2Q", 2, 12, 0) + struct.pack("<I2Q", 2, 13, 13))
    decoded: dict[str, Any] | None = read_electrical_matrix_data(data, 0, len(data), schema)
    assert decoded is not None and decoded["variable"] == "m:u\ns:p" and decoded["pResult"] == "11"
    assert decoded["element"] == ["12", None] and decoded["resultobj"] == ["13", "13"]
    assert read_electrical_matrix_data(data[:-1], 0, len(data) - 1, schema) is None
    circuit: DgsCircuit = DgsCircuit()
    export: dgs_dev.ComRes = dgs_dev.ComRes()
    export.ID = "1"
    export.variable = "m:u\ns:p\n"
    export.element = ["12", None]
    export.resultobj = ["13", "13"]
    export.pResult = "11"
    export.from_ = -1.0
    circuit.comress.append(export)
    path: Path = tmp_path / "results.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.comress[0].variable == export.variable
    assert restored.comress[0].element == export.element and restored.comress[0].resultobj == export.resultobj
    assert restored.comress[0].pResult == "11" and restored.comress[0].from_ == -1.0


def test_study_case_containers_round_trip(tmp_path: Path) -> None:
    """Retain study container descriptions and their case parents.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    for name, contents in (("IntEvtshc", "contents"), ("IntScn", "modules")):
        fields: list[Field] = [Field("desc", 302, 0, 0), Field("dataExtBlob", 303, 0, 8),
                               Field("root_id", 400, 0, 40), Field("fold_id", 400, 0, 48),
                               Field("charact", 500, 0, 56), Field(contents, 500, 0, 64)]
        schema: Schema = Schema(name, fields)
        data: bytes = struct.pack("<I", 4) + b"note" + struct.pack("<IQ", 0, 7)
        assert read_electrical_matrix_data(data, 0, len(data), schema) == {"desc": "note", "root_id": "7"}
        assert read_electrical_matrix_data(data[:-1], 0, len(data) - 1, schema) is None
    circuit: DgsCircuit = DgsCircuit()
    variation: dgs_dev.IntAcscheme = dgs_dev.IntAcscheme()
    variation.ID, variation.fold_id = "1", "10"
    faults: dgs_dev.IntEvtshc = dgs_dev.IntEvtshc()
    faults.ID, faults.fold_id, faults.desc = "2", "10", "short; circuits\nnotes"
    scan: dgs_dev.IntScn = dgs_dev.IntScn()
    scan.ID, scan.fold_id, scan.desc = "3", "10", "scan"
    circuit.intacschemes.append(variation)
    circuit.intevtshcs.append(faults)
    circuit.intscns.append(scan)
    path: Path = tmp_path / "study-containers.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.intacschemes[0].fold_id == "10"
    assert restored.intevtshcs[0].desc == faults.desc
    assert restored.intscns[0].desc == "scan" and restored.intscns[0].fold_id == "10"


def test_study_case_references_and_round_trip(tmp_path: Path) -> None:
    """Preserve study-case settings, text and ordered interface references.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    entries: list[tuple[str, int]] = [("desc", 302), ("dataExtBlob", 303), ("root_id", 400),
                                     ("fold_id", 400), ("DPL_sel", 400), ("pRecSstage", 400),
                                     ("toolbars", 401), ("toolboxgroups", 401), ("toolboxes", 401),
                                     ("charact", 500), ("contents", 500)]
    fields: list[Field] = [Field(name, kind, 0, 0) for name, kind in entries]
    schema: Schema = Schema("IntCase", fields)
    data: bytes = (struct.pack("<I", 4) + b"note" + struct.pack("<I3Q", 0, 7, 0, 11)
                   + struct.pack("<I2Q", 2, 219, 0) + struct.pack("<IQ", 1, 221)
                   + struct.pack("<IQ", 1, 224))
    decoded: dict[str, Any] | None = read_electrical_matrix_data(data, 0, len(data), schema)
    assert decoded is not None and decoded["desc"] == "note" and decoded["pRecSstage"] == "11"
    assert decoded["toolbars"] == ["219", None] and decoded["toolboxgroups"] == ["221"]
    assert decoded["toolboxes"] == ["224"]
    assert read_electrical_matrix_data(data[:-1], 0, len(data) - 1, schema) is None
    circuit: DgsCircuit = DgsCircuit()
    case: dgs_dev.IntCase = dgs_dev.IntCase()
    case.ID = "1"
    case.desc = "study; case\nsecond line"
    case.pRecSstage = "11"
    case.toolbars, case.toolboxgroups, case.toolboxes = ["219", None], ["221"], ["224"]
    case.dErrTol = 0.001
    circuit.intcases.append(case)
    path: Path = tmp_path / "case.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.intcases[0].toolbars == case.toolbars and restored.intcases[0].toolboxgroups == case.toolboxgroups
    assert restored.intcases[0].toolboxes == case.toolboxes and restored.intcases[0].pRecSstage == "11"
    assert restored.intcases[0].desc == case.desc and restored.intcases[0].dErrTol == 0.001


def test_secondary_control_vectors_and_round_trip(tmp_path: Path) -> None:
    """Preserve participation factors and nullable generator references.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    entries: list[tuple[str, int]] = [("vpp", 300), ("cimRdfId", 302), ("desc", 302),
                                     ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                     ("rembar", 400), ("pPmeas", 400), ("doc_id", 400),
                                     ("pOwner", 400), ("pOperator", 400), ("psym", 401), ("charact", 500)]
    fields: list[Field] = [Field(name, kind, 0, 0) for name, kind in entries]
    schema: Schema = Schema("ElmSecctrl", fields)
    data: bytes = (struct.pack("<I2dIII6Q", 2, 25.0, 75.0, 0, 0, 0, 7, 11, 0, 0, 0, 0)
                   + struct.pack("<I2Q", 2, 12, 0))
    decoded: dict[str, Any] | None = read_electrical_matrix_data(data, 0, len(data), schema)
    assert decoded is not None and decoded["vpp"] == [25.0, 75.0] and decoded["psym"] == ["12", None]
    assert decoded["root_id"] == "7" and decoded["rembar"] == "11"
    assert read_electrical_matrix_data(data[:-1], 0, len(data) - 1, schema) is None
    circuit: DgsCircuit = DgsCircuit()
    control: dgs_dev.ElmSecctrl = dgs_dev.ElmSecctrl()
    control.ID = "1"
    control.vpp = [25.0, None, 75.0]
    control.psym = ["12", None, "13"]
    control.rembar = "11"
    circuit.elmsecctrls.append(control)
    path: Path = tmp_path / "secondary.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.elmsecctrls[0].vpp == control.vpp
    assert restored.elmsecctrls[0].psym == control.psym and restored.elmsecctrls[0].rembar == "11"


def test_plot_group_and_dpl_declarations_round_trip(tmp_path: Path) -> None:
    """Retain plot group references and DPL collection declarations.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    fields: list[Field] = [Field("backgroundImage", 307, 0, 0), Field("dataExtBlob", 303, 0, 72),
                           Field("root_id", 400, 0, 104), Field("fold_id", 400, 0, 112),
                           Field("colourPalette", 400, 0, 120), Field("resultFile", 400, 0, 128),
                           Field("plotStyle", 400, 0, 136), Field("charact", 500, 0, 144),
                           Field("pConts", 500, 0, 152)]
    schema: Schema = Schema("GrpPage", fields)
    data: bytes = struct.pack("<II4Q", 0, 0, 7, 11, 12, 13)
    assert read_electrical_matrix_data(data, 0, len(data), schema) == {
        "root_id": "7", "colourPalette": "11", "resultFile": "12", "plotStyle": "13"}
    assert read_electrical_matrix_data(struct.pack("<I", 1) + data[4:], 0, len(data), schema) is None
    assert read_electrical_matrix_data(data[:-1], 0, len(data) - 1, schema) is None
    circuit: DgsCircuit = DgsCircuit()
    group: dgs_dev.GrpPage = dgs_dev.GrpPage()
    group.ID = "1"
    group.colourPalette, group.resultFile, group.plotStyle = "11", "12", "13"
    group.zoomAreaLeft = -5.0
    vector: dgs_dev.IntDplvec = dgs_dev.IntDplvec()
    vector.ID, vector.loc_name = "2", "directories"
    mapping: dgs_dev.IntDplmap = dgs_dev.IntDplmap()
    mapping.ID, mapping.loc_name = "3", "lookup"
    circuit.grppages.append(group)
    circuit.intdplvecs.append(vector)
    circuit.intdplmaps.append(mapping)
    path: Path = tmp_path / "group.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert (restored.grppages[0].colourPalette, restored.grppages[0].resultFile,
            restored.grppages[0].plotStyle) == ("11", "12", "13")
    assert restored.grppages[0].zoomAreaLeft == -5.0
    assert restored.intdplvecs[0].loc_name == "directories" and restored.intdplmaps[0].loc_name == "lookup"


def test_plot_and_desktop_layout_and_round_trip(tmp_path: Path) -> None:
    """Retain plot ranges, desktop state and the linked graphic.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    fields: list[Field] = [Field("pageStateStr", 302, 0, 0), Field("dataExtBlob", 303, 0, 8),
                           Field("root_id", 400, 0, 40), Field("fold_id", 400, 0, 48),
                           Field("pGrph", 400, 0, 56), Field("charact", 500, 0, 64),
                           Field("pConts", 500, 0, 72)]
    schema: Schema = Schema("SetDeskpage", fields)
    data: bytes = struct.pack("<I", 4) + b"zoom" + struct.pack("<I2Q", 0, 7, 11)
    assert read_electrical_matrix_data(data, 0, len(data), schema) == {
        "pageStateStr": "zoom", "root_id": "7", "pGrph": "11"}
    assert read_electrical_matrix_data(data[:-1], 0, len(data) - 1, schema) is None
    circuit: DgsCircuit = DgsCircuit()
    plot: dgs_dev.IntPlot = dgs_dev.IntPlot()
    plot.ID = "1"
    plot.y_min, plot.y_max = -1.5, 2.5
    page: dgs_dev.SetDeskpage = dgs_dev.SetDeskpage()
    page.ID = "2"
    page.pGrph = "11"
    page.pageStateStr = "zoom; x\nline"
    page.rZoomLBX = -4.0
    circuit.intplots.append(plot)
    circuit.setdeskpages.append(page)
    path: Path = tmp_path / "desktop.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.intplots[0].y_min == -1.5 and restored.intplots[0].y_max == 2.5
    assert restored.setdeskpages[0].pGrph == "11"
    assert restored.setdeskpages[0].pageStateStr == page.pageStateStr
    assert restored.setdeskpages[0].rZoomLBX == -4.0


def test_initialization_command_layout_and_round_trip(tmp_path: Path) -> None:
    """Preserve dynamic initialization settings and their study references.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    fields: list[Field] = [Field("dataExtBlob", 303, 0, 0), Field("root_id", 400, 0, 32),
                           Field("fold_id", 400, 0, 40), Field("p_resvar", 400, 0, 48),
                           Field("p_event", 400, 0, 56), Field("p_simscn", 400, 0, 64),
                           Field("charact", 500, 0, 72)]
    schema: Schema = Schema("ComInc", fields)
    data: bytes = struct.pack("<I4Q", 0, 7, 11, 12, 13)
    assert read_electrical_matrix_data(data, 0, len(data), schema) == {
        "root_id": "7", "p_resvar": "11", "p_event": "12", "p_simscn": "13"}
    assert read_electrical_matrix_data(data[:-1], 0, len(data) - 1, schema) is None
    circuit: DgsCircuit = DgsCircuit()
    initial: dgs_dev.ComInc = dgs_dev.ComInc()
    initial.ID = "1"
    initial.iopt_sim = "rms"
    initial.p_resvar, initial.p_event, initial.p_simscn = "11", "12", "13"
    initial.dtgrd = 0.01
    step: dgs_dev.ComStep = dgs_dev.ComStep()
    step.ID = "2"
    step.p_resvar = "11"
    step.valstop = 5.0
    echo: dgs_dev.ComEcho = dgs_dev.ComEcho()
    echo.ID = "3"
    echo.iopt_err = 1
    circuit.comincs.append(initial)
    circuit.comsteps.append(step)
    circuit.comechos.append(echo)
    path: Path = tmp_path / "initialization.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.comincs[0].iopt_sim == "rms" and restored.comincs[0].dtgrd == 0.01
    assert (restored.comincs[0].p_resvar, restored.comincs[0].p_event, restored.comincs[0].p_simscn) == ("11", "12", "13")
    assert restored.comsteps[0].p_resvar == "11" and restored.comsteps[0].valstop == 5.0
    assert restored.comechos[0].iopt_err == 1


def test_calculation_commands_layout_and_round_trip(tmp_path: Path) -> None:
    """Retain simulation and short-circuit settings and validate case records.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    names: tuple[str, ...] = ("shcobj", "p_event", "p_vdeIecRes", "p_ansiRes", "p_fullRes", "pInputCont",
                              "addObjs2Transfer", "p_simres", "pDCRes", "p_simres_emt")
    fields: list[Field] = [Field("caseNum", 307, 0, 0), Field("dataExtBlob", 303, 0, 8),
                           Field("root_id", 400, 0, 40), Field("fold_id", 400, 0, 48)]
    fields.extend(Field(name, 400, 0, 0) for name in names)
    fields.extend((Field("charact", 500, 0, 0), Field("contents", 500, 0, 0)))
    schema: Schema = Schema("ComShc", fields)
    data: bytes = struct.pack("<II11Q", 0, 0, 7, 11, 0, 0, 0, 0, 0, 0, 0, 0, 0)
    assert read_electrical_matrix_data(data, 0, len(data), schema) == {"root_id": "7", "shcobj": "11"}
    assert read_electrical_matrix_data(struct.pack("<I", 1) + data[4:], 0, len(data), schema) is None
    assert read_electrical_matrix_data(data[:-1], 0, len(data) - 1, schema) is None
    older_entries: list[tuple[str, int]] = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                           ("shcobj", 400), ("p_event", 400), ("p_simres", 400),
                                           ("pDCRes", 400), ("p_simres_emt", 400), ("charact", 500), ("contents", 500)]
    older_schema: Schema = Schema("ComShc", [Field(name, kind, 0, 0) for name, kind in older_entries])
    older_data: bytes = struct.pack("<I6Q", 0, 7, 11, 0, 12, 13, 0)
    older: dict[str, Any] | None = read_electrical_matrix_data(older_data, 0, len(older_data), older_schema)
    assert older is not None and older["shcobj"] == "11" and older["p_simres"] == "12" and older["pDCRes"] == "13"
    assert read_electrical_matrix_data(older_data[:-1], 0, len(older_data) - 1, older_schema) is None
    circuit: DgsCircuit = DgsCircuit()
    short_circuit: dgs_dev.ComShc = dgs_dev.ComShc()
    short_circuit.ID = "1"
    short_circuit.shcobj = "11"
    short_circuit.Rf = 2.5
    short_circuit.iopt_shc = "3psc"
    simulation: dgs_dev.ComSim = dgs_dev.ComSim()
    simulation.ID = "2"
    simulation.tstop = 12.5
    circuit.comshcs.append(short_circuit)
    circuit.comsims.append(simulation)
    path: Path = tmp_path / "calculation.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.comshcs[0].shcobj == "11" and restored.comshcs[0].Rf == 2.5
    assert restored.comshcs[0].iopt_shc == "3psc" and restored.comsims[0].tstop == 12.5
    assert restored.comshcs[0].calcCont is None and restored.comshcs[0].IchgThrsh is None


def test_legend_round_trip(tmp_path: Path) -> None:
    """Preserve legend display settings, position and formatting references.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    legend: dgs_dev.VisLegend = dgs_dev.VisLegend()
    legend.ID = "1"
    legend.Position = [1.5, None, -3.25, 4.0]
    legend.show_unit = 1
    legend.IntFormsel = "2"
    legend.FormHead = "3"
    circuit.vislegends.append(legend)
    path: Path = tmp_path / "legend.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert len(restored.vislegends) == 1
    assert restored.vislegends[0].Position == legend.Position
    assert restored.vislegends[0].show_unit == 1
    assert restored.vislegends[0].IntFormsel == "2" and restored.vislegends[0].FormHead == "3"


def test_equipment_folder_data_and_round_trip(tmp_path: Path) -> None:
    """Preserve composite connection settings and reject invalid references.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    fields: list[Field] = [Field("iDatCon", 201, 4, 0), Field("dataExtBlob", 303, 0, 16),
                           Field("root_id", 400, 0, 48), Field("fold_id", 400, 0, 56),
                           Field("typ_id", 400, 0, 64), Field("p_conn1", 400, 0, 72),
                           Field("p_conn2", 400, 0, 80), Field("p_conn3", 400, 0, 88),
                           Field("p_conn4", 400, 0, 96), Field("charact", 500, 0, 104),
                           Field("contents", 500, 0, 112)]
    schema: Schema = Schema("ElmFolder", fields)
    data: bytes = struct.pack("<4iI6Q", 1, 2, 3, 4, 0, 0, 0, 7, 0, 0, 0)
    values: dict[str, Any] | None = read_elmfolder_data(data, 0, len(data), schema, {7})
    assert values is not None and values["iDatCon:3"] == 4 and values["p_conn1"] == "7"
    assert read_elmfolder_data(data, 0, len(data), schema, set()) is None
    assert read_elmfolder_data(data, 0, len(data) - 1, schema, {7}) is None
    circuit: DgsCircuit = DgsCircuit()
    folder: dgs_dev.ElmFolder = dgs_dev.ElmFolder()
    folder.ID = "1"
    folder.p_conn1 = "7"
    folder.iDatCon0 = 1
    folder.iDatCon3 = 4
    circuit.elmfolders.append(folder)
    path: Path = tmp_path / "equipment_folder.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.elmfolders[0].p_conn1 == "7"
    assert restored.elmfolders[0].iDatCon0 == 1 and restored.elmfolders[0].iDatCon3 == 4


def test_harmonic_spectrum_layout_and_dgs_round_trip(tmp_path: Path) -> None:
    """Preserve spectra and nonzero column counts on empty matrices.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    fields: list[Field] = [Field(name, 300, 0, 0) for name in dgs_dev.TypHmccur.vector_names]
    fields.append(Field("k012mat", 301, 0, 0))
    fields.extend(Field(name, 302, 0, 0) for name in dgs_dev.TypHmccur.text_names)
    fields.extend(Field(name, kind, 0, 0) for name, kind in (("dataExtBlob", 303), ("root_id", 400),
                  ("fold_id", 400), ("doc_id", 400), ("charact", 500)))
    schema: Schema = Schema("TypHmccur", fields)
    data: bytes = struct.pack("<Id", 1, 3.0) + bytes(4 * (len(dgs_dev.TypHmccur.vector_names) - 1))
    data += struct.pack("<II", 0, 7) + struct.pack("<I", 4) + b"note" + bytes(12) + struct.pack("<IQQ", 0, 0, 8)
    values: dict[str, Any] | None = read_electrical_matrix_data(data, 0, len(data), schema)
    assert values is not None and values["ifreqs"] == [3.0] and values["k012mat"] == []
    assert values["k012mat:SIZECOL"] == 7 and values["desc"] == "note" and values["doc_id"] == "8"
    assert read_electrical_matrix_data(data[:-1], 0, len(data) - 1, schema) is None
    circuit: DgsCircuit = DgsCircuit()
    spectrum: dgs_dev.TypHmccur = dgs_dev.TypHmccur()
    spectrum.ID = "1"
    spectrum.ifreqs = [1.0, 3.0, 5.0]
    spectrum.ka = [0.0, None, 2.0]
    spectrum.k012mat_columns = 7
    spectrum.desc = "first; row\nsecond "
    spectrum.doc_id = "8"
    circuit.typhmccurs.append(spectrum)
    other: dgs_dev.TypHmccur = dgs_dev.TypHmccur()
    other.ID = "2"
    other.k012mat = [[1.0, None], [2.0, 3.0]]
    other.k012mat_columns = 2
    circuit.typhmccurs.append(other)
    path: Path = tmp_path / "harmonics.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert len(restored.typhmccurs) == 2
    assert restored.typhmccurs[0].vectors() == spectrum.vectors() and restored.typhmccurs[0].texts() == spectrum.texts()
    assert restored.typhmccurs[0].k012mat == [] and restored.typhmccurs[0].k012mat_columns == 7
    assert restored.typhmccurs[1].k012mat == other.k012mat and restored.typhmccurs[1].k012mat_columns == 2
    assert restored.typhmccurs[0].doc_id == "8"


def test_multicore_cable_fixed_arrays_and_dgs_round_trip(tmp_path: Path) -> None:
    """Retain multicore construction, material data, geometry and metadata.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    three_layer: set[str] = {"thIns", "rho", "my", "epsr", "tand", "rhoT", "rhoT_c", "Cf", "ralpha"}
    fields: list[Field] = list()
    data: bytes = b""
    for name in dgs_dev.TypCabmult.vector_names[:24]:
        width: int = 3 if name in three_layer else 2
        fields.append(Field(name, 202, width, len(data)))
        data += struct.pack(f"<{width}f", *range(1, width + 1))
    schema: Schema = Schema("TypCabmult", fields)
    arrays: dict[str, list[float]] | None = read_typcabmult_fixed_arrays(data, 0, len(data), schema)
    assert arrays is not None and arrays["thIns"] == [1.0, 2.0, 3.0] and arrays["rho_c"] == [1.0, 2.0]
    assert read_typcabmult_fixed_arrays(data, 0, len(data) - 1, schema) is None
    variable_fields: list[Field] = [Field(name, 300, 0, 0) for name in dgs_dev.TypCabmult.vector_names[24:]]
    variable_fields.append(Field("Polar_c", 301, 0, 0))
    variable_fields.extend(Field(name, 302, 0, 0) for name in dgs_dev.TypCabmult.text_names)
    variable_fields.extend(Field(name, kind, 0, 0) for name, kind in (("dataExtBlob", 303), ("root_id", 400),
                           ("fold_id", 400), ("FreqChar", 400), ("doc_id", 400), ("charact", 500)))
    variable_schema: Schema = Schema("TypCabmult", variable_fields)
    variable_data: bytes = struct.pack("<Id", 1, 2.0) + bytes(12) + struct.pack("<IIdd", 1, 2, 3.0, 4.0)
    variable_data += bytes(12) + struct.pack("<I", 4) + b"note" + struct.pack("<IQQQ", 0, 0, 7, 0)
    decoded: dict[str, Any] | None = read_electrical_matrix_data(variable_data, 0, len(variable_data), variable_schema)
    assert decoded is not None and decoded["materialCond"] == [2.0] and decoded["Polar_c"] == [[3.0, 4.0]]
    assert decoded["desc"] == "note" and decoded["FreqChar"] == "7"
    assert read_electrical_matrix_data(variable_data[:-1], 0, len(variable_data) - 1, variable_schema) is None
    circuit: DgsCircuit = DgsCircuit()
    cable: dgs_dev.TypCabmult = dgs_dev.TypCabmult()
    cable.ID = "1"
    cable.loc_name = "Multicore; cable"
    cable.nphase = 3
    cable.uline = 30.0
    cable.thIns = [1.0, 2.0, 3.0]
    cable.rho_c = [4.0, 5.0]
    cable.materialCond = [2.0, 5.0, 0.0]
    cable.materialIns_c = [6.0, 7.0]
    cable.Polar_c = [[1.0, None, 3.0], [4.0, 5.0, 6.0]]
    cable.typemetadata_version = " first\nsecond "
    cable.desc = "source; comment"
    cable.FreqChar = "7"
    circuit.typcabmults.append(cable)
    other: dgs_dev.TypCabmult = dgs_dev.TypCabmult()
    other.ID = "2"
    other.thIns = [9.0]
    other.Polar_c = [[8.0]]
    circuit.typcabmults.append(other)
    path: Path = tmp_path / "multicore_cable.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert len(restored.typcabmults) == 2
    assert restored.typcabmults[0].vectors() == cable.vectors()
    assert restored.typcabmults[0].Polar_c == cable.Polar_c and restored.typcabmults[1].Polar_c == [[8.0]]
    assert restored.typcabmults[0].texts() == cable.texts()
    assert restored.typcabmults[0].FreqChar == "7" and restored.typcabmults[0].nphase == 3


def test_physical_cable_source_arrays_and_unknown_properties(tmp_path: Path) -> None:
    """Keep stored cable values separate from unavailable calculated DGS properties.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    names: tuple[str, ...] = ("thIns", "rho", "my", "epsr", "tand", "rhoT", "Cf", "ralpha",
                               "rhoSc", "mySc", "epsrSc", "thSc")
    fields: list[Field] = list()
    data: bytes = b""
    for name in names:
        width: int = 2 if name in ("rhoSc", "mySc", "epsrSc", "thSc") else 3
        fields.append(Field(name, 202, width, len(data)))
        data += struct.pack(f"<{width}f", *range(1, width + 1))
    schema: Schema = Schema("TypCab", fields)
    arrays: dict[str, list[float]] | None = read_typcab_fixed_arrays(data, 0, len(data), schema)
    assert arrays is not None and arrays["rho"] == [1.0, 2.0, 3.0] and arrays["thSc"] == [1.0, 2.0]
    assert read_typcab_fixed_arrays(data, 0, len(data) - 1, schema) is None
    circuit: DgsCircuit = DgsCircuit()
    cable: dgs_dev.TypCab = dgs_dev.TypCab.parse_line("18;;;;;;;", {"ID": 0, "rpha": 1, "diaCab": 2, "crho:0": 3,
                                                   "crho:1": 4, "cepsr:0": 5, "cepsr:1": 6, "ctand:0": 7})
    cable.materialCond = [1.0, 2.0, 0.0]
    cable.materialIns = [0.0, 12.0, 0.0]
    cable.loc_name, cable.typCon, cable.iopt_treated, cable.tmax = " cable ", " copper ", 1, 90.5
    cable.pfd_rho, cable.pfd_epsr, cable.pfd_tand = [1.0, None, 3.0], [4.0, 5.0], [6.0]
    cable.pfd_rhoT, cable.pfd_ralpha, cable.pfd_rhoSc = [7.0], [8.0], [9.0, 10.0]
    cable.pfd_mySc, cable.pfd_epsrSc, cable.pfd_thSc = [11.0], [12.0], [13.0, 14.0]
    cable.pfd_desc = "source; description\nsecond line"
    circuit.typcabs.append(cable)
    path: Path = tmp_path / "physical_cable.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.typcabs[0].rpha is None and restored.typcabs[0].crho[:2] == [None, None]
    assert restored.typcabs[0].materialCond == cable.materialCond
    assert restored.typcabs[0].materialIns == cable.materialIns and restored.typcabs[0].pfd_desc == cable.pfd_desc
    assert (restored.typcabs[0].loc_name, restored.typcabs[0].typCon) == (" cable ", " copper ")
    assert (restored.typcabs[0].iopt_treated, restored.typcabs[0].tmax) == (1, 90.5)
    assert restored.typcabs[0].source_arrays() == cable.source_arrays()
    logger: Logger = Logger()
    assert not build_typcab_catalogue(restored, MultiCircuit(), logger)


def test_pfd_cable_core_properties(tmp_path: Path) -> None:
    """Match native tutorial core resistance while rejecting unverified input modes.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    copper: tuple[float, float] | None = pfd_cable_core_properties(1.0, "cmp", 1, 0, 8.253381729125977, 0.0, 100.0)
    aluminium: tuple[float, float] | None = pfd_cable_core_properties(2.0, "cmp", 1, 0, 8.253381729125977, 0.0, 100.0)
    assert copper is not None and math.isclose(copper[1], 0.322261, rel_tol=2e-6, abs_tol=1e-6)
    assert aluminium is not None and math.isclose(aluminium[1], 0.528299, rel_tol=2e-6, abs_tol=1e-6)
    assert pfd_cable_core_properties(3.0, "cmp", 1, 0, 8.0, 0.0, 100.0) is None
    assert pfd_cable_core_properties(1.0, "seg", 1, 0, 8.0, 0.0, 100.0) is None
    assert pfd_cable_core_properties(1.0, "cmp", 1, 1, 8.0, 0.0, 100.0) is None
    assert pfd_cable_core_properties(1.0, "cmp", 1, 0, 8.0, 1.0, 100.0) is None
    assert pfd_cable_core_properties(1.0, "cmp", 1, 0, 0.0, 0.0, 100.0) is None
    circuit: DgsCircuit = DgsCircuit()
    cable: dgs_dev.TypCab = dgs_dev.TypCab()
    cable.ID = "1"
    cable.rpha = copper[1]
    cable.crho_SIZEROW = 1
    cable.crho_0 = copper[0]
    circuit.typcabs.append(cable)
    path: Path = tmp_path / "cable_core.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.typcabs[0].rpha == copper[1]
    assert restored.typcabs[0].crho == [copper[0], None, None]


def test_pfd_cable_sheath_and_diameter() -> None:
    """Match the native simple-layer cases and reject unverified configurations.

    :return: None.
    """
    assert pfd_cable_sheath_resistivity(5.0, 2.8399999141693115, "cmp", 1, 0) == 2.8399999141693115
    assert pfd_cable_sheath_resistivity(6.0, 1.7240999937057495, "cmp", 1, 0) == 1.7240999937057495
    assert pfd_cable_sheath_resistivity(5.0, 1.0, "cmp", 1, 0) is None
    assert pfd_cable_sheath_resistivity(6.0, 1.7241, "cmp", 1, 1) is None
    fields: dict[str, Any] = dict(typCon="cmp", iopt_treated=1, has_ins2=1, has_ins3=1, has_arm=0,
                                  has_scco=0, has_scio=0, iopt_filler=0, iopt_belted=0, iopt_screen=0,
                                  frmOilDct=0, frmShtCorrug=0, frmScreenTyp=0, frmintercl=0,
                                  numaw=0, numat=0, numew=0, iShtScreen=0,
                                  has_sht=1, diaCon=8.253381729125977, diaTube=0.0, thSht=0.7620000243186951)
    diameter: float | None = pfd_cable_outer_diameter(fields, [6.287309169769287, 2.2860000133514404, 1.0])
    assert diameter is not None and math.isclose(diameter, 26.924, abs_tol=1e-5)
    fields["has_sht"] = 0
    diameter = pfd_cable_outer_diameter(fields, [6.414309024810791, 2.246999979019165, 1.0])
    assert diameter is not None and math.isclose(diameter, 21.082, abs_tol=1e-5)
    fields["has_arm"] = 1
    assert pfd_cable_outer_diameter(fields, [6.4143, 2.247, 1.0]) is None


def test_project_folder_layout_and_round_trip(tmp_path: Path) -> None:
    """Validate the folder description, hierarchy and malformed source data.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    fields: list[Field] = [Field("desc", 302, 0, 0), Field("dataExtBlob", 303, 0, 8),
                           Field("root_id", 400, 0, 40), Field("fold_id", 400, 0, 48),
                           Field("charact", 500, 0, 56), Field("contents", 500, 0, 64)]
    schema: Schema = Schema("IntPrjfolder", fields)
    description: bytes = "  first; línea\nsecond  ".encode("utf-8")
    data: bytes = struct.pack("<I", len(description)) + description + struct.pack("<IQ", 0, 7)
    values: dict[str, str] | None = read_project_folder(data, 0, len(data), schema, {7})
    assert values == {"desc": description.decode("utf-8"), "root_id": "7"}
    assert read_project_folder(data[:-1], 0, len(data) - 1, schema, {7}) is None
    assert read_project_folder(data, 0, len(data), schema, set()) is None
    circuit: DgsCircuit = DgsCircuit()
    folder: dgs_dev.IntPrjfolder = dgs_dev.IntPrjfolder()
    folder.ID = "1"
    folder.loc_name = "Study Cases"
    folder.fold_id = "2"
    folder.iopt_typ = "study"
    folder.desc = description.decode("utf-8")
    circuit.intprjfolders.append(folder)
    path: Path = tmp_path / "project_folder.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert len(restored.intprjfolders) == 1
    assert restored.intprjfolders[0].desc == folder.desc
    assert restored.intprjfolders[0].fold_id == "2" and restored.intprjfolders[0].iopt_typ == "study"


def test_ground_switch_dgs_round_trip(tmp_path: Path) -> None:
    """Preserve grounding switch state and references in DGS.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    switch: dgs_dev.ElmGndswt = dgs_dev.ElmGndswt()
    switch.ID = "1"
    switch.loc_name = "Earth switch"
    switch.fold_id = "2"
    switch.on_off = 1
    switch.outserv = 0
    switch.bus1 = "3"
    switch.typ_id = "4"
    circuit.elmgndswts.append(switch)
    destination: Path = tmp_path / "ground_switch.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert len(restored.elmgndswts) == 1
    assert restored.elmgndswts[0].on_off == 1
    assert restored.elmgndswts[0].bus1 == "3" and restored.elmgndswts[0].typ_id == "4"


def test_ground_switch_reference_tail() -> None:
    """Decode the grounding switch's ordered references and reject unknown IDs.

    :return: None.
    """
    fields: list[Field] = [Field("desc", 302, 0, 0), Field("dataExtBlob", 303, 0, 8),
                           Field("root_id", 400, 0, 16), Field("fold_id", 400, 0, 24),
                           Field("typ_id", 400, 0, 32), Field("bus1", 400, 0, 40),
                           Field("doc_id", 400, 0, 48), Field("pOwner", 400, 0, 56),
                           Field("pOperator", 400, 0, 64), Field("charact", 500, 0, 72)]
    schema: Schema = Schema("ElmGndswt", fields)
    data: bytes = struct.pack("<IIQQQQQQ", 0, 0, 9, 2, 3, 0, 0, 0)
    references: dict[str, str] | None = read_pfd_reference_tail(data, 0, len(data), schema, {2, 3})
    assert references == {"root_id": "9", "typ_id": "2", "bus1": "3"}
    assert read_pfd_reference_tail(data, 0, len(data), schema, {2}) is None
    assert read_pfd_reference_tail(data[:-1], 0, len(data) - 1, schema, {2, 3}) is None


def test_qp_curve_dgs_round_trip(tmp_path: Path) -> None:
    """Preserve both Q(P) unit systems, metadata and opaque-source warnings.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    curve: dgs_dev.IntQpcurve = dgs_dev.IntQpcurve()
    curve.ID = "1"
    curve.inputmod = 1
    curve.mtype = 2
    curve.iOrient = 1
    curve.smoothfac = 0.5
    curve.aP = 1.0
    curve.bP = 2.0
    curve.cP = 3.0
    curve.P = [0.0, 20.0]
    curve.Q = [-3.0, 5.0]
    curve.Ppu = [0.0, 1.0]
    curve.Qpu = [None, 0.25]
    curve.pfd_desc = "curve; note\nsecond line"
    curve.cimRdfId = "cim-id"
    curve.pfd_root_id = "3"
    curve.raw_pfd_payload = b"unsupported layout"
    circuit.intqpcurves.append(curve)
    second: dgs_dev.IntQpcurve = dgs_dev.IntQpcurve()
    second.ID = "2"
    second.P = [9.0]
    circuit.intqpcurves.append(second)
    destination: Path = tmp_path / "qp_curve.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.intqpcurves[0].P == curve.P and restored.intqpcurves[0].Q == curve.Q
    assert restored.intqpcurves[0].Ppu == curve.Ppu and restored.intqpcurves[0].Qpu == curve.Qpu
    assert restored.intqpcurves[0].pfd_desc == curve.pfd_desc and restored.intqpcurves[0].cimRdfId == "cim-id"
    assert restored.intqpcurves[0].pfd_root_id == "3" and restored.intqpcurves[1].P == [9.0]
    assert restored.intqpcurves[0].inputmod == 1 and restored.intqpcurves[0].mtype == 2
    assert restored.intqpcurves[0].iOrient == 1 and restored.intqpcurves[0].smoothfac == 0.5
    assert (restored.intqpcurves[0].aP, restored.intqpcurves[0].bP, restored.intqpcurves[0].cP) == (1.0, 2.0, 3.0)
    assert "Opaque PFD capability or matrix data" in str(circuit.logger)


def test_qp_curve_pfd_bounds() -> None:
    """Decode Q(P) vectors and reject truncated or oversized payloads.

    :return: None.
    """
    fields: list[Field] = [Field(name, 300, 0, 0) for name in ("P", "Q", "Ppu", "Qpu")]
    fields.extend((Field("desc", 302, 0, 0), Field("cimRdfId", 302, 0, 0), Field("dataExtBlob", 303, 0, 0),
                   Field("root_id", 400, 0, 0), Field("fold_id", 400, 0, 0), Field("charact", 500, 0, 0)))
    schema: Schema = Schema("IntQpcurve", fields)
    payload: bytes = struct.pack("<IdIdIIIIIQ", 1, 2.0, 1, -3.0, 0, 0, 0, 0, 0, 7)
    decoded: dict[str, object] | None = read_electrical_matrix_data(payload, 0, len(payload), schema)
    assert decoded is not None and decoded["P"] == [2.0] and decoded["Q"] == [-3.0]
    assert decoded["root_id"] == "7"
    assert read_electrical_matrix_data(payload, 0, len(payload) - 1, schema) is None
    assert read_electrical_matrix_data(struct.pack("<I", 0xffffffff) + payload[4:], 0, len(payload), schema) is None


def test_terminal_zone_references_dgs_round_trip(tmp_path: Path) -> None:
    """Preserve explicit and inherited terminal-zone references in DGS.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    station: dgs_dev.ElmSubstat = dgs_dev.ElmSubstat()
    station.ID = "1"
    station.pZone = "2"
    station.pArea = "3"
    station.cpZone = "2"
    station.cpArea = "3"
    circuit.elmsubstats.append(station)
    terminal: dgs_dev.ElmTerm = dgs_dev.ElmTerm()
    terminal.ID = "4"
    terminal.pZone = "5"
    terminal.pArea = "6"
    terminal.pRating = "7"
    terminal.cpZone = "5"
    terminal.cpArea = "6"
    terminal.cpSubstat = "1"
    terminal.nphase = 3
    terminal.nneutral = 1
    terminal.unknom = 10.0
    circuit.elmterms.append(terminal)
    destination: Path = tmp_path / "terminal_zones.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.elmsubstats[0].pZone == "2" and restored.elmsubstats[0].pArea == "3"
    assert restored.elmterms[0].pZone == "5" and restored.elmterms[0].pArea == "6"
    assert restored.elmterms[0].pRating == "7" and restored.elmterms[0].cpZone == "5"
    assert restored.elmterms[0].cpArea == "6" and restored.elmterms[0].cpSubstat == "1"
    assert restored.elmterms[0].nphase == 3 and restored.elmterms[0].nneutral == 1
    assert restored.elmterms[0].unknom == 10.0


def test_pfd_line_to_ground_voltage() -> None:
    """Derive voltage only for a positive, explicit three-phase AC rating.

    :return: None.
    """
    assert math.isclose(pfd_line_to_ground_voltage(0, 3, 400.0), 400.0 / math.sqrt(3.0))
    assert pfd_line_to_ground_voltage(1, 3, 400.0) is None
    assert pfd_line_to_ground_voltage(0, 1, 400.0) is None
    assert pfd_line_to_ground_voltage(0, 3, None) is None
    assert pfd_line_to_ground_voltage(0, 3, 0.0) is None
    assert pfd_line_to_ground_voltage(0, 3, float("nan")) is None


def test_pfd_shunt_connection() -> None:
    """Recognize validated three-phase star windings and reject other cases.

    :return: None.
    """
    assert pfd_shunt_connection(0, 3, "Y") == dgs_dev.DgsShuntConnection.ThreePhaseStar
    assert pfd_shunt_connection(0, 3, "YN") == dgs_dev.DgsShuntConnection.ThreePhaseNeutralStar
    assert pfd_shunt_connection(0, 3, "D") == dgs_dev.DgsShuntConnection.ThreePhaseDelta
    assert pfd_shunt_connection(1, 3, "Y") is None
    assert pfd_shunt_connection(0, 1, "Y") is None
    assert pfd_shunt_neutral(0, 0) == dgs_dev.DgsShuntNeutral.Grounded
    assert pfd_shunt_neutral(1, 0) == dgs_dev.DgsShuntNeutral.Grounded
    assert pfd_shunt_neutral(2, 0) == dgs_dev.DgsShuntNeutral.Neutral
    assert pfd_shunt_neutral(2, 1) is None
    native_delta: DgsCircuit = DgsCircuit()
    delta_file: Path = Path(__file__).parents[2] / "src/tests/data/grids/DGS/ThreePhaseShuntDelta.dgs"
    native_delta.parse_dgs(str(delta_file))
    assert native_delta.elmshnts[0].ctech == int(dgs_dev.DgsShuntConnection.ThreePhaseDelta)
    reference_dir: Path = (Path(__file__).parents[2] /
                           "src/tests/data/grids/DGS/native_elmshnt_pf2024_20261113/matrix")
    for filename in ("shnt_061_type0.dgs", "shnt_064_type0.dgs"):
        native: DgsCircuit = DgsCircuit()
        native.parse_dgs(str(reference_dir / filename))
        native_shunt: dgs_dev.ElmShnt = native.elmshnts[0]
        neutral: dgs_dev.DgsShuntNeutral | None = pfd_shunt_neutral(native_shunt.ignd, native_shunt.iintgnd)
        assert neutral is not None and int(neutral) == native_shunt.cgnd


def test_shunt_source_fields_dgs_round_trip(tmp_path: Path) -> None:
    """Retain shunt source connection settings and equipment references.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    shunt: dgs_dev.ElmShnt = dgs_dev.ElmShnt()
    shunt.ID = "1"
    shunt.ctech = int(dgs_dev.DgsShuntConnection.ThreePhaseNeutralStar)
    shunt.capsa = "YN"
    shunt.systp = 0
    shunt.nshph = 3
    shunt.ilcph = 1
    shunt.ignd = 2
    shunt.iintgnd = 0
    shunt.cgnd = int(dgs_dev.DgsShuntNeutral.Neutral)
    shunt.bus1 = "2"
    shunt.bus1n = "3"
    shunt.p_cub = "4"
    shunt.p_rem = "5"
    shunt.pOwner = "6"
    circuit.elmshnts.append(shunt)
    destination: Path = tmp_path / "shunt_source.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    result: dgs_dev.ElmShnt = restored.elmshnts[0]
    assert result.capsa == "YN" and result.nshph == 3 and result.systp == 0
    assert result.ilcph == 1 and result.ignd == 2 and result.iintgnd == 0 and result.cgnd == 1
    assert result.bus1 == "2" and result.bus1n == "3" and result.p_cub == "4"
    assert result.p_rem == "5" and result.pOwner == "6"


def test_network_equipment_source_fields_round_trip(tmp_path: Path) -> None:
    """Preserve stored scalar metadata across equipment classes.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    line: dgs_dev.ElmLne = dgs_dev.ElmLne()
    transformer: dgs_dev.ElmTr2 = dgs_dev.ElmTr2()
    machine: dgs_dev.ElmSym = dgs_dev.ElmSym()
    load: dgs_dev.ElmLod = dgs_dev.ElmLod()
    terminal: dgs_dev.ElmTerm = dgs_dev.ElmTerm()
    motor: dgs_dev.ElmAsm = dgs_dev.ElmAsm()
    external: dgs_dev.ElmXnet = dgs_dev.ElmXnet()
    transformer3: dgs_dev.ElmTr3 = dgs_dev.ElmTr3()
    transformer_type: dgs_dev.TypTr2 = dgs_dev.TypTr2()
    line_type: dgs_dev.TypLne = dgs_dev.TypLne()
    machine_type: dgs_dev.TypSym = dgs_dev.TypSym()
    transformer3_type: dgs_dev.TypTr3 = dgs_dev.TypTr3()
    shunt: dgs_dev.ElmShnt = dgs_dev.ElmShnt()
    controller: dgs_dev.ElmStactrl = dgs_dev.ElmStactrl()
    load_flow: dgs_dev.ComLdf = dgs_dev.ComLdf()
    coupler: dgs_dev.ElmCoup = dgs_dev.ElmCoup()
    diagram: dgs_dev.IntGrf = dgs_dev.IntGrf()
    connector: dgs_dev.IntGrfcon = dgs_dev.IntGrfcon()
    cubicle: dgs_dev.StaCubic = dgs_dev.StaCubic()
    switch: dgs_dev.StaSwitch = dgs_dev.StaSwitch()
    division: dgs_dev.BlkDiv = dgs_dev.BlkDiv()
    multiply: dgs_dev.BlkMul = dgs_dev.BlkMul()
    graph_switch: dgs_dev.BlkSwt = dgs_dev.BlkSwt()
    frequency_relay: dgs_dev.RelFrq = dgs_dev.RelFrq()
    logic_relay: dgs_dev.RelLogic = dgs_dev.RelLogic()
    logic_type: dgs_dev.TypLogic = dgs_dev.TypLogic()
    substation: dgs_dev.ElmSubstat = dgs_dev.ElmSubstat()
    protection: dgs_dev.ElmRelay = dgs_dev.ElmRelay()
    converter: dgs_dev.ElmVsc = dgs_dev.ElmVsc()
    transformer4: dgs_dev.ElmTr4 = dgs_dev.ElmTr4()
    network: dgs_dev.ElmNet = dgs_dev.ElmNet()
    diagram_network: dgs_dev.IntGrfnet = dgs_dev.IntGrfnet()
    line_section: dgs_dev.ElmLnesec = dgs_dev.ElmLnesec()
    tower: dgs_dev.ElmTow = dgs_dev.ElmTow()
    voltage_measurement: dgs_dev.StaVmea = dgs_dev.StaVmea()
    motor_type: dgs_dev.TypAsmo = dgs_dev.TypAsmo()
    capability: dgs_dev.IntQlim = dgs_dev.IntQlim()
    boundary: dgs_dev.ElmBoundary = dgs_dev.ElmBoundary()
    neutral: dgs_dev.ElmNec = dgs_dev.ElmNec()
    matrix: dgs_dev.IntMat = dgs_dev.IntMat()
    go_to: dgs_dev.BlkGoto = dgs_dev.BlkGoto()
    switch_type: dgs_dev.TypSwitch = dgs_dev.TypSwitch()
    current_type: dgs_dev.TypCt = dgs_dev.TypCt()
    geometry_type: dgs_dev.TypGeo = dgs_dev.TypGeo()
    voltage_type: dgs_dev.TypVt = dgs_dev.TypVt()
    tower_type: dgs_dev.TypTow = dgs_dev.TypTow()
    block_definition: dgs_dev.BlkDef = dgs_dev.BlkDef()
    voltage_transformer: dgs_dev.StaVt = dgs_dev.StaVt()
    slot: dgs_dev.BlkSlot = dgs_dev.BlkSlot()
    empty_slot: dgs_dev.BlkSlot = dgs_dev.BlkSlot()
    folder: dgs_dev.IntFolder = dgs_dev.IntFolder()
    for index, element in enumerate((line, transformer, machine, load, terminal, motor, external,
                                     transformer3, transformer_type, line_type, machine_type, transformer3_type,
                                     shunt, controller, load_flow, coupler, diagram, connector, cubicle, switch,
                                     division, multiply, frequency_relay, logic_relay, logic_type,
                                     substation, protection, converter, transformer4, network, diagram_network,
                                     line_section, tower, voltage_measurement, motor_type, capability, boundary, neutral,
                                     matrix, go_to, switch_type, current_type, geometry_type, voltage_type, tower_type), 1):
        element.ID = str(index)
        element.gnrl_modby = " source; author "
        element.iSchemeStatus = index
    machine.lambda_ = 0.125
    motor.lambda_ = 0.25
    line.bus1, line.pOwner = "201", "202"
    line.root_id, coupler.root_id = "215", "216"
    transformer.bushv, transformer.buslv = "203", "204"
    load.bus1, terminal.doc_id = "205", "206"
    shunt.fcharC, substation.pMeteo = "207", "208"
    coupler.bus1, diagram_network.pColScheme = "209", "210"
    transformer_type.fcharl1, machine_type.doc_id = "211", "212"
    block_definition.ID, block_definition.configScript = "150", "213"
    voltage_transformer.ID, voltage_transformer.pbusbar = "151", "214"
    load_flow.p_event, line_section.pOwner, neutral.doc_id = "217", "218", "219"
    converter.busac, transformer4.tapctrl, motor_type.fcharlss = "220", "221", "222"
    voltage_type.doc_id, switch_type.doc_id = "223", "224"
    transformer_type.itapzdep, transformer_type.uktmn = 1, 7.5
    division.fold_id, multiply.fold_id, graph_switch.fold_id = "30", "31", "32"
    graph_switch.ID = "133"
    graph_switch.gnrl_modby, graph_switch.iSchemeStatus = " switch author ", 2
    slot.ID, slot.filtnam = "134", "*"
    empty_slot.ID, empty_slot.filtnam = "135", ""
    folder.ID, folder.filter = "136", "*"
    circuit.elmlnes.append(line)
    circuit.elmtr2s.append(transformer)
    circuit.elmsyms.append(machine)
    circuit.elmlods.append(load)
    circuit.elmterms.append(terminal)
    circuit.elmasms.append(motor)
    circuit.elmxnets.append(external)
    circuit.elmtr3s.append(transformer3)
    circuit.typtr2s.append(transformer_type)
    circuit.typlnes.append(line_type)
    circuit.typsyms.append(machine_type)
    circuit.typtr3s.append(transformer3_type)
    circuit.elmshnts.append(shunt)
    circuit.elmstactrls.append(controller)
    circuit.comldfs.append(load_flow)
    circuit.elmcoups.append(coupler)
    circuit.intgrfs.append(diagram)
    circuit.intgrfcons.append(connector)
    circuit.stacubics.append(cubicle)
    circuit.staswitchs.append(switch)
    circuit.blkdivs.append(division)
    circuit.blkmuls.append(multiply)
    circuit.blkswts.append(graph_switch)
    circuit.relfrqs.append(frequency_relay)
    circuit.rellogics.append(logic_relay)
    circuit.typlogics.append(logic_type)
    circuit.elmsubstats.append(substation)
    circuit.elmrelays.append(protection)
    circuit.elmvscs.append(converter)
    circuit.elmtr4s.append(transformer4)
    circuit.elmnets.append(network)
    circuit.intgrfnets.append(diagram_network)
    circuit.elmlnesecs.append(line_section)
    circuit.elmtows.append(tower)
    circuit.stavmeas.append(voltage_measurement)
    circuit.typasmos.append(motor_type)
    circuit.intqlims.append(capability)
    circuit.elmboundaries.append(boundary)
    circuit.elmnecs.append(neutral)
    circuit.intmats.append(matrix)
    circuit.blkgotos.append(go_to)
    circuit.typswitches.append(switch_type)
    circuit.typcts.append(current_type)
    circuit.typgeos.append(geometry_type)
    circuit.typvts.append(voltage_type)
    circuit.typtows.append(tower_type)
    circuit.blkdefs.append(block_definition)
    circuit.stavts.append(voltage_transformer)
    circuit.blkslots.append(slot)
    circuit.blkslots.append(empty_slot)
    circuit.intfolders.append(folder)
    destination: Path = tmp_path / "equipment_source_fields.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    for original, parsed in zip((line, transformer, machine, load, terminal, motor, external, transformer3,
                                 transformer_type, line_type, machine_type, transformer3_type, shunt,
                                 controller, load_flow, coupler, diagram, connector, cubicle, switch, division, multiply,
                                 frequency_relay, logic_relay, logic_type, substation, protection, converter,
                                 transformer4, network, diagram_network, line_section, tower, voltage_measurement,
                                 motor_type, capability, boundary, neutral, matrix, go_to, switch_type, current_type,
                                 geometry_type, voltage_type, tower_type),
                                (restored.elmlnes[0], restored.elmtr2s[0], restored.elmsyms[0],
                                 restored.elmlods[0], restored.elmterms[0], restored.elmasms[0],
                                 restored.elmxnets[0], restored.elmtr3s[0], restored.typtr2s[0],
                                 restored.typlnes[0], restored.typsyms[0], restored.typtr3s[0],
                                 restored.elmshnts[0], restored.elmstactrls[0], restored.comldfs[0],
                                 restored.elmcoups[0], restored.intgrfs[0], restored.intgrfcons[0],
                                 restored.stacubics[0], restored.staswitchs[0], restored.blkdivs[0], restored.blkmuls[0],
                                 restored.relfrqs[0], restored.rellogics[0], restored.typlogics[0],
                                 restored.elmsubstats[0], restored.elmrelays[0], restored.elmvscs[0],
                                 restored.elmtr4s[0], restored.elmnets[0], restored.intgrfnets[0],
                                 restored.elmlnesecs[0], restored.elmtows[0], restored.stavmeas[0],
                                 restored.typasmos[0], restored.intqlims[0], restored.elmboundaries[0],
                                 restored.elmnecs[0], restored.intmats[0], restored.blkgotos[0],
                                 restored.typswitches[0], restored.typcts[0], restored.typgeos[0], restored.typvts[0],
                                 restored.typtows[0])):
        assert parsed.ID == original.ID
        assert parsed.gnrl_modby == original.gnrl_modby, original.element_type
        assert parsed.iSchemeStatus == original.iSchemeStatus
    assert restored.elmsyms[0].lambda_ == 0.125
    assert (restored.elmlnes[0].bus1, restored.elmlnes[0].pOwner) == ("201", "202")
    assert (restored.elmlnes[0].root_id, restored.elmcoups[0].root_id) == ("215", "216")
    assert (restored.elmtr2s[0].bushv, restored.elmtr2s[0].buslv) == ("203", "204")
    assert (restored.elmlods[0].bus1, restored.elmterms[0].doc_id) == ("205", "206")
    assert (restored.elmshnts[0].fcharC, restored.elmsubstats[0].pMeteo) == ("207", "208")
    assert (restored.elmcoups[0].bus1, restored.intgrfnets[0].pColScheme) == ("209", "210")
    assert (restored.typtr2s[0].fcharl1, restored.typsyms[0].doc_id) == ("211", "212")
    assert (restored.blkdefs[0].configScript, restored.stavts[0].pbusbar) == ("213", "214")
    assert (restored.comldfs[0].p_event, restored.elmlnesecs[0].pOwner, restored.elmnecs[0].doc_id) == ("217", "218", "219")
    assert (restored.elmvscs[0].busac, restored.elmtr4s[0].tapctrl, restored.typasmos[0].fcharlss) == ("220", "221", "222")
    assert (restored.typvts[0].doc_id, restored.typswitches[0].doc_id) == ("223", "224")
    assert restored.elmasms[0].lambda_ == 0.25
    assert (restored.typtr2s[0].itapzdep, restored.typtr2s[0].uktmn) == (1, 7.5)
    assert (restored.blkdivs[0].fold_id, restored.blkmuls[0].fold_id, restored.blkswts[0].fold_id) == ("30", "31", "32")
    assert (restored.blkswts[0].gnrl_modby, restored.blkswts[0].iSchemeStatus) == (" switch author ", 2)
    assert restored.blkslots[0].filtnam == "*"
    assert restored.blkslots[1].filtnam == ""
    assert restored.intfolders[0].filter == "*"


def test_static_generator_limits_dgs_round_trip(tmp_path: Path) -> None:
    """Retain source reactive limits and characteristic references in DGS.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    generator: dgs_dev.ElmGenstat = dgs_dev.ElmGenstat()
    generator.ID = "1"
    generator.q_min = -0.3
    generator.q_max = 0.4
    generator.pQlimType = "2"
    generator.pQPcurve = "3"
    generator.pQVcurve = "4"
    generator.pStorage = "5"
    generator.iv_mode = 2
    generator.ip_mode = 1
    generator.phiini = 0.2
    generator.aCategory = "wgen"
    generator.aSubCategory = "test"
    generator.nphase = 3
    generator.sernum, generator.iCoincFrom = " serial; 1 ", 2
    generator.lambda_, generator.costCurtailment = 0.125, 4.5
    generator.bus1n, generator.pPowerCrv, generator.pOperator = "7", "8", "9"
    generator.root_id = "13"
    circuit.elmgenstats.append(generator)
    synchronous: dgs_dev.ElmSym = dgs_dev.ElmSym()
    synchronous.ID = "6"
    synchronous.mode_inp = "DEF"
    synchronous.iv_mode = 1
    synchronous.ip_mode = 2
    synchronous.mode_pgi = 3
    synchronous.phiini = 0.3
    synchronous.aCategory = "hydr"
    synchronous.aSubCategory = "test"
    synchronous.bus1, synchronous.pQPcurve, synchronous.pOwner = "10", "11", "12"
    synchronous.root_id = "14"
    circuit.elmsyms.append(synchronous)
    destination: Path = tmp_path / "static_generator.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.elmgenstats[0].q_min == -0.3 and restored.elmgenstats[0].q_max == 0.4
    assert restored.elmgenstats[0].pQlimType == "2" and restored.elmgenstats[0].pQPcurve == "3"
    assert restored.elmgenstats[0].pQVcurve == "4" and restored.elmgenstats[0].pStorage == "5"
    assert restored.elmgenstats[0].iv_mode == 2 and restored.elmgenstats[0].ip_mode == 1
    assert restored.elmgenstats[0].phiini == 0.2 and restored.elmgenstats[0].aCategory == "wgen"
    assert restored.elmgenstats[0].aSubCategory == "test" and restored.elmgenstats[0].nphase == 3
    assert restored.elmgenstats[0].sernum == " serial; 1 " and restored.elmgenstats[0].iCoincFrom == 2
    assert restored.elmgenstats[0].lambda_ == 0.125 and restored.elmgenstats[0].costCurtailment == 4.5
    assert (restored.elmgenstats[0].bus1n, restored.elmgenstats[0].pPowerCrv,
            restored.elmgenstats[0].pOperator) == ("7", "8", "9")
    assert restored.elmgenstats[0].root_id == "13"
    assert restored.elmsyms[0].mode_inp == "DEF" and restored.elmsyms[0].iv_mode == 1
    assert restored.elmsyms[0].ip_mode == 2 and restored.elmsyms[0].mode_pgi == 3
    assert restored.elmsyms[0].phiini == 0.3 and restored.elmsyms[0].aCategory == "hydr"
    assert restored.elmsyms[0].aSubCategory == "test"
    assert (restored.elmsyms[0].bus1, restored.elmsyms[0].pQPcurve, restored.elmsyms[0].pOwner) == ("10", "11", "12")
    assert restored.elmsyms[0].root_id == "14"


def test_thermal_rating_dgs_scalar_round_trip(tmp_path: Path) -> None:
    """Round-trip rating settings, tables, metadata and equipment references.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    rating: dgs_dev.IntThrating = dgs_dev.IntThrating()
    rating.ID = "42"
    rating.loc_name = "Rating"
    rating.PreRating = 95.0
    rating.preload = [10.0, None, 30.0]
    rating.duration = [5.0, 10.0]
    rating.configTa = [20.0]
    rating.configWind = [2.0]
    rating.configSolar = [500.0]
    rating.MyMatrix = [[1.0, None], [3.0, 4.0]]
    rating.contRatMat = [[9.0]]
    rating.pfd_desc = "winter; rating\nsecond line"
    rating.typemetadata_version = "v1"
    rating.pfd_root_id = "99"
    circuit.intthratings.append(rating)
    second_rating: dgs_dev.IntThrating = dgs_dev.IntThrating()
    second_rating.ID = "45"
    second_rating.preload = [8.0]
    second_rating.MyMatrix = [[5.0, 6.0, 7.0]]
    second_rating.raw_pfd_payload = b"unsupported source layout"
    circuit.intthratings.append(second_rating)
    line: dgs_dev.ElmLne = dgs_dev.ElmLne()
    line.ID = "43"
    line.pRating = "42"
    circuit.elmlnes.append(line)
    transformer: dgs_dev.ElmTr2 = dgs_dev.ElmTr2()
    transformer.ID = "44"
    transformer.pRating = "42"
    circuit.elmtr2s.append(transformer)
    destination: Path = tmp_path / "thermal_rating.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.intthratings[0].ID == "42"
    assert restored.intthratings[0].PreRating == 95.0
    assert restored.elmlnes[0].pRating == "42" and restored.elmtr2s[0].pRating == "42"
    restored_rating: dgs_dev.IntThrating = restored.intthratings[0]
    assert restored_rating.preload == rating.preload and restored_rating.duration == rating.duration
    assert restored_rating.configTa == rating.configTa and restored_rating.configWind == rating.configWind
    assert restored_rating.configSolar == rating.configSolar
    assert restored_rating.MyMatrix == rating.MyMatrix and restored_rating.contRatMat == rating.contRatMat
    assert restored_rating.pfd_desc == rating.pfd_desc and restored_rating.typemetadata_version == "v1"
    assert restored_rating.pfd_root_id == "99"
    assert restored.intthratings[1].preload == [8.0]
    assert restored.intthratings[1].MyMatrix == [[5.0, 6.0, 7.0]]
    assert "Opaque thermal rating source data" in str(circuit.logger)
    malformed: dgs_dev.IntThrating = dgs_dev.IntThrating.parse_line("1;999999999;2.0", {
        "ID": 0, "preload:SIZEROW": 1, "preload:0": 2,
    })
    assert malformed.preload == list()
    malformed_matrix: dgs_dev.IntThrating = dgs_dev.IntThrating.parse_line("1;999999999;0", {
        "ID": 0, "MyMatrix:SIZEROW": 1, "MyMatrix:SIZECOL": 2,
    })
    assert malformed_matrix.MyMatrix == list()


def test_native_capability_and_matrix_round_trip(tmp_path: Path) -> None:
    """Preserve native capability arrays and characteristic matrix labels.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    native: DgsCircuit = DgsCircuit()
    source: Path = Path(__file__).parents[2] / "src/tests/data/grids/DGS/gb_reduced_complete_static_dynamic.dgs"
    native.parse_dgs(str(source))
    assert native.intqlims and native.intmats
    curve: dgs_dev.IntQlim = native.intqlims[0]
    matrix: dgs_dev.IntMat = native.intmats[0]
    assert curve.cap_Ppu and curve.cap_Qmnpu and curve.cap_Qmxpu
    assert matrix.matrix and matrix.pfd_column_labels == "voltage [pu]\ncurrent [pu]"
    curve.psetpoin = [0.2, 0.8]
    curve.psetpoinpu = [0.1, 0.9]
    curve.pfd_desc = "capability; note\nsecond line"
    curve.pfd_root_id = "123"
    matrix.pfd_row_labels = "first\nsecond\nthird"
    matrix.pfd_root_id = "456"
    selected: DgsCircuit = DgsCircuit()
    selected.intqlims.append(curve)
    selected.intmats.append(matrix)
    manual: dgs_dev.IntQlim = dgs_dev.IntQlim()
    manual.ID = "manual"
    manual.inputmod = 1
    manual.active_power = [0.0, 1.0]
    manual.reactive_power_min = [-0.5, -0.1]
    manual.reactive_power_max = [0.5, 0.1]
    manual.raw_pfd_payload = b"unsupported source layout"
    selected.intqlims.append(manual)
    destination: Path = tmp_path / "capabilities.dgs"
    selected.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    restored_curve: dgs_dev.IntQlim = restored.intqlims[0]
    assert restored_curve.cap_P == curve.cap_P and restored_curve.cap_Ppu == curve.cap_Ppu
    assert restored_curve.cap_Qmnpu == curve.cap_Qmnpu and restored_curve.cap_Qmxpu == curve.cap_Qmxpu
    assert restored_curve.volevel == curve.volevel and restored_curve.volevelpu == curve.volevelpu
    assert restored_curve.MatrixQmax == curve.MatrixQmax and restored_curve.MatQmaxpu == curve.MatQmaxpu
    assert restored_curve.MatrixQmin == curve.MatrixQmin and restored_curve.MatQminpu == curve.MatQminpu
    assert restored_curve.psetpoin == curve.psetpoin and restored_curve.psetpoinpu == curve.psetpoinpu
    assert restored_curve.pfd_desc == curve.pfd_desc and restored_curve.pfd_root_id == "123"
    assert restored.intmats[0].matrix == matrix.matrix
    assert restored.intmats[0].pfd_column_labels == matrix.pfd_column_labels
    assert restored.intmats[0].pfd_row_labels == matrix.pfd_row_labels and restored.intmats[0].pfd_root_id == "456"
    assert restored.intqlims[1].active_power == manual.active_power
    assert restored.intqlims[1].reactive_power_min == manual.reactive_power_min
    assert "Opaque PFD capability or matrix data" in str(selected.logger)


def test_photovoltaic_variable_fields() -> None:
    """Decode photovoltaic vectors, text and references only for a valid source layout.

    :return: None.
    """
    fields: list[Field] = [Field(name, kind, width, 0) for name, kind, width in dgs_dev.ElmPvsys.pfd_field_layout if kind >= 300]
    schema: Schema = Schema("ElmPvsys", fields)
    payload: bytearray = bytearray()
    blob_offset: int = 0
    for field in fields:
        if field.kind == 300:
            if field.name == "cpower":
                payload.extend(struct.pack("<I2d", 2, 1.0, 2.0))
            else:
                payload.extend(bytes(4))
        elif field.kind == 302:
            value: bytes = b" text;\n" if field.name == "desc" else bytes()
            payload.extend(struct.pack("<I", len(value)))
            payload.extend(value)
        elif field.kind == 303:
            blob_offset = len(payload)
            payload.extend(bytes(4))
        elif field.kind == 400 and field.name != "fold_id":
            payload.extend(struct.pack("<Q", 9 if field.name == "pStorage" else 0))
        else:
            pass
    decoded: dict[str, Any] | None = read_electrical_matrix_data(bytes(payload), 0, len(payload), schema)
    assert decoded is not None and decoded["cpower"] == [1.0, 2.0] and decoded["desc"] == " text;\n"
    assert decoded["pStorage"] == "9" and read_electrical_matrix_data(bytes(payload[:-1]), 0, len(payload) - 1, schema) is None
    opaque: bytes = bytes(payload[:blob_offset]) + struct.pack("<I", 1) + b"x" + bytes(payload[blob_offset + 4:])
    assert read_electrical_matrix_data(opaque, 0, len(opaque), schema) is None
    invalid: bytes = bytes(payload[:4]) + struct.pack("<d", math.nan) + bytes(payload[12:])
    assert read_electrical_matrix_data(invalid, 0, len(invalid), schema) is None


def test_photovoltaic_dgs_scalar_round_trip(tmp_path: Path) -> None:
    """Write photovoltaic settings while warning about retained source data.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    pv: dgs_dev.ElmPvsys = dgs_dev.ElmPvsys()
    pv.ID = "42"
    pv.loc_name = "PV"
    pv.sgn = 100.0
    pv.pini = 80.0
    pv.bus1 = "43"
    pv.root_id, pv.pStorage, pv.pQPcurve, pv.pQVcurve, pv.pOwner = "44", "45", "46", "47", "48"
    pv.efficiencyCurveGen, pv.pOpCostCurve = "49", "50"
    pv.nphase, pv.availFactor, pv.sernum, pv.chr_name = 3, 75.0, " serial; \n", ""
    pv.cpower, pv.ccost, pv.vecDiscreteCtrlPvals = [1.0, None], [2.0], [3.0, 4.0]
    pv.desc, pv.sOpComment = " description;\n", " comment;\n"
    pv.raw_pfd_payload = b"source"
    circuit.elmpvsyss.append(pv)
    destination: Path = tmp_path / "photovoltaic.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.elmpvsyss[0].sgn == 100.0 and restored.elmpvsyss[0].pini == 80.0
    assert restored.elmpvsyss[0].bus1 == "43"
    assert restored.elmpvsyss[0].root_id == "44" and restored.elmpvsyss[0].pStorage == "45"
    assert restored.elmpvsyss[0].pQPcurve == "46" and restored.elmpvsyss[0].pQVcurve == "47"
    assert restored.elmpvsyss[0].pOwner == "48" and restored.elmpvsyss[0].efficiencyCurveGen == "49"
    assert restored.elmpvsyss[0].pOpCostCurve == "50"
    assert restored.elmpvsyss[0].nphase == 3 and restored.elmpvsyss[0].availFactor == 75.0
    assert restored.elmpvsyss[0].sernum == " serial; \n" and restored.elmpvsyss[0].chr_name == ""
    assert restored.elmpvsyss[0].appr_modby is None
    assert restored.elmpvsyss[0].cpower == [1.0, None] and restored.elmpvsyss[0].ccost == [2.0]
    assert restored.elmpvsyss[0].vecDiscreteCtrlPvals == [3.0, 4.0]
    assert restored.elmpvsyss[0].desc == " description;\n" and restored.elmpvsyss[0].sOpComment == " comment;\n"
    assert "photovoltaic PFD source fields" in str(circuit.logger)
    logger: Logger = Logger()
    dgs_to_circuit(str(destination), logger_=logger)
    assert "Photovoltaic systems are not yet converted" in str(logger)


def test_read_folder_header() -> None:
    """Read a folder header with a child count and reject a truncated name.

    :return: None.
    """
    schemas: dict[int, Schema] = {7: Schema("IntFolder", [Field("loc_name", 200, 7, 0)])}
    header: bytes = struct.pack("<IIQQ8sQII", 0, 69, 123, 0, b"\xff\xff\xff\xff\x00\x00\x00\x00", 0, 7, 8)
    records: list[dict] = read_objects(bytes(16) + header + b"folder\x00\x00", schemas)
    assert len(records) == 1
    assert records[0]["id"] == 123
    assert records[0]["attributes"]["loc_name"] == "folder"
    truncated: bytes = struct.pack("<IIQQ8sQII", 0, 69, 123, 0, b"\xff\xff\xff\xff\x00\x00\x00\x00", 0, 7, 3)
    assert not read_objects(bytes(16) + truncated + b"abc", schemas)


def test_large_record_and_native_name() -> None:
    """Extract large records and preserve non-printing names on native headers.

    :return: None.
    """
    schemas: dict[int, Schema] = {7: Schema("IntFolder", [Field("loc_name", 200, 7, 0)])}
    large_size: int = 100001
    header: bytes = struct.pack("<IIQQ8sQII", 25045, 1, 123, 0, b"\xff\xff\xff\xff\x00\x00\x00\x00", 0, 7, large_size)
    records: list[dict] = read_objects(bytes(16) + header + b"a\x1fb\x00" + bytes(large_size - 4), schemas)
    assert len(records) == 1 and records[0]["attributes"]["loc_name"] == "a\x1fb"
    assert not read_objects(bytes(16) + header + b"a\x1fb\x00" + bytes(large_size - 5), schemas)
    uncertain: bytes = struct.pack("<IIQQ8sQII", 0, 69, 123, 0, b"\xff\xff\xff\xff\x00\x00\x00\x00", 0, 7, 8)
    assert not read_objects(bytes(16) + uncertain + b"a\x1fb\x00\x00\x00\x00\x00", schemas)
    unicode_records: list[dict] = read_objects(bytes(16) + uncertain + "a\u00a0b".encode("utf-8") + bytes(4), schemas)
    assert len(unicode_records) == 1 and unicode_records[0]["attributes"]["loc_name"] == "a\u00a0b"


def test_timestamped_record_header() -> None:
    """Extract timestamped native headers without duplicating sentinel records.

    :return: None.
    """
    schemas: dict[int, Schema] = {7: Schema("IntFolder", [Field("loc_name", 200, 7, 0)])}
    header: bytes = struct.pack("<IIQQQQII", 25045, 1, 123, 100, 0x6a0dca70, 42, 7, 8)
    records: list[dict] = read_objects(bytes(16) + header + b"folder\x00\x00", schemas)
    assert len(records) == 1 and records[0]["id"] == 123 and records[0]["parent_id"] == 42
    older_header: bytes = struct.pack("<IIQQQQII", 24037, 1, 124, 100, 0x6a0dca70, 42, 7, 8)
    older_records: list[dict] = read_objects(bytes(16) + older_header + b"older\x00\x00\x00", schemas)
    assert len(older_records) == 1 and older_records[0]["id"] == 124
    sentinel: bytes = struct.pack("<IIQQQQII", 25045, 1, 123, 100, 0xffffffff, 42, 7, 8)
    assert len(read_objects(bytes(16) + sentinel + b"folder\x00\x00", schemas)) == 1
    revisions: list[dict] = read_objects(bytes(16) + header + b"old\x00\x00\x00\x00\x00"
                                         + sentinel + b"current\x00", schemas)
    assert len(revisions) == 1 and revisions[0]["attributes"]["loc_name"] == "current"
    assert not read_objects(bytes(16) + header + b"fold", schemas)


def test_pfd_text_encodings() -> None:
    """Preserve UTF-8 names and older Windows-1252 names.

    :return: None.
    """
    assert decode_pfd_text(b"Capa est\xc3\xa1ndar") == "Capa estándar"
    assert decode_pfd_text(b"Capa est\xe1ndar") == "Capa estándar"
    fields: list[Field] = [Field("loc_name", 200, 15, 0), Field("description", 302, 0, 16)]
    schemas: dict[int, Schema] = {7: Schema("IntFolder", fields)}
    name: bytes = b"Capa est\xc3\xa1ndar".ljust(16, b"\x00")
    description: bytes = b"Regi\xc3\xb3n"
    payload: bytes = name + struct.pack("<I", len(description)) + description
    header: bytes = struct.pack("<IIQQ8sQII", 0, 1, 123, 0, b"\xff\xff\xff\xff\x00\x00\x00\x00", 0, 7, len(payload))
    objects: list[dict] = read_objects(bytes(16) + header + payload, schemas)
    assert objects[0]["attributes"]["loc_name"] == "Capa estándar"
    assert objects[0]["attributes"]["description"] == "Región"


def test_pfd_to_dgs_circuit() -> None:
    """Extract known terminal data and retain cubicle parent relationships.

    :return: None.
    """
    source: Path = Path(__file__).parent / "14 Bus System.pfd"
    logger: Logger = Logger()
    logger.add_info("Existing caller entry")
    circuit: DgsCircuit = pfd_to_dgs_circuit(source, logger=logger)
    assert logger.entries[0].msg == "Existing caller entry"
    assert any(entry.msg == "PFD unmapped objects" and entry.value == "0" for entry in logger.entries)
    assert any(entry.msg == "PFD unresolved references" and entry.value == "9" for entry in logger.entries)
    assert any(entry.msg == "PFD external reference is unresolved" and entry.device == "219"
               and entry.value.endswith("Main Toolbar.SetTbarconfig") for entry in logger.entries)
    assert any(entry.msg == "PFD object reference is unresolved" and entry.device == "5693552"
               and entry.device_class == "SetVitxt" and entry.device_property == "format"
               and entry.value == "357" for entry in logger.entries)
    assert len(circuit.setcolourss) == 2 and all(item.raw_pfd_payload is None for item in circuit.setcolourss)
    assert all(len(item.tripcol) == len(item.iBBCol) == 6 and len(item.triprg) == 5 for item in circuit.setcolourss)
    assert all(item.rLLVRanges == [1.0, 0.95, 0.9] for item in circuit.setcolourss)
    assert len(circuit.setcolschemes) == 2
    assert all(item.raw_pfd_payload is None for item in circuit.setcolschemes)
    assert all(len(item.energizing) == len(item.alarm) == len(item.colouring) == 43 for item in circuit.setcolschemes)
    assert all(item.udefColouring == [None] * 13 for item in circuit.setcolschemes)
    for folders in (circuit.intcolourings, circuit.intfltcasess, circuit.intfltgroupss, circuit.intmeteostats,
                    circuit.intopts, circuit.intscaless, circuit.intstyles, circuit.intunits,
                    circuit.setfoldforms, circuit.setfoldpages, circuit.setsymbolss):
        assert len(folders) == 1 and folders[0].raw_pfd_payload is None
    assert circuit.pfd_external_references["219"].endswith("Main Toolbar.SetTbarconfig")
    assert len(circuit.elmterms) == 14
    assert len(circuit.elmlnes) == 16
    assert len(circuit.elmnets) == 3
    assert circuit.elmnets[0].loc_name == "Grid"
    assert circuit.elmnets[0].frnom == 60.0
    assert circuit.elmshnts[0].ctech == int(dgs_dev.DgsShuntConnection.ThreePhaseStar)
    assert circuit.elmshnts[0].ccap is not None
    assert "shunt connection types are unavailable" not in str(circuit.logger)
    assert len(circuit.setgrfpages) == 8
    assert all(page.iDrwFrm == 1 and not page.pDrwFrm for page in circuit.setgrfpages)
    assert "diagram page reference layout could not be validated" not in str(circuit.logger)
    assert len(circuit.intgrflayers) == 28
    assert "diagram layer layouts could not be validated" not in str(circuit.logger)
    assert circuit.intgrflayers[0].loadGenPrioColsR == [118.0, 139.0, 177.0]
    assert circuit.intgrflayers[0].loadGenPrioScalsR == [1.0, 1.0, 1.0]
    assert circuit.intgrflayers[0].filterPtr is None
    assert len(circuit.setlevelvis_settings) == 2
    assert len(circuit.setformats) == 2
    assert len(circuit.intsdels) == 4 and len(circuit.intschemes) == 1 and len(circuit.intsstages) == 1
    assert "scheme layouts could not be validated" not in str(circuit.logger)
    assert len(circuit.vistitles) == 1 and len(circuit.settitms) == 5 and len(circuit.pltaxes) == 24
    assert circuit.vistitles[0].SetTit in {settings.ID for settings in circuit.settitms}
    assert len(circuit.vistitles[0].Position) == 4
    assert math.isclose(circuit.vistitles[0].Position[0], 3.3197558, abs_tol=1e-6)
    assert "graphic title layouts could not be validated" not in str(circuit.logger)
    assert "diagram visibility layouts could not be validated" not in str(circuit.logger)
    assert len(circuit.setvitxts) == 54
    text_object: dgs_dev.SetVitxt = next(element for element in circuit.setvitxts if element.ID == "5693552")
    assert text_object.loc_name == "ResElmTermShortTermStrip"
    assert text_object.fold_id == "5693449"
    assert text_object.ifont == 2
    assert text_object.center_x == 0.875
    assert text_object.format_ref == "357"
    assert "diagram text format references are outside" in str(circuit.logger)
    assert all(item.class_name != "SetVitxt" for item in circuit.unmapped_objects)
    assert len(circuit.intforms) == 1
    assert len(circuit.intformsels) == 1
    assert "format selection layouts could not be validated" not in str(circuit.logger)
    assert circuit.intforms[0].loc_name == "ElmTr2_dcldf_sym"
    assert circuit.intforms[0].lstr == "#.# $N,@:m:P:_LOCALBUS"
    assert all(item.class_name != "IntForm" for item in circuit.unmapped_objects)
    terminal = next(element for element in circuit.elmterms if element.loc_name == "Bus_0001")
    assert terminal.uknom == 132.0
    assert any(cubicle.fold_id == terminal.ID for cubicle in circuit.stacubics)
    assert circuit.new_id() not in {element.ID for element in circuit.get_all_elements_iter()}
    assert "incomplete" in str(circuit.logger)
    assert not circuit.unmapped_objects
    assert any(item.loc_name == "14 Bus System" for item in circuit.intprjs)
    assert all(item.ID and item.class_name and item.attributes["loc_name"]
               for item in circuit.unmapped_objects)

    # Compare equipment-to-bus and line-to-type relationships with the export.
    reference: DgsCircuit = DgsCircuit()
    reference.parse_dgs(str(source.parent / "example.dgs"))
    connections: list[set[tuple[str, str]]] = list()
    line_types: list[set[tuple[str, str]]] = list()
    generator_types: list[set[tuple[str, str]]] = list()
    graphic_links: list[set[tuple[str, str]]] = list()
    for case in (circuit, reference):
        names: dict[str, str] = dict()
        for group in (case.elmterms, case.elmlnes, case.elmlods, case.elmsyms, case.elmtr2s, case.typlnes, case.typsyms):
            for element in group:
                names[element.ID] = element.loc_name
        connections.append({(names[cubicle.fold_id], names[cubicle.obj_id])
                            for cubicle in case.stacubics
                            if cubicle.fold_id in names and cubicle.obj_id in names})
        line_types.append({(line.loc_name, names[line.typ_id]) for line in case.elmlnes if line.typ_id in names})
        generator_types.append({(generator.loc_name, names[generator.typ_id])
                                for generator in case.elmsyms if generator.typ_id in names})
        graphic_links.append({(graphic.loc_name, names[graphic.pDataObj])
                              for graphic in case.intgrfs if graphic.pDataObj in names})
    assert len(connections[0]) == 58
    assert connections[0] == connections[1]
    assert len(line_types[0]) == 16
    assert line_types[0] == line_types[1]
    assert len(generator_types[0]) == 5
    assert generator_types[0] == generator_types[1]
    assert len(graphic_links[0]) == 51
    assert graphic_links[0] == graphic_links[1]

    # Compare full connector paths by their parent graphic and connector name.
    connectors: list[dict[tuple[str, str], list[tuple[float, float]]]] = list()
    for case in (circuit, reference):
        graphic_names: dict[str, str] = {graphic.ID: graphic.loc_name for graphic in case.intgrfs}
        paths: dict[tuple[str, str], list[tuple[float, float]]] = dict()
        for connection in case.intgrfcons:
            parent_name: str | None = graphic_names.get(connection.fold_id, None)
            if parent_name is not None:
                if connection.points:
                    paths[(parent_name, connection.loc_name)] = connection.points
                else:
                    paths[(parent_name, connection.loc_name)] = list(zip(connection.rX, connection.rY))
            else:
                pass
        connectors.append(paths)
    assert len(connectors[1]) == 62
    assert connectors[1].keys() <= connectors[0].keys()
    for key, expected in connectors[1].items():
        actual: list[tuple[float, float]] = connectors[0][key]
        assert len(actual) == len(expected)
        for point, expected_point in zip(actual, expected):
            assert math.isclose(point[0], expected_point[0], abs_tol=0.0001)
            assert math.isclose(point[1], expected_point[1], abs_tol=0.0001)


def test_pfd_static_power_flow(tmp_path: Path) -> None:
    """Compare the extracted 14-bus network with the independent IEEE case.

    :param tmp_path: Temporary directory for the intermediate DGS file.
    :return: None.
    """
    source_dir: Path = Path(__file__).parent
    circuit: DgsCircuit = pfd_to_dgs_circuit(source_dir / "14 Bus System.pfd")
    destination: Path = tmp_path / "extracted.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert len(restored.setcolourss) == len(circuit.setcolourss)
    for source_colours, restored_colours in zip(circuit.setcolourss, restored.setcolourss):
        assert source_colours.vectors() == restored_colours.vectors()
        assert source_colours.pBoundary == restored_colours.pBoundary
    assert restored.elmshnts[0].ctech == int(dgs_dev.DgsShuntConnection.ThreePhaseStar)
    assert restored.elmshnts[0].ccap == circuit.elmshnts[0].ccap
    assert len(restored.intgrflayers) == len(circuit.intgrflayers)
    assert all(source.to_dgs_line() == target.to_dgs_line()
               and source.loadGenPrioColsR == target.loadGenPrioColsR
               and source.loadGenPrioScalsR == target.loadGenPrioScalsR
               for source, target in zip(circuit.intgrflayers, restored.intgrflayers))

    # Both models use the same IEEE case, with small source-data differences.
    grid: MultiCircuit = dgs_to_circuit(str(destination))
    reference: MultiCircuit = FileOpen(str(source_dir.parents[1] / "src" / "tests" / "data" / "grids" / "case14.gridcal")).open()
    actual_flow: PowerFlowDriver = PowerFlowDriver(grid, PowerFlowOptions())
    reference_flow: PowerFlowDriver = PowerFlowDriver(reference, PowerFlowOptions())
    actual_flow.run()
    reference_flow.run()
    assert actual_flow.results.converged
    assert reference_flow.results.converged
    assert grid.fBase == 60.0
    assert len(grid.shunts) == 1
    assert math.isclose(grid.shunts[0].B, 19.0, abs_tol=1e-5)
    reference_voltages: dict[int, float] = {int(bus.name): abs(reference_flow.results.voltage[index])
                                            for index, bus in enumerate(reference.buses)}
    assert len(grid.buses) == len(reference_voltages) == 14
    for index, bus in enumerate(grid.buses):
        bus_number: int = int(bus.name.removeprefix("Bus_"))
        assert math.isclose(abs(actual_flow.results.voltage[index]), reference_voltages[bus_number], abs_tol=0.003)


def test_new_dgs_classes_round_trip(tmp_path: Path) -> None:
    """Preserve owner and neutral earthing fields through DGS serialization.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    owner: dgs_dev.ElmOwner = dgs_dev.ElmOwner()
    owner.ID = "1"
    owner.loc_name = "Owner"
    owner.icolor = 7
    circuit.elmowners.append(owner)
    neutral: dgs_dev.ElmNec = dgs_dev.ElmNec()
    neutral.ID = "2"
    neutral.loc_name = "Neutral"
    neutral.R0 = 2.5
    neutral.bus1 = "3"
    circuit.elmnecs.append(neutral)
    boundary: dgs_dev.ElmBoundary = dgs_dev.ElmBoundary()
    boundary.ID = "4"
    boundary.iNeutral = 1
    circuit.elmboundaries.append(boundary)
    relay: dgs_dev.ElmRelay = dgs_dev.ElmRelay()
    relay.ID = "5"
    relay.ctprim = 600.0
    circuit.elmrelays.append(relay)
    frequency_type: dgs_dev.TypFrq = dgs_dev.TypFrq()
    frequency_type.ID = "6"
    frequency_type.rFset = "Fset"
    frequency_type.itype = 2
    circuit.typfrqs.append(frequency_type)
    frequency: dgs_dev.RelFrq = dgs_dev.RelFrq()
    frequency.ID = "7"
    frequency.typ_id = "6"
    frequency.Fset = 49.5
    frequency.Tdel = 0.2
    circuit.relfrqs.append(frequency)
    logic: dgs_dev.TypLogic = dgs_dev.TypLogic()
    logic.ID = "8"
    logic.imat = [[1.0, 0.0], [0.0, 1.0]]
    circuit.typlogics.append(logic)
    shedding: dgs_dev.RelLslogic = dgs_dev.RelLslogic()
    shedding.ID = "9"
    shedding.typ_id = "8"
    shedding.shed = [2.5, 7.0]
    shedding.Tbreak = [0.085]
    shedding.iout = [0.0]
    shedding.pLoad = ["5", None]
    circuit.rellslogics.append(shedding)
    smaller: dgs_dev.RelLslogic = dgs_dev.RelLslogic()
    smaller.ID = "10"
    smaller.shed = [4.0]
    circuit.rellslogics.append(smaller)
    protection_logic: dgs_dev.RelLogic = dgs_dev.RelLogic()
    protection_logic.ID = "11"
    protection_logic.typ_id = "8"
    protection_logic.iout = [1.0, 0.0]
    protection_logic.pSwitch = [None, "12"]
    circuit.rellogics.append(protection_logic)
    voltage_type: dgs_dev.TypUlim = dgs_dev.TypUlim()
    voltage_type.ID = "12"
    voltage_type.rUset = "Uset"
    voltage_type.sfansi = "27"
    circuit.typulims.append(voltage_type)
    voltage: dgs_dev.RelUlim = dgs_dev.RelUlim()
    voltage.ID = "13"
    voltage.typ_id = "12"
    voltage.Uset = 0.9
    circuit.relulims.append(voltage)
    measurement_type: dgs_dev.TypFmeas = dgs_dev.TypFmeas()
    measurement_type.ID = "14"
    measurement_type.rFnom = "Fnom"
    circuit.typfmeas.append(measurement_type)
    measurement: dgs_dev.RelFmeas = dgs_dev.RelFmeas()
    measurement.ID = "15"
    measurement.typ_id = "14"
    measurement.Fnom = 50.0
    circuit.relfmeas.append(measurement)
    text_object: dgs_dev.SetVitxt = dgs_dev.SetVitxt()
    text_object.ID = "16"
    text_object.loc_name = "Diagram label"
    text_object.ifont = 2
    text_object.center_x = 0.875
    text_object.format_ref = "357"
    circuit.setvitxts.append(text_object)
    page: dgs_dev.SetGrfpage = dgs_dev.SetGrfpage()
    page.ID = "99"
    page.loc_name = "Page"
    page.iDrwFrm = 1
    page.pDrwFrm = "357"
    circuit.setgrfpages.append(page)
    layer: dgs_dev.IntGrflayer = dgs_dev.IntGrflayer()
    layer.ID = "98"
    layer.loc_name = "Capa estándar"
    layer.annotationElementsStr = '  $G\nText("S/E Peñón; alta")\n  '
    layer.loadGenPrioColsR = [118.0, None, 177.0]
    layer.loadGenPrioScalsR = [1.0]
    layer.filterPtr = "357"
    circuit.intgrflayers.append(layer)
    diagram_format: dgs_dev.IntForm = dgs_dev.IntForm()
    diagram_format.ID = "17"
    diagram_format.loc_name = "Format; with quotes"
    diagram_format.modulesym = 2 ** 60 + 3
    diagram_format.lstr = '  value; "quoted"\r\n* not a comment\n$$NotAHeader; still text\n  tail  '
    circuit.intforms.append(diagram_format)
    monitor: dgs_dev.IntMon = dgs_dev.IntMon()
    monitor.ID = "18"
    monitor.obj_id = "13"
    monitor.classnm = "*"
    monitor.filtvar = "*"
    monitor.filtbus = "*"
    monitor.vars = ["m:u1", "", 'name;"quoted"\n*still a value']
    circuit.intmons.append(monitor)
    shorter_monitor: dgs_dev.IntMon = dgs_dev.IntMon()
    shorter_monitor.ID = "19"
    shorter_monitor.vars = ["s:P"]
    circuit.intmons.append(shorter_monitor)
    instant_type: dgs_dev.TypIoc = dgs_dev.TypIoc()
    instant_type.ID = "20"
    instant_type.rIpset = "Ipset"
    instant_type.pIref = "21"
    circuit.typiocs.append(instant_type)
    instant: dgs_dev.RelIoc = dgs_dev.RelIoc()
    instant.ID = "22"
    instant.typ_id = "20"
    instant.Ipset = 2.5
    circuit.reliocs.append(instant)
    timed_type: dgs_dev.TypToc = dgs_dev.TypToc()
    timed_type.ID = "23"
    timed_type.pcharac = [None, "24"]
    timed_type.prcharac = ["25"]
    circuit.typtocs.append(timed_type)
    timed: dgs_dev.RelToc = dgs_dev.RelToc()
    timed.ID = "26"
    timed.typ_id = "23"
    timed.pcharac = "24"
    timed.Tpset = 0.6
    circuit.reltocs.append(timed)
    characteristic: dgs_dev.TypChatoc = dgs_dev.TypChatoc()
    characteristic.ID = "29"
    characteristic.vmat = [[1.0, None], [3.0, 4.0]]
    characteristic.expr = ' Tp * (I; "quoted")\nsecond line '
    characteristic.typemetadata_changeLog = "  revision \n"
    characteristic.root_id = "7"
    characteristic.raw_pfd_payload = b"unsupported protection matrix"
    circuit.typchatocs.append(characteristic)
    empty_characteristic: dgs_dev.TypChatoc = dgs_dev.TypChatoc()
    empty_characteristic.ID = "34"
    empty_characteristic.vmat_SIZECOL = 3
    circuit.typchatocs.append(empty_characteristic)
    relay_type: dgs_dev.TypRelay = dgs_dev.TypRelay()
    relay_type.ID = "28"
    relay_type.typ_id = "27"
    relay_type.desc = '  first; "test"\nsecond line  '
    relay_type.typemetadata_key = "key"
    relay_type.pblk = ["31", None, "33"]
    relay_type.ptyp = [None, "32"]
    circuit.typrelays.append(relay_type)
    relay_measurement_type: dgs_dev.TypMeasure = dgs_dev.TypMeasure()
    relay_measurement_type.ID = "30"
    relay_measurement_type.rInom = "rated current"
    relay_measurement_type.measureCurrent = 1
    circuit.typmeasures.append(relay_measurement_type)
    relay_measure: dgs_dev.RelMeasure = dgs_dev.RelMeasure()
    relay_measure.ID = "31"
    relay_measure.typ_id = "30"
    relay_measure.Inom = 5.0
    circuit.relmeasures.append(relay_measure)
    timer_type: dgs_dev.TypTimer = dgs_dev.TypTimer()
    timer_type.ID = "32"
    timer_type.rTdelay = "delay"
    circuit.typtimers.append(timer_type)
    timer: dgs_dev.RelTimer = dgs_dev.RelTimer()
    timer.ID = "33"
    timer.typ_id = "32"
    timer.Tdelay = 0.5
    circuit.reltimers.append(timer)
    destination: Path = tmp_path / "new_classes.dgs"
    circuit.write_dgs(str(destination))
    assert "lstr:SIZEROW(i)" in destination.read_text(encoding="utf-8")
    assert "typemetadata_changeLog:SIZEROW(i)" in destination.read_text(encoding="utf-8")
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.typchatocs[0].vmat == [[1.0, None], [3.0, 4.0]]
    assert restored.typchatocs[0].expr == characteristic.expr
    assert restored.typchatocs[0].typemetadata_changeLog == characteristic.typemetadata_changeLog
    assert restored.typchatocs[0].root_id == "7"
    assert restored.typchatocs[1].vmat == [] and restored.typchatocs[1].vmat_SIZECOL == 3
    assert "PFD characteristic-vector data cannot be serialized" in str(circuit.logger)
    assert restored.typrelays[0].typ_id == "27"
    assert restored.typrelays[0].doc_id is None
    assert restored.typrelays[0].desc == relay_type.desc
    assert restored.typrelays[0].typemetadata_key == "key"
    assert restored.typrelays[0].pblk == ["31", None, "33"]
    assert restored.typrelays[0].ptyp == [None, "32"]
    assert restored.typmeasures[0].rInom == "rated current"
    assert restored.typmeasures[0].measureCurrent == 1
    assert restored.relmeasures[0].typ_id == "30"
    assert restored.relmeasures[0].Inom == 5.0
    assert restored.typtimers[0].rTdelay == "delay"
    assert restored.reltimers[0].typ_id == "32"
    assert restored.reltimers[0].Tdelay == 0.5
    assert restored.elmowners[0].icolor == 7
    assert restored.elmnecs[0].R0 == 2.5
    assert restored.elmnecs[0].bus1 == "3"
    assert restored.elmboundaries[0].iNeutral == 1
    assert restored.elmrelays[0].ctprim == 600.0
    assert restored.typfrqs[0].rFset == "Fset"
    assert restored.typfrqs[0].itype == 2
    assert restored.relfrqs[0].typ_id == "6"
    assert restored.relfrqs[0].Fset == 49.5
    assert restored.relfrqs[0].Tdel == 0.2
    assert restored.typlogics[0].imat == [[1.0, 0.0], [0.0, 1.0]]
    assert restored.rellslogics[0].typ_id == "8"
    assert restored.rellslogics[0].shed == [2.5, 7.0]
    assert restored.rellslogics[0].Tbreak == [0.085]
    assert restored.rellslogics[0].pLoad == ["5", None]
    assert restored.rellslogics[1].shed == [4.0]
    assert restored.rellslogics[1].pLoad == list()
    assert restored.rellogics[0].typ_id == "8"
    assert restored.rellogics[0].iout == [1.0, 0.0]
    assert restored.rellogics[0].pSwitch == [None, "12"]
    assert restored.typulims[0].rUset == "Uset"
    assert restored.typulims[0].sfansi == "27"
    assert restored.relulims[0].typ_id == "12"
    assert restored.relulims[0].Uset == 0.9
    assert restored.typfmeas[0].rFnom == "Fnom"
    assert restored.relfmeas[0].typ_id == "14"
    assert restored.relfmeas[0].Fnom == 50.0
    assert restored.setvitxts[0].loc_name == "Diagram label"
    assert restored.setvitxts[0].ifont == 2
    assert restored.setvitxts[0].center_x == 0.875
    assert restored.setvitxts[0].format_ref == "357"
    assert restored.intforms[0].loc_name == "Format; with quotes"
    assert restored.intforms[0].modulesym == 2 ** 60 + 3
    assert restored.intforms[0].lstr == diagram_format.lstr
    assert restored.setgrfpages[0].iDrwFrm == 1
    assert restored.setgrfpages[0].pDrwFrm == "357"
    assert restored.intgrflayers[0].loc_name == layer.loc_name
    assert restored.intgrflayers[0].annotationElementsStr == layer.annotationElementsStr
    assert restored.intgrflayers[0].loadGenPrioColsR == [118.0, None, 177.0]
    assert restored.intgrflayers[0].loadGenPrioScalsR == [1.0]
    assert restored.intgrflayers[0].filterPtr == "357"
    assert restored.intgrflayers[0].mapProviderUrl is None
    assert restored.intgrflayers[0].pIntGrfnet is None
    assert restored.intmons[0].obj_id == "13"
    assert restored.intmons[0].classnm == "*"
    assert restored.intmons[0].filtvar == "*"
    assert restored.intmons[0].filtbus == "*"
    assert restored.intmons[0].vars == monitor.vars
    assert restored.intmons[1].vars == ["s:P"]
    assert restored.typiocs[0].rIpset == "Ipset"
    assert restored.typiocs[0].pIref == "21"
    assert restored.reliocs[0].typ_id == "20"
    assert restored.reliocs[0].Ipset == 2.5
    assert restored.typtocs[0].pcharac == [None, "24"]
    assert restored.typtocs[0].prcharac == ["25"]
    assert restored.reltocs[0].typ_id == "23"
    assert restored.reltocs[0].pcharac == "24"
    assert restored.reltocs[0].Tpset == 0.6


def test_characteristic_scalar_values_round_trip(tmp_path: Path) -> None:
    """Preserve legacy characteristic values and warn about opaque payloads.

    :param tmp_path: Temporary output directory.
    :return: None.
    """
    characteristic: dgs_dev.ChaVec = dgs_dev.ChaVec()
    characteristic.ID = "1"
    characteristic.scale = "2"
    characteristic.root_id = "7"
    characteristic.vector_SIZEROW = 2
    characteristic.vector_0 = 1.5
    characteristic.vector_1 = 2.5
    characteristic.raw_pfd_payload = b"unsupported characteristic"
    circuit: DgsCircuit = DgsCircuit()
    circuit.chavecs.append(characteristic)
    output: Path = tmp_path / "characteristic.dgs"
    circuit.write_dgs(str(output))
    assert "PFD characteristic-vector data cannot be serialized" in str(circuit.logger)
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(output))
    assert restored.chavecs[0].scale == "2" and restored.chavecs[0].vector == [1.5, 2.5]
    assert restored.chavecs[0].root_id == "7"
    sparse: dgs_dev.ChaVec = dgs_dev.ChaVec.parse_line("4;3;1;;3", {
        "ID": 0, "vector:SIZEROW": 1, "vector:0": 2, "vector:1": 3, "vector:2": 4})
    assert sparse.vector == [1.0, None, 3.0]
    malformed: dgs_dev.ChaVec = dgs_dev.ChaVec.parse_line("5;999999999;1", {
        "ID": 0, "vector:SIZEROW": 1, "vector:0": 2})
    assert malformed.vector == []
    sparse_circuit: DgsCircuit = DgsCircuit()
    sparse_circuit.chavecs.append(sparse)
    sparse_circuit.write_dgs(str(output))
    assert ";None;" not in output.read_text(encoding="utf-8")
    restored = DgsCircuit()
    restored.parse_dgs(str(output))
    assert restored.chavecs[0].vector == [1.0, None, 3.0]
    native: DgsCircuit = DgsCircuit()
    native.parse_dgs(str(Path(__file__).parent / "Switches.dgs"))
    assert len(native.chavecs) == 2
    assert native.chavecs[0].vector == [100.0, 199.98, 199.98]
    characteristic_circuit: DgsCircuit = DgsCircuit()
    characteristic_circuit.chavecs.extend(native.chavecs)
    characteristic_circuit.write_dgs(str(output))
    restored = DgsCircuit()
    restored.parse_dgs(str(output))
    assert [(item.ID, item.scale, item.vector) for item in restored.chavecs] == [
        (item.ID, item.scale, item.vector) for item in native.chavecs]
    discrete: dgs_dev.TriDisc = dgs_dev.TriDisc()
    discrete.ID = "3"
    discrete.root_id = "7"
    discrete.raw_pfd_payload = b"unsupported scale"
    characteristic_circuit.tridiscs.append(discrete)
    characteristic_circuit.write_dgs(str(output))
    assert "Opaque PFD discrete scale data" in str(characteristic_circuit.logger)
    restored = DgsCircuit()
    restored.parse_dgs(str(output))
    assert restored.tridiscs[0].root_id == "7"


def test_graphic_scalar_attributes_round_trip(tmp_path: Path) -> None:
    """Preserve graphic attributes assigned through the original scalar fields.

    :param tmp_path: Temporary output directory.
    :return: None.
    """
    graphic: dgs_dev.IntGrf = dgs_dev.IntGrf()
    graphic.ID = "1"
    graphic.sAttr_SIZEROW = 2
    graphic.sAttr_0 = "CONPOINT,1"
    graphic.sAttr_1 = "label;with delimiter"
    circuit: DgsCircuit = DgsCircuit()
    circuit.intgrfs.append(graphic)
    output: Path = tmp_path / "graphic.dgs"
    circuit.write_dgs(str(output))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(output))
    assert restored.intgrfs[0].sAttr == ["CONPOINT,1", "label;with delimiter"]


def test_legacy_connector_geometry(tmp_path: Path) -> None:
    """Compare legacy fixed-array connectors against the DFIG DGS export.

    :return: None.
    """
    source_dir: Path = Path(__file__).parents[1] / "dynamics" / "DFIG_RMS_v5_powerfactory_reference"
    circuit: DgsCircuit = pfd_to_dgs_circuit(source_dir / "DFIG_RMS_v5_Export.pfd")
    assert not circuit.unmapped_objects
    assert len(circuit.visxvalues) == 4
    assert all(item.raw_pfd_payload is None and item.Position == [5.0, 5.0, 20.0, 5.0]
               and item.lab_text == "{value}" for item in circuit.visxvalues)
    reference: DgsCircuit = DgsCircuit()
    reference.parse_dgs(str(source_dir / "DFIG_RMS_v5_Export_complete.dgs"))
    assert len(circuit.elmvacs) == len(reference.elmvacs) == 1
    source_terminals: dict[str, str] = {term.ID: term.loc_name for term in circuit.elmterms}
    reference_terminals: dict[str, str] = {term.ID: term.loc_name for term in reference.elmterms}
    assert source_terminals[circuit.elmvacs[0].contbar] == "BUS2"
    assert source_terminals[circuit.elmvacs[0].contbar] == reference_terminals[reference.elmvacs[0].contbar]
    assert circuit.elmvacs[0].Kpf == reference.elmvacs[0].Kpf
    assert circuit.elmvacs[0].iAstabint == reference.elmvacs[0].iAstabint
    assert circuit.elmvacs[0].iPossibleSlack == 1 and circuit.elmvacs[0].iztreqz == 1
    assert circuit.elmvacs[0].ifreq == 1.0 and circuit.elmvacs[0].cospreld == 1.0
    assert circuit.elmvacs[0].dat_src == "MAN"
    assert circuit.elmvacs[0].commissionDate == "1970-01-01T00:00:00Z"
    assert circuit.elmvacs[0].gnrl_modif == 1573076839 and circuit.elmvacs[0].appr_modif == 1573072593
    assert math.isclose(circuit.elmvacs[0].tdss, 0.03, rel_tol=1e-6)
    assert math.isclose(circuit.elmvacs[0].tds, 1.2, rel_tol=1e-6)
    voltage_source: dgs_dev.ElmVac = dgs_dev.ElmVac.parse_line("1;2.5;3", {"FID": 0, "Kpf": 1, "iAstabint": 2})
    assert voltage_source.Kpf == 2.5 and voltage_source.iAstabint == 3
    assert circuit.elmvacs[0].pfd_vectors["ifreqs"] == [1.0]
    assert circuit.elmvacs[0].pfd_matrices["matZ"] == [[], [], [], [], []]
    assert circuit.elmvacs[0].pfd_matrix_columns["matZ"] == 0
    output: Path = tmp_path / "voltage-source.dgs"
    circuit.write_dgs(str(output))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(output))
    assert restored.elmvacs[0].pfd_vectors == circuit.elmvacs[0].pfd_vectors
    assert restored.elmvacs[0].pfd_matrices == circuit.elmvacs[0].pfd_matrices
    assert restored.elmvacs[0].pfd_matrix_columns == circuit.elmvacs[0].pfd_matrix_columns
    assert restored.elmvacs[0].iPossibleSlack == 1
    assert math.isclose(restored.elmvacs[0].tds, 1.2, rel_tol=1e-6)
    assert Counter((route.ID, tuple(route.signals)) for route in restored.blkfroms) == Counter(
        (route.ID, tuple(route.signals)) for route in circuit.blkfroms)
    assert max(len(graphic.sAttr) for graphic in circuit.intgrfs) > 3
    assert {graphic.ID: graphic.sAttr for graphic in restored.intgrfs} == {
        graphic.ID: graphic.sAttr for graphic in circuit.intgrfs}
    assert len(circuit.elmvalves) == len(restored.elmvalves) == 4
    for valve in restored.elmvalves:
        assert valve.iblock_apd == 1
        assert math.isclose(valve.Ron_apd, 0.001, rel_tol=1e-6)
        assert math.isclose(valve.Goff_apd, 1e-6, rel_tol=1e-6)
        assert valve.Uf_apd == 0.0 and valve.dat_src == "MAN"
        assert valve.commissionDate == "1970-01-01T00:00:00Z"
        assert valve.gnrl_modif in (1654396237, 1674517384) and valve.appr_modif == 1387470956
    voltage_source.pfd_vectors["ifreqs"] = [50.0, 60.0]
    voltage_source.pfd_matrices["matZ"] = [[1.0, 2.0], [3.0, 4.0]]
    voltage_source.pfd_matrix_columns["matZ"] = 2
    voltage_source.desc = "source; description\nsecond line"
    voltage_source.cimRdfId = "source-cim"
    voltage_source.bus1 = "11"
    voltage_source.fcharR1 = "12"
    voltage_source.p_uctrl = "13"
    voltage_source.raw_pfd_payload = b"unsupported source data"
    example: DgsCircuit = DgsCircuit()
    example.elmvacs.append(voltage_source)
    example.write_dgs(str(output))
    assert "PFD voltage-source data cannot be serialized" in str(example.logger)
    restored = DgsCircuit()
    restored.parse_dgs(str(output))
    assert restored.elmvacs[0].pfd_vectors["ifreqs"] == [50.0, 60.0]
    assert restored.elmvacs[0].pfd_matrices["matZ"] == [[1.0, 2.0], [3.0, 4.0]]
    assert restored.elmvacs[0].desc == voltage_source.desc and restored.elmvacs[0].cimRdfId == "source-cim"
    assert restored.elmvacs[0].bus1 == "11" and restored.elmvacs[0].fcharR1 == "12"
    assert restored.elmvacs[0].p_uctrl == "13"
    assert circuit.elmnets[0].loc_name == reference.elmnets[0].loc_name
    assert circuit.elmnets[0].frnom == reference.elmnets[0].frnom
    names: dict[str, str] = {graphic.ID: graphic.loc_name for graphic in circuit.intgrfs}
    reference_names: dict[str, str] = {graphic.ID: graphic.loc_name for graphic in reference.intgrfs}
    graphic_attributes: Counter[tuple[str, str, tuple[str, ...]]] = Counter(
        (names.get(graphic.fold_id, ""), graphic.loc_name, tuple(graphic.sAttr))
        for graphic in circuit.intgrfs if graphic.sAttr)
    reference_graphic_attributes: Counter[tuple[str, str, tuple[str, ...]]] = Counter(
        (reference_names.get(graphic.fold_id, ""), graphic.loc_name, tuple(graphic.sAttr))
        for graphic in reference.intgrfs if graphic.sAttr)
    assert sum(reference_graphic_attributes.values()) == 2
    assert not reference_graphic_attributes - graphic_attributes
    compared: int = 0
    for expected in reference.intgrfcons:
        parent: str | None = reference_names.get(expected.fold_id, None)
        if parent is not None:
            expected_points: list[tuple[float, float]] = list(zip(expected.rX, expected.rY))
            matched: bool = False
            for candidate in circuit.intgrfcons:
                if names.get(candidate.fold_id, None) == parent and candidate.loc_name == expected.loc_name:
                    actual_points: list[tuple[float, float]] = list(zip(candidate.rX, candidate.rY))
                    if (len(actual_points) == len(expected_points)
                            and all(math.isclose(value, expected_value, abs_tol=0.0001)
                                    for point, expected_point in zip(actual_points, expected_points)
                                    for value, expected_value in zip(point, expected_point))):
                        matched = True
                    else:
                        pass
                else:
                    pass
            assert matched
            compared += 1
        else:
            pass
    assert compared == 35

    # Validate the decoded interface and initialization text of every exported block.
    assert len(reference.blkdefs) == 92
    for expected_block in reference.blkdefs:
        assert any(block.loc_name == expected_block.loc_name
                   and block.outputs == expected_block.outputs
                   and block.inputs == expected_block.inputs
                   and block.states == expected_block.states
                   and block.params == expected_block.params
                   and block.equations_raw == expected_block.equations_raw
                   for block in circuit.blkdefs)

    # Compare signal endpoints by names because PFD and DGS use different IDs.
    signal_links: list[set[tuple[str, str, str, str, int, int, int, int]]] = list()
    for case in (circuit, reference):
        object_names: dict[str, str] = dict()
        for element in case.get_all_elements_iter():
            if any(prop.name == "loc_name" for prop in element.properties_list):
                object_names[element.ID] = element.loc_name
            else:
                pass
        for unmapped in case.unmapped_objects:
            object_names[unmapped.ID] = unmapped.attributes["loc_name"]
        links: set[tuple[str, str, str, str, int, int, int, int]] = set()
        for signal in case.blksigs:
            parent_name: str | None = object_names.get(signal.fold_id, None)
            from_name: str | None = object_names.get(signal.pnodfrom, None)
            to_name: str | None = object_names.get(signal.pnodto, None)
            if parent_name and from_name and to_name:
                links.add((parent_name, signal.loc_name, from_name, to_name,
                           signal.inodfrom, signal.inodto, signal.iconfrom, signal.iconto))
            else:
                pass
        signal_links.append(links)
    assert len(signal_links[1]) == 156
    assert signal_links[1] <= signal_links[0]

    # Dynamic instances must retain the parameter vectors used by their blocks.
    assert len(reference.elmdsls) == 16
    block_names: dict[str, str] = {block.ID: block.loc_name for block in circuit.blkdefs}
    reference_block_names: dict[str, str] = {block.ID: block.loc_name for block in reference.blkdefs}
    block_links: Counter[tuple[str, str, str]] = Counter()
    reference_block_links: Counter[tuple[str, str, str]] = Counter()
    for block_ref in circuit.blkrefs:
        parent_name: str | None = block_names.get(block_ref.fold_id, None)
        type_name: str | None = block_names.get(block_ref.typ_id, None)
        if parent_name and type_name:
            block_links[(parent_name, type_name, block_ref.cdisName)] += 1
        else:
            pass
    for block_ref in reference.blkrefs:
        parent_name = reference_block_names.get(block_ref.fold_id, None)
        type_name = reference_block_names.get(block_ref.typ_id, None)
        if parent_name and type_name:
            reference_block_links[(parent_name, type_name, block_ref.cdisName)] += 1
        else:
            pass
    assert reference_block_links.total() == 143
    assert not reference_block_links - block_links
    source_routes: Counter[tuple[str, str, tuple[str, ...]]] = Counter()
    reference_routes: Counter[tuple[str, str, tuple[str, ...]]] = Counter()
    for route in circuit.blkfroms:
        source_routes[(block_names.get(route.fold_id, ""), route.loc_name, tuple(route.signals))] += 1
    for route in reference.blkfroms:
        reference_routes[(reference_block_names.get(route.fold_id, ""), route.loc_name, tuple(route.signals))] += 1
    assert len(reference.blkfroms) == 108
    assert not reference_routes - source_routes
    for expected_dsl in reference.elmdsls:
        assert any(dsl.loc_name == expected_dsl.loc_name
                   and block_names.get(dsl.typ_id, None) == reference_block_names.get(expected_dsl.typ_id, None)
                   and dsl.parameter_names == expected_dsl.parameter_names
                   and dsl.pelm == expected_dsl.pelm
                   and dsl.signal == expected_dsl.signal
                   and dsl.matrix == expected_dsl.matrix
                   and dsl.matrix2 == expected_dsl.matrix2
                   and len(dsl.params) == len(expected_dsl.params)
                   and all(isinstance(value, (int, float)) and isinstance(expected_value, (int, float))
                           and math.isclose(value, expected_value, rel_tol=1e-7, abs_tol=1e-8)
                           for value, expected_value in zip(dsl.params, expected_dsl.params))
                   for dsl in circuit.elmdsls)


def test_quoted_dynamic_rows() -> None:
    """Retain quoted delimiters and newlines in dynamic-object names.

    :return: None.
    """
    line: str = '1;"name;with\nnewline";owner'
    header: dict[str, int] = {"ID": 0, "loc_name": 1, "fold_id": 2}
    component: dgs_dev.ElmComp = dgs_dev.ElmComp.parse_line(line, header)
    matrix: dgs_dev.IntMat = dgs_dev.IntMat.parse_line(line, header)
    source: dgs_dev.BlkFrom = dgs_dev.BlkFrom.parse_line(line, header)
    assert component.loc_name == matrix.loc_name == source.loc_name == "name;with\nnewline"
    assert component.fold_id == matrix.fold_id == source.fold_id == "owner"
    instance: dgs_dev.ElmDsl = dgs_dev.ElmDsl.parse_line("1;3;left;;right", {
        "ID": 0, "signal:SIZEROW": 1, "signal:0": 2, "signal:1": 3, "signal:2": 4,
    })
    assert instance.signal == ["left", "", "right"]
    malformed_logic: dgs_dev.RelLogic = dgs_dev.RelLogic.parse_line("1;1;0", {
        "ID": 0, "iout:SIZEROW": 1, "iout:999999999": 2,
    })
    malformed_shedding: dgs_dev.RelLslogic = dgs_dev.RelLslogic.parse_line("1;1;0", {
        "ID": 0, "shed:SIZEROW": 1, "shed:999999999": 2,
    })
    malformed_type: dgs_dev.TypLogic = dgs_dev.TypLogic.parse_line("1;999999999;0", {
        "ID": 0, "imat:SIZEROW": 1, "imat:SIZECOL": 2,
    })
    malformed_monitor: dgs_dev.IntMon = dgs_dev.IntMon.parse_line("1;1;value", {
        "ID": 0, "vars:SIZEROW": 1, "vars:999999999": 2,
    })
    assert malformed_logic.iout == list()
    assert malformed_shedding.shed == list()
    assert malformed_type.imat == list()
    assert malformed_monitor.vars == list()
    vector_format: dgs_dev.IntForm = dgs_dev.IntForm.parse_line('1;3;"  first";;"last  "', {
        "ID": 0, "lstr:SIZEROW": 1, "lstr:0": 2, "lstr:1": 3, "lstr:2": 4,
    })
    assert vector_format.lstr == "  first\n\nlast  "


def test_dsl_tail_bounds_and_references() -> None:
    """Reject impossible dimensions, truncation and unidentified references.

    :return: None.
    """
    descriptions: list[tuple[str, int]] = [("params", 300), ("matrix", 301), ("matrix2", 301),
                                            ("desc", 302), ("signal", 302), ("parnam", 302),
                                            ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                            ("typ_id", 400), ("pelm", 401)]
    schema: Schema = Schema("ElmDsl", [Field(name, kind, 0, 0) for name, kind in descriptions])
    payload: bytes = (struct.pack("<I", 0) + struct.pack("<IIII", 0, 0, 0, 0)
                      + struct.pack("<III", 0, 0, 0) + bytes(12)
                      + struct.pack("<QIQQ", 7, 2, 8, 0))
    decoded: dict[str, object] | None = read_dsl_tail(payload, 0, len(payload), schema, 0, {7, 8})
    assert decoded is not None
    assert decoded["typ_id"] == "7"
    assert decoded["pelm:0"] == "8"
    assert decoded["pelm:1"] == ""
    assert read_dsl_tail(payload, 0, len(payload) - 1, schema, 0, {7, 8}) is None
    assert read_dsl_tail(payload, 0, len(payload) + 1, schema, 0, {7, 8}) is None
    assert read_dsl_tail(payload, 0, len(payload), schema, 0, {7}) is None
    oversized: bytes = payload[:4] + struct.pack("<II", 0xffffffff, 0xffffffff) + payload[12:]
    assert read_dsl_tail(oversized, 0, len(oversized), schema, 0, {7, 8}) is None
    oversized_empty: bytes = payload[:4] + struct.pack("<II", 0xffffffff, 0) + payload[12:]
    assert read_dsl_tail(oversized_empty, 0, len(oversized_empty), schema, 0, {7, 8}) is None

    modern_descriptions: list[tuple[str, int]] = [("params", 300), ("matrix", 301), ("matrix2", 301),
                                                   ("desc", 302), ("parnam", 302), ("signal", 306),
                                                   ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                                   ("typ_id", 400), ("pelm", 401)]
    modern_schema: Schema = Schema("ElmDsl", [Field(name, kind, 0, 0) for name, kind in modern_descriptions])
    modern_payload: bytes = (struct.pack("<IIIII", 0, 0, 0, 0, 0) + struct.pack("<I", 4) + b"note" + struct.pack("<I", 4) + b"gain"
                             + struct.pack("<II", 2, 3) + b"abc" + struct.pack("<I", 0)
                             + struct.pack("<IQ", 0, 8) + struct.pack("<QIQQ", 7, 2, 8, 0))
    modern: dict[str, object] | None = read_dsl_tail(modern_payload, 0, len(modern_payload), modern_schema, 0, {7, 8})
    assert modern is not None
    assert modern["desc"] == "note" and modern["root_id"] == "8"
    assert modern["parameterNames"] == "gain"
    assert modern["signal:SIZEROW"] == 2
    assert modern["signal:0"] == "abc"
    assert modern["signal:1"] == ""
    assert modern["typ_id"] == "7"


def test_dsl_description_round_trip(tmp_path: Path) -> None:
    """Preserve the DSL instance description and root reference in DGS.

    :param tmp_path: Temporary DGS directory.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    model: dgs_dev.ElmDsl = dgs_dev.ElmDsl()
    model.ID = "1"
    model.desc = "Homologado\nSecond line"
    model.root_id = "8"
    circuit.elmdsls.append(model)
    path: Path = tmp_path / "dsl_description.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert restored.elmdsls[0].desc == model.desc
    assert restored.elmdsls[0].root_id == model.root_id


def test_block_interface_and_equations_round_trip(tmp_path: Path) -> None:
    """Preserve block interface text, equation whitespace and metadata.

    :param tmp_path: Temporary DGS directory.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    block: dgs_dev.BlkDef = dgs_dev.BlkDef()
    block.ID = "1"
    block.sInput = "u1,u2"
    block.sOutput = "y"
    block.sParams = "K,T"
    block.sAddParam = "x"
    block.sPSSEParam = "MODEL,FRAME,K;T"
    block.sCompany = "Company"
    block.pfd_equations = " y = K * u1;\n\n  y2 = u2 \n"
    circuit.blkdefs.append(block)
    slot: dgs_dev.BlkSlot = dgs_dev.BlkSlot()
    slot.ID = "2"
    slot.sInput = "input_a,input_b"
    slot.sOutput = "output"
    slot.root_id = "3"
    slot.typ_id = "4"
    slot.pDsl = "5"
    circuit.blkslots.append(slot)
    reference: dgs_dev.BlkRef = dgs_dev.BlkRef()
    reference.ID = "6"
    reference.sParams = "gain,delay"
    reference.sStates = "state"
    circuit.blkrefs.append(reference)
    path: Path = tmp_path / "block_interface.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    result: dgs_dev.BlkDef = restored.blkdefs[0]
    assert result.pfd_equations == block.pfd_equations
    assert result.sPSSEParam == block.sPSSEParam and result.sCompany == block.sCompany
    assert result.inputs == ["u1", "u2"] and result.outputs == ["y"]
    assert result.declared_params == ["K", "T"] and result.additional_params == ["x"]
    assert restored.blkslots[0].inputs == ["input_a", "input_b"]
    assert restored.blkslots[0].pDsl == "5" and restored.blkslots[0].typ_id == "4"
    assert restored.blkslots[0].root_id == "3" and restored.blkslots[0].outputs == ["output"]
    assert restored.blkrefs[0].params == ["gain", "delay"] and restored.blkrefs[0].states == ["state"]


def test_native_vector_slot_interface_round_trip(tmp_path: Path) -> None:
    """Keep a native DGS slot's vector-form symbols when writing it again.

    :param tmp_path: Temporary DGS directory.
    :return: None.
    """
    source: Path = tmp_path / "native_slot.dgs"
    source.write_text('$$BlkSlot;FID(a:40);loc_name(a:80);sInput:SIZEROW(i);sInput:0(a);sInput:1(a);sOutput:SIZEROW(i);sOutput:0(a)\n'
                      '1;slot;2;u1;u2;1;y\n', encoding="utf-8")
    circuit: DgsCircuit = DgsCircuit()
    circuit.parse_dgs(str(source))
    assert circuit.blkslots[0].inputs == ["u1", "u2"]
    destination: Path = tmp_path / "rewritten_slot.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.blkslots[0].inputs == ["u1", "u2"]
    assert restored.blkslots[0].outputs == ["y"]


def test_t4_dynamic_instances_against_dgs() -> None:
    """Compare a second project's dynamic instances with its native export.

    :return: None.
    """
    source_dir: Path = Path(__file__).parents[1] / "dynamics" / "T4_RMS_CSC_Simple_powerfactory_reference"
    circuit: DgsCircuit = pfd_to_dgs_circuit(source_dir / "T4_RMS_CSC_Simple_mdlWIP.pfd")
    assert len(circuit.visxvalues) == 5
    assert all(item.raw_pfd_payload is None and item.Position == [5.0, 5.0, 20.0, 5.0]
               for item in circuit.visxvalues)
    assert any(item.lab_text == "X = {value}" for item in circuit.visxvalues)
    reference: DgsCircuit = DgsCircuit()
    reference.parse_dgs(str(source_dir / "T4_RMS_CSC_Simple_mdlWIP_complete.dgs"))
    assert circuit.elmnets[0].loc_name == reference.elmnets[0].loc_name
    assert circuit.elmnets[0].frnom == reference.elmnets[0].frnom
    block_names: dict[str, str] = {block.ID: block.loc_name for block in circuit.blkdefs}
    reference_names: dict[str, str] = {block.ID: block.loc_name for block in reference.blkdefs}
    assert len(reference.elmdsls) == 37
    for expected in reference.elmdsls:
        assert any(instance.loc_name == expected.loc_name
                   and block_names.get(instance.typ_id, None) == reference_names.get(expected.typ_id, None)
                   and instance.parameter_names == expected.parameter_names
                   and instance.signal == expected.signal
                   and instance.matrix == expected.matrix
                   and instance.matrix2 == expected.matrix2
                   and len(instance.params) == len(expected.params)
                   and all(isinstance(value, (int, float)) and isinstance(expected_value, (int, float))
                           and math.isclose(value, expected_value, rel_tol=1e-6, abs_tol=1e-6)
                           for value, expected_value in zip(instance.params, expected.params))
                   for instance in circuit.elmdsls)
    pfd_composite: dgs_dev.ElmComp = next(item for item in circuit.elmcomps if item.loc_name == "Modelica_test")
    dgs_composite: dgs_dev.ElmComp = next(item for item in reference.elmcomps if item.loc_name == "Modelica_test")
    pfd_names: dict[str, str] = {item.ID: item.loc_name for group in (circuit.elmdsls, circuit.stavmeas, circuit.staimeas)
                                 for item in group}
    dgs_names: dict[str, str] = {item.ID: item.loc_name for group in (reference.elmdsls, reference.stavmeas, reference.staimeas)
                                 for item in group}
    assert [pfd_names.get(pointer, None) for pointer in pfd_composite.pelm[:2]] == [
        dgs_names.get(pointer, None) for pointer in dgs_composite.pelm[:2]]
    assert [pfd_names.get(pointer, None) for pointer in pfd_composite.pelm[3:7]] == [
        dgs_names.get(pointer, None) for pointer in dgs_composite.pelm[3:7]]
    external_model: dgs_dev.ElmMdl = next(item for item in circuit.elmmdls if item.ID == pfd_composite.pelm[2])
    assert external_model.loc_name == "Meas_mdl" and b'T_dq_v' in external_model.attrs
    native_model: dgs_dev.ElmMdl = next(item for item in reference.elmmdls if item.ID == dgs_composite.pelm[2])
    assert native_model.loc_name == external_model.loc_name
    assert external_model.parameterNames == native_model.parameterNames
    assert external_model.parameters[:2] == [("T_dq_v", 0.004), ("T_dq_i", 0.00016)]
    model_type: dgs_dev.TypMdl = next(item for item in circuit.typmdls if item.ID == external_model.typ_id)
    assert model_type.loc_name == "Meas" and model_type.inputName == "Udc_p\nUdc_n\nVr\nVi\nIr\nIi"
    native_type: dgs_dev.TypMdl = next(item for item in reference.typmdls if item.ID == native_model.typ_id)
    assert native_type.loc_name == model_type.loc_name and native_type.cCategory == ""
    assert native_type.typemetadata_version == "" and native_type.typemetadata_key == ""
    assert model_type.paramName and model_type.paramName.startswith("T_dq_v\nT_dq_i")
    assert len(model_type.blockTypeRef) == 6 and model_type.raw_pfd_payload is None
    assert model_type.applyLocalInit == [0]
    source_data: bytes = decode_pfd(source_dir / "T4_RMS_CSC_Simple_mdlWIP.pfd")
    source_schemas: dict[int, Schema] = read_schemas(source_data)
    source_records: list[dict[str, Any]] = read_objects(source_data, source_schemas)
    source_record: dict[str, Any] = next(item for item in source_records if str(item["id"]) == model_type.ID)
    known_ids: set[int] = {item["id"] for item in source_records}
    known_ids.update(int(item) for item in circuit.pfd_external_references)
    source_offset: int = source_record["offset"]
    source_size: int = struct.unpack_from("<I", source_data, source_offset - 4)[0]
    assert read_model_type(source_data, source_offset, source_size, source_schemas[source_record["class_id"]], known_ids) is not None
    assert read_model_type(source_data, source_offset, source_size - 1, source_schemas[source_record["class_id"]], known_ids) is None
    assert len(circuit.typmdls) == 37 and not circuit.unmapped_objects
    assert all(item.raw_pfd_payload is None and item.applyLocalInit == [0] for item in circuit.typmdls)
    assert circuit.comcimexps[0].selectedGrids == "Grid"
    assert circuit.comfrequencys[0].inputVar == "s:ur\ns:ui"
    assert len(circuit.comfrequencys[0].inputRes) == len(circuit.comfrequencys[0].inputElt) == 2
    assert circuit.comfmuexports[0].loc_name == "FMU Model Export"


def test_protection_variable_fields() -> None:
    """Decode protection settings and reject truncated or invalid references.

    :return: None.
    """
    descriptions: list[tuple[str, int]] = [("shed", 300), ("Tbreak", 300), ("iout", 300),
                                            ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                            ("typ_id", 400), ("pLoad", 401), ("charact", 500)]
    schema: Schema = Schema("RelLslogic", [Field(name, kind, 0, 0) for name, kind in descriptions])
    payload: bytes = (struct.pack("<IdIdId", 1, 2.5, 1, 0.085, 1, 0.0)
                      + struct.pack("<IQQIQQ", 0, 7, 8, 2, 9, 0))
    fields: dict[str, object] | None = read_protection_data(payload, 0, len(payload), schema, {7, 8, 9})
    assert fields is not None
    assert fields["shed:0"] == 2.5
    assert fields["root_id"] == "7"
    assert fields["Tbreak:0"] == 0.085
    assert fields["typ_id"] == "8"
    assert fields["pLoad:0"] == "9"
    assert fields["pLoad:1"] == ""
    assert read_protection_data(payload, 0, len(payload) - 1, schema, {7, 8, 9}) is None
    assert read_protection_data(payload, 0, len(payload) + 1, schema, {7, 8, 9}) is None
    assert read_protection_data(payload, 0, len(payload), schema, {7, 8}) is None
    oversized: bytes = struct.pack("<I", 0xffffffff) + payload[4:]
    assert read_protection_data(oversized, 0, len(oversized), schema, {7, 8, 9}) is None

    matrix_schema: Schema = Schema("TypLogic", [Field("imat", 301, 0, 0), Field("dataExtBlob", 303, 0, 0),
                                                Field("root_id", 400, 0, 0), Field("fold_id", 400, 0, 0),
                                                Field("charact", 500, 0, 0)])
    matrix_payload: bytes = struct.pack("<IIddddIQ", 2, 2, 1.0, 0.0, 0.0, 1.0, 0, 7)
    matrix: dict[str, object] | None = read_protection_data(matrix_payload, 0, len(matrix_payload), matrix_schema, {7})
    assert matrix is not None
    assert matrix["imat:0:0"] == 1.0
    assert matrix["imat:1:1"] == 1.0

    logic_schema: Schema = Schema("RelLogic", [Field("iout", 300, 0, 0), Field("dataExtBlob", 303, 0, 0),
                                              Field("root_id", 400, 0, 0), Field("fold_id", 400, 0, 0),
                                              Field("typ_id", 400, 0, 0), Field("pSwitch", 401, 0, 0),
                                              Field("charact", 500, 0, 0)])
    logic_payload: bytes = struct.pack("<IdIQQIQQ", 1, 1.0, 0, 7, 8, 2, 0, 9)
    logic_fields: dict[str, object] | None = read_protection_data(logic_payload, 0, len(logic_payload), logic_schema, {7, 8, 9})
    assert logic_fields is not None
    assert logic_fields["iout:0"] == 1.0
    assert logic_fields["typ_id"] == "8"
    assert logic_fields["pSwitch:0"] == ""
    assert logic_fields["pSwitch:1"] == "9"


def test_diagram_text_format_bounds() -> None:
    """Retain external format IDs and reject unvalidated record layouts.

    :return: None.
    """
    schema: Schema = Schema("SetVitxt", [Field("root_id", 400, 0, 0), Field("fold_id", 400, 0, 0),
                                         Field("format", 400, 0, 0), Field("charact", 500, 0, 0)])
    payload: bytes = struct.pack("<QQ", 7, 357)
    assert read_visual_text_format(payload, 0, len(payload), schema, {7}) == 357
    assert read_visual_text_format(payload, 0, len(payload), schema, set()) is None
    assert read_visual_text_format(payload, 0, len(payload) - 1, schema, {7}) is None
    assert read_visual_text_format(payload, 0, len(payload) + 1, schema, {7}) is None


def test_monitor_variable_fields() -> None:
    """Decode monitor strings and retain empty slots and target references.

    :return: None.
    """
    schema: Schema = Schema("IntMon", [Field("vars", 306, 0, 0), Field("root_id", 400, 0, 0),
                                      Field("fold_id", 400, 0, 0), Field("obj_id", 400, 0, 0),
                                      Field("setFilt", 400, 0, 0), Field("charact", 500, 0, 0)])
    payload: bytes = struct.pack("<II", 3, 4) + b"m:u1" + struct.pack("<II", 0, 1) + b"\xf1" + struct.pack("<QQQ", 7, 8, 0)
    fields: dict[str, object] | None = read_monitor_data(payload, 0, len(payload), schema, {7, 8})
    assert fields is not None
    assert fields["vars:SIZEROW"] == 3
    assert fields["vars:0"] == "m:u1"
    assert fields["vars:1"] == ""
    assert fields["vars:2"] == "ñ"
    assert fields["obj_id"] == "8"
    assert read_monitor_data(payload, 0, len(payload) - 1, schema, {7, 8}) is None
    assert read_monitor_data(payload, 0, len(payload) + 1, schema, {7, 8}) is None
    external: dict[str, object] | None = read_monitor_data(payload, 0, len(payload), schema, {7})
    assert external is not None
    assert external["obj_id"] == "8"
    assert read_monitor_data(payload, 0, len(payload), schema, set()) is None
    oversized: bytes = struct.pack("<I", 0xffffffff) + payload[4:]
    assert read_monitor_data(oversized, 0, len(oversized), schema, {7, 8}) is None


def test_python_command_and_round_trip(tmp_path: Path) -> None:
    """Retain Python source, interface entries, paths and sparse references.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    text_names: tuple[str, ...] = ("typemetadata_version", "typemetadata_key", "typemetadata_changeLog",
                                   "xScript", "xDesc", "xNotes")
    array_names: tuple[str, ...] = ("IntType", "IntName", "IntExpr", "IntUnit", "IntDesc", "obj_name", "obj_desc",
                                    "IntResType", "IntResName", "IntResExpr", "IntResUnit", "IntResDesc")
    fields: list[Field] = [Field(name, 302, 0, 0) for name in text_names]
    fields.extend(Field(name, 306, 0, 0) for name in array_names)
    fields.extend((Field("filePath", 307, 0, 0), Field("dataExtBlob", 303, 0, 0), Field("root_id", 400, 0, 0),
                   Field("fold_id", 400, 0, 0), Field("script_id", 400, 0, 0), Field("obj_id", 401, 0, 0),
                   Field("charact", 500, 0, 0), Field("contents", 500, 0, 0)))
    schema: Schema = Schema("ComPython", fields)
    script: bytes = b"a = 1\nprint(a)\n"
    payload: bytes = bytes(12) + struct.pack("<I", len(script)) + script + bytes(8)
    payload += struct.pack("<II", 2, 3) + b"int" + struct.pack("<I", 0) + bytes(44)
    payload += struct.pack("<I", 6) + b"run.py" + struct.pack("<I", 3) + b"xyz"
    payload += struct.pack("<QQIQQ", 7, 8, 2, 9, 0)
    decoded: tuple[dict[str, object], bytes] | None = read_python_command(payload, 0, len(payload), schema)
    assert decoded is not None and decoded[0]["xScript"] == script.decode() and decoded[0]["filePath"] == "run.py"
    assert decoded[0]["IntType:0"] == "int" and decoded[0]["IntType:1"] == ""
    assert decoded[0]["obj_id:0"] == "9" and decoded[0]["obj_id:1"] == "" and decoded[1] == b"xyz"
    assert read_python_command(payload, 0, len(payload) - 1, schema) is None
    circuit: DgsCircuit = DgsCircuit()
    command: dgs_dev.ComPython = dgs_dev.ComPython()
    command.ID = "1"
    command.xScript = script.decode()
    command.IntType = ["int", ""]
    command.obj_id = ["9", None]
    command.filePath = "run.py"
    command.dataExtBlob = b"xyz"
    circuit.compythons.append(command)
    destination: Path = tmp_path / "python.dgs"
    circuit.write_dgs(str(destination))
    assert "Opaque PFD Python command data cannot be serialized" in str(circuit.logger)
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.compythons[0].xScript == command.xScript and restored.compythons[0].IntType == ["int", ""]
    assert restored.compythons[0].obj_id == ["9", None] and restored.compythons[0].filePath == "run.py"


def test_subset_decoded_row() -> None:
    """Decode typed subset values and preserve unknown string storage.

    :return: None.
    """
    subset: dgs_dev.IntSubset = dgs_dev.IntSubset()
    subset.pOpd_label = "ElmTest;state,i;voltage,r;power,d;name,a,2;comment,s;target,p"
    subset.pOpd = ["7"]
    subset.pOpd_values = [struct.pack("<Hifd", 0, -2, 1.5, 2.5) + "ñ".encode("utf-8") + b"\x00" + b"X" + bytes(7)]
    subset.pOpd_links = [["9"]]
    row: dgs_dev.DgsSubsetRow | None = subset.decode_pfd_row(0)
    assert row is not None and row.object_id == "7" and row.class_name == "ElmTest"
    assert [field.name for field in row.fields] == ["state", "voltage", "power", "name", "comment", "target"]
    assert [field.value for field in row.fields] == [-2, 1.5, 2.5, "ñ", b"X" + bytes(7), "9"]
    assert row.fields[4].kind is dgs_dev.DgsSubsetFieldKind.StringStorage
    assert row.fields[5].kind is dgs_dev.DgsSubsetFieldKind.ObjectReference
    assert subset.decode_pfd_row(-1) is None and subset.decode_pfd_row(1) is None
    subset.pOpd_values[0] = subset.pOpd_values[0][:-1]
    assert subset.decode_pfd_row(0) is None


def test_subset_source_data_and_reference_round_trip(tmp_path: Path) -> None:
    """Retain subset references and opaque source values without guessing their type.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    names: list[tuple[str, int]] = [("desc", 302), ("paraminfo", 302), ("dataExtBlob", 303),
                                    ("root_id", 400), ("fold_id", 400), ("pGrid", 400), ("pOpd", 402),
                                    ("charact", 500)]
    schema: Schema = Schema("IntSubset", [Field(name, kind, 0, 0) for name, kind in names])
    payload: bytes = struct.pack("<I", 3) + b"a\nb" + struct.pack("<I", 1) + b"x"
    payload += struct.pack("<IQQiII", 0, 7, 8, -1, 100, 3) + b"a,i"
    payload += struct.pack("<IQQI", 2, 9, 0, 3) + b"\x00\x01\x02" + struct.pack("<I", 0)
    payload += struct.pack("<IQQI", 2, 10, 0, 0)
    decoded: dict[str, object] | None = read_subset_data(payload, 0, len(payload), schema)
    assert decoded is not None and decoded["pOpd"] == ["9", None] and decoded["pGrid"] == "8"
    assert decoded["pOpd_values"] == [b"\x00\x01\x02", b""] and decoded["pOpd_links"] == [["10", None], []]
    assert read_subset_data(payload, 0, 20, schema) is None
    circuit: DgsCircuit = DgsCircuit()
    subset: dgs_dev.IntSubset = dgs_dev.IntSubset()
    subset.ID = "1"
    subset.desc = "a\nb"
    subset.paraminfo = "x"
    subset.pGrid = "8"
    subset.pOpd = ["9", None]
    subset.pOpd_values = [b"\x00\x01\x02", b""]
    circuit.intsubsets.append(subset)
    destination: Path = tmp_path / "subset.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.intsubsets[0].desc == "a\nb" and restored.intsubsets[0].pGrid == "8"
    assert restored.intsubsets[0].pOpd == ["9", None] and not restored.intsubsets[0].pOpd_values


def test_electrical_matrix_data() -> None:
    """Decode capability arrays and matrix labels while rejecting truncated values.

    :return: None.
    """
    matrix_names: list[tuple[str, int]] = [("M", 301), ("RowLabels", 302), ("ColLabels", 302),
                                           ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                           ("charact", 500)]
    matrix_schema: Schema = Schema("IntMat", [Field(name, kind, 0, 0) for name, kind in matrix_names])
    matrix_payload: bytes = struct.pack("<II4dI", 2, 2, 1, 2, 3, 4, 3) + b"a\nb"
    matrix_payload += struct.pack("<I", 1) + b"x" + struct.pack("<IQ", 0, 7)
    matrix: dict[str, object] | None = read_electrical_matrix_data(matrix_payload, 0, len(matrix_payload), matrix_schema)
    assert matrix is not None and matrix["M"] == [[1.0, 2.0], [3.0, 4.0]]
    assert matrix["RowLabels"] == "a\nb" and matrix["ColLabels"] == "x" and matrix["root_id"] == "7"
    assert read_electrical_matrix_data(matrix_payload, 0, len(matrix_payload) - 1, matrix_schema) is None
    vector_names: tuple[str, ...] = ("cap_P", "cap_Qmn", "cap_Qmx", "cap_Ppu", "cap_Qmnpu", "cap_Qmxpu",
                                     "volevel", "volevelpu", "psetpoin", "psetpoinpu")
    matrix_names_qlim: tuple[str, ...] = ("MatrixQmax", "MatQmaxpu", "MatrixQmin", "MatQminpu")
    fields: list[Field] = [Field(name, 300, 0, 0) for name in vector_names]
    fields.extend(Field(name, 301, 0, 0) for name in matrix_names_qlim)
    fields.extend((Field("desc", 302, 0, 0), Field("dataExtBlob", 303, 0, 0), Field("root_id", 400, 0, 0),
                   Field("fold_id", 400, 0, 0), Field("charact", 500, 0, 0)))
    schema: Schema = Schema("IntQlim", fields)
    payload: bytes = struct.pack("<I2d", 2, 10.0, 20.0) + struct.pack("<I2d", 2, -2.0, -3.0)
    payload += struct.pack("<I2d", 2, 2.0, 3.0) + bytes(28) + bytes(32) + bytes(8) + struct.pack("<Q", 0)
    decoded: dict[str, object] | None = read_electrical_matrix_data(payload, 0, len(payload), schema)
    assert decoded is not None and decoded["cap_P"] == [10.0, 20.0]
    assert decoded["cap_Qmn"] == [-2.0, -3.0] and decoded["cap_Qmx"] == [2.0, 3.0]
    assert read_electrical_matrix_data(payload, 0, len(payload) - 1, schema) is None


def test_plot_series_and_presentation_round_trip(tmp_path: Path) -> None:
    """Retain curve arrays, result references, title and plot ownership.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    numeric: tuple[str, ...] = ("curveTableVisible", "curveTableNormalise", "curveTableNormValue", "curveTableAxisIndexY",
                                "curveTableNormaliseX", "curveTableNormValueX", "curveTableAxisIndexX", "curveTableColor",
                                "curveTableLineStyle", "curveTableLineWidth", "curveTableSampleMarker", "curveTableShape",
                                "curveTableFillStyle")
    text_arrays: tuple[str, ...] = ("curveVariableStore", "curveAngleStore", "curveVariableStoreX", "curveTableLabel")
    refs: tuple[str, ...] = ("curveTableResultFile", "curveTableElement", "curveFunctionStore", "curveTableElementX",
                             "discreteBarAxisElements")
    fields: list[Field] = [Field(name, 300, 0, 0) for name in numeric]
    fields.extend(Field(name, 302, 0, 0) for name in ("harmonicStandard", "harmonicLimits"))
    fields.extend(Field(name, 306, 0, 0) for name in text_arrays)
    fields.append(Field("dataExtBlob", 303, 0, 0))
    fields.extend(Field(name, 400, 0, 0) for name in ("root_id", "fold_id", "userSelectedResultFile",
                                                      "discreteBarAxisPath", "colourPalette"))
    fields.extend(Field(name, 401, 0, 0) for name in refs)
    fields.extend((Field("charact", 500, 0, 0), Field("Internals", 500, 0, 0)))
    schema: Schema = Schema("PltDataseries", fields)
    payload: bytes = struct.pack("<I2d", 2, 1.0, 0.0) + bytes(48) + struct.pack("<I", 3) + b"a\nb" + bytes(4)
    payload += struct.pack("<II", 2, 3) + b"m:u" + struct.pack("<I", 0) + bytes(12)
    payload += struct.pack("<IQQQQIQQ", 0, 7, 8, 0, 0, 2, 9, 0) + bytes(16)
    decoded: dict[str, object] | None = read_plot_data(payload, 0, len(payload), schema)
    assert decoded is not None and decoded["curveTableVisible:1"] == 0.0 and decoded["harmonicStandard:1"] == "b"
    assert decoded["curveVariableStore:0"] == "m:u" and decoded["curveVariableStore:1"] == ""
    assert decoded["curveTableResultFile:0"] == "9" and decoded["curveTableResultFile:1"] == ""
    older_fields: list[Field] = [Field(name, 300, 0, 0) for name in numeric]
    older_fields.extend(Field(name, 302, 0, 0) for name in text_arrays)
    older_fields.extend(Field(name, 302, 0, 0) for name in ("harmonicStandard", "harmonicLimits"))
    older_fields.append(Field("dataExtBlob", 303, 0, 0))
    older_fields.extend(Field(name, 400, 0, 0) for name in ("root_id", "fold_id", "userSelectedResultFile", "discreteBarAxisPath", "colourPalette"))
    older_fields.extend(Field(name, 401, 0, 0) for name in refs)
    older_fields.extend((Field("charact", 500, 0, 0), Field("Internals", 500, 0, 0)))
    older_schema: Schema = Schema("PltDataseries", older_fields)
    older_payload: bytes = (struct.pack("<I2d", 2, 1.0, 0.0) + bytes(48) + struct.pack("<I", 4) + b"m:u\n"
                            + bytes(12) + struct.pack("<I", 3) + b"a\nb" + bytes(4)
                            + struct.pack("<IQQQQIQQ", 0, 7, 8, 0, 0, 2, 9, 0) + bytes(16))
    older: dict[str, Any] | None = read_plot_data(older_payload, 0, len(older_payload), older_schema)
    assert older is not None and older["curveVariableStore:0"] == "m:u" and older["curveVariableStore:1"] == ""
    assert older["harmonicStandard:1"] == "b" and older["curveTableResultFile:0"] == "9"
    assert read_plot_data(older_payload[:-1], 0, len(older_payload) - 1, older_schema) is None
    assert read_plot_data(payload, 0, len(payload) - 1, schema) is None
    title_schema: Schema = Schema("PltTitle", [Field("titleString", 302, 0, 0), Field("dataExtBlob", 303, 0, 0),
                                               Field("root_id", 400, 0, 0), Field("fold_id", 400, 0, 0),
                                               Field("charact", 500, 0, 0), Field("Internals", 500, 0, 0)])
    title_payload: bytes = struct.pack("<I", 3) + b"a\nb" + struct.pack("<IQ", 0, 7)
    title_fields: dict[str, object] | None = read_plot_presentation(title_payload, 0, len(title_payload), title_schema)
    assert title_fields is not None and title_fields["titleString:1"] == "b" and title_fields["root_id"] == "7"
    circuit: DgsCircuit = DgsCircuit()
    series: dgs_dev.PltDataseries = dgs_dev.PltDataseries()
    series.ID = "1"
    series.curveTableVisible = [1.0, 0.0]
    series.curveVariableStore = ["m:u", ""]
    series.curveTableResultFile = ["9", None]
    series.harmonicStandard = "a\nb"
    circuit.pltdataseries.append(series)
    title: dgs_dev.PltTitle = dgs_dev.PltTitle()
    title.ID = "2"
    title.titleString = "Title\nother"
    circuit.plttitles.append(title)
    plot: dgs_dev.PltLinebarplot = dgs_dev.PltLinebarplot()
    plot.ID = "3"
    circuit.pltlinebarplots.append(plot)
    legend: dgs_dev.PltLegend = dgs_dev.PltLegend()
    legend.ID = "4"
    circuit.pltlegends.append(legend)
    destination: Path = tmp_path / "plot_series.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.pltdataseries[0].curveTableVisible == [1.0, 0.0]
    assert restored.pltdataseries[0].curveVariableStore == ["m:u", ""]
    assert restored.pltdataseries[0].curveTableResultFile == ["9", None]
    assert restored.pltdataseries[0].harmonicStandard == "a\nb" and restored.plttitles[0].titleString == "Title\nother"
    assert restored.pltlinebarplots[0].ID == "3" and restored.pltlegends[0].ID == "4"


def test_electrical_types_round_trip(tmp_path: Path) -> None:
    """Retain tap values, type metadata and electrical characteristic fields.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    names: list[tuple[str, int]] = [("sectaps", 300), ("typemetadata_version", 302),
                                    ("typemetadata_key", 302), ("typemetadata_changeLog", 302), ("desc", 302),
                                    ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                    ("doc_id", 400), ("charact", 500)]
    schema: Schema = Schema("TypVtsec", [Field(name, kind, 0, 0) for name, kind in names])
    payload: bytes = struct.pack("<I2d", 2, 0.5, 1.0) + bytes(12) + struct.pack("<I", 3) + b"a\nb"
    payload += struct.pack("<IQQ", 0, 7, 8)
    decoded: dict[str, object] | None = read_electrical_type_data(payload, 0, len(payload), schema)
    assert decoded is not None and decoded["sectaps:0"] == 0.5 and decoded["sectaps:1"] == 1.0
    assert decoded["desc:1"] == "b" and decoded["root_id"] == "7" and decoded["doc_id"] == "8"
    assert read_electrical_type_data(payload, 0, len(payload) - 1, schema) is None
    assert read_electrical_type_data(struct.pack("<I", 0xffffffff) + payload[4:], 0, len(payload), schema) is None
    circuit: DgsCircuit = DgsCircuit()
    characteristic: dgs_dev.ChaPol = dgs_dev.ChaPol()
    characteristic.ID = "1"
    characteristic.a = 1.25
    characteristic.desc = "a\nb"
    circuit.chapols.append(characteristic)
    voltage_type: dgs_dev.TypVtsec = dgs_dev.TypVtsec()
    voltage_type.ID = "2"
    voltage_type.sectaps = [0.5, 1.0]
    voltage_type.doc_id = "8"
    circuit.typvtsecs.append(voltage_type)
    bar_type: dgs_dev.TypBar = dgs_dev.TypBar()
    bar_type.ID = "3"
    bar_type.uknom = 220.0
    bar_type.pStoch = "9"
    circuit.typbars.append(bar_type)
    destination: Path = tmp_path / "electrical_types.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.chapols[0].a == 1.25 and restored.chapols[0].desc == "a\nb"
    assert restored.typvtsecs[0].sectaps == [0.5, 1.0] and restored.typvtsecs[0].doc_id == "8"
    assert restored.typbars[0].uknom == 220.0 and restored.typbars[0].pStoch == "9"


def test_distance_fault_direction_round_trip(tmp_path: Path) -> None:
    """Retain distance, fault detector and directional settings with type links.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    schema: Schema = Schema("RelSeldir", [Field("dataExtBlob", 303, 0, 0), Field("root_id", 400, 0, 0),
                                         Field("fold_id", 400, 0, 0), Field("typ_id", 400, 0, 0),
                                         Field("charact", 500, 0, 0)])
    payload: bytes = struct.pack("<IQQ", 0, 7, 8)
    assert read_relay_references(payload, 0, len(payload), schema, set()) == {"root_id": "7", "typ_id": "8"}
    assert read_relay_references(payload, 0, len(payload) - 1, schema, set()) is None
    circuit: DgsCircuit = DgsCircuit()
    distance: dgs_dev.RelDispspoly = dgs_dev.RelDispspoly()
    distance.ID = "1"
    distance.typ_id = "2"
    distance.Rtilt = 1.25
    circuit.reldispspolys.append(distance)
    distance_type: dgs_dev.TypDispspoly = dgs_dev.TypDispspoly()
    distance_type.ID = "2"
    distance_type.Ts = 0.5
    circuit.typdispspolys.append(distance_type)
    fault: dgs_dev.RelFdetabb = dgs_dev.RelFdetabb()
    fault.ID = "3"
    fault.typ_id = "4"
    fault.X1PE = 2.5
    circuit.relfdetabbs.append(fault)
    fault_type: dgs_dev.TypFdetabb = dgs_dev.TypFdetabb()
    fault_type.ID = "4"
    fault_type.rX1PE = "X1;PE"
    circuit.typfdetabbs.append(fault_type)
    directional: dgs_dev.RelSeldir = dgs_dev.RelSeldir()
    directional.ID = "5"
    directional.typ_id = "6"
    directional.phi = 30.0
    circuit.relseldirs.append(directional)
    directional_type: dgs_dev.TypSeldir = dgs_dev.TypSeldir()
    directional_type.ID = "6"
    directional_type.rphi = "phi"
    circuit.typseldirs.append(directional_type)
    destination: Path = tmp_path / "protection.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.reldispspolys[0].typ_id == "2" and restored.reldispspolys[0].Rtilt == 1.25
    assert restored.typdispspolys[0].Ts == 0.5 and restored.relfdetabbs[0].X1PE == 2.5
    assert restored.typfdetabbs[0].rX1PE == "X1;PE" and restored.relseldirs[0].typ_id == "6"
    assert restored.relseldirs[0].phi == 30.0 and restored.typseldirs[0].rphi == "phi"


def test_arrangement_states_and_round_trip(tmp_path: Path) -> None:
    """Decode ordered switch states and retain references in a DGS round-trip.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    names: list[tuple[str, int]] = [("desc", 302), ("dataExtBlob", 303), ("root_id", 400),
                                    ("fold_id", 400), ("pSubstat", 400), ("pOpd", 402), ("charact", 500)]
    schema: Schema = Schema("IntRunarrange", [Field(name, kind, 0, 0) for name, kind in names])
    label: bytes = b"ElmCoup;on_off,i\nStaSwitch;on_off,i"
    payload: bytes = struct.pack("<I", 3) + b"a\nb" + struct.pack("<IQQiII", 0, 7, 8, -1, 100, len(label)) + label
    payload += struct.pack("<IQQ", 2, 9, 0) + struct.pack("<IHiIHi", 6, 0, 1, 6, 0, 0) + bytes(8)
    fields: dict[str, object] | None = read_arrangement_data(payload, 0, len(payload), schema)
    assert fields is not None and fields["pSubstat"] == "8" and fields["pOpd:0"] == "9"
    assert fields["pOpd:1"] == "" and fields["pOpd_on_off"] == [1, 0]
    assert read_arrangement_data(payload, 0, len(payload) - 1, schema) is None
    assert read_arrangement_data(payload.replace(label, b"X" * len(label)), 0, len(payload), schema) is None
    circuit: DgsCircuit = DgsCircuit()
    arrangement: dgs_dev.IntRunarrange = dgs_dev.IntRunarrange()
    arrangement.ID = "1"
    arrangement.desc = "a\nb"
    arrangement.pSubstat = "8"
    arrangement.pOpd = ["9", None]
    arrangement.pOpd_on_off = [1, 0]
    circuit.intrunarranges.append(arrangement)
    destination: Path = tmp_path / "arrangement.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.intrunarranges[0].desc == arrangement.desc and restored.intrunarranges[0].pOpd == ["9", None]
    assert not restored.intrunarranges[0].pOpd_on_off


def test_plot_data_and_round_trip(tmp_path: Path) -> None:
    """Preserve plot curve vectors, position, text and sparse references.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    numeric: tuple[str, ...] = ("Color", "Style", "Width", "Height", "Brush", "dIsNom", "dValNom", "cIdx")
    texts: tuple[str, ...] = ("Variable", "Objectx", "Variablex", "userdesc", "descx", "fullLimits")
    references: tuple[str, ...] = ("ResFile", "funObj", "Elements", "pObjs")
    fields: list[Field] = [Field("Position", 202, 4, 0)]
    fields.extend(Field(name, 300, 0, 16) for name in numeric)
    fields.extend(Field(name, 302, 0, 0) for name in texts)
    fields.extend(Field(name, 400, 0, 0) for name in ("root_id", "fold_id", "typ_id", "pObjx", "vPath", "commonResults"))
    fields.extend(Field(name, 401, 0, 0) for name in references)
    fields.extend((Field("charact", 500, 0, 0), Field("Utils", 500, 0, 0)))
    schema: Schema = Schema("VisPlot", fields)
    payload: bytes = struct.pack("<4fI2d", 1, 2, 3, 4, 2, 5, 6) + bytes(28)
    payload += struct.pack("<I", 3) + b"P\nQ" + bytes(20)
    payload += struct.pack("<QQQQQIQQ", 7, 8, 0, 0, 0, 2, 9, 0) + bytes(12)
    decoded: dict[str, object] | None = read_plot_data(payload, 0, len(payload), schema)
    assert decoded is not None and decoded["Position:2"] == 3.0 and decoded["Color:1"] == 6.0
    assert decoded["Variable:1"] == "Q" and decoded["root_id"] == "7" and decoded["ResFile:0"] == "9"
    assert read_plot_data(payload, 0, len(payload) - 1, schema) is None
    circuit: DgsCircuit = DgsCircuit()
    plot: dgs_dev.VisPlot = dgs_dev.VisPlot()
    plot.ID = "1"
    plot.Position = [1.0, 2.0, 3.0, 4.0]
    plot.Color = [5.0, 6.0]
    plot.Variable = "P\nQ"
    plot.ResFile = ["9", None]
    circuit.visplots.append(plot)
    xy: dgs_dev.VisXyplot = dgs_dev.VisXyplot()
    xy.ID = "2"
    xy.Position = [0.0, 1.0, 2.0, 3.0]
    xy.x_min = [0.5]
    xy.xVar = "m:u"
    xy.pyObj = ["12", None]
    circuit.visxyplots.append(xy)
    destination: Path = tmp_path / "plots.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.visplots[0].Position == plot.Position and restored.visplots[0].Color == plot.Color
    assert restored.visplots[0].Variable == plot.Variable and restored.visplots[0].ResFile == ["9", None]
    assert restored.visxyplots[0].x_min == [0.5] and restored.visxyplots[0].xVar == "m:u"
    assert restored.visxyplots[0].pyObj == ["12", None]
    oversized: dgs_dev.VisPlot = dgs_dev.VisPlot.parse_line("1000000000;1000000000", {"Position:SIZEROW": 0, "Color:SIZEROW": 1})
    assert not oversized.Position and not oversized.Color
    sparse: dgs_dev.VisPlot = dgs_dev.VisPlot.parse_line("1", {"Color:999999999": 0})
    assert not sparse.Color
    fractional: dgs_dev.VisPlot = dgs_dev.VisPlot.parse_line("1000000000.5", {"Color:SIZEROW": 0})
    assert not fractional.Color


def test_plot_settings_round_trip(tmp_path: Path) -> None:
    """Preserve plot layout fields and validate their source-object tail.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    schema: Schema = Schema("SetVilytaxis", [Field("dataExtBlob", 303, 0, 0), Field("root_id", 400, 0, 0),
                                             Field("fold_id", 400, 0, 0), Field("charact", 500, 0, 0)])
    payload: bytes = struct.pack("<IQ", 0, 7)
    assert read_relay_references(payload, 0, len(payload), schema, set()) == {"root_id": "7"}
    assert read_relay_references(payload, 0, len(payload) - 1, schema, set()) is None
    assert read_relay_references(b"\x01" + payload[1:], 0, len(payload), schema, set()) is None
    circuit: DgsCircuit = DgsCircuit()
    axis: dgs_dev.SetVilytaxis = dgs_dev.SetVilytaxis()
    axis.ID = "1"
    axis.fold_id = "4"
    axis.root_id = "7"
    axis.Ticks = 5
    axis.DistText = 1.5
    circuit.setvilytaxes.append(axis)
    plot: dgs_dev.SetVilytplot = dgs_dev.SetVilytplot()
    plot.ID = "2"
    plot.fold_id = "4"
    plot.ColorMain = 3
    circuit.setvilytplots.append(plot)
    value: dgs_dev.SetVilytvalue = dgs_dev.SetVilytvalue()
    value.ID = "3"
    value.Precision = 4
    circuit.setvilytvalues.append(value)
    destination: Path = tmp_path / "plot_settings.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.setvilytaxes[0].root_id == "7" and restored.setvilytaxes[0].fold_id == "4"
    assert restored.setvilytaxes[0].Ticks == 5 and restored.setvilytaxes[0].DistText == 1.5
    assert restored.setvilytplots[0].ColorMain == 3 and restored.setvilytvalues[0].Precision == 4


def test_pfd_identity_table() -> None:
    """Match persistent identities only after validating the complete ID table.

    :return: None.
    """
    header: bytes = struct.pack("<III", 25045, 1, 2)
    first: bytes = struct.pack("<QI", 7, 5) + b"first"
    second: bytes = struct.pack("<QI", 8, 6) + b"second"
    table: bytes = header + first + second
    assert read_pfd_identity_table(table, 0, {7, 8}, {8, 9}) == {8: "second"}
    assert read_pfd_identity_table(table, 0, {7}, {7}) is None
    assert read_pfd_identity_table(table[:-1], 0, {7, 8}, {7}) is None
    duplicate: bytes = header + first + struct.pack("<QI", 7, 6) + b"second"
    assert read_pfd_identity_table(duplicate, 0, {7, 8}, {7}) is None
    assert read_pfd_identity_table(struct.pack("<III", 24037, 1, 2) + first + second, 0, {7, 8}, {7}) == {7: "first"}


def test_pfd_library_identity_and_hierarchy_match() -> None:
    """Reject external library matches with a wrong identity or hierarchy.

    :return: None.
    """
    records: list[dict[str, Any]] = [
        {"id": 1, "parent_id": 0, "class_name": "IntLibrary", "attributes": {"loc_name": "Lib"}},
        {"id": 2, "parent_id": 1, "class_name": "IntFolder", "attributes": {"loc_name": "Dynamics"}},
        {"id": 3, "parent_id": 2, "class_name": "BlkDef", "attributes": {"loc_name": "Model"}},
    ]
    path: str = "#database#identity;Database.IntFolder\\Lib.IntLibrary\\Dynamics.IntFolder\\Model.BlkDef"
    assert match_pfd_library_references({"3": path}, records, {3: "identity"}) == {3}
    assert not match_pfd_library_references({"3": path}, records, {3: "different"})
    assert not match_pfd_library_references({"3": path.replace("Dynamics.IntFolder", "Other.IntFolder")},
                                             records, {3: "identity"})
    assert not match_pfd_library_references({"3": path.replace("Model.BlkDef", "Model.BlkSlot")},
                                             records, {3: "identity"})
    assert not match_pfd_library_references({"bad": path}, records, {3: "identity"})


def test_pfd_library_subtree_requires_closed_references() -> None:
    """Reject library subtrees with collisions or dangling core block links.

    :return: None.
    """
    root_fields: list[Field] = [Field("root_id", 400, 0, 0), Field("fold_id", 400, 0, 8),
                                Field("configScript", 400, 0, 16), Field("contents", 500, 0, 24)]
    child_fields: list[Field] = [Field("root_id", 400, 0, 0), Field("fold_id", 400, 0, 8),
                                 Field("typ_id", 400, 0, 16), Field("charact", 500, 0, 24)]
    schemas: dict[int, Schema] = {1: Schema("BlkDef", root_fields), 2: Schema("BlkRef", child_fields)}
    data: bytes = struct.pack("<IQQIQQ", 16, 0, 2, 16, 0, 1)
    records: dict[int, dict[str, Any]] = {
        1: {"id": 1, "class_id": 1, "class_name": "BlkDef", "offset": 4},
        2: {"id": 2, "class_id": 2, "class_name": "BlkRef", "offset": 24},
    }
    children: dict[int, list[int]] = {1: [2]}
    assert collect_pfd_library_subtree(data, schemas, records, children, 1, set(), {1, 2}) == {1, 2}
    assert collect_pfd_library_subtree(data, schemas, records, children, 1, {2}, {1, 2}) is None
    dangling: bytes = struct.pack("<IQQIQQ", 16, 0, 3, 16, 0, 1)
    assert collect_pfd_library_subtree(dangling, schemas, records, children, 1, set(), {1, 2, 3}) is None


def test_pfd_library_resolution_and_collision() -> None:
    """Attach an identity-matched definition and reject an ID collision.

    :return: None.
    """
    fixed: list[Field] = [Field("loc_name", 200, 7, 0)]
    root_fields: list[Field] = [Field("loc_name", 200, 7, 0), Field("root_id", 400, 0, 8),
                                Field("fold_id", 400, 0, 16), Field("configScript", 400, 0, 24),
                                Field("contents", 500, 0, 32)]
    ref_fields: list[Field] = [Field("loc_name", 200, 7, 0), Field("root_id", 400, 0, 8),
                               Field("fold_id", 400, 0, 16), Field("typ_id", 400, 0, 24),
                               Field("charact", 500, 0, 32)]
    schemas: dict[int, Schema] = {1: Schema("IntLibrary", fixed), 2: Schema("IntFolder", fixed),
                                  3: Schema("BlkDef", root_fields), 4: Schema("BlkRef", ref_fields)}
    data: bytes = (struct.pack("<I", 8) + b"Lib\x00\x00\x00\x00\x00" +
                   struct.pack("<I", 8) + b"Dyn\x00\x00\x00\x00\x00" +
                   struct.pack("<I", 24) + b"Model\x00\x00\x00" + struct.pack("<QQ", 0, 0) +
                   struct.pack("<I", 24) + b"Ref\x00\x00\x00\x00\x00" + struct.pack("<QQ", 0, 12))
    records: list[dict[str, Any]] = [
        {"id": 10, "parent_id": 0, "class_id": 1, "class_name": "IntLibrary", "offset": 4,
         "attributes": {"loc_name": "Lib"}},
        {"id": 11, "parent_id": 10, "class_id": 2, "class_name": "IntFolder", "offset": 16,
         "attributes": {"loc_name": "Dyn"}},
        {"id": 12, "parent_id": 11, "class_id": 3, "class_name": "BlkDef", "offset": 28,
         "attributes": {"loc_name": "Model"}},
        {"id": 13, "parent_id": 12, "class_id": 4, "class_name": "BlkRef", "offset": 56,
         "attributes": {"loc_name": "Ref"}},
    ]
    data += (struct.pack("<III", 25045, 1, 4) + struct.pack("<QI", 10, 5) + b"libid" +
             struct.pack("<QI", 11, 8) + b"folderid" + struct.pack("<QI", 12, 7) + b"modelid" +
             struct.pack("<QI", 13, 5) + b"refid")
    external: str = "#database#modelid;Database.IntFolder\\Lib.IntLibrary\\Dyn.IntFolder\\Model.BlkDef"
    circuit: DgsCircuit = DgsCircuit()
    circuit.pfd_external_references["12"] = external
    resolve_pfd_library_objects(circuit, {100}, data, schemas, records)
    assert circuit.pfd_resolved_external_references == {"12"}
    assert len(circuit.blkdefs) == 1 and circuit.blkdefs[0].ID == "12"
    assert len(circuit.blkrefs) == 1 and circuit.blkrefs[0].typ_id == "12"
    assert any(folder.ID == "11" for folder in circuit.intfolders)
    collision: DgsCircuit = DgsCircuit()
    collision.pfd_external_references["12"] = external
    resolve_pfd_library_objects(collision, {13}, data, schemas, records)
    assert not collision.pfd_resolved_external_references and not collision.blkdefs


def test_external_reference_table() -> None:
    """Retain named and unnamed external references and reject truncated tables.

    :return: None.
    """
    schema: Schema = Schema("IntPrj", [Field("loc_name", 200, 80, 0)])
    path: bytes = "Database.IntFolder\\Red eléctrica.ElmNet".encode("utf-8")
    payload: bytes = struct.pack("<IQI", 1, 7, 3) + b"abc" + struct.pack("<IIQI", 0, 2, 8, len(path))
    payload += path + struct.pack("<QIII", 9, 0, 1, 6) + b"IntPrj"
    references: dict[str, str] | None = read_external_reference_table(payload, 0, {1: schema})
    assert references == {"8": path.decode("utf-8"), "9": ""}
    assert read_external_reference_table(payload[:-1], 0, {1: schema}) is None
    assert read_external_reference_table(struct.pack("<I", 0xffffffff) + payload[4:], 0, {1: schema}) is None


def test_result_references_and_round_trip(tmp_path: Path) -> None:
    """Preserve result references, empty slots and text while checking the trailer.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    names: list[tuple[str, int]] = [("desc", 302), ("cases", 302), ("header", 302), ("f_name", 307),
                                    ("f_pcl", 307), ("dataExtBlob", 303), ("root_id", 400),
                                    ("fold_id", 400), ("pResElm", 400), ("pResElm2", 400),
                                    ("dbOdbcSettings", 400), ("pXObjs", 401), ("pObjs", 401),
                                    ("pObjects", 402), ("pXObjects", 402), ("charact", 500), ("contents", 500)]
    schema: Schema = Schema("ElmRes", [Field(name, kind, 0, 0) for name, kind in names])
    payload: bytes = struct.pack("<I", 3) + b"a\nb" + bytes(20) + struct.pack("<QQQQ", 7, 8, 0, 0)
    payload += struct.pack("<IQI", 1, 10, 0)
    payload += struct.pack("<iII", -1, 100, 1) + b"X" + struct.pack("<IQQ", 2, 9, 0) + bytes(16)
    payload += struct.pack("<iIII", -1, 100, 0, 0)
    fields: dict[str, object] | None = read_result_data(payload, 0, len(payload), schema)
    assert fields is not None and fields["desc:1"] == "b" and fields["pXObjs:0"] == "10"
    assert fields["pObjects_label"] == "X" and fields["pObjects:0"] == "9" and fields["pObjects:1"] == ""
    older_schema: Schema = Schema("ElmRes", [Field(name, kind, 0, 0) for name, kind in names if name != "dbOdbcSettings"])
    older_payload: bytes = payload[:27] + payload[27:51] + payload[59:]
    older_fields: dict[str, Any] | None = read_result_data(older_payload, 0, len(older_payload), older_schema)
    assert older_fields is not None and older_fields["pResElm"] == "8" and older_fields["pObjects:0"] == "9"
    assert "dbOdbcSettings" not in older_fields and read_result_data(older_payload[:-1], 0, len(older_payload) - 1, older_schema) is None
    assert read_result_data(payload, 0, len(payload) - 1, schema) is None
    corrupted: bytes = payload[:-17] + b"\x01" + payload[-16:]
    assert read_result_data(corrupted, 0, len(corrupted), schema) is None
    circuit: DgsCircuit = DgsCircuit()
    result: dgs_dev.ElmRes = dgs_dev.ElmRes()
    result.ID = "1"
    result.desc = "a\nb"
    result.pXObjs = ["10"]
    result.pObjects = ["9", None]
    circuit.elmresults.append(result)
    destination: Path = tmp_path / "result.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.elmresults[0].desc == "a\nb" and restored.elmresults[0].pXObjs == ["10"]
    assert restored.elmresults[0].pObjects == ["9", None]


def test_outage_and_sampling_round_trip(tmp_path: Path) -> None:
    """Preserve outage state, sparse references, and sampling type links.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    names: list[tuple[str, int]] = [("IntState", 300), ("dataExtBlob", 303), ("root_id", 400),
                                    ("fold_id", 400), ("pCase", 400), ("Elms", 401), ("Nodes", 401),
                                    ("Couplers", 401), ("CouplersClose", 401), ("Faults", 401),
                                    ("pSWSC", 401), ("charact", 500), ("contents", 500)]
    schema: Schema = Schema("ComOutage", [Field(name, kind, 0, 0) for name, kind in names])
    payload: bytes = struct.pack("<I2dIQQIQQ", 2, 1.0, 0.0, 0, 7, 8, 2, 9, 0)
    payload += struct.pack("<I", 1) + struct.pack("<Q", 10) + bytes(16)
    fields: dict[str, object] | None = read_outage_data(payload, 0, len(payload), schema)
    assert fields is not None and fields["root_id"] == "7" and fields["pCase"] == "8"
    assert fields["Elms:0"] == "9" and fields["Elms:1"] == "" and fields["Nodes:0"] == "10"
    assert read_outage_data(payload, 0, len(payload) - 1, schema) is None
    assert read_outage_data(struct.pack("<I", 0xffffffff) + payload[4:], 0, len(payload), schema) is None
    circuit: DgsCircuit = DgsCircuit()
    outage: dgs_dev.ComOutage = dgs_dev.ComOutage()
    outage.ID = "1"
    outage.pCase = "8"
    outage.IntState = [1.0, 0.0]
    outage.Elms = ["9", None]
    outage.Nodes = ["10"]
    circuit.comoutages.append(outage)
    sample: dgs_dev.ElmSamp = dgs_dev.ElmSamp()
    sample.ID = "2"
    sample.typ_id = "11"
    sample.nphase = 3
    circuit.elmsamps.append(sample)
    destination: Path = tmp_path / "outage.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.comoutages[0].IntState == [1.0, 0.0] and restored.comoutages[0].Elms == ["9", None]
    assert restored.comoutages[0].Nodes == ["10"] and restored.comoutages[0].pCase == "8"
    assert restored.elmsamps[0].typ_id == "11" and restored.elmsamps[0].nphase == 3


def test_differential_protection_round_trip(tmp_path: Path) -> None:
    """Retain differential and fault detector settings and their references.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    names: list[tuple[str, int]] = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                    ("pIref", 400), ("ptref", 400), ("charact", 500)]
    schema: Schema = Schema("TypBiasidiff", [Field(name, kind, 0, 0) for name, kind in names])
    payload: bytes = struct.pack("<IQQQ", 0, 7, 8, 9)
    assert read_relay_references(payload, 0, len(payload), schema, {7}) == {
        "root_id": "7", "pIref": "8", "ptref": "9"}
    assert read_relay_references(payload, 0, len(payload), schema, set()) == {
        "root_id": "7", "pIref": "8", "ptref": "9"}
    assert read_relay_references(payload, 0, len(payload) - 1, schema, {7}) is None
    circuit: DgsCircuit = DgsCircuit()
    differential: dgs_dev.RelBiasidiff = dgs_dev.RelBiasidiff()
    differential.ID = "1"
    differential.typ_id = "2"
    differential.Idiff = 1.25
    differential.root_id = "7"
    circuit.relbiasidiffs.append(differential)
    differential_type: dgs_dev.TypBiasidiff = dgs_dev.TypBiasidiff()
    differential_type.ID = "2"
    differential_type.pIref = "8"
    differential_type.ptref = "9"
    differential_type.rIdiff = "Idiff; setting"
    circuit.typbiasidiffs.append(differential_type)
    detector: dgs_dev.RelFdetsie = dgs_dev.RelFdetsie()
    detector.ID = "3"
    detector.typ_id = "4"
    detector.Ieg = 0.3
    circuit.relfdetsies.append(detector)
    detector_type: dgs_dev.TypFdetsie = dgs_dev.TypFdetsie()
    detector_type.ID = "4"
    detector_type.rIeg = "Ieg"
    circuit.typfdetsies.append(detector_type)
    destination: Path = tmp_path / "differential.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.relbiasidiffs[0].typ_id == "2" and restored.relbiasidiffs[0].Idiff == 1.25
    assert restored.relbiasidiffs[0].root_id == "7"
    assert restored.typbiasidiffs[0].pIref == "8" and restored.typbiasidiffs[0].rIdiff == "Idiff; setting"
    assert restored.relfdetsies[0].typ_id == "4" and restored.relfdetsies[0].Ieg == 0.3
    assert restored.typfdetsies[0].rIeg == "Ieg"


def test_recloser_fields_and_round_trip(tmp_path: Path) -> None:
    """Preserve recloser matrices, block names and source references.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    names: list[tuple[str, int]] = [("ilogicpos", 301), ("blockid", 302), ("dataExtBlob", 303),
                                    ("root_id", 400), ("fold_id", 400), ("prefblock", 400), ("charact", 500)]
    schema: Schema = Schema("TypRecl", [Field(name, kind, 0, 0) for name, kind in names])
    payload: bytes = struct.pack("<II4dI", 2, 2, 4.0, 5.0, 6.0, 7.0, 8) + b"Z1\nZ2;X\n"
    payload += struct.pack("<IQQ", 0, 7, 9)
    decoded: dict[str, object] | None = read_recloser_data(payload, 0, len(payload), schema)
    assert decoded is not None and decoded["ilogicpos:1:0"] == 6.0
    assert decoded["blockid:1"] == "Z2;X" and decoded["prefblock"] == "9" and decoded["root_id"] == "7"
    assert read_recloser_data(payload, 0, len(payload) - 1, schema) is None
    assert read_recloser_data(struct.pack("<II", 0xffffffff, 2) + payload[8:], 0, len(payload), schema) is None
    relay_schema: Schema = Schema("RelRecl", [Field(name, kind, 0, 0) for name, kind in
                                               [("ilogic", 301), ("dataExtBlob", 303), ("root_id", 400),
                                                ("fold_id", 400), ("typ_id", 400), ("charact", 500)]])
    relay_payload: bytes = struct.pack("<II2dIQQ", 1, 2, 1.0, 2.0, 0, 0, 42)
    relay_fields: dict[str, object] | None = read_recloser_data(relay_payload, 0, len(relay_payload), relay_schema)
    assert relay_fields is not None and relay_fields["typ_id"] == "42" and relay_fields["ilogic:0:1"] == 2.0
    circuit: DgsCircuit = DgsCircuit()
    relay: dgs_dev.RelRecl = dgs_dev.RelRecl()
    relay.ID = "1"
    relay.typ_id = "42"
    relay.ilogic = [[1.0, 2.0], [3.0, 4.0]]
    circuit.relrecls.append(relay)
    relay_type: dgs_dev.TypRecl = dgs_dev.TypRecl()
    relay_type.ID = "42"
    relay_type.ilogicpos = [[4.0, 5.0], [6.0, 7.0]]
    relay_type.blockid = "Z1\nZ2;X\n"
    relay_type.prefblock = "9"
    circuit.typrecls.append(relay_type)
    destination: Path = tmp_path / "recloser.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.relrecls[0].ilogic == relay.ilogic and restored.relrecls[0].typ_id == "42"
    assert restored.typrecls[0].ilogicpos == relay_type.ilogicpos
    assert restored.typrecls[0].blockid == relay_type.blockid and restored.typrecls[0].prefblock == "9"


def test_selection_fields_and_round_trip(tmp_path: Path) -> None:
    """Preserve filter expressions and sparse monitor reference arrays.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    names: list[tuple[str, int]] = [("root_id", 400), ("fold_id", 400), ("mon_ptrs", 401),
                                    ("charact", 500), ("contents", 500)]
    schema: Schema = Schema("IntMonsel", [Field(name, kind, 0, 0) for name, kind in names])
    payload: bytes = struct.pack("<QIQQQ", 7, 3, 8, 0, 9)
    fields: dict[str, object] | None = read_selection_data(payload, 0, len(payload), schema)
    assert fields == {"root_id": "7", "mon_ptrs:SIZEROW": 3, "mon_ptrs:0": "8",
                      "mon_ptrs:1": "", "mon_ptrs:2": "9"}
    assert read_selection_data(payload, 0, len(payload) - 1, schema) is None
    filter_names: list[tuple[str, int]] = [("objset", 302), ("expr", 302), ("sInFold", 302),
                                          ("ptrName", 302), ("dataExtBlob", 303), ("root_id", 400),
                                          ("fold_id", 400), ("pstart", 400), ("pGraphic", 400),
                                          ("cmpObj", 400), ("charact", 500), ("contents", 500)]
    filter_schema: Schema = Schema("SetFilt", [Field(name, kind, 0, 0) for name, kind in filter_names])
    expression: bytes = "{e:uknom=220}; ñ\nsecond".encode("utf-8")
    filter_payload: bytes = struct.pack("<I", 4) + b"*.Xx" + struct.pack("<I", len(expression)) + expression
    filter_payload += bytes(12) + struct.pack("<QQQQ", 0, 8, 0, 9)
    filter_fields: dict[str, object] | None = read_selection_data(filter_payload, 0, len(filter_payload), filter_schema)
    assert filter_fields is not None and filter_fields["expr:1"] == "second" and filter_fields["cmpObj"] == "9"
    older_names: list[tuple[str, int]] = [(name, kind) for name, kind in filter_names if name not in ("ptrName", "cmpObj")]
    older_schema: Schema = Schema("SetFilt", [Field(name, kind, 0, 0) for name, kind in older_names])
    older_payload: bytes = (struct.pack("<I", 4) + b"*.Xx" + struct.pack("<I", len(expression)) + expression
                            + bytes(8) + struct.pack("<QQQ", 0, 8, 9))
    older_fields: dict[str, Any] | None = read_selection_data(older_payload, 0, len(older_payload), older_schema)
    assert older_fields is not None and older_fields["expr:1"] == "second" and older_fields["pGraphic"] == "9"
    assert "ptrName:SIZEROW" not in older_fields and "cmpObj" not in older_fields
    assert read_selection_data(older_payload[:-1], 0, len(older_payload) - 1, older_schema) is None
    assert read_selection_data(filter_payload, 0, len(filter_payload) - 1, filter_schema) is None
    circuit: DgsCircuit = DgsCircuit()
    selection: dgs_dev.IntMonsel = dgs_dev.IntMonsel()
    selection.ID = "1"
    selection.mon_ptrs = ["8", None, "9"]
    circuit.intmonsels.append(selection)
    filt: dgs_dev.SetFilt = dgs_dev.SetFilt()
    filt.ID = "2"
    filt.objset = "*.Xx"
    filt.expr = expression.decode("utf-8")
    filt.cmpObj = "9"
    assert filt.ptrName is None
    circuit.setfilts.append(filt)
    selected: dgs_dev.SetSelect = dgs_dev.SetSelect()
    selected.ID = "3"
    selected.iused = 1
    circuit.setselects.append(selected)
    destination: Path = tmp_path / "selections.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.intmonsels[0].mon_ptrs == ["8", None, "9"]
    assert restored.setfilts[0].expr == filt.expr and restored.setfilts[0].cmpObj == "9"
    assert restored.setselects[0].iused == 1


def test_source_root_layout_and_round_trip(tmp_path: Path) -> None:
    """Retain variation source links and reject incomplete reference tails.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    schema: Schema = Schema("RelFrq", [Field("dataExtBlob", 303, 0, 0), Field("root_id", 400, 0, 0),
                                     Field("fold_id", 400, 0, 0), Field("typ_id", 400, 0, 0),
                                     Field("charact", 500, 0, 0)])
    payload: bytes = struct.pack("<I", 3) + b"abc" + struct.pack("<QQ", 4566851, 9)
    assert read_source_root(payload, 0, len(payload), schema) == 4566851
    assert read_source_root(payload, 0, len(payload) - 1, schema) is None
    assert read_source_root(struct.pack("<I", 0xffffffff) + payload[4:], 0, len(payload), schema) is None
    fixed_schema: Schema = Schema("SetVitxt", [Field("root_id", 400, 0, 0), Field("fold_id", 400, 0, 0),
                                             Field("format", 400, 0, 0), Field("charact", 500, 0, 0)])
    assert read_source_root(struct.pack("<QQ", 7, 8), 0, 16, fixed_schema) == 7
    circuit: DgsCircuit = DgsCircuit()
    relay: dgs_dev.RelFrq = dgs_dev.RelFrq()
    relay.ID = "4566949"
    relay.root_id = "4566851"
    circuit.relfrqs.append(relay)
    destination: Path = tmp_path / "variation.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.relfrqs[0].root_id == "4566851"


def test_scheme_round_trip(tmp_path: Path) -> None:
    """Retain scheme ownership, affected objects and planning metadata.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    scheme: dgs_dev.IntScheme = dgs_dev.IntScheme()
    scheme.ID = "1"
    scheme.iStartTime = 2 ** 60 + 3
    scheme.desc = "  historial; proyecto\nsegunda línea  "
    scheme.sRepres = "cambio de línea\n"
    circuit.intschemes.append(scheme)
    stage: dgs_dev.IntSstage = dgs_dev.IntSstage()
    stage.ID = "2"
    stage.fold_id = "1"
    stage.doc_id = "4"
    stage.InvCosts = 123.5
    stage.desc = "  etapa  "
    circuit.intsstages.append(stage)
    deletion: dgs_dev.IntSdel = dgs_dev.IntSdel()
    deletion.ID = "3"
    deletion.fold_id = "2"
    deletion.root_id = "4506726"
    circuit.intsdels.append(deletion)
    destination: Path = tmp_path / "schemes.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.intschemes[0].iStartTime == scheme.iStartTime
    assert restored.intschemes[0].desc == scheme.desc and restored.intschemes[0].sRepres == scheme.sRepres
    assert restored.intsstages[0].fold_id == "1" and restored.intsstages[0].doc_id == "4"
    assert restored.intsstages[0].InvCosts == 123.5 and restored.intsstages[0].desc == stage.desc
    assert restored.intsdels[0].fold_id == "2" and restored.intsdels[0].root_id == "4506726"


def test_scheme_fields() -> None:
    """Decode scheme roots and document references without requiring local targets.

    :return: None.
    """
    deletion_names: list[tuple[str, int]] = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                             ("charact", 500)]
    deletion_schema: Schema = Schema("IntSdel", [Field(name, kind, 0, 0) for name, kind in deletion_names])
    deletion_payload: bytes = struct.pack("<IQ", 0, 4506726)
    assert read_scheme_data(deletion_payload, 0, len(deletion_payload), deletion_schema) == {"root_id": "4506726"}
    assert read_scheme_data(deletion_payload, 0, len(deletion_payload) - 1, deletion_schema) is None
    stage_names: list[tuple[str, int]] = [("desc", 302), ("dataExtBlob", 303), ("root_id", 400),
                                          ("fold_id", 400), ("doc_id", 400), ("charact", 500), ("contents", 500)]
    stage_schema: Schema = Schema("IntSstage", [Field(name, kind, 0, 0) for name, kind in stage_names])
    description: bytes = "etapa ñ".encode("utf-8")
    stage_payload: bytes = struct.pack("<I", len(description)) + description + struct.pack("<IQQ", 0, 7, 8)
    assert read_scheme_data(stage_payload, 0, len(stage_payload), stage_schema) == {
        "desc": "etapa ñ", "root_id": "7", "doc_id": "8"}
    assert read_scheme_data(stage_payload, 0, len(stage_payload) - 1, stage_schema) is None


def test_additional_protection_round_trip(tmp_path: Path) -> None:
    """Preserve protection settings, type links and characteristic slots.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    characteristic: dgs_dev.RelChar = dgs_dev.RelChar()
    characteristic.ID = "1"
    characteristic.typ_id = "2"
    characteristic.pcharac = "3"
    characteristic.Ipset = 1.5
    circuit.relchars.append(characteristic)
    characteristic_type: dgs_dev.TypChar = dgs_dev.TypChar()
    characteristic_type.ID = "2"
    characteristic_type.pref = "4"
    characteristic_type.pcharac = [None, "3"]
    characteristic_type.prcharac = ["5"]
    circuit.typchars.append(characteristic_type)
    adapter: dgs_dev.RelCtadapt = dgs_dev.RelCtadapt()
    adapter.ID = "6"
    adapter.typ_id = "7"
    adapter.CTratio = 100.0
    circuit.relctadapts.append(adapter)
    adapter_type: dgs_dev.TypCtadapt = dgs_dev.TypCtadapt()
    adapter_type.ID = "7"
    adapter_type.prefblock = "8"
    adapter_type.rCTratio = "ratio"
    circuit.typctadapts.append(adapter_type)
    blocking: dgs_dev.RelDisbl = dgs_dev.RelDisbl()
    blocking.ID = "9"
    blocking.typ_id = "10"
    blocking.X = 0.5
    circuit.reldisbls.append(blocking)
    blocking_type: dgs_dev.TypDisbl = dgs_dev.TypDisbl()
    blocking_type.ID = "10"
    blocking_type.rX = "reactance"
    circuit.typdisbls.append(blocking_type)
    encroachment: dgs_dev.RelDisloadenc = dgs_dev.RelDisloadenc()
    encroachment.ID = "11"
    encroachment.typ_id = "12"
    encroachment.ZLF = 3.0
    circuit.reldisloadencs.append(encroachment)
    encroachment_type: dgs_dev.TypDisloadenc = dgs_dev.TypDisloadenc()
    encroachment_type.ID = "12"
    encroachment_type.rZLF = "reach"
    circuit.typdisloadencs.append(encroachment_type)
    destination: Path = tmp_path / "additional_protection.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.relchars[0].typ_id == "2" and restored.relchars[0].pcharac == "3"
    assert restored.relchars[0].Ipset == 1.5
    assert restored.typchars[0].pref == "4"
    assert restored.typchars[0].pcharac == [None, "3"] and restored.typchars[0].prcharac == ["5"]
    assert restored.relctadapts[0].typ_id == "7" and restored.relctadapts[0].CTratio == 100.0
    assert restored.typctadapts[0].prefblock == "8" and restored.typctadapts[0].rCTratio == "ratio"
    assert restored.reldisbls[0].typ_id == "10" and restored.reldisbls[0].X == 0.5
    assert restored.typdisbls[0].rX == "reactance"
    assert restored.reldisloadencs[0].typ_id == "12" and restored.reldisloadencs[0].ZLF == 3.0
    assert restored.typdisloadencs[0].rZLF == "reach"


def test_symbol_layout_and_dgs_round_trip(tmp_path: Path) -> None:
    """Preserve symbol coordinates, drawing text and image paths.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    paths: tuple[str, ...] = ("sFileName", "sFileName90", "sFileName180", "sFileName270", "sFileClos",
                               "sFileClos90", "sFileClos180", "sFileClos270")
    fields: list[Field] = [Field("rX", 202, 15, 0), Field("rY", 202, 15, 60), Field("sGeos", 302, 0, 120)]
    fields.extend(Field(name, 307, 0, 0) for name in paths)
    fields.extend(Field(name, kind, 0, 0) for name, kind in (("dataExtBlob", 303), ("root_id", 400),
                  ("fold_id", 400), ("charact", 500), ("Internals", 500)))
    schema: Schema = Schema("IntSym", fields)
    drawing: bytes = "Icon(\n  línea; 1\n)".encode("utf-8")
    filename: bytes = " símbolos; A.svg ".encode("utf-8")
    data: bytes = struct.pack("<30f", *range(30)) + struct.pack("<I", len(drawing)) + drawing
    data += struct.pack("<I", len(filename)) + filename + bytes(4 * 7) + struct.pack("<IQ", 0, 7)
    values: dict[str, Any] | None = read_symbol_data(data, 0, len(data), schema, {7})
    assert values is not None and values["sGeos"] == drawing.decode("utf-8")
    assert values["sFileName"] == filename.decode("utf-8") and values["root_id"] == "7"
    assert values["rX"] == [float(value) for value in range(15)]
    assert values["rY"] == [float(value) for value in range(15, 30)]
    assert read_symbol_data(data, 0, len(data) - 1, schema, {7}) is None
    assert read_symbol_data(data, 0, len(data), schema, set()) is None
    circuit: DgsCircuit = DgsCircuit()
    symbol: dgs_dev.IntSym = dgs_dev.IntSym()
    symbol.ID = "1"
    symbol.sFileName = filename.decode("utf-8")
    symbol.sGeos = drawing.decode("utf-8")
    symbol.sVals = " a; b "
    symbol.rX = [1.0, None, 3.0]
    symbol.rY = [4.0, 5.0]
    circuit.intsyms.append(symbol)
    other: dgs_dev.IntSym = dgs_dev.IntSym()
    other.ID = "2"
    other.rX = [8.0]
    circuit.intsyms.append(other)
    path: Path = tmp_path / "symbols.dgs"
    circuit.write_dgs(str(path))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(path))
    assert len(restored.intsyms) == 2
    assert restored.intsyms[0].sGeos == symbol.sGeos and restored.intsyms[0].sFileName == symbol.sFileName
    assert restored.intsyms[0].sVals == symbol.sVals
    assert restored.intsyms[0].rX == symbol.rX and restored.intsyms[0].rY == symbol.rY
    assert restored.intsyms[1].rX == [8.0] and restored.intsyms[1].rY == []


def test_button_round_trip(tmp_path: Path) -> None:
    """Preserve a button's action, command and four coordinates.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    button: dgs_dev.VisButton = dgs_dev.VisButton()
    button.ID = "1"
    button.loc_name = "Botón de comando"
    button.caption = "Ajuste; Jama"
    button.action = 2
    button.pObj = "3"
    button.pCmd = "4"
    button.Position = [1.5, None, 3.25, 4.0]
    circuit.visbuttons.append(button)
    destination: Path = tmp_path / "button.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert len(restored.visbuttons) == 1
    assert restored.visbuttons[0].caption == button.caption
    assert restored.visbuttons[0].action == 2
    assert restored.visbuttons[0].pObj == "3" and restored.visbuttons[0].pCmd == "4"
    assert restored.visbuttons[0].Position == button.Position


def test_chile_diagram_button_commands(tmp_path: Path) -> None:
    """Keep Chile's native button actions and their DPL/Python command links.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    source: Path = Path(__file__).parent / "Chile_OD.pfd"
    circuit: DgsCircuit = pfd_to_dgs_circuit(source)
    described_current: dgs_dev.TypCt = next(item for item in circuit.typcts if item.ID == "2697629")
    described_voltage: dgs_dev.TypVt = next(item for item in circuit.typvts if item.ID == "2404409")
    assert described_current.typemetadata_version == described_voltage.typemetadata_version == "v001.0"
    assert described_current.typemetadata_key == "40dfcd0f-2bbc-4c32-96a6-64cf99d8dc84"
    assert described_voltage.typemetadata_key == "a8174f49-3d20-4ee4-9cbe-75b33afd18bd"
    assert next(item for item in circuit.elmasms if item.ID == "1902637").desc.startswith(">>Controladores")
    assert next(item for item in circuit.typasmos if item.ID == "2655514").desc.startswith("ProyectoActual")
    induction_machine: dgs_dev.ElmAsm = next(item for item in circuit.elmasms if item.ID == "1902562")
    assert induction_machine.typ_id == "1902563"
    assert induction_machine.pfd_matrices["mdTradd"] == [[], [], []]
    assert induction_machine.pfd_matrix_columns["mdTradd"] == 0
    assert induction_machine.pCharYrMW == [None] and induction_machine.pCharYrWS == [None]
    induction_circuit: DgsCircuit = DgsCircuit()
    induction_circuit.elmasms.append(induction_machine)
    induction_path: Path = tmp_path / "chile_induction_machine.dgs"
    induction_circuit.write_dgs(str(induction_path))
    restored_induction: DgsCircuit = DgsCircuit()
    restored_induction.parse_dgs(str(induction_path))
    assert restored_induction.elmasms[0].pfd_matrices["mdTradd"] == [[], [], []]
    assert restored_induction.elmasms[0].pCharYrMW == [None] and restored_induction.elmasms[0].pCharYrWS == [None]
    capacitor: dgs_dev.ElmScap = next(item for item in circuit.elmscaps if item.ID == "2586753")
    assert capacitor.pfd_vectors["Im"] == [0.0] * 5 and capacitor.pfd_vectors["Vm"] == [0.0] * 5
    current_type: dgs_dev.TypCt = next(item for item in circuit.typcts if item.ID == "2787907")
    voltage_type: dgs_dev.TypVt = next(item for item in circuit.typvts if item.ID == "2993612")
    assert current_type.primtaps[:3] == [200.0, 400.0, 600.0] and current_type.sectaps == [1.0]
    assert voltage_type.primtaps[:3] == [400.0, 690.0, 1000.0]
    matrix_characteristic: dgs_dev.ChaMat = next(item for item in circuit.chamats if item.ID == "1529230")
    assert matrix_characteristic.scalecol == "1529231" and matrix_characteristic.scalerow == "1529232"
    assert len(matrix_characteristic.matrix) == 2 and matrix_characteristic.matrix_SIZECOL == 19
    assert matrix_characteristic.matrix[0][0] == 0.339
    matrix_circuit: DgsCircuit = DgsCircuit()
    matrix_circuit.chamats.append(matrix_characteristic)
    column_scale: dgs_dev.TriDisc = next(item for item in circuit.tridiscs if item.ID == matrix_characteristic.scalecol)
    row_scale: dgs_dev.TriDisc = next(item for item in circuit.tridiscs if item.ID == matrix_characteristic.scalerow)
    assert len(column_scale.cases.split("\n")) == 19 and column_scale.cases.startswith("  0.0\n  2.5")
    assert row_scale.cases == "SS\nCS"
    matrix_circuit.tridiscs.extend((column_scale, row_scale))
    matrix_path: Path = tmp_path / "chile_matrix_characteristic.dgs"
    matrix_circuit.write_dgs(str(matrix_path))
    restored_matrix: DgsCircuit = DgsCircuit()
    restored_matrix.parse_dgs(str(matrix_path))
    assert restored_matrix.chamats[0].matrix == matrix_characteristic.matrix
    assert restored_matrix.chamats[0].scalecol == "1529231" and restored_matrix.chamats[0].scalerow == "1529232"
    assert {item.ID: item.cases for item in restored_matrix.tridiscs} == {
        column_scale.ID: column_scale.cases, row_scale.ID: row_scale.cases}
    characteristic: dgs_dev.ChaVec = next(item for item in circuit.chavecs if item.ID == "2530055")
    discrete_scale: dgs_dev.TriDisc = next(item for item in circuit.tridiscs if item.ID == characteristic.scale)
    assert len(characteristic.vector) == 6 and characteristic.vector[:4] == [1.0, 1.0, 0.976744, 0.93023]
    assert discrete_scale.cases == "0\n18\n23\n30\n40\n45"
    characteristic_circuit: DgsCircuit = DgsCircuit()
    characteristic_circuit.chavecs.append(characteristic)
    characteristic_circuit.tridiscs.append(discrete_scale)
    characteristic_path: Path = tmp_path / "chile_discrete_characteristic.dgs"
    characteristic_circuit.write_dgs(str(characteristic_path))
    restored_characteristic: DgsCircuit = DgsCircuit()
    restored_characteristic.parse_dgs(str(characteristic_path))
    assert restored_characteristic.chavecs[0].vector == characteristic.vector
    assert restored_characteristic.chavecs[0].scale == restored_characteristic.tridiscs[0].ID
    assert restored_characteristic.tridiscs[0].cases == discrete_scale.cases
    controller: dgs_dev.ElmStactrl = next(item for item in circuit.elmstactrls if item.ID == "3001342")
    assert controller.psym == ["1902778"]
    controller_circuit: DgsCircuit = DgsCircuit()
    controller_circuit.elmstactrls.append(controller)
    controller_path: Path = tmp_path / "chile_station_controller.dgs"
    controller_circuit.write_dgs(str(controller_path))
    restored_controller: DgsCircuit = DgsCircuit()
    restored_controller.parse_dgs(str(controller_path))
    assert restored_controller.elmstactrls[0].psym == controller.psym
    assert next(item for item in circuit.elmcomps if item.ID == "1528129").pelm[:3] == [None, "1528130", "1528131"]
    assert next(item for item in circuit.elmcomps if item.ID == "1791717").pblk[:3] == ["1532748", "1532749", "1532750"]
    assert next(item for item in circuit.elmrelays if item.ID == "1561006").pelm[:4] == [None, None, None, "1561007"]
    assert next(item for item in circuit.elmboundaries if item.ID == "2390536").cubicles == ["2189285", "1836188"]
    assert next(item for item in circuit.typfuses if item.ID == "1940207").pmelt == "1940209"
    assert next(item for item in circuit.charefs if item.ID == "1529249").typ_id == "1529246"
    assert next(item for item in circuit.elmbranches if item.ID == "1528016").p_conn0 == "1528018"
    assert next(item for item in circuit.blkslots if item.ID == "1573781").pDsl == "1573799"
    assert next(item for item in circuit.blkdefs if item.ID == "1531208").sCompany == "P/S TER PETROPOWER U1"
    chile_dsl: dgs_dev.ElmDsl = next(item for item in circuit.elmdsls if item.ID == "1791787")
    assert chile_dsl.desc and "EE-ES-2016-0802-RB_Anexo 1" in chile_dsl.desc
    assert next(item for item in circuit.elmtr2s if item.ID == "1836263").coldloadtab2[:3] == [[2.0, 300.0], [3.0, 10.0], [5.0, 1.0]]
    geographic_line: dgs_dev.ElmLne = next(item for item in circuit.elmlnes if item.ID == "1777124")
    assert geographic_line.GPScoords[:2] == [[-21.98404884, -68.72031403], [-21.98344994, -68.71671295]]
    assert next(item for item in circuit.elmlods if item.ID == "1776281").desc == "variable\nEndesa"
    assert next(item for item in circuit.elmlods if item.ID == "1777236").cimRdfId == "fefef"
    assert next(item for item in circuit.elmnets if item.ID == "1776269").desc == "Sistema de Transmisión Atacama"
    assert next(item for item in circuit.elmsubstats if item.ID == "1789772").desc == "PETRODOW\nOXY\nEKA NOBEL"
    load_type: dgs_dev.TypLod = next(item for item in circuit.typlods if item.ID == "2236154")
    assert load_type.desc and "CH Pilmaiquén" in load_type.desc
    slot_filters: Counter[str | None] = Counter(slot.filtnam for slot in circuit.blkslots)
    assert slot_filters[""] == 98 and slot_filters["*"] == 25892
    assert len(circuit.compfdexports) == 1 and circuit.compfdexports[0].raw_pfd_payload is None
    assert circuit.compfdexports[0].cbExportPrjData is not None and circuit.compfdexports[0].cbAskForFiles is not None
    assert len(circuit.comcosims) == len(circuit.comcosimsetups) == 1
    for command in (circuit.comcosims[0], circuit.comcosimsetups[0]):
        assert command.raw_pfd_payload is None
        assert command.keepLdfMeth is not None and command.doNotExeInc is not None
    assert not circuit.unmapped_objects
    assert len(circuit.intswitchings) == 1 and circuit.intswitchings[0].raw_pfd_payload is None
    assert circuit.intswitchings[0].ID == "2110945" and circuit.intswitchings[0].matrix_columns == 17
    assert len(circuit.intswitchings[0].Switches) == 40 and len(circuit.intswitchings[0].Faults) == 17
    assert len(circuit.viscursors) == 2 and all(item.raw_pfd_payload is None and len(item.Position) == 4
                                               for item in circuit.viscursors)
    for settings in (circuit.comstatsims, circuit.setfeedertoolss, circuit.setscenariosels):
        assert len(settings) == 1 and settings[0].raw_pfd_payload is None
    for commands in (circuit.comaddlabels, circuit.comaddons, circuit.comcntreports, circuit.comdiffoutages,
                     circuit.comsetevals, circuit.comshctraces, circuit.comvsags, circuit.settransfs):
        assert len(commands) == 1 and commands[0].raw_pfd_payload is None
    assert len(circuit.typflickers) == 1 and circuit.typflickers[0].raw_pfd_payload is None
    assert circuit.typflickers[0].ID == "2525973" and circuit.typflickers[0].psi == [0.0, 30.0, 50.0, 70.0, 85.0]
    assert len(circuit.typfrls) == 1 and circuit.typfrls[0].raw_pfd_payload is None
    assert circuit.typfrls[0].ID == "2107410" and all(len(curve) == 5 for curve in circuit.typfrls[0].curves())
    for folders in (circuit.intfiltsets, circuit.intplotstyless, circuit.setscenarios):
        assert folders and all(item.raw_pfd_payload is None for item in folders)
    source_options: list[dgs_dev.DgsOption] = [item for item in circuit.get_all_elements_iter() if isinstance(item, dgs_dev.DgsOption)]
    assert source_options and all(item.raw_pfd_payload is None for item in source_options)
    assert len(circuit.setvilytpages) == 5 and len(circuit.intfonts) == len(circuit.intcolpalettes) == 3
    assert all(item.raw_pfd_payload is None for item in circuit.setvilytpages)
    assert all(item.raw_pfd_payload is None for item in circuit.intfonts)
    assert all(item.raw_pfd_payload is None for item in circuit.intcolpalettes)
    grayscale: dgs_dev.IntColpalette = next(item for item in circuit.intcolpalettes if item.ID == "1869789")
    assert len(grayscale.colours) == 8 and grayscale.colours[0] == -16777216.0
    assert len(circuit.elmcompares) == 3
    assert all(item.raw_pfd_payload is None and len(item.qz) == 10 for item in circuit.elmcompares)
    assert all(item.tmpVals == [] for item in circuit.elmcompares)
    assert len(circuit.intdvars) == 2 and all(item.raw_pfd_payload is None for item in circuit.intdvars)
    assert all(item.strval == "dline=3.62e+001k" for item in circuit.intdvars)
    assert len(circuit.relfdetalsts) == len(circuit.typfdetalsts) == 1
    assert circuit.relfdetalsts[0].ID == "1724012" and circuit.relfdetalsts[0].typ_id == "1723968"
    assert circuit.relfdetalsts[0].raw_pfd_payload is None
    assert circuit.typfdetalsts[0].raw_pfd_payload is None
    assert (circuit.typfdetalsts[0].pz01refblock, circuit.typfdetalsts[0].pz02refblock) == ("1723975", "1723976")
    assert len(circuit.typlodinds) == 2 and len(circuit.chascalars) == 1 and len(circuit.intfaultgrps) == 3
    assert all(item.raw_pfd_payload is None for item in circuit.typlodinds)
    assert all(item.raw_pfd_payload is None for item in circuit.chascalars)
    assert all(item.raw_pfd_payload is None for item in circuit.intfaultgrps)
    assert next(item for item in circuit.typlodinds if item.ID == "1940202").fold_id == "1530845"
    assert len(circuit.relfdetaegalsts) == 3 and len(circuit.typfdetaegalsts) == 3
    assert len(circuit.settriggers) == 4
    assert all(item.raw_pfd_payload is None for item in circuit.relfdetaegalsts)
    assert all(item.raw_pfd_payload is None for item in circuit.typfdetaegalsts)
    assert all(item.raw_pfd_payload is None for item in circuit.settriggers)
    assert next(item for item in circuit.relfdetaegalsts if item.ID == "1612840").typ_id == "1612362"
    assert next(item for item in circuit.settriggers if item.ID == "1910645").ptrigger == "1529222"
    assert len(circuit.elmrecs) == 4 and len(circuit.typrecs) == 2 and len(circuit.elmdcus) == 2
    assert all(item.raw_pfd_payload is None for item in circuit.elmrecs)
    assert all(item.raw_pfd_payload is None for item in circuit.typrecs)
    assert all(item.raw_pfd_payload is None for item in circuit.elmdcus)
    rectifier: dgs_dev.ElmRec = next(item for item in circuit.elmrecs if item.ID == "2370125")
    assert rectifier.typ_id == "2370126" and rectifier.pctrl == "2370127"
    assert len(circuit.elmpco__2s) == 3 and len(circuit.elmpmu__1s) == 5 and len(circuit.elmpmu__17s) == 6
    assert all(item.raw_pfd_payload is None for item in circuit.elmpco__2s)
    assert all(item.raw_pfd_payload is None for item in circuit.elmpmu__1s)
    assert all(item.raw_pfd_payload is None for item in circuit.elmpmu__17s)
    assert len(circuit.elmpco__4s) == 16 and len(circuit.elmpco__17s) == 6
    assert len(circuit.elmpmu__6s) == 7 and len(circuit.elmvco__1s) == 15
    assert all(item.raw_pfd_payload is None for item in circuit.elmpco__4s)
    assert all(item.raw_pfd_payload is None for item in circuit.elmpco__17s)
    assert all(item.raw_pfd_payload is None for item in circuit.elmpmu__6s)
    assert all(item.raw_pfd_payload is None for item in circuit.elmvco__1s)
    assert next(item for item in circuit.elmpco__4s if item.ID == "1798833").fold_id == "1798832"
    assert len(circuit.intprjs) == 1 and len(circuit.intscenarios) == 10
    assert circuit.intprjs[0].ID == "1528001" and circuit.intprjs[0].pCase == "1528003"
    assert circuit.intprjs[0].Sbase > 0.0 and circuit.intprjs[0].raw_pfd_payload is None
    assert all(item.raw_pfd_payload is None for item in circuit.intscenarios)
    assert len(circuit.grppages) == 16
    assert len(circuit.intdplvecs) == 24 and len(circuit.intdplmaps) == 12
    assert all(item.raw_pfd_payload is None for item in circuit.grppages)
    assert all(item.raw_pfd_payload is None for item in circuit.intdplvecs)
    assert all(item.raw_pfd_payload is None for item in circuit.intdplmaps)
    assert len(circuit.visbuttons) == 95
    assert len(circuit.vislegends) == 32
    assert all(len(item.Position) == 4 and item.raw_pfd_payload is None for item in circuit.vislegends)
    assert next(item for item in circuit.vislegends if item.ID == "1778093").IntFormsel == "1778094"
    assert len(circuit.intsyms) == 69
    assert all(symbol.sGeos and len(symbol.rX) == 15 and len(symbol.rY) == 15 for symbol in circuit.intsyms)
    assert len(circuit.elmclocks) == 19
    assert len(circuit.elmoperators) == 24
    assert len(circuit.intviewbookmarks) == 42
    assert len(circuit.setautofilters) == 46
    assert all(item.raw_pfd_payload is None for item in circuit.elmoperators)
    assert all(item.raw_pfd_payload is None for item in circuit.intviewbookmarks)
    assert all(item.raw_pfd_payload is None for item in circuit.setautofilters)
    assert any(item.pDiagram for item in circuit.intviewbookmarks)
    assert any(item.sValue1 and item.columnVariable for item in circuit.setautofilters)
    assert len(circuit.elmmuts) == 4
    assert all(item.bus1 is None and item.bus2 is None and item.raw_pfd_payload is None
               for item in circuit.elmmuts)
    assert len(circuit.elmcabsyss) == 29
    cable: dgs_dev.ElmCabsys = next(item for item in circuit.elmcabsyss if item.ID == "1528073")
    assert cable.typ_id == "1528014" and cable.plines == ["1528037"]
    assert cable.dpolar == [0.0]
    assert all(item.raw_pfd_payload is None for item in circuit.elmcabsyss)
    assert len(circuit.typcabsys) == 80
    assert all(item.raw_pfd_payload is None for item in circuit.typcabsys)
    assert len(circuit.typcabmults) == 3
    assert all(item.raw_pfd_payload is None for item in circuit.typcabmults)
    multicore_ids: set[str] = {item.ID for item in circuit.typcabmults}
    assert multicore_ids == {"1900382", "1901075", "1901091"}
    assert sum(ref in multicore_ids for item in circuit.typcabsys for ref in item.pcab_c) == 3
    assert all(len(item.materialCond) == 3 and len(item.materialCond_c) == 2
               and len(item.materialIns) == 3 and len(item.materialIns_c) == 2
               and len(item.Polar_c) == 1 and len(item.Polar_c[0]) == 6 for item in circuit.typcabmults)
    cable_type: dgs_dev.TypCabsys = next(item for item in circuit.typcabsys if item.ID == "1528014")
    assert cable_type.pcab_c == ["1528008"] and cable_type.nphas == [3.0]
    assert len(cable_type.xy_c) == 1 and len(cable_type.xy_c[0]) == 6
    physical_cable: dgs_dev.TypCab = next(item for item in circuit.typcabs if item.ID == "1528008")
    assert physical_cable.raw_pfd_payload is None and len(physical_cable.pfd_rho) == 3
    assert physical_cable.iopt_treated == int(physical_cable.pfd_source_attributes["iopt_treated"])
    assert physical_cable.tmax == float(physical_cable.pfd_source_attributes["tmax"])
    assert len(physical_cable.materialCond) == 3 and len(physical_cable.materialIns) == 3
    assert sum(item.rpha is not None for item in circuit.typcabs) == 65
    assert sum(item.crho[1] is not None for item in circuit.typcabs) == 15
    assert sum(item.diaCab is not None for item in circuit.typcabs) == 3
    assert physical_cable.crho[2] is None
    assert physical_cable.cepsr == [None, None, None] and physical_cable.ctand == [None, None, None]
    commands: set[str] = {command.ID for command in circuit.comdpls}
    commands.update(command.ID for command in circuit.compythons)
    assert all(button.pCmd in commands for button in circuit.visbuttons)
    assert all(button.raw_pfd_payload is None and len(button.Position) == 4 for button in circuit.visbuttons)
    button: dgs_dev.VisButton = next(item for item in circuit.visbuttons if item.ID == "2119355")
    assert button.caption == "Ajuste Jama" and button.pCmd == "1915801"
    assert math.isclose(button.Position[0], 14.655710220336914, rel_tol=1e-7)
    sample: DgsCircuit = DgsCircuit()
    sample.visbuttons.append(button)
    sample.elmcabsyss.extend(circuit.elmcabsyss)
    sample.typcabs.extend(circuit.typcabs)
    sample.typcabsys.extend(circuit.typcabsys)
    sample.typcabmults.extend(circuit.typcabmults)
    sample.intsyms.extend(circuit.intsyms)
    destination: Path = tmp_path / "chile_button.dgs"
    sample.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert len(restored.typcabs) == len(circuit.typcabs)
    for original_physical, restored_physical in zip(circuit.typcabs, restored.typcabs):
        assert restored_physical.source_arrays() == original_physical.source_arrays()
        assert restored_physical.to_dgs_line() == original_physical.to_dgs_line()
    assert restored.visbuttons[0].pCmd == button.pCmd
    assert restored.visbuttons[0].Position == button.Position
    assert len(restored.elmcabsyss) == 29
    for original_cable, restored_cable in zip(circuit.elmcabsyss, restored.elmcabsyss):
        assert restored_cable.ID == original_cable.ID
        assert restored_cable.typ_id == original_cable.typ_id and restored_cable.plines == original_cable.plines
        assert restored_cable.vectors() == original_cable.vectors()
        assert restored_cable.matrices() == original_cable.matrices()
    assert len(restored.typcabsys) == 80
    for original_type, restored_type in zip(circuit.typcabsys, restored.typcabsys):
        assert restored_type.ID == original_type.ID and restored_type.pcab_c == original_type.pcab_c
        assert restored_type.vectors() == original_type.vectors()
        assert restored_type.xy_c == original_type.xy_c and restored_type.Polar_c == original_type.Polar_c
    assert len(restored.typcabmults) == 3
    for original_multicore, restored_multicore in zip(circuit.typcabmults, restored.typcabmults):
        assert restored_multicore.ID == original_multicore.ID
        assert restored_multicore.to_dgs_line() == original_multicore.to_dgs_line()
        assert restored_multicore.vectors() == original_multicore.vectors()
        assert restored_multicore.Polar_c == original_multicore.Polar_c
        assert restored_multicore.texts() == original_multicore.texts()
    assert len(restored.intsyms) == len(circuit.intsyms)
    for original_symbol, restored_symbol in zip(circuit.intsyms, restored.intsyms):
        assert restored_symbol.ID == original_symbol.ID and restored_symbol.sGeos == original_symbol.sGeos
        assert restored_symbol.rX == original_symbol.rX and restored_symbol.rY == original_symbol.rY


def test_title_and_axis_round_trip(tmp_path: Path) -> None:
    """Retain title positions, settings links, paths and plot axis fields.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    title: dgs_dev.VisTitle = dgs_dev.VisTitle()
    title.ID = "1"
    title.SetTit = "2"
    title.Position = [1.5, None, 3.25, 4.0]
    circuit.vistitles.append(title)
    settings: dgs_dev.SetTitm = dgs_dev.SetTitm()
    settings.ID = "2"
    settings.FileName = "  imágenes; título.bmp  "
    settings.tit_bmp = "  first\nsecond  "
    circuit.settitms.append(settings)
    axis: dgs_dev.PltAxis = dgs_dev.PltAxis()
    axis.ID = "3"
    axis.rangeMin = -2.5
    axis.rangeMax = 8.0
    axis.majorTickCount = 5
    circuit.pltaxes.append(axis)
    destination: Path = tmp_path / "title_axis.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.vistitles[0].Position == title.Position
    assert restored.vistitles[0].SetTit == "2"
    assert restored.settitms[0].FileName == settings.FileName
    assert restored.settitms[0].tit_bmp == settings.tit_bmp
    assert restored.pltaxes[0].rangeMin == -2.5
    assert restored.pltaxes[0].rangeMax == 8.0
    assert restored.pltaxes[0].majorTickCount == 5


def test_title_settings_fields() -> None:
    """Decode title bitmap text and a Windows-1252 image path safely.

    :return: None.
    """
    names: list[tuple[str, int]] = [("tit_bmp", 302), ("FileName", 307), ("dataExtBlob", 303),
                                    ("root_id", 400), ("fold_id", 400), ("charact", 500)]
    schema: Schema = Schema("SetTitm", [Field(name, kind, 0, 0) for name, kind in names])
    bitmap: bytes = "título".encode("utf-8")
    image_path: bytes = b"Mis im\xe1genes\\colbun.bmp"
    payload: bytes = (struct.pack("<I", len(bitmap)) + bitmap + struct.pack("<I", len(image_path)) + image_path
                      + struct.pack("<IQ", 0, 7))
    fields: dict[str, str] | None = read_title_settings(payload, 0, len(payload), schema, {7})
    assert fields == {"tit_bmp": "título", "FileName": "Mis imágenes\\colbun.bmp"}
    assert read_title_settings(payload, 0, len(payload) - 1, schema, {7}) is None
    assert read_title_settings(payload, 0, len(payload), schema, set()) is None


def test_dpl_round_trip(tmp_path: Path) -> None:
    """Retain script text, string-array cells and object-reference slots.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    script: dgs_dev.ComDpl = dgs_dev.ComDpl()
    script.ID = "1"
    script.loc_name = "Cálculo"
    script.xScript = '  printf("x;y");\n\nreturn;  '
    script.xDesc = "  description \n"
    script.IntName = ["input", "", "  another name  "]
    script.IntExpr = ["first\nsecond", '"quoted; value"']
    script.obj_id = ["2", None, "3"]
    script.encScript = b"\x00\xff"
    circuit.comdpls.append(script)
    destination: Path = tmp_path / "scripts.dgs"
    circuit.write_dgs(str(destination))
    assert "Opaque PFD script data cannot be serialized" in str(circuit.logger)
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.comdpls[0].xScript == script.xScript
    assert restored.comdpls[0].xDesc == script.xDesc
    assert restored.comdpls[0].IntName == script.IntName
    assert restored.comdpls[0].IntExpr == script.IntExpr
    assert restored.comdpls[0].obj_id == script.obj_id
    assert restored.comdpls[0].encScript == bytes()


def test_dpl_newer_text_array_layout() -> None:
    """Decode newline-delimited DPL parameter arrays without losing empty slots.

    :return: None.
    """
    texts: tuple[str, ...] = ("typemetadata_version", "typemetadata_key", "typemetadata_changeLog", "xDesc", "xScript")
    arrays: tuple[str, ...] = ("obj_name", "obj_desc", "IntType", "IntName", "IntExpr", "IntUnit", "IntDesc",
                               "IntResType", "IntResName", "IntResExpr", "IntResDynModPar", "IntResUnit", "IntResDesc")
    fields: list[Field] = [Field(name, 302, 0, 0) for name in texts]
    fields.extend(Field(name, 302, 0, 0) for name in arrays)
    fields.extend((Field("xNotes", 302, 0, 0), Field("encScript", 303, 0, 0), Field("encScriptExt", 303, 0, 0),
                   Field("dataExtBlob", 303, 0, 0), Field("root_id", 400, 0, 0), Field("fold_id", 400, 0, 0),
                   Field("script_id", 400, 0, 0), Field("sel_id", 400, 0, 0), Field("obj", 400, 0, 0),
                   Field("obj_id", 401, 0, 0), Field("charact", 500, 0, 0), Field("contents", 500, 0, 0)))
    schema: Schema = Schema("ComDpl", fields)
    payload: bytearray = bytearray(bytes(4 * 5))
    payload.extend(struct.pack("<I", 4) + b"a\n\nb" + bytes(4 * 12))
    payload.extend(struct.pack("<I", 5) + b"note\n" + bytes(4 * 3))
    payload.extend(struct.pack("<QQQQI2Q", 7, 8, 0, 0, 2, 0, 9))
    decoded: tuple[dict[str, Any], tuple[bytes, bytes, bytes]] | None = read_dpl(bytes(payload), 0, len(payload), schema, {7})
    assert decoded is not None and decoded[0]["obj_name:SIZEROW"] == 3
    assert [decoded[0][f"obj_name:{index}"] for index in range(3)] == ["a", "", "b"]
    assert decoded[0]["xNotes"] == "note\n" and decoded[0]["script_id"] == "8"
    assert read_dpl(bytes(payload[:-1]), 0, len(payload) - 1, schema, {7}) is None


def test_dpl_fields() -> None:
    """Decode bounded script arrays, opaque blobs and references.

    :return: None.
    """
    texts: tuple[str, ...] = ("typemetadata_version", "typemetadata_key", "typemetadata_changeLog",
                              "xDesc", "xScript", "xNotes")
    arrays: tuple[str, ...] = ("obj_name", "obj_desc", "IntType", "IntName", "IntExpr", "IntUnit", "IntDesc",
                               "IntResType", "IntResName", "IntResExpr", "IntResDynModPar", "IntResUnit", "IntResDesc")
    fields: list[Field] = [Field(name, 302, 0, 0) for name in texts]
    fields.extend(Field(name, 306, 0, 0) for name in arrays)
    fields.extend((Field("encScript", 303, 0, 0), Field("encScriptExt", 303, 0, 0),
                   Field("dataExtBlob", 303, 0, 0), Field("root_id", 400, 0, 0), Field("fold_id", 400, 0, 0),
                   Field("script_id", 400, 0, 0), Field("sel_id", 400, 0, 0), Field("obj", 400, 0, 0),
                   Field("obj_id", 401, 0, 0), Field("charact", 500, 0, 0), Field("contents", 500, 0, 0)))
    schema: Schema = Schema("ComDpl", fields)
    script_text: bytes = "print(ñ)".encode("utf-8")
    payload: bytearray = bytearray(bytes(4 * 4) + struct.pack("<I", len(script_text)) + script_text + bytes(4))
    payload.extend(struct.pack("<II", 2, 3) + b"abc" + bytes(4))
    payload.extend(bytes(12 * 4))
    payload.extend(struct.pack("<I", 2) + b"\x00\xff" + bytes(8))
    payload.extend(struct.pack("<QQQQIQQ", 7, 8, 0, 0, 2, 0, 9))
    decoded: tuple[dict[str, object], tuple[bytes, bytes, bytes]] | None = read_dpl(
        bytes(payload), 0, len(payload), schema, {7})
    assert decoded is not None
    values: dict[str, object]
    blobs: tuple[bytes, bytes, bytes]
    values, blobs = decoded
    assert values["xScript"] == "print(ñ)"
    assert values["obj_name:SIZEROW"] == 2
    assert values["obj_name:0"] == "abc" and values["obj_name:1"] == ""
    assert values["script_id"] == "8" and values["obj_id:1"] == "9"
    assert blobs == (b"\x00\xff", b"", b"")
    assert read_dpl(bytes(payload), 0, len(payload) - 1, schema, {7}) is None
    assert read_dpl(bytes(payload), 0, len(payload), schema, set()) is None


def test_format_selection_round_trip(tmp_path: Path) -> None:
    """Preserve selected result formats, vector slots and selection text.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    selection: dgs_dev.IntFormsel = dgs_dev.IntFormsel()
    selection.ID = "1"
    selection.otar_ldf_s = '  target; "quoted"\n second  '
    selection.form_ldf_s = ["5", None, "7"]
    selection.all_forms = [None, "5"]
    selection.form_s613_s = ["8"]
    circuit.intformsels.append(selection)
    destination: Path = tmp_path / "format_selection.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.intformsels[0].otar_ldf_s == selection.otar_ldf_s
    assert restored.intformsels[0].form_ldf_s == ["5", None, "7"]
    assert restored.intformsels[0].all_forms == [None, "5"]
    assert restored.intformsels[0].form_s613_s == ["8"]


def test_format_selection_fields() -> None:
    """Decode bounded selection strings and positional form references.

    :return: None.
    """
    texts: tuple[str, ...] = ("otar_bas_s", "otar_ldf_s", "otar_ldf_r", "otar_shc_s", "otar_shc_r",
                              "otar_pro_s", "otar_pro_r", "otar_hrm_s", "otar_hrm_r", "otar_rms_s",
                              "otar_rms_r", "otar_emt_r", "otar_opf_s", "otar_opf_r", "otar_shcf_s",
                              "otar_shcf_r", "otar_rel_s", "otar_sans_s", "otar_sans_r", "otar_s613_s")
    refs: tuple[str, ...] = ("form_bas_s", "form_ldf_s", "form_ldf_r", "form_shc_s", "form_shc_r",
                             "form_pro_s", "form_pro_r", "form_hrm_s", "form_hrm_r", "form_rms_s",
                             "form_rms_r", "form_emt_r", "form_opf_s", "form_opf_r", "form_shcf_s",
                             "form_shcf_r", "all_forms", "brc_forms", "nod_forms", "form_this",
                             "form_rel_s", "form_sans_s", "form_sans_r", "form_s613_s")
    fields: list[Field] = [Field(name, 302, 0, 0) for name in texts]
    fields.extend((Field("root_id", 400, 0, 0), Field("fold_id", 400, 0, 0)))
    fields.extend(Field(name, 401, 0, 0) for name in refs)
    fields.extend((Field("charact", 500, 0, 0), Field("contents", 500, 0, 0)))
    schema: Schema = Schema("IntFormsel", fields)
    label: bytes = "  energía ".encode("utf-8")
    payload: bytearray = bytearray(struct.pack("<I", len(label)) + label + bytes(19 * 4) + struct.pack("<Q", 7))
    payload.extend(struct.pack("<IQQ", 2, 0, 8))
    payload.extend(bytes(23 * 4))
    result: dict[str, object] | None = read_format_selection(bytes(payload), 0, len(payload), schema, {7})
    assert result is not None
    assert result["otar_bas_s"] == "  energía "
    assert result["form_bas_s:SIZEROW"] == 2
    assert result["form_bas_s:0"] == "" and result["form_bas_s:1"] == "8"
    assert read_format_selection(bytes(payload), 0, len(payload) - 1, schema, {7}) is None
    assert read_format_selection(bytes(payload), 0, len(payload), schema, set()) is None


def test_matrix_characteristic_round_trip(tmp_path: Path) -> None:
    """Retain matrix values, discrete scale references and spaced case labels.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    scale: dgs_dev.TriDisc = dgs_dev.TriDisc()
    scale.ID = "1"
    scale.cases = "  0.0\n  2.5\n5.0"
    scale.desc = "Temperatura °C"
    circuit.tridiscs.append(scale)
    characteristic: dgs_dev.ChaMat = dgs_dev.ChaMat()
    characteristic.ID = "2"
    characteristic.scalecol = "1"
    characteristic.scalerow = "1"
    characteristic.root_id = "7"
    characteristic.matrix_SIZECOL = 2
    characteristic.raw_pfd_payload = b"unsupported matrix"
    characteristic.matrix = [[0.339, None], [0.327, 0.322]]
    characteristic.desc = "  values; by temperature  "
    circuit.chamats.append(characteristic)
    empty_matrix: dgs_dev.ChaMat = dgs_dev.ChaMat()
    empty_matrix.ID = "3"
    empty_matrix.matrix_SIZECOL = 3
    circuit.chamats.append(empty_matrix)
    destination: Path = tmp_path / "matrix_characteristic.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.tridiscs[0].cases == scale.cases
    assert restored.tridiscs[0].desc == scale.desc
    assert restored.chamats[0].matrix == characteristic.matrix
    assert restored.chamats[0].scalecol == "1" and restored.chamats[0].scalerow == "1"
    assert restored.chamats[0].desc == characteristic.desc
    assert restored.chamats[0].root_id == "7"
    assert restored.chamats[1].matrix == [] and restored.chamats[1].matrix_SIZECOL == 3
    assert "PFD characteristic-vector data cannot be serialized" in str(circuit.logger)


def test_characteristic_scale_fields() -> None:
    """Decode matrix dimensions and both scale references with strict bounds.

    :return: None.
    """
    matrix_names: list[tuple[str, int]] = [("matrix", 301), ("typemetadata_version", 302),
                                            ("typemetadata_key", 302), ("typemetadata_changeLog", 302),
                                            ("desc", 302), ("root_id", 400), ("fold_id", 400),
                                            ("scalecol", 400), ("scalerow", 400), ("charact", 500)]
    schema: Schema = Schema("ChaMat", [Field(name, kind, 0, 0) for name, kind in matrix_names])
    payload: bytes = struct.pack("<II4dIIIIQQQ", 2, 2, 1.0, 2.0, 3.0, 4.0, 0, 0, 0, 0, 7, 8, 9)
    fields: dict[str, object] | None = read_characteristic_matrix(payload, 0, len(payload), schema, {7})
    assert fields is not None
    assert fields["matrix:1:0"] == 3.0
    assert fields["scalecol"] == "8" and fields["scalerow"] == "9"
    assert fields["root_id"] == "7"
    unlinked_payload: bytes = struct.pack("<II4dIIIIQQQ", 2, 2, 1.0, 2.0, 3.0, 4.0, 0, 0, 0, 0, 0, 8, 9)
    source_data: bytes = struct.pack("<I", len(unlinked_payload)) + unlinked_payload
    records: list[dict[str, Any]] = [{"id": 1, "class_id": 1, "class_name": "ChaMat", "offset": 4,
                                     "parent_id": 0, "attributes": {"loc_name": "matrix"}}]
    converted: DgsCircuit = pfd_objects_to_dgs_circuit(source_data, {1: schema}, records, None)
    assert converted.chamats[0].scalecol == "8" and converted.chamats[0].scalerow == "9"
    assert "scale references are absent from the external reference table" in str(converted.logger)
    protection_names: list[tuple[str, int]] = [("vmat", 301), ("typemetadata_version", 302),
                                               ("typemetadata_key", 302), ("typemetadata_changeLog", 302),
                                               ("expr", 302), ("dataExtBlob", 303), ("root_id", 400),
                                               ("fold_id", 400), ("charact", 500)]
    protection_schema: Schema = Schema("TypChatoc", [Field(name, kind, 0, 0) for name, kind in protection_names])
    protection_payload: bytes = struct.pack("<II4dIIIIIQ", 2, 2, 1.0, 2.0, 3.0, 4.0, 0, 0, 0, 0, 0, 7)
    protection_fields: dict[str, object] | None = read_characteristic_matrix(
        protection_payload, 0, len(protection_payload), protection_schema, {7})
    assert protection_fields is not None and protection_fields["root_id"] == "7"
    assert protection_fields["vmat:1:1"] == 4.0
    assert read_characteristic_matrix(protection_payload, 0, len(protection_payload), protection_schema, set()) is None
    assert read_characteristic_matrix(payload, 0, len(payload) - 1, schema, {7}) is None
    assert read_characteristic_matrix(payload, 0, len(payload), schema, set()) is None
    scale_names: list[tuple[str, int]] = [("cases", 302), ("desc", 302), ("dataExtBlob", 303),
                                          ("root_id", 400), ("fold_id", 400), ("charact", 500)]
    scale_schema: Schema = Schema("TriDisc", [Field(name, kind, 0, 0) for name, kind in scale_names])
    cases: bytes = "  0.0\n  2.5\nñ".encode("utf-8")
    scale_payload: bytes = struct.pack("<I", len(cases)) + cases + struct.pack("<IIQ", 0, 0, 7)
    scale_fields: dict[str, str] | None = read_discrete_scale(scale_payload, 0, len(scale_payload), scale_schema, {7})
    assert scale_fields is not None and scale_fields["cases"] == "  0.0\n  2.5\nñ"
    assert scale_fields["root_id"] == "7"
    assert read_discrete_scale(scale_payload, 0, len(scale_payload), scale_schema, set()) is None
    assert read_discrete_scale(scale_payload, 0, len(scale_payload) - 1, scale_schema, {7}) is None


def test_directional_protection_round_trip(tmp_path: Path) -> None:
    """Preserve directional and impedance-polarization settings and type links.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    directional: dgs_dev.RelDir = dgs_dev.RelDir()
    directional.ID = "1"
    directional.typ_id = "2"
    directional.mtau = 30.0
    circuit.reldirs.append(directional)
    directional_type: dgs_dev.TypDir = dgs_dev.TypDir()
    directional_type.ID = "2"
    directional_type.rmtau = "angle setting"
    circuit.typdirs.append(directional_type)
    distance: dgs_dev.RelDisdir = dgs_dev.RelDisdir()
    distance.ID = "3"
    distance.typ_id = "4"
    distance.phi = 45.0
    circuit.reldisdirs.append(distance)
    distance_type: dgs_dev.TypDisdir = dgs_dev.TypDisdir()
    distance_type.ID = "4"
    distance_type.rphi = "distance angle"
    circuit.typdisdirs.append(distance_type)
    polarization: dgs_dev.RelZpol = dgs_dev.RelZpol()
    polarization.ID = "5"
    polarization.typ_id = "6"
    polarization.k0 = 0.5
    circuit.relzpols.append(polarization)
    polarization_type: dgs_dev.TypZpol = dgs_dev.TypZpol()
    polarization_type.ID = "6"
    polarization_type.rk0 = "zero sequence"
    circuit.typzpols.append(polarization_type)
    destination: Path = tmp_path / "directional.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.reldirs[0].typ_id == "2" and restored.reldirs[0].mtau == 30.0
    assert restored.typdirs[0].rmtau == "angle setting"
    assert restored.reldisdirs[0].typ_id == "4" and restored.reldisdirs[0].phi == 45.0
    assert restored.typdisdirs[0].rphi == "distance angle"
    assert restored.relzpols[0].typ_id == "6" and restored.relzpols[0].k0 == 0.5
    assert restored.typzpols[0].rk0 == "zero sequence"


def test_visibility_round_trip(tmp_path: Path) -> None:
    """Retain diagram visibility settings, background path and priority vectors.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    visibility: dgs_dev.SetLevelvis = dgs_dev.SetLevelvis()
    visibility.ID = "1"
    visibility.iMapProvider = 2
    visibility.sBackFilNam = "  mapa; fondo.png  "
    visibility.rPrioCols = [118.0, None, 177.0]
    visibility.rPrioScals = [1.0, 2.0]
    circuit.setlevelvis_settings.append(visibility)
    window: dgs_dev.IntWdt = dgs_dev.IntWdt()
    window.ID = "2"
    window.loc_name = "NavigationPane"
    window.f_name = "  pane; window  "
    window.isplit = 0.5
    circuit.intwdts.append(window)
    page_format: dgs_dev.SetFormat = dgs_dev.SetFormat()
    page_format.ID = "3"
    page_format.iSizeX = 420
    page_format.iTop = 15
    circuit.setformats.append(page_format)
    destination: Path = tmp_path / "visibility.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.setlevelvis_settings[0].iMapProvider == 2
    assert restored.setlevelvis_settings[0].sBackFilNam == visibility.sBackFilNam
    assert restored.setlevelvis_settings[0].rPrioCols == [118.0, None, 177.0]
    assert restored.setlevelvis_settings[0].rPrioScals == [1.0, 2.0]
    assert restored.intwdts[0].f_name == window.f_name
    assert restored.intwdts[0].isplit == 0.5
    assert restored.setformats[0].iSizeX == 420
    assert restored.setformats[0].iTop == 15


def test_visibility_fields() -> None:
    """Decode bounded priority vectors and length-prefixed path data.

    :return: None.
    """
    names: list[tuple[str, int]] = [("rPrioCols", 300), ("rPrioScals", 300), ("sBackFilNam", 307),
                                    ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                    ("charact", 500), ("Internals", 500)]
    schema: Schema = Schema("SetLevelvis", [Field(name, kind, 0, 0) for name, kind in names])
    payload: bytes = struct.pack("<I2dIdIIQ", 2, 118.0, 139.0, 1, 1.0, 0, 0, 7)
    fields: dict[str, object] | None = read_level_visibility(payload, 0, len(payload), schema, {7})
    assert fields is not None
    assert fields["rPrioCols:1"] == 139.0
    assert fields["rPrioScals:0"] == 1.0
    assert read_level_visibility(payload, 0, len(payload) - 1, schema, {7}) is None
    assert read_level_visibility(payload, 0, len(payload), schema, set()) is None
    with_path: bytes = payload[:-16] + struct.pack("<I", 4) + b"pane" + payload[-12:]
    path_fields: dict[str, object] | None = read_level_visibility(with_path, 0, len(with_path), schema, {7})
    assert path_fields is not None and path_fields["sBackFilNam"] == "pane"
    oversized: bytes = payload[:-16] + struct.pack("<I", 0xffffffff) + payload[-12:]
    assert read_level_visibility(oversized, 0, len(oversized), schema, {7}) is None
    window_names: list[tuple[str, int]] = [("f_name", 307), ("dataExtBlob", 303), ("root_id", 400),
                                           ("fold_id", 400), ("charact", 500)]
    window_schema: Schema = Schema("IntWdt", [Field(name, kind, 0, 0) for name, kind in window_names])
    window_payload: bytes = struct.pack("<I", 4) + b"pane" + struct.pack("<IQ", 0, 7)
    assert read_window_path(window_payload, 0, len(window_payload), window_schema, {7}) == "pane"
    assert read_window_path(window_payload, 0, len(window_payload) - 1, window_schema, {7}) is None
    assert read_window_path(window_payload, 0, len(window_payload), window_schema, set()) is None
    assert read_window_path(struct.pack("<I", 0xffffffff) + window_payload[4:],
                            0, len(window_payload), window_schema, {7}) is None
    drawing_names: list[tuple[str, int]] = [("dataExtBlob", 303), ("root_id", 400),
                                            ("fold_id", 400), ("charact", 500)]
    drawing_schema: Schema = Schema("SetFormat", [Field(name, kind, 0, 0) for name, kind in drawing_names])
    drawing_payload: bytes = struct.pack("<IQ", 0, 7)
    assert validate_empty_extension(drawing_payload, 0, len(drawing_payload), drawing_schema, {7})
    assert not validate_empty_extension(drawing_payload, 0, len(drawing_payload) - 1, drawing_schema, {7})
    assert not validate_empty_extension(drawing_payload, 0, len(drawing_payload), drawing_schema, set())


def test_dip_logic_round_trip(tmp_path: Path) -> None:
    """Retain logic expression lines and ordered relay outputs.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    circuit: DgsCircuit = DgsCircuit()
    logic_type: dgs_dev.TypLogdip = dgs_dev.TypLogdip()
    logic_type.ID = "1"
    logic_type.sInput = "y1,y2"
    logic_type.sDefLogic = '  trip = y1; "quoted"\n  output = y2  '
    logic_type.prefblock1 = "4"
    circuit.typlogdips.append(logic_type)
    logic: dgs_dev.RelLogdip = dgs_dev.RelLogdip()
    logic.ID = "2"
    logic.typ_id = "1"
    logic.iout = [1.0, None]
    logic.pSwitch = [None, "3"]
    logic.sLogic = "first\n  second  "
    circuit.rellogdips.append(logic)
    destination: Path = tmp_path / "dip_logic.dgs"
    circuit.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.typlogdips[0].sDefLogic == logic_type.sDefLogic
    assert restored.typlogdips[0].sInput == "y1,y2"
    assert restored.typlogdips[0].prefblock1 == "4"
    assert restored.rellogdips[0].typ_id == "1"
    assert restored.rellogdips[0].iout == [1.0, None]
    assert restored.rellogdips[0].pSwitch == [None, "3"]
    assert restored.rellogdips[0].sLogic == logic.sLogic


def test_dip_logic_fields() -> None:
    """Decode logic text, outputs and references with bounded lengths.

    :return: None.
    """
    names: list[tuple[str, int]] = [("iout", 300), ("sTripsig", 302), ("sLogic", 302),
                                    ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                    ("typ_id", 400), ("pSwitch", 401), ("charact", 500)]
    schema: Schema = Schema("RelLogdip", [Field(name, kind, 0, 0) for name, kind in names])
    expression: bytes = "  y = ñ ".encode("utf-8")
    payload: bytes = (struct.pack("<IdII", 1, 1.0, 0, len(expression)) + expression
                      + struct.pack("<IQQIQQ", 0, 7, 8, 2, 0, 9))
    fields: dict[str, object] | None = read_dip_logic(payload, 0, len(payload), schema, {7, 8})
    assert fields is not None
    assert fields["sLogic"] == "  y = ñ "
    assert fields["iout:0"] == 1.0
    assert fields["typ_id"] == "8"
    assert fields["pSwitch:0"] == "" and fields["pSwitch:1"] == "9"
    assert read_dip_logic(payload, 0, len(payload) - 1, schema, {7, 8}) is None
    assert read_dip_logic(payload, 0, len(payload), schema, {8}) is None
    type_names: list[tuple[str, int]] = [("sInput", 302), ("sOutput", 302), ("sOutTrip", 302),
                                         ("sDefLogic", 302), ("dataExtBlob", 303), ("root_id", 400),
                                         ("fold_id", 400), ("prefblock1", 400), ("prefblock2", 400),
                                         ("charact", 500)]
    type_schema: Schema = Schema("TypLogdip", [Field(name, kind, 0, 0) for name, kind in type_names])
    type_payload: bytes = (struct.pack("<I", len(expression)) + expression + bytes(12)
                           + struct.pack("<IQQQ", 0, 7, 8, 9))
    type_fields: dict[str, object] | None = read_dip_logic(type_payload, 0, len(type_payload), type_schema, {7})
    assert type_fields is not None
    assert type_fields["sInput"] == "  y = ñ "
    assert type_fields["prefblock1"] == "8" and type_fields["prefblock2"] == "9"


def test_event_round_trip(tmp_path: Path) -> None:
    """Retain scheduled event ownership, field types and folder description.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    source: DgsCircuit = DgsCircuit()
    folder: dgs_dev.IntEvt = dgs_dev.IntEvt()
    folder.ID = "10"
    folder.loc_name = "Events"
    folder.fold_id = "1"
    folder.desc = "  first line\nsecond line  "
    source.intevts.append(folder)
    source.simulation_event_folders.update({"10", "11"})
    source.event_folder_parents.update({"10": "1", "11": "2"})
    fields: dict[str, str] = {"ID": "20", "fold_id": "10", "loc_name": "Load; event ", "p_target": "30",
                              "time": "2.5", "dP": "-10", "iopt_type": "0"}
    types: dict[str, str] = {"ID": "a:40", "fold_id": "p", "loc_name": "a:80", "p_target": "p",
                             "time": "r", "dP": "r", "iopt_type": "i"}
    source.events.append(DgsEventDeclaration(DgsEventKind.Load, fields, field_types=types))
    source.events.append(DgsEventDeclaration(DgsEventKind.Parameter,
                                              {"ID": "21", "fold_id": "11", "variable": "gain", "value": "2"}))
    source.events.append(DgsEventDeclaration(DgsEventKind.Generator,
                                              {"ID": "23", "fold_id": "10", "powerChange": "1"}))
    source.events.append(DgsEventDeclaration(DgsEventKind.Outage,
                                              {"ID": "24", "fold_id": "10", "i_what": "1", "p_target": "30"}))
    source.events.append(DgsEventDeclaration(DgsEventKind.ShortCircuit,
                                              {"ID": "25", "fold_id": "10", "R_f": "0.1", "i_shc": "2"}))
    source.events.append(DgsEventDeclaration(DgsEventKind.Load, {"ID": "22"}, origin=DgsEventOrigin.Dsl))
    destination: Path = tmp_path / "events.dgs"
    source.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.simulation_event_folders == {"10", "11"}
    assert restored.event_folder_parents == {"10": "1", "11": "2"}
    restored_folders: dict[str, dgs_dev.IntEvt] = {item.ID: item for item in restored.intevts}
    assert restored_folders["10"].desc == folder.desc
    assert len(restored.events) == 5
    restored_events: dict[str, DgsEventDeclaration] = {item.fields["ID"]: item for item in restored.events}
    assert all(restored_events["20"].fields[name] == value for name, value in fields.items())
    assert all(restored_events["20"].field_types[name] == value for name, value in types.items())
    assert restored_events["21"].fields["value"] == "2"
    assert restored_events["23"].field_types["powerChange"] == "i"
    assert restored_events["24"].kind == DgsEventKind.Outage
    assert restored_events["24"].field_types["i_what"] == "i"
    assert restored_events["25"].kind == DgsEventKind.ShortCircuit
    assert restored_events["25"].field_types["R_f"] == "r"


def test_event_reference_fields() -> None:
    """Decode event targets and reject truncated or shifted layouts.

    :return: None.
    """
    schema: Schema = Schema("EvtLod", [Field("root_id", 400, 0, 0), Field("fold_id", 400, 0, 8),
                                      Field("p_target", 400, 0, 16), Field("p_from", 400, 0, 24),
                                      Field("charact", 500, 0, 32), Field("contents", 500, 0, 40)])
    payload: bytes = struct.pack("<QQQ", 7, 8, 9)
    assert read_fixed_references(payload, 0, len(payload), schema, {7}) == {"p_target": "8", "p_from": "9"}
    assert read_fixed_references(payload, 0, len(payload), Schema("EvtOutage", schema.fields), {7}) == {
        "p_target": "8", "p_from": "9"}
    assert read_fixed_references(payload, 0, len(payload), Schema("EvtShc", schema.fields), {7}) == {
        "p_target": "8", "p_from": "9"}
    assert read_fixed_references(payload, 0, len(payload) - 1, schema, {7}) is None
    assert read_fixed_references(payload, 0, len(payload), schema, set()) is None
    folder_schema: Schema = Schema("IntEvt", [Field("desc", 302, 0, 0), Field("dataExtBlob", 303, 0, 8),
                                             Field("root_id", 400, 0, 40), Field("fold_id", 400, 0, 48),
                                             Field("charact", 500, 0, 56), Field("contents", 500, 0, 64)])
    description: bytes = "Energía".encode("utf-8")
    folder_payload: bytes = struct.pack("<I", len(description)) + description + struct.pack("<IQ", 0, 7)
    assert read_event_folder(folder_payload, 0, len(folder_payload), folder_schema, {7}) == "Energía"
    assert read_event_folder(folder_payload, 0, len(folder_payload) - 1, folder_schema, {7}) is None
    assert read_event_folder(folder_payload, 0, len(folder_payload), folder_schema, set()) is None


def test_distance_and_fault_protection_round_trip(tmp_path: Path) -> None:
    """Preserve distance and fault-detection settings and their type references.

    :param tmp_path: Temporary directory for the DGS file.
    :return: None.
    """
    source: DgsCircuit = DgsCircuit()
    mho: dgs_dev.RelDismho = dgs_dev.RelDismho()
    mho.ID = "1"
    mho.typ_id = "2"
    mho.Zm = 3.5
    source.reldismhos.append(mho)
    mho_type: dgs_dev.TypDismho = dgs_dev.TypDismho()
    mho_type.ID = "2"
    mho_type.rZm = "mho reach"
    mho_type.prefblock = "3"
    source.typdismhos.append(mho_type)
    polygon: dgs_dev.RelDispoly = dgs_dev.RelDispoly()
    polygon.ID = "4"
    polygon.typ_id = "5"
    polygon.Xmax = 6.5
    source.reldispolys.append(polygon)
    polygon_type: dgs_dev.TypDispoly = dgs_dev.TypDispoly()
    polygon_type.ID = "5"
    polygon_type.rXmax = "maximum reach"
    source.typdispolys.append(polygon_type)
    detector: dgs_dev.RelFdetect = dgs_dev.RelFdetect()
    detector.ID = "6"
    detector.typ_id = "7"
    detector.Ip2 = 1.5
    source.relfdetects.append(detector)
    detector_type: dgs_dev.TypFdetect = dgs_dev.TypFdetect()
    detector_type.ID = "7"
    detector_type.rIp2 = "current threshold"
    source.typfdetects.append(detector_type)
    destination: Path = tmp_path / "distance_protection.dgs"
    source.write_dgs(str(destination))
    restored: DgsCircuit = DgsCircuit()
    restored.parse_dgs(str(destination))
    assert restored.reldismhos[0].typ_id == "2" and restored.reldismhos[0].Zm == 3.5
    assert restored.typdismhos[0].rZm == "mho reach" and restored.typdismhos[0].prefblock == "3"
    assert restored.reldispolys[0].typ_id == "5" and restored.reldispolys[0].Xmax == 6.5
    assert restored.typdispolys[0].rXmax == "maximum reach"
    assert restored.relfdetects[0].typ_id == "7" and restored.relfdetects[0].Ip2 == 1.5
    assert restored.typfdetects[0].rIp2 == "current threshold"


def test_relay_type_fields() -> None:
    """Decode relay metadata, type references and sparse ordered vectors.

    :return: None.
    """
    names: list[tuple[str, int]] = [
        ("typemetadata_version", 302), ("typemetadata_key", 302), ("typemetadata_changeLog", 302),
        ("sCopyright", 302), ("desc", 302), ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
        ("typ_id", 400), ("doc_id", 400), ("pblk", 401), ("ptyp", 401), ("charact", 500), ("contents", 500),
    ]
    schema: Schema = Schema("TypRelay", [Field(name, kind, 0, 0) for name, kind in names])
    description: bytes = "relé".encode("utf-8")
    payload: bytes = (bytes(16) + struct.pack("<I", len(description)) + description
                      + struct.pack("<IQQQIQQIQ", 0, 7, 8, 0, 2, 0, 9, 1, 10))
    fields: dict[str, object] | None = read_relay_type(payload, 0, len(payload), schema, {7, 8})
    assert fields is not None
    assert fields["desc"] == "relé"
    assert fields["typ_id"] == "8"
    assert fields["pblk:0"] == ""
    assert fields["pblk:1"] == "9"
    assert fields["ptyp:0"] == "10"
    older_schema: Schema = Schema("TypRelay", [Field(name, kind, 0, 0) for name, kind in names if name != "sCopyright"])
    older_payload: bytes = payload[:12] + payload[16:]
    older_fields: dict[str, Any] | None = read_relay_type(older_payload, 0, len(older_payload), older_schema, {7, 8})
    assert older_fields is not None and older_fields["desc"] == "relé" and older_fields["pblk:1"] == "9"
    assert "sCopyright" not in older_fields and read_relay_type(older_payload[:-1], 0, len(older_payload) - 1, older_schema, {7, 8}) is None
    assert read_relay_type(payload, 0, len(payload) - 1, schema, {7, 8}) is None
    assert read_relay_type(payload, 0, len(payload), schema, {8}) is None


def test_overcurrent_characteristic_fields() -> None:
    """Decode a characteristic matrix and compare a native DGS curve.

    :return: None.
    """
    names: list[tuple[str, int]] = [
        ("vmat", 301), ("typemetadata_version", 302), ("typemetadata_key", 302),
        ("typemetadata_changeLog", 302), ("expr", 302), ("dataExtBlob", 303),
        ("root_id", 400), ("fold_id", 400), ("charact", 500),
    ]
    schema: Schema = Schema("TypChatoc", [Field(name, kind, 0, 0) for name, kind in names])
    expression: bytes = "curva ñ".encode("utf-8")
    payload: bytes = (struct.pack("<II4d", 2, 2, 1.0, 2.0, 3.0, 4.0) + bytes(12)
                      + struct.pack("<I", len(expression)) + expression + struct.pack("<IQ", 0, 7))
    fields: dict[str, object] | None = read_characteristic_matrix(payload, 0, len(payload), schema, {7})
    assert fields is not None
    assert fields["vmat:SIZEROW"] == 2
    assert fields["vmat:1:0"] == 3.0
    assert fields["expr"] == "curva ñ"
    assert read_characteristic_matrix(payload, 0, len(payload) - 1, schema, {7}) is None
    assert read_characteristic_matrix(payload, 0, len(payload), schema, set()) is None
    assert read_characteristic_matrix(struct.pack("<I", 0xffffffff) + payload[4:], 0, len(payload), schema, {7}) is None

    # The vendor export supplies an independent IEC curve and expression.
    source: Path = Path(__file__).parents[2] / "src" / "tests" / "data" / "grids" / "DGS" / "COES_dgs.dgs"
    header: dict[str, int] = dict()
    with source.open(encoding="utf-8") as stream:
        for line in stream:
            if line.startswith("$$TypChatoc;"):
                columns: list[str] = line.strip().split(";")[1:]
                header = {column.split("(", 1)[0]: index for index, column in enumerate(columns)}
            elif header and ";IEC Normal inverse;" in line:
                native: dgs_dev.TypChatoc = dgs_dev.TypChatoc.parse_line(line, header)
                assert native.vmat == [[0.14], [0.02], [1.0]]
                assert native.expr == "(((Tp*14)-5)/9)*((0.0086/(pow(Ip,0.02)-1))+0.0185)"
                break
            else:
                pass
        else:
            assert False, "Native IEC characteristic not found"


def test_graphic_layer_fields() -> None:
    """Decode layer vectors, UTF-8 annotations and bounded references.

    :return: None.
    """
    names: list[tuple[str, int]] = [
        ("loadGenPrioColsR", 300), ("loadGenPrioScalsR", 300), ("multiMapLayerConfStr", 302),
        ("annotationElementsStr", 302), ("localMapCatalogFile", 307), ("backgroundImageFile", 307),
        ("sObjs", 303), ("root_id", 400), ("fold_id", 400), ("filterPtr", 400),
        ("mapProviderUrl", 400), ("pIntGrfnet", 400), ("charact", 500), ("contents", 500),
    ]
    schema: Schema = Schema("IntGrflayer", [Field(name, kind, 0, 0) for name, kind in names])
    annotation: bytes = "S/E Peñón".encode("utf-8")
    payload: bytes = (struct.pack("<I2dIdI", 2, 118.0, 139.0, 1, 1.0, 0)
                      + struct.pack("<I", len(annotation)) + annotation
                      + struct.pack("<I", 4) + b"pane" + bytes(8) + struct.pack("<QQQQ", 7, 8, 0, 9))
    fields: dict[str, object] | None = read_graphic_layer(payload, 0, len(payload), schema, {7, 8, 9})
    assert fields is not None
    assert fields["loadGenPrioColsR:SIZEROW"] == 2
    assert fields["loadGenPrioColsR:1"] == 139.0
    assert fields["loadGenPrioScalsR:0"] == 1.0
    assert fields["annotationElementsStr"] == "S/E Peñón"
    assert fields["root_id"] == "7"
    assert fields["localMapCatalogFile"] == "pane"
    assert fields["filterPtr"] == "8"
    assert fields["pIntGrfnet"] == "9"
    newer_schema: Schema = Schema("IntGrflayer", [Field(name, kind, 0, 0) for name, kind in names if name != "filterPtr"])
    newer_payload: bytes = payload[:-32] + struct.pack("<QQQ", 7, 0, 9)
    newer_fields: dict[str, Any] | None = read_graphic_layer(newer_payload, 0, len(newer_payload), newer_schema, {7, 9})
    assert newer_fields is not None and newer_fields["pIntGrfnet"] == "9" and "filterPtr" not in newer_fields
    assert read_graphic_layer(newer_payload[:-1], 0, len(newer_payload) - 1, newer_schema, {7, 9}) is None
    assert read_graphic_layer(payload, 0, len(payload) - 1, schema, {7, 8, 9}) is None
    assert read_graphic_layer(payload, 0, len(payload), schema, {8, 9}) is None
    assert read_graphic_layer(struct.pack("<I", 0xffffffff) + payload[4:], 0, len(payload), schema, {7}) is None


def test_overcurrent_reference_fields() -> None:
    """Decode scalar and vector references with bounded lengths.

    :return: None.
    """
    schema: Schema = Schema("TypToc", [Field("dataExtBlob", 303, 0, 0), Field("root_id", 400, 0, 0),
                                      Field("fold_id", 400, 0, 0), Field("pIref", 400, 0, 0),
                                      Field("pcharac", 401, 0, 0), Field("prcharac", 401, 0, 0),
                                      Field("charact", 500, 0, 0)])
    payload: bytes = struct.pack("<IQQIQQIQ", 0, 7, 8, 2, 0, 9, 1, 10)
    fields: dict[str, object] | None = read_relay_references(payload, 0, len(payload), schema, {7, 8})
    assert fields is not None
    assert fields["pIref"] == "8"
    assert fields["pcharac:SIZEROW"] == 2
    assert fields["pcharac:0"] == ""
    assert fields["pcharac:1"] == "9"
    assert fields["prcharac:0"] == "10"
    assert read_relay_references(payload, 0, len(payload) - 1, schema, {7, 8}) is None
    assert read_relay_references(payload, 0, len(payload) + 1, schema, {7, 8}) is None
    assert read_relay_references(payload, 0, len(payload), schema, set()) is None
    char_schema: Schema = Schema("TypChar", [Field("dataExtBlob", 303, 0, 0), Field("root_id", 400, 0, 0),
                                              Field("fold_id", 400, 0, 0), Field("pref", 400, 0, 0),
                                              Field("pcharac", 401, 0, 0), Field("prcharac", 401, 0, 0),
                                              Field("charact", 500, 0, 0)])
    char_fields: dict[str, object] | None = read_relay_references(payload, 0, len(payload), char_schema, {7, 8})
    assert char_fields is not None and char_fields["pref"] == "8" and char_fields["pcharac:1"] == "9"
    relay_schema: Schema = Schema("RelMeasure", [Field("dataExtBlob", 303, 0, 0), Field("root_id", 400, 0, 0),
                                                Field("fold_id", 400, 0, 0), Field("typ_id", 400, 0, 0),
                                                Field("charact", 500, 0, 0)])
    relay_payload: bytes = struct.pack("<IQQ", 0, 7, 9)
    relay_fields: dict[str, object] | None = read_relay_references(
        relay_payload, 0, len(relay_payload), relay_schema, {7, 9})
    assert relay_fields == {"typ_id": "9"}
    assert read_relay_references(relay_payload, 0, len(relay_payload) - 1, relay_schema, {7, 9}) is None
    distance_schema: Schema = Schema("TypDismho", [Field("dataExtBlob", 303, 0, 0), Field("root_id", 400, 0, 0),
                                                   Field("fold_id", 400, 0, 0), Field("prefblock", 400, 0, 0),
                                                   Field("charact", 500, 0, 0)])
    assert read_relay_references(relay_payload, 0, len(relay_payload), distance_schema, {7, 9}) == {"prefblock": "9"}
    directional_schema: Schema = Schema("RelZpol", relay_schema.fields)
    assert read_relay_references(relay_payload, 0, len(relay_payload), directional_schema, {7, 9}) == {"typ_id": "9"}
