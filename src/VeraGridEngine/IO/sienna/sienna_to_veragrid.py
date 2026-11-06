"""Convert the supported Sienna v0.4 static-network subset into VeraGrid."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import VeraGridEngine.Devices as dev
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.IO.sienna.devices import (SiennaACBus, SiennaArc, SiennaArea, SiennaDCBus, SiennaLine,
                                               SiennaLoadZone, SiennaPowerLoad, SiennaSchemaVersion,
                                               SiennaSystemDocument, parse_sienna_ac_bus, parse_sienna_arc,
                                               parse_sienna_area, parse_sienna_dc_bus, parse_sienna_line,
                                               parse_sienna_load_zone, parse_sienna_power_load,
                                               SiennaFixedAdmittance, parse_sienna_fixed_admittance)
from VeraGridEngine.IO.sienna.devices.schema_object import SiennaObjectKind, parse_sienna_schema_object
from VeraGridEngine.IO.sienna.devices.core.common.min_max import SiennaMinMax
from VeraGridEngine.IO.sienna.sienna_json_validator import SiennaJsonValidator
from VeraGridEngine.IO.sienna.devices.format_version import resolve_sienna_format_version
from VeraGridEngine.IO.sienna.devices.core.associations.supplemental_attribute_association import (SiennaSupplementalAttributeAssociation,
                                                                                                    parse_sienna_supplemental_attribute_association)
from VeraGridEngine.IO.sienna.devices.operations.associations.plant_association import parse_sienna_plant_association
from VeraGridEngine.IO.sienna.devices.operations.associations.combined_cycle_association import parse_sienna_combined_cycle_association
from VeraGridEngine.IO.sienna.devices.operations.associations.service_association import parse_sienna_service_association
from VeraGridEngine.IO.sienna.devices.operations.associations.trading_hub_association import parse_sienna_trading_hub_association
from VeraGridEngine.IO.sienna.devices.operations.associations.voltage_control_association import parse_sienna_voltage_control_association
from VeraGridEngine.IO.sienna.devices.time_series.time_series_association import parse_sienna_time_series_association


def load_sienna_document(file_name: str, schema_directory: Path) -> SiennaSystemDocument:
    """Load, validate and parse one pinned-version Sienna SystemDocument JSON file.

    :param file_name: SystemDocument JSON file name.
    :param schema_directory: Root directory of the pinned SiennaSchemas checkout.
    :return: Parsed supported Sienna SystemDocument.
    :raises ValueError: When the document is invalid or outside the supported subset.
    """
    with Path(file_name).open(encoding="utf-8") as document_file:
        raw_document: Any = json.load(document_file)
    if not isinstance(raw_document, dict):
        raise ValueError("Sienna SystemDocument root must be an object")
    else:
        pass
    validator: SiennaJsonValidator = SiennaJsonValidator(schema_directory=schema_directory)
    validator.validate(raw_document)
    return parse_sienna_document(raw_document)


def parse_sienna_document(data: dict[str, Any]) -> SiennaSystemDocument:
    """Create Sienna device objects from a schema-validated document.

    :param data: Schema-validated Sienna SystemDocument data.
    :return: Parsed Sienna SystemDocument.
    :raises ValueError: When required conversion metadata is absent or unsupported.
    """
    schema_version_value: Any | None = data.get("schema_version", None)
    if not isinstance(schema_version_value, str):
        raise ValueError("Sienna schema_version must be a string")
    else:
        resolve_sienna_format_version(schema_version_value)
    _validate_empty_association_tables(data)
    components: Any | None = data.get("components", None)
    if not isinstance(components, dict):
        raise ValueError("Sienna SystemDocument components must be an object")
    else:
        pass
    areas: list[SiennaArea] = _parse_areas(components)
    load_zones: list[SiennaLoadZone] = _parse_load_zones(components)
    buses: list[SiennaACBus] = _parse_ac_buses(components)
    dc_buses: list[SiennaDCBus] = _parse_dc_buses(components)
    arcs: list[SiennaArc] = _parse_arcs(components)
    lines: list[SiennaLine] = _parse_lines(components)
    power_loads: list[SiennaPowerLoad] = _parse_power_loads(components)
    fixed_admittances: list[SiennaFixedAdmittance] = _parse_fixed_admittances(components)
    unmapped_components: dict[SiennaObjectKind, list[object]] = _parse_unmapped_components(components)
    supplemental_attribute_associations: list[SiennaSupplementalAttributeAssociation] = [parse_sienna_supplemental_attribute_association(row) for row in data.get("supplemental_attribute_associations", list())]
    supplemental_attributes: list[object] = _parse_supplemental_attributes(
        values=data.get("supplemental_attributes", list()), associations=supplemental_attribute_associations)
    return SiennaSystemDocument(schema_version=SiennaSchemaVersion.V0_4_0, name=data.get("name", None),
                                description=data.get("description", None), frequency=data.get("frequency", None),
                                areas=areas, load_zones=load_zones,
                                buses=buses, dc_buses=dc_buses, arcs=arcs, lines=lines, power_loads=power_loads,
                                fixed_admittances=fixed_admittances, unmapped_components=unmapped_components,
                                supplemental_attributes=supplemental_attributes,
                                supplemental_attribute_associations=supplemental_attribute_associations,
                                plant_associations=[parse_sienna_plant_association(row) for row in data.get("plant_associations", list())],
                                combined_cycle_associations=[parse_sienna_combined_cycle_association(row) for row in data.get("combined_cycle_associations", list())],
                                service_associations=[parse_sienna_service_association(row) for row in data.get("service_associations", list())],
                                trading_hub_associations=[parse_sienna_trading_hub_association(row) for row in data.get("trading_hub_associations", list())],
                                voltage_control_associations=[parse_sienna_voltage_control_association(row) for row in data.get("voltage_control_associations", list())],
                                time_series_associations=[parse_sienna_time_series_association(row) for row in data.get("time_series_associations", list())],
                                ext=data.get("ext", dict()),
                                time_series_storage_file=data.get("time_series_storage_file", None))


def _parse_supplemental_attributes(values: object, associations: list[SiennaSupplementalAttributeAssociation]) -> list[object]:
    """Materialize supplemental attributes through their declared association discriminator.

    :param values: Raw supplemental-attribute JSON rows.
    :param associations: Typed rows carrying the declared attribute type for each identifier.
    :return: Concrete fixed-slot supplemental-attribute models.
    :raises ValueError: When a row lacks a declared association discriminator.
    """
    if not isinstance(values, list):
        raise ValueError("Sienna SystemDocument supplemental_attributes must be an array")
    else:
        pass
    attribute_kinds: dict[int, SiennaObjectKind] = dict()
    for association in associations:
        attribute_type: str = association.attribute_type
        attribute_identifier: int = association.attribute_id
        try:
            attribute_kinds[attribute_identifier] = SiennaObjectKind(attribute_type)
        except ValueError as error:
            raise ValueError(f"Unsupported Sienna supplemental attribute type '{attribute_type}'") from error
    parsed_attributes: list[object] = list()
    for value in values:
        if isinstance(value, dict):
            raw_identifier: object = value.get("id", None)
            if isinstance(raw_identifier, int):
                kind: SiennaObjectKind | None = attribute_kinds.get(raw_identifier, None)
                if kind is None:
                    raise ValueError(f"Supplemental attribute {raw_identifier} has no declared association")
                else:
                    parsed_attributes.append(parse_sienna_schema_object(kind=kind, data=value))
            else:
                raise ValueError("Supplemental attribute must declare an integer id")
        else:
            raise ValueError("Supplemental attribute must be a JSON object")
    return parsed_attributes


def sienna_to_veragrid(document: SiennaSystemDocument) -> MultiCircuit:
    """Convert a parsed Sienna document into a VeraGrid MultiCircuit.

    :param document: Parsed and validated Sienna SystemDocument.
    :return: VeraGrid circuit with the supported static network.
    :raises ValueError: When cross-reference or base-power constraints are invalid.
    """
    if len(document.unmapped_components) > 0:
        unsupported_kinds: list[str] = list()
        for object_kind in document.unmapped_components:
            unsupported_kinds.append(object_kind.value)
        raise ValueError(f"VeraGrid conversion does not yet support Sienna components: {unsupported_kinds}")
    else:
        pass
    base_power: float = _get_common_base_power(document)
    frequency: float = 50.0 if document.frequency is None else document.frequency
    circuit: MultiCircuit = MultiCircuit(name="" if document.name is None else document.name,
                                        Sbase=base_power, fbase=frequency)
    areas_by_id: dict[int, dev.Area] = dict()
    for sienna_area in document.areas:
        area: dev.Area = dev.Area(name=sienna_area.name, code=str(sienna_area.identifier))
        areas_by_id[sienna_area.identifier] = area
        circuit.add_area(obj=area)
    zones_by_id: dict[int, dev.Zone] = dict()
    for sienna_load_zone in document.load_zones:
        load_zone: dev.Zone = dev.Zone(name=sienna_load_zone.name, code=str(sienna_load_zone.identifier))
        zones_by_id[sienna_load_zone.identifier] = load_zone
        circuit.add_zone(obj=load_zone)
    buses_by_id: dict[int, dev.Bus] = dict()
    for sienna_bus in document.buses:
        bus: dev.Bus = _convert_bus(sienna_bus, areas_by_id, zones_by_id)
        buses_by_id[sienna_bus.identifier] = bus
        circuit.add_bus(obj=bus)
    for sienna_dc_bus in document.dc_buses:
        dc_bus: dev.Bus = _convert_dc_bus(sienna_dc_bus, areas_by_id, zones_by_id)
        buses_by_id[sienna_dc_bus.identifier] = dc_bus
        circuit.add_bus(obj=dc_bus)
    arcs_by_id: dict[int, SiennaArc] = dict()
    for arc in document.arcs:
        _validate_arc_buses(arc, buses_by_id)
        arcs_by_id[arc.identifier] = arc
    for sienna_line in document.lines:
        arc: SiennaArc | None = arcs_by_id.get(sienna_line.arc, None)
        if arc is None:
            raise ValueError(f"Line '{sienna_line.name}' references unknown Arc {sienna_line.arc}")
        else:
            pass
        if sienna_line.base_power != circuit.Sbase:
            raise ValueError(f"Line '{sienna_line.name}' base_power differs from the VeraGrid circuit base")
        else:
            line: dev.Line = dev.Line(bus_from=buses_by_id[arc.from_id], bus_to=buses_by_id[arc.to_id],
                                      name=sienna_line.name, code=str(sienna_line.identifier),
                                      r=sienna_line.resistance, x=sienna_line.reactance,
                                      b=sienna_line.susceptance, g=sienna_line.conductance,
                                      rate=sienna_line.rating, active=sienna_line.available)
            circuit.add_line(obj=line)
    for sienna_load in document.power_loads:
        bus: dev.Bus | None = buses_by_id.get(sienna_load.bus, None)
        if bus is None:
            raise ValueError(f"PowerLoad '{sienna_load.name}' references unknown ACBus {sienna_load.bus}")
        else:
            load: dev.Load = dev.Load(name=sienna_load.name, code=str(sienna_load.identifier),
                                      P=sienna_load.active_power, Q=sienna_load.reactive_power,
                                      active=sienna_load.available)
            circuit.add_load(bus=bus, api_obj=load)
    for sienna_shunt in document.fixed_admittances:
        bus: dev.Bus | None = buses_by_id.get(sienna_shunt.bus, None)
        if bus is None:
            raise ValueError(f"FixedAdmittance '{sienna_shunt.name}' references unknown bus {sienna_shunt.bus}")
        else:
            shunt: dev.Shunt = dev.Shunt(name=sienna_shunt.name, code=str(sienna_shunt.identifier),
                                         G=sienna_shunt.conductance, B=sienna_shunt.susceptance,
                                         active=sienna_shunt.available)
            circuit.add_shunt(bus=bus, api_obj=shunt)
    return circuit


def _parse_ac_buses(components: dict[str, Any]) -> list[SiennaACBus]:
    """Parse the Sienna ACBus bucket into explicit bus objects.

    :param components: Raw Sienna components mapping.
    :return: Parsed AC buses.
    """
    component_data: Any | None = components.get("ACBus", list())
    if not isinstance(component_data, list):
        raise ValueError("Sienna component bucket 'ACBus' must be an array")
    else:
        buses: list[SiennaACBus] = list()
        for component in component_data:
            if not isinstance(component, dict):
                raise ValueError("Sienna component bucket 'ACBus' contains a non-object")
            else:
                buses.append(parse_sienna_ac_bus(component))
        return buses


def _parse_areas(components: dict[str, Any]) -> list[SiennaArea]:
    """Parse the Sienna Area bucket into explicit area objects.

    :param components: Raw Sienna components mapping.
    :return: Parsed areas.
    """
    component_data: Any | None = components.get("Area", list())
    if not isinstance(component_data, list):
        raise ValueError("Sienna component bucket 'Area' must be an array")
    else:
        areas: list[SiennaArea] = list()
        for component in component_data:
            if not isinstance(component, dict):
                raise ValueError("Sienna component bucket 'Area' contains a non-object")
            else:
                areas.append(parse_sienna_area(component))
        return areas


def _parse_load_zones(components: dict[str, Any]) -> list[SiennaLoadZone]:
    """Parse the Sienna LoadZone bucket into explicit load-zone objects.

    :param components: Raw Sienna components mapping.
    :return: Parsed load zones.
    """
    component_data: Any | None = components.get("LoadZone", list())
    if not isinstance(component_data, list):
        raise ValueError("Sienna component bucket 'LoadZone' must be an array")
    else:
        load_zones: list[SiennaLoadZone] = list()
        for component in component_data:
            if not isinstance(component, dict):
                raise ValueError("Sienna component bucket 'LoadZone' contains a non-object")
            else:
                load_zones.append(parse_sienna_load_zone(component))
        return load_zones


def _parse_dc_buses(components: dict[str, Any]) -> list[SiennaDCBus]:
    """Parse the Sienna DCBus bucket into explicit DC-bus objects.

    :param components: Raw Sienna components mapping.
    :return: Parsed DC buses.
    """
    component_data: Any | None = components.get("DCBus", list())
    if not isinstance(component_data, list):
        raise ValueError("Sienna component bucket 'DCBus' must be an array")
    else:
        dc_buses: list[SiennaDCBus] = list()
        for component in component_data:
            if not isinstance(component, dict):
                raise ValueError("Sienna component bucket 'DCBus' contains a non-object")
            else:
                dc_buses.append(parse_sienna_dc_bus(component))
        return dc_buses


def _parse_arcs(components: dict[str, Any]) -> list[SiennaArc]:
    """Parse the Sienna Arc bucket into explicit arc objects.

    :param components: Raw Sienna components mapping.
    :return: Parsed arcs.
    """
    component_data: Any | None = components.get("Arc", list())
    if not isinstance(component_data, list):
        raise ValueError("Sienna component bucket 'Arc' must be an array")
    else:
        arcs: list[SiennaArc] = list()
        for component in component_data:
            if not isinstance(component, dict):
                raise ValueError("Sienna component bucket 'Arc' contains a non-object")
            else:
                arcs.append(parse_sienna_arc(component))
        return arcs


def _parse_lines(components: dict[str, Any]) -> list[SiennaLine]:
    """Parse the Sienna Line bucket into explicit line objects.

    :param components: Raw Sienna components mapping.
    :return: Parsed lines.
    """
    component_data: Any | None = components.get("Line", list())
    if not isinstance(component_data, list):
        raise ValueError("Sienna component bucket 'Line' must be an array")
    else:
        lines: list[SiennaLine] = list()
        for component in component_data:
            if not isinstance(component, dict):
                raise ValueError("Sienna component bucket 'Line' contains a non-object")
            else:
                lines.append(parse_sienna_line(component))
        return lines


def _parse_power_loads(components: dict[str, Any]) -> list[SiennaPowerLoad]:
    """Parse the Sienna PowerLoad bucket into explicit load objects.

    :param components: Raw Sienna components mapping.
    :return: Parsed static loads.
    """
    component_data: Any | None = components.get("PowerLoad", list())
    if not isinstance(component_data, list):
        raise ValueError("Sienna component bucket 'PowerLoad' must be an array")
    else:
        power_loads: list[SiennaPowerLoad] = list()
        for component in component_data:
            if not isinstance(component, dict):
                raise ValueError("Sienna component bucket 'PowerLoad' contains a non-object")
            else:
                power_loads.append(parse_sienna_power_load(component))
        return power_loads


def _parse_fixed_admittances(components: dict[str, Any]) -> list[SiennaFixedAdmittance]:
    """Parse the Sienna FixedAdmittance bucket into explicit shunt objects.

    :param components: Raw Sienna components mapping.
    :return: Parsed fixed shunts.
    """
    component_data: Any | None = components.get("FixedAdmittance", list())
    if not isinstance(component_data, list):
        raise ValueError("Sienna component bucket 'FixedAdmittance' must be an array")
    else:
        fixed_admittances: list[SiennaFixedAdmittance] = list()
        for component in component_data:
            if not isinstance(component, dict):
                raise ValueError("Sienna component bucket 'FixedAdmittance' contains a non-object")
            else:
                fixed_admittances.append(parse_sienna_fixed_admittance(component))
        return fixed_admittances


def _parse_unmapped_components(components: dict[str, Any]) -> dict[SiennaObjectKind, list[object]]:
    """Retain all non-converted SystemDocument component buckets losslessly.

    :param components: Raw Sienna components mapping.
    :return: Unmapped components indexed by their published Sienna kind.
    """
    mapped_types: set[str] = {"ACBus", "Arc", "Area", "DCBus", "FixedAdmittance", "Line", "LoadZone",
                              "PowerLoad"}
    parsed_components: dict[SiennaObjectKind, list[object]] = dict()
    for component_type, component_values in components.items():
        if component_type not in mapped_types:
            kind: SiennaObjectKind = SiennaObjectKind(component_type)
            objects: list[object] = list()
            if not isinstance(component_values, list):
                raise ValueError(f"Sienna component bucket '{component_type}' must be an array")
            else:
                for component_value in component_values:
                    if not isinstance(component_value, dict):
                        raise ValueError(f"Sienna component bucket '{component_type}' contains a non-object")
                    else:
                        objects.append(parse_sienna_schema_object(kind=kind, data=component_value))
            parsed_components[kind] = objects
        else:
            pass
    return parsed_components


def _validate_empty_association_tables(data: dict[str, Any]) -> None:
    """Reject unsupported associations and profile sidecars before conversion.

    :param data: Raw Sienna SystemDocument data.
    :return: None.
    :raises ValueError: When the document contains unsupported data that would be lost.
    """
    table_names: list[str] = ["supplemental_attributes", "supplemental_attribute_associations",
                              "plant_associations", "combined_cycle_associations", "service_associations",
                              "trading_hub_associations", "voltage_control_associations",
                              "time_series_associations"]
    for table_name in table_names:
        table_value: Any | None = data.get(table_name, list())
        if table_value != list():
            raise ValueError(f"Sienna '{table_name}' is not supported by this static-network adapter")
        else:
            pass
    sidecar_name: Any | None = data.get("time_series_storage_file", None)
    if sidecar_name is not None:
        raise ValueError("Sienna time_series_storage_file is not supported by this static-network adapter")
    else:
        pass


def _get_common_base_power(document: SiennaSystemDocument) -> float:
    """Select the shared base power required by VeraGrid's per-unit network model.

    :param document: Parsed Sienna SystemDocument.
    :return: Common base power in MVA.
    :raises ValueError: When component bases disagree.
    """
    base_powers: list[float] = list()
    for line in document.lines:
        base_powers.append(line.base_power)
    for area in document.areas:
        base_powers.append(area.base_power)
    for load_zone in document.load_zones:
        base_powers.append(load_zone.base_power)
    for power_load in document.power_loads:
        base_powers.append(power_load.base_power)
    for fixed_admittance in document.fixed_admittances:
        base_powers.append(fixed_admittance.base_power)
    if len(base_powers) == 0:
        return 100.0
    else:
        base_power: float = base_powers[0]
        for candidate_base_power in base_powers:
            if candidate_base_power != base_power:
                raise ValueError("Sienna component base_power values must match for VeraGrid conversion")
            else:
                pass
        return base_power


def _convert_bus(sienna_bus: SiennaACBus, areas_by_id: dict[int, dev.Area],
                 zones_by_id: dict[int, dev.Zone]) -> dev.Bus:
    """Convert one Sienna AC bus into its VeraGrid counterpart.

    :param sienna_bus: Parsed Sienna AC bus.
    :return: VeraGrid bus.
    """
    limits: SiennaMinMax | None = sienna_bus.voltage_limits
    vmin: float = 0.9 if limits is None else float(limits.min)
    vmax: float = 1.1 if limits is None else float(limits.max)
    is_slack: bool = sienna_bus.bus_type == "SLACK" or sienna_bus.bus_type == "REF"
    area: dev.Area | None = None
    zone: dev.Zone | None = None
    # Sienna uses integer references, which must resolve before the VeraGrid bus is constructed.
    if sienna_bus.area is not None:
        area = areas_by_id.get(sienna_bus.area, None)
        if area is None:
            raise ValueError(f"ACBus '{sienna_bus.name}' references unknown Area {sienna_bus.area}")
        else:
            pass
    else:
        pass
    if sienna_bus.load_zone is not None:
        zone = zones_by_id.get(sienna_bus.load_zone, None)
        if zone is None:
            raise ValueError(f"ACBus '{sienna_bus.name}' references unknown LoadZone {sienna_bus.load_zone}")
        else:
            pass
    else:
        pass
    return dev.Bus(name=sienna_bus.name, code=str(sienna_bus.identifier), area=area, zone=zone,
                   Vnom=10.0 if sienna_bus.base_voltage is None else sienna_bus.base_voltage,
                   vmin=vmin, vmax=vmax, Vm0=1.0 if sienna_bus.magnitude is None else sienna_bus.magnitude,
                   Va0=0.0 if sienna_bus.angle is None else sienna_bus.angle,
                   active=sienna_bus.available, is_slack=is_slack)


def _convert_dc_bus(sienna_bus: SiennaDCBus, areas_by_id: dict[int, dev.Area],
                    zones_by_id: dict[int, dev.Zone]) -> dev.Bus:
    """Convert one Sienna DC bus into its VeraGrid counterpart.

    :param sienna_bus: Parsed Sienna DC bus.
    :param areas_by_id: Converted areas by Sienna identifier.
    :param zones_by_id: Converted load zones by Sienna identifier.
    :return: VeraGrid DC bus.
    :raises ValueError: When referenced areas or load zones are absent.
    """
    area: dev.Area | None = None
    zone: dev.Zone | None = None
    limits: dict[str, float] | None = sienna_bus.voltage_limits
    if sienna_bus.area is not None:
        area = areas_by_id.get(sienna_bus.area, None)
        if area is None:
            raise ValueError(f"DCBus '{sienna_bus.name}' references unknown Area {sienna_bus.area}")
        else:
            pass
    else:
        pass
    if sienna_bus.load_zone is not None:
        zone = zones_by_id.get(sienna_bus.load_zone, None)
        if zone is None:
            raise ValueError(f"DCBus '{sienna_bus.name}' references unknown LoadZone {sienna_bus.load_zone}")
        else:
            pass
    else:
        pass
    return dev.Bus(name=sienna_bus.name, code=str(sienna_bus.identifier), area=area, zone=zone, is_dc=True,
                   Vnom=10.0 if sienna_bus.base_voltage is None else sienna_bus.base_voltage,
                   vmin=0.9 if limits is None else float(limits.min),
                   vmax=1.1 if limits is None else float(limits.max),
                   Vm0=1.0 if sienna_bus.magnitude is None else sienna_bus.magnitude,
                   active=sienna_bus.available)


def _validate_arc_buses(arc: SiennaArc, buses_by_id: dict[int, dev.Bus]) -> None:
    """Validate that both endpoints of one Sienna arc exist.

    :param arc: Sienna arc to validate.
    :param buses_by_id: Converted buses indexed by Sienna identifier.
    :return: None.
    :raises ValueError: When either endpoint is missing.
    """
    if arc.from_id not in buses_by_id:
        raise ValueError(f"Arc {arc.identifier} references unknown from_id {arc.from_id}")
    elif arc.to_id not in buses_by_id:
        raise ValueError(f"Arc {arc.identifier} references unknown to_id {arc.to_id}")
    else:
        pass
