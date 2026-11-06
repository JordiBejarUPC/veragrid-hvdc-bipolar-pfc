"""Round-trip checks for the supported Sienna static-network subset."""

from pathlib import Path
import json

import pytest

import VeraGridEngine.Devices as dev
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.IO.sienna.sienna_to_veragrid import (load_sienna_document, parse_sienna_document,
                                                          sienna_to_veragrid)
from VeraGridEngine.IO.sienna.veragrid_to_sienna import save_veragrid_to_sienna
from VeraGridEngine.IO.sienna.devices.format_version import resolve_sienna_format_version
from VeraGridEngine.IO.sienna.devices.schema_object import SiennaObjectKind
from VeraGridEngine.IO.sienna.devices.schema_registry import get_sienna_object_parser, get_sienna_object_parsers
from VeraGridEngine.IO.sienna.devices.writer_registry import get_sienna_object_writers
from VeraGridEngine.IO.sienna.devices.operations.static_injection.standard_load import parse_sienna_standard_load
from VeraGridEngine.IO.sienna.devices.core.common.average_rate_curve import (parse_sienna_average_rate_curve,
                                                                              sienna_average_rate_curve_to_json)
from VeraGridEngine.IO.sienna.devices.core.common.linear_function_data import SiennaLinearFunctionData
from VeraGridEngine.IO.sienna.devices.core.common.value_curve import parse_sienna_value_curve
from VeraGridEngine.IO.sienna.devices.system_document import sienna_system_document_to_json


def build_sienna_export_grid() -> MultiCircuit:
    """Build the smallest VeraGrid circuit that exercises every supported Sienna component.

    :return: VeraGrid circuit with buses, one line and one static load.
    """
    circuit: MultiCircuit = MultiCircuit(name="sienna-round-trip", Sbase=100.0, fbase=50.0)
    area: dev.Area = dev.Area(name="North", code="10")
    zone: dev.Zone = dev.Zone(name="North-load", code="20", area=area)
    slack_bus: dev.Bus = dev.Bus(name="Slack", code="1", Vnom=220.0, is_slack=True, area=area, zone=zone)
    load_bus: dev.Bus = dev.Bus(name="Demand", code="2", Vnom=220.0, area=area, zone=zone)
    dc_bus: dev.Bus = dev.Bus(name="DC", code="5", Vnom=400.0, is_dc=True, area=area, zone=zone)
    line: dev.Line = dev.Line(bus_from=slack_bus, bus_to=load_bus, name="L1", code="3",
                              r=0.01, x=0.1, b=0.02, rate=100.0)
    load: dev.Load = dev.Load(name="D1", code="4", P=20.0, Q=5.0, contracted_power=20.0)
    shunt: dev.Shunt = dev.Shunt(name="S1", code="6", G=1.0, B=2.0)
    circuit.add_area(obj=area)
    circuit.add_zone(obj=zone)
    circuit.add_bus(obj=slack_bus)
    circuit.add_bus(obj=load_bus)
    circuit.add_bus(obj=dc_bus)
    circuit.add_line(obj=line)
    circuit.add_load(bus=load_bus, api_obj=load)
    circuit.add_shunt(bus=load_bus, api_obj=shunt)
    return circuit


def test_sienna_static_network_round_trip(tmp_path: Path) -> None:
    """Export and import the supported static Sienna network without external dependencies.

    :param tmp_path: Pytest temporary directory.
    :return: None.
    """
    circuit: MultiCircuit = build_sienna_export_grid()
    export_path: Path = tmp_path / "sienna.json"

    # The adapter currently needs only a pinned schema-root location for provenance.
    save_veragrid_to_sienna(circuit=circuit, file_name=str(export_path), schema_directory=tmp_path)
    document = load_sienna_document(file_name=str(export_path), schema_directory=tmp_path)
    restored_circuit: MultiCircuit = sienna_to_veragrid(document=document)

    assert restored_circuit.name == circuit.name
    assert restored_circuit.Sbase == circuit.Sbase
    assert restored_circuit.fBase == circuit.fBase
    assert restored_circuit.get_bus_number() == 3
    assert len(restored_circuit.get_areas()) == 1
    assert len(restored_circuit.get_zones()) == 1
    assert restored_circuit.get_buses()[0].area.name == "North"
    assert restored_circuit.get_buses()[2].is_dc
    assert restored_circuit.get_lines_number() == 1
    assert restored_circuit.get_loads_number() == 1
    assert restored_circuit.get_shunts_number() == 1
    assert restored_circuit.get_lines()[0].R == 0.01
    assert restored_circuit.get_loads()[0].P == 20.0
    assert restored_circuit.get_shunts()[0].B == 2.0


