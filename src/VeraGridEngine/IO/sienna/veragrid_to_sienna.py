"""Convert the supported VeraGrid static-network subset into Sienna v0.4 JSON."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.IO.sienna.devices.enums import SiennaImpedanceUnitBasis, SiennaSchemaVersion, SiennaUnitSystem
from VeraGridEngine.IO.sienna.sienna_json_validator import SiennaJsonValidator


def save_veragrid_to_sienna(circuit: MultiCircuit, file_name: str, schema_directory: Path) -> None:
    """Convert, validate and write one Sienna SystemDocument JSON file.

    :param circuit: VeraGrid circuit to export.
    :param file_name: Destination JSON file name.
    :param schema_directory: Root directory of the pinned SiennaSchemas checkout.
    :return: None.
    :raises ValueError: When the circuit uses unsupported elements or lacks integer codes.
    """
    document: dict[str, Any] = veragrid_to_sienna_document(circuit)
    validator: SiennaJsonValidator = SiennaJsonValidator(schema_directory=schema_directory)
    validator.validate(document)
    with Path(file_name).open("w", encoding="utf-8") as document_file:
        json.dump(document, document_file, indent=2, sort_keys=True)
        document_file.write("\n")


def veragrid_to_sienna_document(circuit: MultiCircuit) -> dict[str, Any]:
    """Build a Sienna v0.4 SystemDocument from supported VeraGrid devices.

    :param circuit: VeraGrid circuit to export.
    :return: Sienna SystemDocument JSON data.
    :raises ValueError: When the circuit has devices this first adapter cannot preserve.
    """
    _validate_supported_veragrid_devices(circuit)
    components: dict[str, list[dict[str, Any]]] = {"ACBus": list(), "Arc": list(), "Line": list(),
                                                   "PowerLoad": list(), "Area": list(), "LoadZone": list(),
                                                   "DCBus": list(), "FixedAdmittance": list()}
    area_ids: dict[object, int] = dict()
    for area in circuit.get_areas():
        area_identifier: int = _get_sienna_identifier(area.code, "Area", area.name)
        area_ids[area] = area_identifier
        components["Area"].append({"id": area_identifier, "name": area.name, "base_power": circuit.Sbase,
                                   "power_units": SiennaUnitSystem.NATURAL_UNITS.value})
    load_zone_ids: dict[object, int] = dict()
    for load_zone in circuit.get_zones():
        load_zone_identifier: int = _get_sienna_identifier(load_zone.code, "LoadZone", load_zone.name)
        load_zone_ids[load_zone] = load_zone_identifier
        components["LoadZone"].append({"id": load_zone_identifier, "name": load_zone.name,
                                        "peak_active_power": 0.0, "peak_reactive_power": 0.0,
                                        "base_power": circuit.Sbase,
                                        "power_units": SiennaUnitSystem.NATURAL_UNITS.value})
    bus_ids: dict[object, int] = dict()
    for bus in circuit.get_buses():
        bus_identifier: int = _get_sienna_identifier(bus.code, "Bus", bus.name)
        bus_ids[bus] = bus_identifier
        area_identifier: int | None = area_ids.get(bus.area, None)
        load_zone_identifier: int | None = load_zone_ids.get(bus.zone, None)
        if bus.is_dc:
            dc_bus_data: dict[str, Any] = {"id": bus_identifier, "name": bus.name, "available": bus.active,
                                            "number": bus_identifier, "base_voltage": bus.Vnom,
                                            "magnitude": bus.Vm0,
                                            "voltage_limits": {"min": bus.Vmin, "max": bus.Vmax}}
            if area_identifier is not None:
                dc_bus_data["area"] = area_identifier
            else:
                pass
            if load_zone_identifier is not None:
                dc_bus_data["load_zone"] = load_zone_identifier
            else:
                pass
            components["DCBus"].append(dc_bus_data)
        else:
            ac_bus_data: dict[str, Any] = {"id": bus_identifier, "name": bus.name, "available": bus.active,
                                            "number": bus_identifier, "base_voltage": bus.Vnom,
                                            "magnitude": bus.Vm0, "angle": bus.Va0,
                                            "voltage_limits": {"min": bus.Vmin, "max": bus.Vmax},
                                            "bustype": "SLACK" if bus.is_slack else "PQ"}
            if area_identifier is not None:
                ac_bus_data["area"] = area_identifier
            else:
                pass
            if load_zone_identifier is not None:
                ac_bus_data["load_zone"] = load_zone_identifier
            else:
                pass
            components["ACBus"].append(ac_bus_data)
    arc_identifier: int = 1
    for line in circuit.get_lines():
        line_identifier: int = _get_sienna_identifier(line.code, "Line", line.name)
        from_identifier: int | None = bus_ids.get(line.bus_from, None)
        to_identifier: int | None = bus_ids.get(line.bus_to, None)
        if from_identifier is None or to_identifier is None:
            raise ValueError(f"Line '{line.name}' has a bus that is not in the circuit")
        else:
            pass
        components["Arc"].append({"id": arc_identifier, "from_id": from_identifier, "to_id": to_identifier})
        components["Line"].append({"id": line_identifier, "name": line.name, "available": line.active,
                                   # Sienna requires an initial flow, while an unsolved VeraGrid branch has none.
                                   "active_power_flow": 0.0, "reactive_power_flow": 0.0,
                                   "arc": arc_identifier, "r": line.R, "x": line.X,
                                   "base_power": circuit.Sbase, "power_units": SiennaUnitSystem.NATURAL_UNITS.value,
                                   "parameter_units": SiennaImpedanceUnitBasis.COMPONENT_BASE.value,
                                   "b": {"from": line.B / 2.0, "to": line.B / 2.0},
                                   "g": {"from": line.G / 2.0, "to": line.G / 2.0}, "rating": line.rate,
                                   "angle_limits": {"min": -6.283185307179586, "max": 6.283185307179586}})
        arc_identifier += 1
    for load in circuit.get_loads():
        load_identifier: int = _get_sienna_identifier(load.code, "Load", load.name)
        bus_identifier_value: int | None = bus_ids.get(load.bus, None)
        if bus_identifier_value is None:
            raise ValueError(f"Load '{load.name}' has a bus that is not in the circuit")
        else:
            components["PowerLoad"].append({"id": load_identifier, "name": load.name,
                                              "available": load.active, "bus": bus_identifier_value,
                                              "active_power": load.P, "reactive_power": load.Q,
                                              "base_power": circuit.Sbase,
                                              "power_units": SiennaUnitSystem.NATURAL_UNITS.value,
                                              "max_active_power": load.P,
                                              "max_reactive_power": load.Q})
    for shunt in circuit.get_shunts():
        shunt_identifier: int = _get_sienna_identifier(shunt.code, "Shunt", shunt.name)
        bus_identifier_value: int | None = bus_ids.get(shunt.bus, None)
        if bus_identifier_value is None:
            raise ValueError(f"Shunt '{shunt.name}' has a bus that is not in the circuit")
        else:
            components["FixedAdmittance"].append({"id": shunt_identifier, "name": shunt.name,
                                                   "available": shunt.active, "bus": bus_identifier_value,
                                                   "Y": {"real": shunt.G, "imag": shunt.B},
                                                   "admittance_units": "COMPONENT_MVAR",
                                                   "base_power": circuit.Sbase})
    return {"schema_version": SiennaSchemaVersion.V0_4_0.value, "name": circuit.name,
            "frequency": circuit.fBase, "components": components, "supplemental_attributes": list(),
            "supplemental_attribute_associations": list(), "plant_associations": list(),
            "combined_cycle_associations": list(), "service_associations": list(),
            "trading_hub_associations": list(), "voltage_control_associations": list(),
            "time_series_associations": list(), "time_series_storage_file": None}


def _validate_supported_veragrid_devices(circuit: MultiCircuit) -> None:
    """Reject VeraGrid devices the first Sienna adapter cannot preserve.

    :param circuit: VeraGrid circuit to inspect.
    :return: None.
    :raises ValueError: When unsupported non-empty device groups are found.
    """
    unsupported_groups: dict[str, int] = {"generators": circuit.get_generators_number(),
                                          "transformers": circuit.get_transformers2w_number(),
                                          "batteries": circuit.get_batteries_number(),
                                          "static_generators": circuit.get_static_generators_number()}
    for group_name, group_count in unsupported_groups.items():
        if group_count > 0:
            raise ValueError(f"Sienna export does not yet support VeraGrid {group_name}")
        else:
            pass


def _get_sienna_identifier(code: str, device_type: str, device_name: str) -> int:
    """Read the required integer Sienna identifier from a VeraGrid device code.

    :param code: VeraGrid secondary code.
    :param device_type: VeraGrid device type for diagnostics.
    :param device_name: VeraGrid device name for diagnostics.
    :return: Sienna integer identifier.
    :raises ValueError: When the VeraGrid device code is not a positive integer.
    """
    try:
        identifier: int = int(code)
    except ValueError as error:
        raise ValueError(f"{device_type} '{device_name}' needs an integer code for Sienna export") from error
    if identifier <= 0:
        raise ValueError(f"{device_type} '{device_name}' needs a positive integer code for Sienna export")
    else:
        return identifier
