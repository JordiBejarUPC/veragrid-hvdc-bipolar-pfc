# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Apply the project's line catalogue and infer missing station connections."""

import json
import math
from typing import Any

from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Devices.Branches.line import Line
from VeraGridEngine.Devices.Branches.overhead_line_type import OverheadLineType
from VeraGridEngine.Devices.Branches.sequence_line_type import SequenceLineType
from VeraGridEngine.Devices.Branches.underground_line_type import UndergroundLineType
from VeraGridEngine.Devices.Branches.transformer import Transformer2W
from VeraGridEngine.Devices.Substation.bus import Bus
from VeraGridEngine.Devices.multi_circuit import MultiCircuit


def apply_power_line_catalogue(imported: MultiCircuit, catalogue: MultiCircuit, logger: Logger) -> None:
    """Match AC lines to catalogue entries with the same voltage and circuit count.

    :param imported: Circuit assembled from OSM features.
    :param catalogue: Current project, which owns the catalogue and base values.
    :param logger: Import log receiving unmatched and ambiguous cases.
    :return: None.
    """
    templates: list[OverheadLineType | UndergroundLineType | SequenceLineType] = list()
    for group in (catalogue.overhead_line_types, catalogue.underground_cable_types, catalogue.sequence_line_types):
        for template in group:
            templates.append(template)
    for line in imported.get_lines():
        properties: dict[str, Any] = json.loads(line.comment)
        count_value: Any = properties.get('circuits', None)
        count: int = 0
        if isinstance(count_value, (str, int, float)) and not isinstance(count_value, bool):
            try:
                number: float = float(count_value)
                if math.isfinite(number) and number >= 1 and number.is_integer():
                    count = int(number)
                else:
                    pass
            except ValueError:
                pass
        else:
            pass
        voltage: float = line.bus_from.Vnom
        matches: list[OverheadLineType | UndergroundLineType | SequenceLineType] = list()
        for template in templates:
            if (count > 0 and voltage > 0 and template.n_circuits == count
                    and math.isclose(template.Vnom, voltage, rel_tol=0.001, abs_tol=0.001)):
                matches.append(template)
            else:
                pass
        if len(matches) == 1:
            template = matches[0]
            if isinstance(template, OverheadLineType) and not template.is_computed():
                logger.add_warning('Matching overhead template has no computed data', device=line.name, value=template.name)
            elif isinstance(template, UndergroundLineType) and template.has_physical_data() and not template.is_computed():
                logger.add_warning('Matching underground template has no computed data', device=line.name, value=template.name)
            else:
                line.apply_template(template, Sbase=catalogue.Sbase, freq=catalogue.fBase, logger=logger)
                line.design_rate = line.rate
                logger.add_info('Matched line catalogue template', device=line.name, value=template.name)
                if count > 1:
                    logger.add_warning('Only the first circuit is represented; parallel circuits require review', device=line.name)
                else:
                    pass
        elif len(matches) > 1:
            logger.add_warning('Multiple line templates match; no template assigned', device=line.name, value=len(matches))
        else:
            logger.add_warning('No line template matches the known voltage and circuit count', device=line.name)


def infer_power_transformers(imported: MultiCircuit, logger: Logger) -> None:
    """Connect otherwise disconnected known AC voltage levels at each line site.

    The inferred rating is the maximum available incident line rating. The
    resulting transformer remains inactive and has unknown impedance.

    :param imported: Imported circuit with line templates already applied.
    :param logger: Import log.
    :return: None.
    """
    site_buses: dict[str, list[Bus]] = dict()
    site_lines: dict[str, list[Line]] = dict()
    connections: list[tuple[Bus, Bus]] = list()
    for bus in imported.buses:
        if bus.substation is not None and not bus.is_dc and not bus.internal and bus.Vnom > 0.0:
            site_buses.setdefault(bus.substation.idtag, list()).append(bus)
        else:
            pass
    for line in imported.get_lines():
        if line.bus_from.substation is not None:
            site_lines.setdefault(line.bus_from.substation.idtag, list()).append(line)
        else:
            pass
        if line.bus_to.substation is not None and line.bus_to.substation is not line.bus_from.substation:
            site_lines.setdefault(line.bus_to.substation.idtag, list()).append(line)
        else:
            pass
    for transformer in imported.get_transformers2w():
        if transformer.bus_from is not None and transformer.bus_to is not None:
            connections.append((transformer.bus_from, transformer.bus_to))
        else:
            pass
    for transformer in imported.get_transformers3w():
        if transformer.bus1 is not None and transformer.bus2 is not None and transformer.bus3 is not None:
            connections.append((transformer.bus1, transformer.bus2))
            connections.append((transformer.bus2, transformer.bus3))
        else:
            pass
    site_connections: dict[str, list[tuple[Bus, Bus]]] = dict()
    for first, second in connections:
        if first.substation is not None and first.substation is second.substation:
            site_connections.setdefault(first.substation.idtag, list()).append((first, second))
        else:
            pass
    for site in imported.substations:
        buses: list[Bus] = sorted(site_buses.get(site.idtag, list()), key=bus_voltage, reverse=True)
        incident: list[Line] = site_lines.get(site.idtag, list())
        if len(buses) > 1 and incident:
            groups: dict[str, str] = {bus.idtag: bus.idtag for bus in buses}
            for first, second in site_connections.get(site.idtag, list()):
                join_power_buses(groups, first, second)
            for index in range(len(buses) - 1):
                high: Bus = buses[index]
                low: Bus = buses[index + 1]
                if high.Vnom != low.Vnom and groups[high.idtag] != groups[low.idtag]:
                    rating: float = max((line.rate for line in incident if line.bus_from in (high, low)
                                         or line.bus_to in (high, low)), default=0.0)
                    transformer = Transformer2W(name=f'Inferred {site.name} {high.Vnom:g}/{low.Vnom:g} kV',
                                                bus_from=high, bus_to=low, HV=high.Vnom, LV=low.Vnom,
                                                nominal_power=rating, rate=rating, design_rate=rating,
                                                r=0.0, x=0.0, g=0.0, b=0.0, active=False)
                    transformer.comment = 'Inferred from line voltage levels; transformer presence and parameters require review.'
                    imported.add_transformer2w(transformer)
                    join_power_buses(groups, high, low)
                    logger.add_warning('Inferred transformer between voltage levels', device=transformer.name, value=rating)
                else:
                    pass
        else:
            pass


def bus_voltage(bus: Bus) -> float:
    """Return nominal voltage for ordering station buses.

    :param bus: Station bus.
    :return: Nominal voltage in kV.
    """
    return bus.Vnom


def join_power_buses(groups: dict[str, str], first: Bus, second: Bus) -> None:
    """Join known station-bus components using an existing transformer.

    :param groups: Bus IDs mapped to their current component.
    :param first: First transformer bus.
    :param second: Second transformer bus.
    :return: None.
    """
    first_group: str | None = groups.get(first.idtag, None)
    second_group: str | None = groups.get(second.idtag, None)
    if first_group is not None and second_group is not None and first_group != second_group:
        for key in groups:
            if groups[key] == second_group:
                groups[key] = first_group
            else:
                pass
    else:
        pass