def test_sienna_parser_retains_unmapped_components_before_conversion() -> None:
    """Keep an unsupported Sienna component visible instead of silently discarding it.

    :return: None.
    """
    document_data: dict[str, object] = {
        "schema_version": "0.4.0",
        "components": {"AGC": [{"id": 1, "name": "A", "available": True, "bias": 0.0,
                               "K_p": 0.0, "K_i": 0.0, "K_d": 0.0, "delta_t": 1.0}]},
        "supplemental_attributes": list(), "supplemental_attribute_associations": list(),
        "plant_associations": list(), "combined_cycle_associations": list(), "service_associations": list(),
        "time_series_associations": list(), "time_series_storage_file": None,
    }
    document = parse_sienna_document(document_data)

    assert len(document.unmapped_components) == 1
    with pytest.raises(ValueError, match="AGC"):
        sienna_to_veragrid(document)


def test_sienna_format_profiles_reject_unknown_versions() -> None:
    """Keep new schema versions isolated until they receive an explicit profile.

    :return: None.
    """
    profile = resolve_sienna_format_version("0.4.0")

    assert profile.schema_checkout_tag == "v0.4.0"
    with pytest.raises(ValueError, match="Unsupported Sienna schema_version"):
        resolve_sienna_format_version("0.5.0")


def test_every_pinned_sienna_object_has_a_registered_parser() -> None:
    """Expose every published v0.4 schema type through the object registry.

    :return: None.
    """
    parsers = get_sienna_object_parsers()
    writers = get_sienna_object_writers()
    agc_parser = get_sienna_object_parser(SiennaObjectKind.AGC)
    agc = agc_parser({"id": 1, "name": "area-control", "available": True, "bias": 0.0,
                      "K_p": 0.0, "K_i": 0.0, "K_d": 0.0, "delta_t": 1.0})

    assert len(parsers) == len(SiennaObjectKind)
    assert len(writers) == len(SiennaObjectKind)
    assert agc.name == "area-control"
    assert "data" not in agc.__slots__


def test_standard_load_has_fixed_slots_for_declared_zip_fields() -> None:
    """Parse ZIP demand fields without retaining a dynamic JSON dictionary.

    :return: None.
    """
    standard_load = parse_sienna_standard_load({"id": 1, "name": "zip", "available": True, "bus": 2,
                                                "base_power": 100.0, "power_units": "NATURAL_UNITS",
                                                "constant_active_power": 10.0,
                                                "impedance_reactive_power": 2.5})

    assert standard_load.constant_active_power == 10.0
    assert standard_load.impedance_reactive_power == 2.5
    assert "data" not in standard_load.__slots__


def test_average_rate_curve_constructs_and_writes_a_typed_nested_model() -> None:
    """Replace nested JSON with the declared fixed-slot function-data object.

    :return: None.
    """
    curve = parse_sienna_average_rate_curve({"curve_type": "AVERAGE_RATE", "function_data": {
        "function_type": "LINEAR", "constant_term": 1.0, "proportional_term": 2.0}})

    assert isinstance(curve.function_data, SiennaLinearFunctionData)
    assert sienna_average_rate_curve_to_json(curve)["function_data"]["proportional_term"] == 2.0
    json.dumps(sienna_average_rate_curve_to_json(curve))


def test_value_curve_constructs_a_declared_union_member() -> None:
    """Parse a oneOf curve into its concrete fixed-slot member.

    :return: None.
    """
    value_curve = parse_sienna_value_curve({"value": {"curve_type": "AVERAGE_RATE", "function_data": {
        "function_type": "LINEAR", "constant_term": 1.0, "proportional_term": 2.0}}})

    assert value_curve.value.__class__.__name__ == "SiennaAverageRateCurve"


def test_system_document_writer_preserves_declared_empty_collections() -> None:
    """Write a fully typed minimal SystemDocument without a dynamic payload bag.

    :return: None.
    """
    document = parse_sienna_document({"schema_version": "0.4.0", "components": dict(),
                                     "supplemental_attributes": list(),
                                     "supplemental_attribute_associations": list(),
                                     "plant_associations": list(), "combined_cycle_associations": list(),
                                     "service_associations": list(), "time_series_associations": list(),
                                     "time_series_storage_file": None})
    encoded = sienna_system_document_to_json(document)

    assert all(len(items) == 0 for items in encoded["components"].values())
    assert encoded["supplemental_attributes"] == list()
    assert encoded["time_series_storage_file"] is None
