"""Extract experimentally identified electrical data from PSS/E SAV files."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import struct
from typing import Any
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.IO.raw.psse_circuit import PsseCircuit
from VeraGridEngine.IO.raw.versioned.base.area import RawArea
from VeraGridEngine.IO.raw.versioned.base.branch import RawBranch
from VeraGridEngine.IO.raw.versioned.base.bus import RawBus
from VeraGridEngine.IO.raw.versioned.base.fixed_shunt import RawFixedShunt
from VeraGridEngine.IO.raw.versioned.base.generator import RawGenerator
from VeraGridEngine.IO.raw.versioned.base.load import RawLoad
from VeraGridEngine.IO.raw.versioned.base.owner import RawOwner
from VeraGridEngine.IO.raw.versioned.base.switched_shunt import RawSwitchedShunt
from VeraGridEngine.IO.raw.versioned.base.system_switching_device import RawSystemSwitchingDevice
from VeraGridEngine.IO.raw.versioned.base.transformer import RawTransformer
from VeraGridEngine.IO.raw.versioned.base.zone import RawZone
from sav_reader_plugin.sav_mapping import SavCircuit, map_ownership, map_three_winding, map_facts_and_machines, map_dc_lines, map_substations, map_correction_tables, map_remaining_records


def find_bus_names(data: bytes, count: int, earliest: int) -> int:
    """Locate the name and nominal-voltage tables by their joint structure.

    :param data: Complete SAV file contents.
    :param count: Number of bus records in the file.
    :param earliest: Earliest possible byte offset for the name table.
    :return: Offset of the first twelve-byte bus name.
    """
    candidates: list[tuple[int, int]] = list()
    name_bytes: int = count * 12
    # Prefer ASCII, then allow extended bytes while retaining the voltage checks.
    for pattern in (rb"[\x20-\x7e]+", rb"[\x20-\x7e\x80-\xff]+"):
        if not candidates:
            for match in re.finditer(pattern, data):
                if match.end() - match.start() >= name_bytes:
                    first: int = (max(match.start(), match.end() - name_bytes - 16) + 3) & ~3
                    for position in range(first, match.end() - name_bytes + 1, 4):
                        voltage_start: int = position + name_bytes
                        if position >= earliest and voltage_start + count * 4 <= len(data):
                            first_voltage: float = struct.unpack_from("<f", data, voltage_start)[0]
                            if first_voltage == 0.0 or 0.01 <= first_voltage <= 2000.0:
                                voltages: tuple[float, ...] = struct.unpack_from(f"<{count}f", data, voltage_start)
                                if all(value == 0.0 or (math.isfinite(value) and 0.01 <= value <= 2000.0) for value in voltages):
                                    candidates.append((sum(value > 0.0 for value in voltages), position))
                                else:
                                    pass
                            else:
                                pass
                        else:
                            pass
                else:
                    pass
        else:
            pass
    best: int = max((score for score, position in candidates), default=-1)
    best_candidates: list[int] = [position for score, position in candidates if score == best]
    if len(best_candidates) != 1:
        raise ValueError(f"Cannot uniquely identify the bus-name table (found {len(best_candidates)} best candidates)")
    else:
        return best_candidates[0]


def read_generators(data: bytes, buses: list[dict[str, Any]], group_count: int, generator_count: int,
                    earliest: int, version: int, base_mva: float,
                    owner_numbers: list[int] | None, ownership_count: int | None,
                    wind_count: int) -> list[dict[str, Any]] | None:
    """Find and validate the generator chains, then decode identified arrays.

    :param data: SAV bytes.
    :param buses: Bus records in SAV order.
    :param group_count: Number of generator bus groups.
    :param generator_count: Number of generator records.
    :param earliest: Earliest possible array offset.
    :param version: Observed SAV layout marker.
    :param base_mva: System power base in MVA.
    :param owner_numbers: Resolved owner identifiers, when available.
    :param ownership_count: Candidate number of ownership records.
    :param wind_count: Candidate number of wind-machine records.
    :return: Generator records, or None if the layout is not unambiguous.
    """
    count: int = len(buses)
    if generator_count == 0 and group_count == 0:
        return list()
    else:
        pass
    if not 0 < group_count <= count or not group_count <= generator_count <= len(data) // 200:
        return None
    else:
        candidates: list[tuple[int, tuple[int, ...], tuple[int, ...], tuple[int, ...]]] = list()
    # The bus-to-group map, linked lists and generator status must agree exactly.
    previous_arrays: int = 8 if version == 30 else 7
    end: int = len(data) - 4 * (group_count + 2 * generator_count)
    possible_positions: set[int] = set()
    # Two-character machine IDs identify a short list of possible table positions.
    id_length: int = 2 * generator_count
    for pattern in (rb"[\x20-\x7e]+", rb"[\x20-\x7e\x80-\xff]+"):
        for match in re.finditer(pattern, data):
            if match.end() - match.start() >= id_length:
                first_id: int = (max(match.start(), match.end() - id_length - 16) + 3) & ~3
                for id_position in range(first_id, match.end() - id_length + 1, 4):
                    position: int = id_position - 48 * generator_count - 4 * (group_count + 2 * generator_count)
                    if earliest <= position < end:
                        possible_positions.add(position)
                    else:
                        pass
            else:
                pass
    for position in sorted(possible_positions):
        group_start: int = position - 4 * (previous_arrays * group_count + count)
        if group_start >= earliest:
            first: int = struct.unpack_from("<I", data, position)[0]
            if 0 < first <= generator_count:
                heads: tuple[int, ...] = struct.unpack_from(f"<{group_count}I", data, position)
                if all(0 < value <= generator_count for value in heads) and len(set(heads)) == group_count:
                    mapping: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, group_start)
                    if sorted(value for value in mapping if value) == list(range(1, group_count + 1)):
                        nexts: tuple[int, ...] = struct.unpack_from(f"<{generator_count}I", data,
                                                                    position + 4 * group_count)
                        status: tuple[int, ...] = struct.unpack_from(f"<{generator_count}i", data,
                                                                     position + 4 * (group_count + generator_count))
                        if all(value <= generator_count for value in nexts) and all(value in (0, 1) for value in status):
                            seen: set[int] = set()
                            valid: bool = True
                            for head in heads:
                                pointer: int = head
                                while pointer and valid:
                                    if pointer in seen:
                                        valid = False
                                    else:
                                        seen.add(pointer)
                                        pointer = nexts[pointer - 1]
                            pg_start: int = position + 4 * (group_count + 2 * generator_count)
                            ids_start: int = pg_start + 48 * generator_count
                            if (valid and len(seen) == generator_count and ids_start + 2 * generator_count <= len(data)
                                    and all(32 <= value <= 126 or value >= 128 for value in data[ids_start:ids_start + 2 * generator_count])):
                                candidates.append((position, mapping, nexts, status))
                            else:
                                pass
                        else:
                            pass
                    else:
                        pass
                else:
                    pass
            else:
                pass
        else:
            pass
    if len(candidates) != 1:
        return None
    else:
        position, mapping, nexts, status = candidates[0]
    heads = struct.unpack_from(f"<{group_count}I", data, position)
    group_start = position - 4 * (previous_arrays * group_count + count)
    control_start: int = group_start + 4 * count
    # These plant totals are stored separately from individual machine values.
    plant_values: tuple[float, ...] = struct.unpack_from(f"<{4 * group_count}f", data, control_start)
    voltage_setpoints: tuple[float, ...] = struct.unpack_from(f"<{group_count}f", data,
                                                             control_start + 16 * group_count)
    regulated_buses: tuple[int, ...] = struct.unpack_from(f"<{group_count}I", data,
                                                          control_start + 20 * group_count)
    regulated_nodes: tuple[int, ...] = (struct.unpack_from(f"<{group_count}I", data,
                                                          control_start + 24 * group_count)
                                        if version == 30 else tuple())
    participation: tuple[float, ...] = struct.unpack_from(f"<{group_count}f", data,
                                                          control_start + (28 if version == 30 else 24) * group_count)
    pg_start = position + 4 * (group_count + 2 * generator_count)
    ids_start = pg_start + 48 * generator_count
    arrays: tuple[float, ...] = struct.unpack_from(f"<{5 * generator_count}f", data, pg_start)
    impedances: tuple[float, ...] = struct.unpack_from(f"<{2 * generator_count}f", data,
                                                       pg_start + 20 * generator_count)
    transformer_impedances: tuple[float, ...] = struct.unpack_from(f"<{2 * generator_count}f", data,
                                                                   pg_start + 28 * generator_count)
    generator_taps: tuple[float, ...] = struct.unpack_from(f"<{generator_count}f", data,
                                                           pg_start + 36 * generator_count)
    # Isorce occupies the remaining complex-valued machine array before IDs.
    source_currents: tuple[float, ...] = struct.unpack_from(f"<{2 * generator_count}f", data,
                                                             pg_start + 40 * generator_count)
    limits_start: int = (ids_start + 2 * generator_count + 3) & ~3
    if limits_start + 8 * generator_count > len(data):
        return None
    else:
        active_limits: tuple[float, ...] = struct.unpack_from(f"<{2 * generator_count}f", data, limits_start)
    ownership: list[list[dict[str, Any]]] | None = None
    ownership_start: int = limits_start + 8 * generator_count
    if (ownership_count is not None and 0 <= ownership_count <= len(data) // 12
            and ownership_start + 4 * generator_count + 12 * ownership_count <= len(data)):
        owner_heads: tuple[int, ...] = struct.unpack_from(f"<{generator_count}I", data, ownership_start)
        next_start: int = ownership_start + 4 * generator_count
        owner_next: tuple[int, ...] = struct.unpack_from(f"<{ownership_count}I", data, next_start)
        owner_indices: tuple[int, ...] = struct.unpack_from(f"<{ownership_count}I", data,
                                                            next_start + 4 * ownership_count)
        owner_fractions: tuple[float, ...] = struct.unpack_from(f"<{ownership_count}f", data,
                                                               next_start + 8 * ownership_count)
        if (all(value <= ownership_count for value in owner_heads + owner_next)
                and all(0 < value <= (len(owner_numbers) if owner_numbers is not None else 10000)
                        for value in owner_indices)
                and all(math.isfinite(value) and 0 <= value <= 1 for value in owner_fractions)):
            candidate_ownership: list[list[dict[str, Any]]] = [list() for _ in range(generator_count)]
            owner_seen: set[int] = set()
            owner_valid: bool = True
            for index in range(generator_count):
                owner_pointer: int = owner_heads[index]
                while owner_pointer and owner_valid:
                    if owner_pointer in owner_seen:
                        owner_valid = False
                    else:
                        owner_seen.add(owner_pointer)
                        owner_index: int = owner_indices[owner_pointer - 1]
                        candidate_ownership[index].append(dict(stored_owner_index=owner_index,
                                                              owner=owner_numbers[owner_index - 1]
                                                              if owner_numbers is not None else None,
                                                              fraction=owner_fractions[owner_pointer - 1]))
                        owner_pointer = owner_next[owner_pointer - 1]
            if owner_valid and len(owner_seen) == ownership_count:
                ownership = candidate_ownership
            else:
                pass
        else:
            pass
    else:
        pass
    wind_indices: tuple[int, ...] = tuple()
    wind_modes: tuple[int, ...] = tuple()
    wind_factors: tuple[float, ...] = tuple()
    base_flags: tuple[int, ...] = tuple()
    if ownership is not None and ownership_count is not None and 0 <= wind_count <= generator_count:
        wind_start: int = ownership_start + 4 * generator_count + 12 * ownership_count
        wind_map_start: int = wind_start + (4 * generator_count if version == 30 else 0)
        if wind_map_start + 4 * generator_count + 8 * wind_count <= len(data):
            candidate_map: tuple[int, ...] = struct.unpack_from(f"<{generator_count}I", data, wind_map_start)
            candidate_modes: tuple[int, ...] = struct.unpack_from(f"<{wind_count}I", data,
                                                                  wind_map_start + 4 * generator_count)
            candidate_factors: tuple[float, ...] = struct.unpack_from(f"<{wind_count}f", data,
                                                                       wind_map_start + 4 * generator_count + 4 * wind_count)
            if (sorted(value for value in candidate_map if value) == list(range(1, wind_count + 1))
                    and all(value <= 4 for value in candidate_modes)
                    and all(math.isfinite(value) and -1 <= value <= 1 for value in candidate_factors)):
                wind_indices = candidate_map
                wind_modes = candidate_modes
                wind_factors = candidate_factors
                if version == 30:
                    candidate_flags: tuple[int, ...] = struct.unpack_from(f"<{generator_count}I", data, wind_start)
                    if all(value <= 2 for value in candidate_flags):
                        base_flags = candidate_flags
                    else:
                        pass
                else:
                    pass
            else:
                pass
        else:
            pass
    else:
        pass
    if not all(math.isfinite(value) for value in arrays + impedances + transformer_impedances + generator_taps + active_limits):
        return None
    else:
        generators: list[dict[str, Any]] = list()
    for bus_index in range(count):
        group: int = mapping[bus_index]
        if group:
            pointer = heads[group - 1]
            while pointer:
                index: int = pointer - 1
                p: float = arrays[index]
                q: float = arrays[generator_count + index]
                generator: dict[str, Any] = dict(bus_number=buses[bus_index]["number"], record_index=pointer,
                                       encoded_bus_number=buses[bus_index]["encoded_number"],
                                       id=data[ids_start + 2 * index:ids_start + 2 * index + 2].decode("latin-1").strip(" "),
                                       status=status[index], p_pu=p, q_pu=q, p_mw=p * base_mva,
                                       q_mvar=q * base_mva, qmax_pu=arrays[2 * generator_count + index],
                                       qmin_pu=arrays[3 * generator_count + index],
                                       pmax_pu=active_limits[index], pmin_pu=active_limits[generator_count + index],
                                       machine_base_mva=arrays[4 * generator_count + index],
                                       source_r=impedances[2 * index], source_x=impedances[2 * index + 1],
                                       transformer_r=transformer_impedances[2 * index],
                                       transformer_x=transformer_impedances[2 * index + 1],
                                       transformer_tap=generator_taps[index],
                                       plant_p_pu=plant_values[group - 1] if math.isfinite(plant_values[group - 1]) else None,
                                       plant_q_pu=plant_values[group_count + group - 1]
                                       if math.isfinite(plant_values[group_count + group - 1]) else None,
                                       plant_qmax_pu=plant_values[2 * group_count + group - 1]
                                       if math.isfinite(plant_values[2 * group_count + group - 1]) else None,
                                       plant_qmin_pu=plant_values[3 * group_count + group - 1]
                                       if math.isfinite(plant_values[3 * group_count + group - 1]) else None,
                                       stored_source_current_real=(source_currents[2 * index]
                                                                   if math.isfinite(source_currents[2 * index]) else None),
                                       stored_source_current_imag=(source_currents[2 * index + 1]
                                                                   if math.isfinite(source_currents[2 * index + 1]) else None),
                                       voltage_setpoint_pu=voltage_setpoints[group - 1]
                                       if math.isfinite(voltage_setpoints[group - 1]) else None,
                                       stored_regulating_bus_index=regulated_buses[group - 1],
                                       regulating_bus=(buses[regulated_buses[group - 1] - 1]["number"]
                                                       if 0 < regulated_buses[group - 1] <= count else None),
                                       regulating_encoded_bus=(buses[regulated_buses[group - 1] - 1]["encoded_number"]
                                                               if 0 < regulated_buses[group - 1] <= count else None),
                                       stored_regulating_node=regulated_nodes[group - 1]
                                       if version == 30 else None,
                                       participation_percent=participation[group - 1]
                                       if math.isfinite(participation[group - 1]) else None)
                if ownership is not None:
                    generator["ownership"] = ownership[index]
                else:
                    pass
                if wind_indices:
                    wind_index: int = wind_indices[index]
                    generator["wind_control_mode"] = wind_modes[wind_index - 1] if wind_index else 0
                    generator["wind_power_factor"] = wind_factors[wind_index - 1] if wind_index else None
                    if base_flags:
                        generator["baseload_flag"] = base_flags[index]
                    else:
                        pass
                else:
                    pass
                generators.append(generator)
                pointer = nexts[index]
        else:
            pass
    return generators


def read_branches(data: bytes, buses: list[dict[str, Any]], branch_count: int,
                  earliest: int, version: int, ownership_count: int | None,
                  owner_numbers: list[int] | None) -> tuple[list[dict[str, Any]] | None, dict[str, Any] | None]:
    """Locate branch chains and decode the shared branch electrical arrays.

    :param data: SAV bytes.
    :param buses: Bus records in SAV order.
    :param branch_count: Number of branch records, including transformer equivalents.
    :param earliest: Earliest possible branch-table offset.
    :param version: Observed SAV layout marker.
    :param ownership_count: Candidate count of branch ownership entries.
    :param owner_numbers: Resolved owner table, when available.
    :return: Branch records and rating metadata, with None for unresolved layouts.
    """
    count: int = len(buses)
    if branch_count == 0:
        return list(), None
    elif branch_count > len(data) // 50:
        return None, None
    else:
        candidates: list[int] = list()
    # Follow each bus chain to make sure every branch has one source bus.
    end: int = len(data) - (8 * count + 46 * branch_count + 4)
    possible_positions: set[int] = set()
    id_length: int = 2 * branch_count
    for pattern in (rb"[\x20-\x7e]+", rb"[\x20-\x7e\x80-\xff]+"):
        for match in re.finditer(pattern, data):
            if match.end() - match.start() >= id_length:
                first_id: int = (max(match.start(), match.end() - id_length - 16) + 3) & ~3
                for id_position in range(first_id, match.end() - id_length + 1, 4):
                    position: int = id_position - 4 * count - 12 * branch_count
                    if earliest <= position < end:
                        possible_positions.add(position)
                    else:
                        pass
            else:
                pass
    for position in sorted(possible_positions):
        to_start: int = position + 4 * count
        first_target: int = struct.unpack_from("<I", data, to_start)[0]
        first_status: int = struct.unpack_from("<I", data, to_start + 8 * branch_count)[0]
        first_id: int = data[to_start + 12 * branch_count]
        if (struct.unpack_from("<I", data, position)[0] <= branch_count and 1 <= first_target <= count
                and first_status in (0, 1) and (32 <= first_id <= 126 or first_id >= 128)):
            heads: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, position)
            if all(value <= branch_count for value in heads):
                targets: tuple[int, ...] = struct.unpack_from(f"<{branch_count}I", data, to_start)
                if all(1 <= value <= count for value in targets):
                    nexts: tuple[int, ...] = struct.unpack_from(f"<{branch_count}I", data, to_start + 4 * branch_count)
                    status: tuple[int, ...] = struct.unpack_from(f"<{branch_count}i", data, to_start + 8 * branch_count)
                    ids_start: int = to_start + 12 * branch_count
                    if (all(value <= branch_count for value in nexts) and all(value in (0, 1) for value in status)
                            and all(32 <= value <= 126 or value >= 128 for value in data[ids_start:ids_start + 2 * branch_count])):
                        seen: set[int] = set()
                        valid: bool = True
                        for head in heads:
                            pointer: int = head
                            while pointer and valid:
                                if pointer in seen:
                                    valid = False
                                else:
                                    seen.add(pointer)
                                    pointer = nexts[pointer - 1]
                        if valid and len(seen) == branch_count:
                            candidates.append(position)
                        else:
                            pass
                    else:
                        pass
                else:
                    pass
            else:
                pass
        else:
            pass
    if len(candidates) != 1:
        return None, None
    else:
        position = candidates[0]
    heads = struct.unpack_from(f"<{count}I", data, position)
    to_start = position + 4 * count
    targets = struct.unpack_from(f"<{branch_count}I", data, to_start)
    nexts = struct.unpack_from(f"<{branch_count}I", data, to_start + 4 * branch_count)
    status = struct.unpack_from(f"<{branch_count}i", data, to_start + 8 * branch_count)
    ids_start = to_start + 12 * branch_count
    electrical_start: int = (ids_start + 2 * branch_count + 4 * count + 24 * branch_count + 3) & ~3
    if electrical_start + 12 * branch_count > len(data):
        return None, None
    else:
        electrical: tuple[float, ...] = struct.unpack_from(f"<{3 * branch_count}f", data, electrical_start)
    if not all(math.isfinite(value) for value in electrical):
        return None, None
    else:
        branches: list[dict[str, Any]] = list()
    # Four interleaved terminal-admittance components follow the charging array.
    terminal_shunts: tuple[float, ...] = tuple()
    if electrical_start + 28 * branch_count <= len(data):
        shunt_values: tuple[float, ...] = struct.unpack_from(f"<{4 * branch_count}f", data,
                                                             electrical_start + 12 * branch_count)
        if all(math.isfinite(value) for value in shunt_values):
            terminal_shunts = shunt_values
        else:
            pass
    else:
        pass
    meter_indices: tuple[int, ...] = tuple()
    if electrical_start + 32 * branch_count <= len(data):
        possible_meters: tuple[int, ...] = struct.unpack_from(f"<{branch_count}I", data,
                                                               electrical_start + 28 * branch_count)
        meter_indices = possible_meters
    else:
        pass
    branch_names: bytes = b""
    if version in (29, 30) and electrical_start + 72 * branch_count <= len(data):
        # Preserve every byte: one unusual name must not hide the whole table.
        branch_names = data[electrical_start + 32 * branch_count:electrical_start + 72 * branch_count]
    else:
        pass
    # Rating arrays have a different location in the two observed layouts.
    rating_numbers: list[int] = [1, 2, 3]
    rating_mask: int | None = None
    ratings_start: int = electrical_start + (32 * branch_count if version == 28 else 76 * branch_count + 460)
    if version in (29, 30) and ratings_start <= len(data):
        rating_mask = struct.unpack_from("<I", data, ratings_start - 4)[0]
        rating_numbers = [index + 1 for index in range(12) if rating_mask & (1 << index)]
    else:
        pass
    rating_count: int = len(rating_numbers)
    branch_metadata: dict[str, Any] | None = None
    if version in (29, 30) and rating_mask is not None:
        # The twelve six-byte labels and 32-byte descriptions precede the mask.
        rating_metadata_start: int = ratings_start - 460
        metadata_bytes: bytes = data[rating_metadata_start:ratings_start - 4]
        name_order_start: int = rating_metadata_start - 4 * branch_count
        if (name_order_start >= 0 and len(metadata_bytes) == 456
                and all(32 <= value <= 126 or value >= 128 for value in metadata_bytes)):
            name_order: tuple[int, ...] = struct.unpack_from(f"<{branch_count}I", data, name_order_start)
            branch_metadata = dict(
                stored_rating_mask=rating_mask,
                stored_branch_name_order=list(name_order)
                if sorted(name_order) == list(range(1, branch_count + 1)) else None,
                rating_sets=[dict(number=index + 1,
                                  name=metadata_bytes[6 * index:6 * (index + 1)].decode("latin-1").rstrip(" "),
                                  description=metadata_bytes[72 + 32 * index:72 + 32 * (index + 1)]
                                  .decode("latin-1").rstrip(" "),
                                  stored=bool(rating_mask & (1 << index))) for index in range(12)])
        else:
            pass
    else:
        pass
    ratings: tuple[float, ...] = tuple()
    if rating_count and ratings_start + 4 * rating_count * branch_count <= len(data):
        candidate_ratings: tuple[float, ...] = struct.unpack_from(f"<{rating_count * branch_count}f", data, ratings_start)
        if all(math.isfinite(value) and 0 <= value < 1e8 for value in candidate_ratings):
            ratings = candidate_ratings
        else:
            pass
    else:
        pass
    lengths: tuple[float, ...] = tuple()
    ownership: list[list[dict[str, Any]]] | None = None
    if (ratings or rating_mask == 0) and ownership_count is not None:
        lengths_start: int = ratings_start + 4 * rating_count * branch_count
        owner_heads_start: int = lengths_start + 4 * branch_count
        owner_next_start: int = owner_heads_start + 4 * branch_count
        owner_ids_start: int = owner_next_start + 4 * ownership_count
        owner_fractions_start: int = owner_ids_start + 4 * ownership_count
        if 0 <= ownership_count <= len(data) // 12 and owner_fractions_start + 4 * ownership_count <= len(data):
            candidate_lengths: tuple[float, ...] = struct.unpack_from(f"<{branch_count}f", data, lengths_start)
            if all(math.isfinite(value) and value >= 0 for value in candidate_lengths):
                lengths = candidate_lengths
            else:
                pass
            owner_heads: tuple[int, ...] = struct.unpack_from(f"<{branch_count}I", data, owner_heads_start)
            owner_next: tuple[int, ...] = struct.unpack_from(f"<{ownership_count}I", data, owner_next_start)
            owner_ids: tuple[int, ...] = struct.unpack_from(f"<{ownership_count}I", data, owner_ids_start)
            owner_fractions: tuple[float, ...] = struct.unpack_from(f"<{ownership_count}f", data,
                                                                   owner_fractions_start)
            if (all(value <= ownership_count for value in owner_heads + owner_next)
                    and all(value > 0 and (owner_numbers is None or value <= len(owner_numbers)) for value in owner_ids)
                    and all(math.isfinite(value) and 0 <= value <= 1 for value in owner_fractions)):
                candidate_ownership: list[list[dict[str, Any]]] = [list() for _ in range(branch_count)]
                owner_seen: set[int] = set()
                owner_valid: bool = True
                for index in range(branch_count):
                    owner_pointer: int = owner_heads[index]
                    while owner_pointer and owner_valid:
                        if owner_pointer in owner_seen:
                            owner_valid = False
                        else:
                            owner_seen.add(owner_pointer)
                            owner_index: int = owner_ids[owner_pointer - 1]
                            candidate_ownership[index].append(dict(stored_owner_index=owner_index,
                                                                  owner=owner_numbers[owner_index - 1]
                                                                  if owner_numbers is not None else None,
                                                                  fraction=owner_fractions[owner_pointer - 1]))
                            owner_pointer = owner_next[owner_pointer - 1]
                if owner_valid and len(owner_seen) == ownership_count:
                    ownership = candidate_ownership
                else:
                    pass
            else:
                pass
        else:
            pass
    else:
        pass
    for bus_index in range(count):
        pointer = heads[bus_index]
        while pointer:
            index: int = pointer - 1
            stored_real: float = electrical[2 * index]
            stored_imag: float = electrical[2 * index + 1]
            # SAV stores the negative of the series admittance; retain it alongside impedance.
            impedance: complex | None = (-1 / complex(stored_real, stored_imag)
                                          if stored_real or stored_imag else None)
            branch: dict[str, Any] = dict(from_bus=buses[bus_index]["number"], to_bus=buses[targets[index] - 1]["number"],
                                 from_encoded_bus=buses[bus_index]["encoded_number"],
                                 to_encoded_bus=buses[targets[index] - 1]["encoded_number"],
                                 record_index=pointer, id=data[ids_start + 2 * index:ids_start + 2 * index + 2].decode("latin-1").strip(" "),
                                 status=status[index], stored_admittance_real=stored_real,
                                 stored_admittance_imag=stored_imag,
                                 r_pu=impedance.real if impedance is not None else None,
                                 x_pu=impedance.imag if impedance is not None else None,
                                 stored_shunt_half_pu=electrical[2 * branch_count + index])
            if terminal_shunts:
                branch["from_shunt_g_pu"] = terminal_shunts[4 * index]
                branch["from_shunt_b_pu"] = terminal_shunts[4 * index + 1]
                branch["to_shunt_g_pu"] = terminal_shunts[4 * index + 2]
                branch["to_shunt_b_pu"] = terminal_shunts[4 * index + 3]
            else:
                pass
            if meter_indices:
                branch["stored_metered_bus_index"] = meter_indices[index]
                if meter_indices[index] in (bus_index + 1, targets[index]):
                    branch["metered_bus"] = buses[meter_indices[index] - 1]["number"]
                    branch["metered_encoded_bus"] = buses[meter_indices[index] - 1]["encoded_number"]
                else:
                    pass
            else:
                pass
            if branch_names:
                branch["name"] = branch_names[40 * index:40 * (index + 1)].decode("latin-1").strip(" ")
            else:
                pass
            if lengths:
                branch["length"] = lengths[index]
            else:
                pass
            if ownership is not None:
                branch["ownership"] = ownership[index]
            else:
                pass
            if ratings:
                branch["ratings_mva"] = [ratings[rate * branch_count + index] for rate in range(rating_count)]
                branch["rating_numbers"] = rating_numbers
            elif rating_mask == 0 and ownership is not None:
                branch["ratings_mva"] = list()
                branch["rating_numbers"] = list()
            else:
                pass
            branches.append(branch)
            pointer = nexts[index]
    # The K arrays describe each branch from both endpoint buses.
    adjacency_start: int = (ids_start + 2 * branch_count + 3) & ~3
    adjacency_heads: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, adjacency_start)
    adjacency_targets: tuple[int, ...] = struct.unpack_from(f"<{2 * branch_count}I", data,
                                                            adjacency_start + 4 * count)
    adjacency_next: tuple[int, ...] = struct.unpack_from(f"<{2 * branch_count}I", data,
                                                         adjacency_start + 4 * count + 8 * branch_count)
    adjacency_branches: tuple[int, ...] = struct.unpack_from(f"<{2 * branch_count}I", data,
                                                             adjacency_start + 4 * count + 16 * branch_count)
    adjacency_valid: bool = (all(value <= 2 * branch_count for value in adjacency_heads + adjacency_next)
                             and all(0 < value <= count for value in adjacency_targets)
                             and all(0 < value <= branch_count for value in adjacency_branches))
    adjacency_lists: list[list[int]] = [list() for _ in range(count)]
    adjacency_positions: list[list[int]] = [list() for _ in range(count)]
    adjacency_seen: set[int] = set()
    branch_occurrences: list[int] = [0] * branch_count
    indexed_branches: dict[int, dict[str, Any]] = {branch["record_index"]: branch for branch in branches}
    for bus_index, head in enumerate(adjacency_heads):
        adjacency_pointer: int = head
        while adjacency_pointer and adjacency_valid:
            if adjacency_pointer in adjacency_seen:
                adjacency_valid = False
            else:
                adjacency_seen.add(adjacency_pointer)
                adjacency_index: int = adjacency_pointer - 1
                adjacent_branch_index: int = adjacency_branches[adjacency_index]
                adjacent_branch: dict[str, Any] = indexed_branches[adjacent_branch_index]
                other_bus_index: int = adjacency_targets[adjacency_index] - 1
                if ({buses[bus_index]["encoded_number"], buses[other_bus_index]["encoded_number"]}
                        == {adjacent_branch["from_encoded_bus"], adjacent_branch["to_encoded_bus"]}):
                    adjacency_lists[bus_index].append(adjacent_branch_index)
                    adjacency_positions[bus_index].append(adjacency_pointer)
                    branch_occurrences[adjacent_branch_index - 1] += 1
                    adjacency_pointer = adjacency_next[adjacency_index]
                else:
                    adjacency_valid = False
    if (adjacency_valid and len(adjacency_seen) == 2 * branch_count
            and all(value == 2 for value in branch_occurrences)):
        for bus_index, bus in enumerate(buses):
            bus["stored_branch_adjacency_indices"] = adjacency_positions[bus_index]
            bus["connected_branch_record_indices"] = adjacency_lists[bus_index]
    else:
        pass
    return branches, branch_metadata


def read_system_switches(data: bytes, branches: list[dict[str, Any]] | None, total_count: int,
                         link_count: int, earliest: int) -> tuple[list[dict[str, Any]] | None, int | None]:
    """Identify system switches through their validated branch mapping.

    :param data: Complete SAV contents.
    :param branches: Parsed branch records.
    :param total_count: Number of system and substation switching devices.
    :param link_count: Number of substation links.
    :param earliest: Earliest possible table offset.
    :return: System switches and the mapping end, or None where ambiguous.
    """
    switch_count: int = total_count - link_count
    if branches is None or switch_count < 0 or total_count > len(data) // 8:
        return None, None
    elif switch_count == 0:
        return list(), None
    elif switch_count > len(branches):
        return None, None
    else:
        branch_count: int = len(branches)
        candidates: list[int] = list()
    # Fixed-width names, type and status arrays precede the branch mapping.
    for position in range(earliest + 48 * total_count, len(data) - 4 * branch_count + 1, 4):
        first_type: int = struct.unpack_from("<I", data, position - 8 * total_count)[0]
        first_status: int = struct.unpack_from("<I", data, position - 4 * total_count)[0]
        last_status: int = struct.unpack_from("<I", data, position - 4)[0]
        if 0 < first_type <= 5 and first_status <= 1 and last_status <= 1:
            types: tuple[int, ...] = struct.unpack_from(f"<{total_count}I", data, position - 8 * total_count)
            statuses: tuple[int, ...] = struct.unpack_from(f"<{total_count}I", data, position - 4 * total_count)
            name_start: int = position - 48 * total_count
            names: bytes = data[name_start:position - 8 * total_count]
            if (all(value <= 5 for value in types) and all(value <= 1 for value in statuses)
                    and all(32 <= value <= 126 or value >= 128 for value in names)):
                mapping: tuple[int, ...] = struct.unpack_from(f"<{branch_count}I", data, position)
                used_indices: list[int] = [value for value in mapping if value]
                if (len(used_indices) == switch_count and len(set(used_indices)) == switch_count
                        and all(value <= total_count for value in used_indices)):
                    candidates.append(position)
                else:
                    pass
            else:
                pass
        else:
            pass
    if len(candidates) != 1:
        return None, None
    else:
        position = candidates[0]
    types = struct.unpack_from(f"<{total_count}I", data, position - 8 * total_count)
    statuses = struct.unpack_from(f"<{total_count}I", data, position - 4 * total_count)
    mapping = struct.unpack_from(f"<{branch_count}I", data, position)
    names = data[position - 48 * total_count:position - 8 * total_count]
    result: list[dict[str, Any]] = list()
    for branch in branches:
        switch_index: int = mapping[branch["record_index"] - 1]
        if switch_index:
            result.append(dict(record_index=switch_index, branch_record_index=branch["record_index"],
                               from_bus=branch["from_bus"], to_bus=branch["to_bus"],
                               from_encoded_bus=branch["from_encoded_bus"], to_encoded_bus=branch["to_encoded_bus"],
                               id=branch["id"], status=branch["status"],
                               name=names[40 * (switch_index - 1):40 * switch_index].decode("latin-1").strip(" "),
                               stored_normal_status=statuses[switch_index - 1],
                               switching_type=types[switch_index - 1]))
        else:
            pass
    return result, position + 4 * branch_count


def three_winding_vector_name(index: int) -> str | None:
    """Translate the standard three-winding vector-group index.

    :param index: Stored vector-group index.
    :return: Group name, blank for zero, or None for an unknown index.
    """
    if index == 0:
        return ""
    elif 1 <= index <= 8:
        value: int = index - 1
        return ("YN" + ("0", "6")[value // 4] + "yn" + ("0", "6")[(value // 2) % 2]
                + "yn" + ("0", "6")[value % 2])
    elif 9 <= index <= 32:
        value = index - 9
        return ("YN" + ("0", "6")[value // 12] + "yn" + ("0", "6")[(value // 6) % 2]
                + ("y0", "y6", "d1", "d5", "d7", "d11")[value % 6])
    elif 33 <= index <= 64:
        value = index - 33
        return ("D" + ("1", "5", "7", "11")[value // 8] + "yn" + ("0", "6")[(value // 4) % 2]
                + ("d1", "d5", "d7", "d11")[value % 4])
    elif 65 <= index <= 280:
        value = index - 65
        primary: tuple[str, ...] = ("Y0", "Y6", "D1", "D5", "D7", "D11")
        secondary: tuple[str, ...] = ("y0", "y6", "d1", "d5", "d7", "d11")
        return primary[value // 36] + secondary[(value // 6) % 6] + secondary[value % 6]
    elif 281 <= index <= 288:
        value = index - 281
        return ("YNa0", "Ya0")[value // 4] + ("d1", "d5", "d7", "d11")[value % 4]
    else:
        return None


def read_substation_terminals(data: bytes, nodes: list[dict[str, Any]] | None, bus_count: int,
                              count: int, earliest: int) -> tuple[list[dict[str, Any]] | None, int | None]:
    """Recover node-to-equipment terminal references from validated node arrays.

    :param data: Complete SAV bytes.
    :param nodes: Validated nodes in stored order.
    :param bus_count: Number of stored bus records.
    :param count: Candidate number of terminals.
    :param earliest: First possible table offset.
    :return: Terminals and the next descriptor offset, or None for unresolved portions.
    """
    if count == 0:
        return list(), None
    elif nodes is None or not nodes or count < 0 or count > len(data) // 12 or not nodes[0]["name"]:
        return None, None
    else:
        candidates: list[tuple[list[dict[str, Any]], tuple[int, ...], tuple[int, ...], int]] = list()
    node_count: int = len(nodes)
    name: bytes = nodes[0]["name"].encode("latin-1").ljust(40, b" ")
    for match in re.finditer(re.escape(name), data):
        position: int = match.start()
        node_first_start: int = position + 60 * node_count + 4 * bus_count
        terminal_start: int = node_first_start + 4 * node_count
        if position >= earliest and position % 4 == 0 and terminal_start + 12 * count <= len(data):
            stored_names: bytes = data[position:position + 40 * node_count]
            if all(stored_names[40 * index:40 * (index + 1)].decode("latin-1").rstrip(" ")
                   == nodes[index]["name"] for index in range(node_count)):
                firsts: tuple[int, ...] = struct.unpack_from(f"<{node_count}I", data, node_first_start)
                nexts: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, terminal_start)
                types: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, terminal_start + 4 * count)
                indices: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, terminal_start + 8 * count)
                if all(value <= count for value in firsts) and all(value <= count for value in nexts):
                    terminals: list[dict[str, Any]] = list()
                    seen: set[int] = set()
                    valid: bool = True
                    categories: tuple[str, ...] = ("load", "generator", "fixed_shunt", "switched_shunt",
                                                   "branch_from", "branch_to", "adjustable_shunt", "induction_machine",
                                                   "two_terminal_dc", "vsc_dc", "facts", "multi_terminal_dc")
                    for node_index, head in enumerate(firsts):
                        current: int = head
                        while current and current not in seen:
                            seen.add(current)
                            terminals.append(dict(record_index=current, substation=nodes[node_index]["substation"],
                                                  node=nodes[node_index]["number"], bus_number=nodes[node_index]["bus_number"],
                                                  encoded_bus_number=nodes[node_index]["encoded_bus_number"],
                                                  stored_node_record_index=node_index + 1,
                                                  stored_next_terminal_index=nexts[current - 1],
                                                  equipment_type=types[current - 1],
                                                  equipment_category=(categories[types[current - 1] - 1]
                                                                      if 1 <= types[current - 1] <= len(categories) else None),
                                                  stored_equipment_index=indices[current - 1]))
                            current = nexts[current - 1]
                        if current:
                            valid = False
                        else:
                            pass
                    if valid and len(seen) == count:
                        candidates.append((terminals, firsts, nexts, terminal_start + 12 * count))
                    else:
                        pass
                else:
                    pass
            else:
                pass
        else:
            pass
    if len(candidates) == 1:
        terminals, firsts, nexts, end = candidates[0]
        node_terminals: list[list[int]] = [list() for _ in range(node_count)]
        for terminal in terminals:
            node_terminals[terminal["stored_node_record_index"] - 1].append(terminal["record_index"])
        for node_index, node in enumerate(nodes):
            node["stored_first_terminal_index"] = firsts[node_index]
            node["terminal_record_indices"] = node_terminals[node_index]
        return terminals, end
    else:
        return None, None


def read_substation_links(data: bytes, nodes: list[dict[str, Any]] | None, branches: list[dict[str, Any]] | None,
                          system_switches: list[dict[str, Any]] | None, total_count: int, link_count: int,
                          earliest: int) -> tuple[list[dict[str, Any]] | None, dict[str, Any] | None]:
    """Recover node switching devices from validated linked lists.

    :param data: Complete SAV bytes.
    :param nodes: Validated nodes in stored order.
    :param branches: Validated branch records.
    :param system_switches: Validated switches associated with branches.
    :param total_count: Combined system switch and node link count.
    :param link_count: Candidate number of node links.
    :param earliest: First possible table offset.
    :return: Links and stored adjacency arrays, or None for unresolved portions.
    """
    if link_count == 0:
        return list(), None
    elif (nodes is None or branches is None or system_switches is None or link_count < 0
          or total_count < link_count or link_count > len(data) // 28):
        return None, None
    else:
        candidates: list[tuple[int, tuple[int, ...]]] = list()
    node_count: int = len(nodes)
    expected: set[int] = set(range(1, total_count + 1))
    expected.difference_update(item["record_index"] for item in system_switches)
    if len(expected) != link_count:
        return None, None
    else:
        circuit_size: int = (2 * link_count + 3) & ~3
    required_after: int = 28 * link_count + 4 * node_count
    for position in range(earliest, len(data) - required_after + 1, 4):
        first: int = struct.unpack_from("<I", data, position)[0]
        names_start: int = position - 4 * link_count - circuit_size - 4 * len(branches) - 48 * total_count
        if first in expected and names_start >= earliest:
            indices: tuple[int, ...] = struct.unpack_from(f"<{link_count}I", data, position)
            if set(indices) == expected:
                statuses: tuple[int, ...] = struct.unpack_from(f"<{link_count}I", data, position - 4 * link_count)
                firsts_start: int = position + 20 * link_count
                firsts: tuple[int, ...] = struct.unpack_from(f"<{node_count}I", data, firsts_start)
                nexts: tuple[int, ...] = struct.unpack_from(f"<{link_count}I", data, firsts_start + 4 * node_count)
                targets: tuple[int, ...] = struct.unpack_from(f"<{link_count}I", data,
                                                              firsts_start + 4 * node_count + 4 * link_count)
                types: tuple[int, ...] = struct.unpack_from(f"<{total_count}I", data, names_start + 40 * total_count)
                normal: tuple[int, ...] = struct.unpack_from(f"<{total_count}I", data, names_start + 44 * total_count)
                names: bytes = data[names_start:names_start + 40 * total_count]
                circuits: bytes = data[position - 4 * link_count - circuit_size:position - 4 * link_count]
                if (all(value <= 1 for value in statuses) and all(value <= link_count for value in firsts + nexts)
                        and all(0 < value <= node_count for value in targets)
                        and all(value <= 5 for value in types) and all(value <= 1 for value in normal)
                        and all(32 <= value <= 126 or value >= 128 for value in names)
                        and all(32 <= value <= 126 or value >= 128 for value in circuits[:2 * link_count])):
                    seen: set[int] = set()
                    sources: list[int] = [0] * link_count
                    valid: bool = True
                    for node_index, head in enumerate(firsts):
                        current: int = head
                        while current and current not in seen:
                            seen.add(current)
                            sources[current - 1] = node_index + 1
                            if nodes[node_index]["substation"] != nodes[targets[current - 1] - 1]["substation"]:
                                valid = False
                            else:
                                pass
                            current = nexts[current - 1]
                        if current:
                            valid = False
                        else:
                            pass
                    if valid and len(seen) == link_count:
                        candidates.append((position, tuple(sources)))
                    else:
                        pass
                else:
                    pass
            else:
                pass
        else:
            pass
    if len(candidates) != 1:
        return None, None
    else:
        position, sources = candidates[0]
    indices = struct.unpack_from(f"<{link_count}I", data, position)
    statuses = struct.unpack_from(f"<{link_count}I", data, position - 4 * link_count)
    firsts_start = position + 20 * link_count
    targets = struct.unpack_from(f"<{link_count}I", data, firsts_start + 4 * node_count + 4 * link_count)
    ratings: tuple[float, ...] = struct.unpack_from(f"<{4 * link_count}f", data, position + 4 * link_count)
    if not all(math.isfinite(value) for value in ratings):
        return None, None
    else:
        names_start = position - 4 * link_count - circuit_size - 4 * len(branches) - 48 * total_count
    types = struct.unpack_from(f"<{total_count}I", data, names_start + 40 * total_count)
    normal = struct.unpack_from(f"<{total_count}I", data, names_start + 44 * total_count)
    circuits = data[position - 4 * link_count - circuit_size:position - 4 * link_count]
    links: list[dict[str, Any]] = [dict(record_index=indices[index], substation=nodes[sources[index] - 1]["substation"],
                 from_node=nodes[sources[index] - 1]["number"], to_node=nodes[targets[index] - 1]["number"],
                 id=circuits[2 * index:2 * index + 2].decode("latin-1").strip(" "),
                 name=data[names_start + 40 * (indices[index] - 1):names_start + 40 * indices[index]].decode("latin-1").rstrip(" "),
                 switching_type=types[indices[index] - 1], status=statuses[index],
                 normal_status=normal[indices[index] - 1], reactance_pu=ratings[3 * link_count + index],
                 ratings_mva=[ratings[column * link_count + index] for column in range(3)])
            for index in range(link_count)]
    adjacency_start: int = firsts_start + 4 * node_count + 8 * link_count
    adjacency: dict[str, Any] | None = None
    if adjacency_start + 4 * node_count + 24 * link_count <= len(data):
        adjacency_heads: tuple[int, ...] = struct.unpack_from(f"<{node_count}I", data, adjacency_start)
        adjacency_next: tuple[int, ...] = struct.unpack_from(f"<{2 * link_count}I", data,
                                                              adjacency_start + 4 * node_count)
        adjacency_to: tuple[int, ...] = struct.unpack_from(f"<{2 * link_count}I", data,
                                                            adjacency_start + 4 * node_count + 8 * link_count)
        adjacency_link: tuple[int, ...] = struct.unpack_from(f"<{2 * link_count}I", data,
                                                              adjacency_start + 4 * node_count + 16 * link_count)
        adjacency = dict(stored_firsts=list(adjacency_heads), stored_next=list(adjacency_next),
                         stored_targets=list(adjacency_to), stored_link_indices=list(adjacency_link))
        valid_adjacency: bool = (all(value <= 2 * link_count for value in adjacency_heads)
                                 and all(value <= 2 * link_count for value in adjacency_next)
                                 and all(0 < value <= node_count for value in adjacency_to)
                                 and all(0 < value <= link_count for value in adjacency_link))
        seen_adjacency: set[int] = set()
        appearances: list[int] = [0] * link_count
        node_adjacency: list[list[int]] = [list() for _ in range(node_count)]
        for node_index, head in enumerate(adjacency_heads):
            current: int = head
            while current and valid_adjacency:
                if current in seen_adjacency:
                    valid_adjacency = False
                else:
                    slot: int = current - 1
                    link_index: int = adjacency_link[slot] - 1
                    endpoint: int = adjacency_to[slot]
                    if not ((sources[link_index] == node_index + 1 and targets[link_index] == endpoint)
                            or (targets[link_index] == node_index + 1 and sources[link_index] == endpoint)):
                        valid_adjacency = False
                    else:
                        seen_adjacency.add(current)
                        appearances[link_index] += 1
                        node_adjacency[node_index].append(current)
                        current = adjacency_next[slot]
        if valid_adjacency and len(seen_adjacency) == 2 * link_count and all(value == 2 for value in appearances):
            for node_index, node in enumerate(nodes):
                node["stored_switch_adjacency_indices"] = node_adjacency[node_index]
                node["connected_switch_record_indices"] = [indices[adjacency_link[slot - 1] - 1]
                                                           for slot in node_adjacency[node_index]]
                node["connected_node_record_indices"] = [adjacency_to[slot - 1] for slot in node_adjacency[node_index]]
            adjacency["validated"] = True
        else:
            adjacency["validated"] = False
    else:
        pass
    return links, adjacency


def read_substation_nodes(data: bytes, buses: list[dict[str, Any]], substations: list[dict[str, Any]] | None,
                          count: int, earliest: int) -> list[dict[str, Any]] | None:
    """Recover node names, numbers, electrical buses, status and substations.

    :param data: Complete SAV bytes.
    :param buses: Buses in stored order.
    :param substations: Validated substations in stored order.
    :param count: Candidate node count from the header.
    :param earliest: First possible table offset.
    :return: Nodes, or None if the table is ambiguous or unsupported.
    """
    if count == 0:
        return list()
    elif substations is None or count < 0 or count > len(data) // 56:
        return None
    else:
        candidates: list[int] = list()
    # Adjacent integer arrays identify each node's bus and parent substation.
    for match in re.finditer(rb"[\x20-\x7e\x80-\xff]+", data):
        first: int = (max(match.start(), earliest) + 3) & ~3
        for position in range(first, match.end() - 40 * count + 1, 4):
            numbers_start: int = position + 40 * count
            if numbers_start + 16 * count <= len(data):
                numbers: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, numbers_start)
                if all(0 < value <= 999999 for value in numbers):
                    bus_indices: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, numbers_start + 4 * count)
                    statuses: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, numbers_start + 8 * count)
                    stations: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, numbers_start + 12 * count)
                    if (all(value <= len(buses) for value in bus_indices)
                            and all(value in (0, 1) for value in statuses)
                            and all(0 < value <= len(substations) for value in stations)
                            and len(set(zip(stations, numbers))) == count):
                        candidates.append(position)
                    else:
                        pass
                else:
                    pass
            else:
                pass
    ascii_candidates: list[int] = [position for position in candidates
                                   if all(32 <= value <= 126 for value in data[position:position + 40 * count])]
    if ascii_candidates:
        candidates = ascii_candidates
    else:
        pass
    if len(candidates) != 1:
        return None
    else:
        position = candidates[0]
    numbers_start = position + 40 * count
    numbers = struct.unpack_from(f"<{count}I", data, numbers_start)
    bus_indices = struct.unpack_from(f"<{count}I", data, numbers_start + 4 * count)
    statuses = struct.unpack_from(f"<{count}I", data, numbers_start + 8 * count)
    stations = struct.unpack_from(f"<{count}I", data, numbers_start + 12 * count)
    nodes: list[dict[str, Any]] = [
        dict(record_index=index + 1, substation=substations[stations[index] - 1]["number"],
             number=numbers[index], name=data[position + 40 * index:position + 40 * (index + 1)].decode("latin-1").rstrip(" "),
             stored_bus_index=bus_indices[index], stored_substation_index=stations[index],
             bus_number=buses[bus_indices[index] - 1]["number"] if bus_indices[index] else None,
             encoded_bus_number=buses[bus_indices[index] - 1]["encoded_number"] if bus_indices[index] else None,
             bus_section=(buses[bus_indices[index] - 1]["encoded_number"] % 1000 if bus_indices[index] else None),
             section_voltage_pu=(buses[bus_indices[index] - 1].get("voltage_pu", None)
                                 if bus_indices[index] and buses[bus_indices[index] - 1]["encoded_number"] % 1000
                                 else 0.0 if bus_indices[index] else None),
             section_angle_deg=(buses[bus_indices[index] - 1].get("angle_deg", None)
                                if bus_indices[index] and buses[bus_indices[index] - 1]["encoded_number"] % 1000
                                else 0.0 if bus_indices[index] else None),
             status=statuses[index]) for index in range(count)]
    bus_count: int = len(buses)
    chain_start: int = position + 56 * count
    if chain_start + 4 * (bus_count + count) <= len(data):
        heads: tuple[int, ...] = struct.unpack_from(f"<{bus_count}I", data, chain_start)
        next_nodes: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, chain_start + 4 * bus_count)
        for index, bus in enumerate(buses):
            bus["stored_first_substation_node_index"] = heads[index]
        for index, node in enumerate(nodes):
            node["stored_next_node_for_bus_index"] = next_nodes[index]
        valid: bool = all(value <= count for value in heads) and all(value <= count for value in next_nodes)
        seen: set[int] = set()
        memberships: list[list[int]] = [list() for _ in range(bus_count)]
        for bus_index, head in enumerate(heads):
            current: int = head
            while current and valid:
                if current > count or current in seen or bus_indices[current - 1] != bus_index + 1:
                    valid = False
                else:
                    seen.add(current)
                    memberships[bus_index].append(current)
                    current = next_nodes[current - 1]
        if valid and len(seen) == sum(value != 0 for value in bus_indices):
            for index, bus in enumerate(buses):
                bus["substation_node_record_indices"] = memberships[index]
        else:
            pass
    else:
        pass
    return nodes


def read_substations(data: bytes, buses: list[dict[str, Any]], count: int, earliest: int) -> list[dict[str, Any]] | None:
    """Locate substation names, identifiers, coordinates and grounding values.

    :param data: Complete SAV bytes.
    :param buses: Buses in stored order, updated with validated substation links.
    :param count: Candidate substation count from the header.
    :param earliest: First possible table offset.
    :return: Substations, or None when the table cannot be identified uniquely.
    """
    if count == 0:
        return list()
    elif count < 0 or count > len(data) // 64:
        return None
    else:
        candidates: list[int] = list()
    for match in re.finditer(rb"[\x20-\x7e\x80-\xff]+", data):
        first: int = (max(match.start(), earliest) + 3) & ~3
        for position in range(first, match.end() - 40 * count + 1, 4):
            numbers_start: int = position + 40 * count
            if numbers_start + 24 * count <= len(data):
                numbers: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, numbers_start)
                order: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, numbers_start + 4 * count)
                if (len(set(numbers)) == count and all(0 < value <= 999999 for value in numbers)
                        and sorted(order) == list(range(1, count + 1))):
                    longitude: tuple[float, ...] = struct.unpack_from(f"<{count}f", data, numbers_start + 12 * count)
                    latitude: tuple[float, ...] = struct.unpack_from(f"<{count}f", data, numbers_start + 16 * count)
                    grounding: tuple[float, ...] = struct.unpack_from(f"<{count}f", data, numbers_start + 20 * count)
                    if (all(math.isfinite(value) and -180 <= value <= 180 for value in longitude)
                            and all(math.isfinite(value) and -90 <= value <= 90 for value in latitude)
                            and all(math.isfinite(value) and 0 <= value < 1e8 for value in grounding)):
                        candidates.append(position)
                    else:
                        pass
                else:
                    pass
            else:
                pass
    ascii_candidates: list[int] = [position for position in candidates
                                   if all(32 <= value <= 126 for value in data[position:position + 40 * count])]
    if ascii_candidates:
        candidates = ascii_candidates
    else:
        pass
    if len(candidates) != 1:
        return None
    else:
        position = candidates[0]
    numbers_start = position + 40 * count
    numbers = struct.unpack_from(f"<{count}I", data, numbers_start)
    order = struct.unpack_from(f"<{count}I", data, numbers_start + 4 * count)
    longitude = struct.unpack_from(f"<{count}f", data, numbers_start + 12 * count)
    latitude = struct.unpack_from(f"<{count}f", data, numbers_start + 16 * count)
    grounding = struct.unpack_from(f"<{count}f", data, numbers_start + 20 * count)
    substations: list[dict[str, Any]] = [
        dict(record_index=index + 1, number=numbers[index],
             name=data[position + 40 * index:position + 40 * (index + 1)].decode("latin-1").rstrip(" "),
             latitude=latitude[index], longitude=longitude[index], grounding_resistance_ohm=grounding[index])
        for index in range(count)]
    bus_count: int = len(buses)
    if numbers_start + 36 * count + 8 * bus_count <= len(data):
        node_counts: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, numbers_start + 8 * count)
        alphabetical: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, numbers_start + 24 * count)
        inverse_alphabetical: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, numbers_start + 28 * count)
        first_buses: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, numbers_start + 32 * count)
        next_buses: tuple[int, ...] = struct.unpack_from(f"<{bus_count}I", data, numbers_start + 36 * count)
        bus_stations: tuple[int, ...] = struct.unpack_from(f"<{bus_count}I", data,
                                                           numbers_start + 36 * count + 4 * bus_count)
        for index, substation in enumerate(substations):
            substation["stored_stsord_entry"] = order[index]
            substation["stored_node_count"] = node_counts[index]
            substation["stored_salford_entry"] = alphabetical[index]
            substation["stored_sordalf_entry"] = inverse_alphabetical[index]
            substation["stored_first_bus_index"] = first_buses[index]
        for index, bus in enumerate(buses):
            bus["stored_substation_next_bus_index"] = next_buses[index]
            bus["stored_substation_index"] = bus_stations[index]
        valid: bool = (all(value <= bus_count for value in first_buses)
                       and all(value <= bus_count for value in next_buses)
                       and all(value <= count for value in bus_stations))
        visited: set[int] = set()
        memberships: list[list[int]] = [list() for _ in range(count)]
        for station_index, first_bus in enumerate(first_buses):
            current: int = first_bus
            while current and valid:
                if current in visited or current > bus_count or bus_stations[current - 1] != station_index + 1:
                    valid = False
                else:
                    visited.add(current)
                    memberships[station_index].append(current)
                    current = next_buses[current - 1]
        if valid and len(visited) == sum(value != 0 for value in bus_stations):
            for station_index, substation in enumerate(substations):
                substation["bus_record_indices"] = memberships[station_index]
                substation["encoded_bus_numbers"] = [buses[index - 1]["encoded_number"]
                                                      for index in memberships[station_index]]
            for index, bus in enumerate(buses):
                bus["substation_number"] = (substations[bus_stations[index] - 1]["number"]
                                            if bus_stations[index] else None)
        else:
            pass
    else:
        pass
    return substations


def read_multisection_lines(data: bytes, buses: list[dict[str, Any]], branches: list[dict[str, Any]] | None,
                            count: int, section_count: int, earliest: int) -> tuple[list[dict[str, Any]] | None, int | None]:
    """Recover multisection lines from their section and branch indices.

    :param data: Complete SAV bytes.
    :param buses: Buses in stored order.
    :param branches: Validated branch records.
    :param count: Candidate number of line groups.
    :param section_count: Candidate number of line sections.
    :param earliest: First possible table offset.
    :return: Line groups and table end, or None for ambiguous or unsupported layouts.
    """
    if count == 0 and section_count == 0:
        return list(), None
    elif branches is None or count <= 0 or section_count < count or section_count > len(branches):
        return None, None
    else:
        candidates: list[tuple[list[dict[str, Any]], int]] = list()
    branch_by_index: dict[int, dict[str, Any]] = {branch["record_index"]: branch for branch in branches}
    id_bytes: int = (count + 3) & ~3
    circuit_bytes: int = (2 * section_count + 3) & ~3
    size: int = 20 * count + 8 * section_count + id_bytes + circuit_bytes
    for position in range(earliest, len(data) - size + 1, 4):
        first_bus: int = struct.unpack_from("<I", data, position)[0]
        first_section: int = struct.unpack_from("<I", data, position + 8 * count)[0]
        if 0 < first_bus <= len(buses) and first_section == 1:
            starts: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, position)
            ends: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, position + 4 * count)
            firsts: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, position + 8 * count)
            lasts: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, position + 12 * count)
            if (all(0 < value <= len(buses) for value in starts + ends)
                    and all(firsts[index] <= lasts[index] <= section_count for index in range(count))
                    and all(firsts[index] == lasts[index - 1] + 1 for index in range(1, count))
                    and lasts[-1] == section_count):
                section_start: int = position + 16 * count
                destinations: tuple[int, ...] = struct.unpack_from(f"<{section_count}I", data, section_start)
                branch_indices: tuple[int, ...] = struct.unpack_from(f"<{section_count}I", data,
                                                                   section_start + 4 * section_count)
                ids_start: int = section_start + 8 * section_count
                ids: bytes = data[ids_start:ids_start + count]
                circuits_start: int = ids_start + id_bytes
                circuits: bytes = data[circuits_start:circuits_start + 2 * section_count]
                meters: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, circuits_start + circuit_bytes)
                if (all(0 < value <= len(buses) for value in destinations)
                        and all(value in branch_by_index for value in branch_indices)
                        and all(33 <= value <= 126 or value >= 128 for value in ids)
                        and all(32 <= value <= 126 or value >= 128 for value in circuits)
                        and all(meters[index] in (starts[index], ends[index]) for index in range(count))):
                    lines: list[dict[str, Any]] = list()
                    valid: bool = True
                    for index in range(count):
                        previous: int = starts[index]
                        sections: list[dict[str, Any]] = list()
                        for section in range(firsts[index] - 1, lasts[index]):
                            destination: int = destinations[section]
                            branch: dict[str, Any] = branch_by_index[branch_indices[section]]
                            circuit: str = circuits[2 * section:2 * section + 2].decode("latin-1").strip(" ")
                            if ({branch["from_bus"], branch["to_bus"]}
                                    != {buses[previous - 1]["number"], buses[destination - 1]["number"]}
                                    or branch["id"] != circuit):
                                valid = False
                            else:
                                pass
                            sections.append(dict(from_bus=buses[previous - 1]["number"],
                                                 to_bus=buses[destination - 1]["number"],
                                                 circuit_id=circuit, branch_record_index=branch_indices[section]))
                            previous = destination
                        if previous != ends[index]:
                            valid = False
                        else:
                            pass
                        lines.append(dict(from_bus=buses[starts[index] - 1]["number"],
                                          to_bus=buses[ends[index] - 1]["number"], id="&" + chr(ids[index]),
                                          metered_bus=buses[meters[index] - 1]["number"], sections=sections))
                    if valid:
                        candidates.append((lines, position + size))
                    else:
                        pass
                else:
                    pass
            else:
                pass
        else:
            pass
    if len(candidates) == 1:
        return candidates[0]
    else:
        return None, None


def read_nonconventional_tables(data: bytes, earliest: int) -> tuple[list[dict[str, Any]] | None, int | None]:
    """Find non-conventional source curves using their metadata and point arrays.

    :param data: Complete SAV contents.
    :param earliest: Earliest possible table offset.
    :return: Curves and table end, or None when no unique layout is identified.
    """
    candidates: list[tuple[list[dict[str, Any]], int]] = list()
    extended_candidates: list[tuple[list[dict[str, Any]], int]] = list()
    for match in re.finditer(rb"[\x20-\x7e\x80-\xff]+", data):
        if match.end() - match.start() >= 12 and match.end() > earliest:
            first: int = (max(match.start(), earliest) + 3) & ~3
            for name_start in range(first, match.end() - 11, 4):
                for count in range(1, min(128, (name_start - earliest - 4) // 8) + 1):
                    header: int = name_start - 8 * count - 4
                    if struct.unpack_from("<I", data, header)[0] == count and name_start + 12 * count <= match.end():
                        metadata: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, header + 4)
                        ordering: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, header + 4 + 4 * count)
                        names: list[bytes] = [data[name_start + 12 * index:name_start + 12 * (index + 1)]
                                              for index in range(count)]
                        if (sorted(ordering) == list(range(1, count + 1))
                                and all((value >> 7) in (1, 2) and 1 <= (value & 127) <= 100 for value in metadata)
                                and all(name.strip() for name in names)):
                            position: int = name_start + 12 * count
                            curves: list[dict[str, Any]] = list()
                            valid: bool = True
                            for index in range(count):
                                points: int = metadata[index] & 127
                                if position + 12 * points <= len(data):
                                    values: tuple[float, ...] = struct.unpack_from(f"<{3 * points}f", data, position)
                                    axis: tuple[float, ...] = values[:points]
                                    if (all(math.isfinite(value) and abs(value) < 1e6 for value in values)
                                            and all(axis[item] < axis[item + 1] for item in range(points - 1))):
                                        curves.append(dict(name=names[index].decode("latin-1").strip(" "),
                                                           stored_metadata_word=metadata[index],
                                                           stored_ordering_index=ordering[index],
                                                           stored_type_code=metadata[index] >> 7,
                                                           characteristic_type="TIM" if metadata[index] >> 7 == 1 else "VLT",
                                                           input_unit="s" if metadata[index] >> 7 == 1 else "pu",
                                                           points=[dict(input=axis[item], active_factor=values[points + 2 * item],
                                                                        reactive_factor=values[points + 2 * item + 1])
                                                                   for item in range(points)]))
                                        position += 12 * points
                                    else:
                                        valid = False
                                else:
                                    valid = False
                            if valid:
                                if all(all(32 <= value <= 126 for value in name) for name in names):
                                    candidates.append((curves, position))
                                else:
                                    extended_candidates.append((curves, position))
                            else:
                                pass
                        else:
                            pass
                    else:
                        pass
        else:
            pass
    if not candidates:
        candidates = extended_candidates
    else:
        pass
    if len(candidates) == 1:
        return candidates[0]
    else:
        return None, None


def read_mutual_couplings(data: bytes, buses: list[dict[str, Any]], branches: list[dict[str, Any]] | None,
                          start: int, expected_count: int) -> tuple[list[dict[str, Any]] | None, int | None]:
    """Identify mutual-coupling arrays using both referenced branch records.

    :param data: Complete SAV contents.
    :param buses: Bus records in stored order.
    :param branches: Validated branch records.
    :param start: Candidate start of the coupling arrays.
    :param expected_count: Candidate coupling count from the SAV header.
    :return: Couplings and table end, or None if no unique table is identified.
    """
    if expected_count == 0 and 0 <= start <= len(data):
        return list(), start
    elif branches is None or start < 0 or expected_count < 0:
        return None, None
    else:
        branch_keys: set[tuple[int, int, str]] = set()
    for branch in branches:
        branch_keys.add((min(branch["from_bus"], branch["to_bus"]),
                         max(branch["from_bus"], branch["to_bus"]), branch["id"]))
    candidates: list[tuple[list[dict[str, Any]], int]] = list()
    max_count: int = min(len(branches), (len(data) - start) // 44)
    for count in range(expected_count, min(expected_count, max_count) + 1):
        id_width: int = (2 * count + 3) & ~3
        indices_start: int = start + 2 * id_width
        end: int = indices_start + 40 * count
        if end <= len(data) and 0 < struct.unpack_from("<I", data, indices_start)[0] <= len(buses):
            ids1: bytes = data[start:start + 2 * count]
            ids2: bytes = data[start + id_width:start + id_width + 2 * count]
            indices: tuple[int, ...] = struct.unpack_from(f"<{4 * count}I", data, indices_start)
            if (all(32 <= value <= 126 or value >= 128 for value in ids1 + ids2)
                    and all(0 < value <= len(buses) for value in indices)):
                values: tuple[float, ...] = struct.unpack_from(f"<{6 * count}f", data,
                                                               indices_start + 16 * count)
                if (all(math.isfinite(value) for value in values)
                        and all(0 <= value <= 1 for value in values[2 * count:])):
                    records: list[dict[str, Any]] = list()
                    valid: bool = True
                    for index in range(count):
                        first_from: int = buses[indices[index] - 1]["number"]
                        first_to: int = buses[indices[count + index] - 1]["number"]
                        second_from: int = buses[indices[2 * count + index] - 1]["number"]
                        second_to: int = buses[indices[3 * count + index] - 1]["number"]
                        first_id: str = ids1[2 * index:2 * index + 2].decode("latin-1").strip(" ")
                        second_id: str = ids2[2 * index:2 * index + 2].decode("latin-1").strip(" ")
                        if ((min(first_from, first_to), max(first_from, first_to), first_id) not in branch_keys
                                or (min(second_from, second_to), max(second_from, second_to), second_id) not in branch_keys):
                            valid = False
                        else:
                            records.append(dict(first_from_bus=first_from, first_to_bus=first_to, first_id=first_id,
                                                second_from_bus=second_from, second_to_bus=second_to, second_id=second_id,
                                                mutual_impedance_pu=list(values[2 * index:2 * index + 2]),
                                                first_from_fraction=values[2 * count + index],
                                                first_to_fraction=values[3 * count + index],
                                                second_from_fraction=values[4 * count + index],
                                                second_to_fraction=values[5 * count + index]))
                    if valid:
                        candidates.append((records, end))
                    else:
                        pass
                else:
                    pass
            else:
                pass
        else:
            pass
    if len(candidates) == 1:
        return candidates[0]
    else:
        return None, None


def find_generator_sequence(data: bytes, generators: list[dict[str, Any]], earliest: int) -> int | None:
    """Locate sequence arrays when every source resistance matches uniquely.

    :param data: Complete SAV contents.
    :param generators: Validated machine records.
    :param earliest: Earliest candidate offset.
    :return: Unique candidate offset, or None when the data is ambiguous.
    """
    ordered: list[tuple[int, float]] = sorted((item["record_index"], item["source_r"]) for item in generators)
    count: int = len(ordered)
    if (count < 3 or [item[0] for item in ordered] != list(range(1, count + 1))
            or len({item[1] for item in ordered}) < 2):
        return None
    else:
        pattern: bytes = struct.pack(f"<{count}f", *(item[1] for item in ordered))
    candidates: list[int] = list()
    position: int = data.find(pattern, earliest)
    while position >= 0:
        code_start: int = position + 40 * count
        angle_start: int = (code_start + count + 3) & ~3
        if position % 4 == 0 and angle_start + 4 * count <= len(data):
            codes: bytes = data[code_start:code_start + count]
            values: tuple[float, ...] = struct.unpack_from(f"<{10 * count}f", data, position)
            angles: tuple[float, ...] = struct.unpack_from(f"<{count}f", data, angle_start)
            if (all(value in b"1234" for value in codes)
                    and all(math.isfinite(value) and abs(value) < 1e12 for value in values)
                    and all(math.isfinite(value) and abs(value) <= 3600 for value in angles)):
                candidates.append(position)
            else:
                pass
        else:
            pass
        position = data.find(pattern, position + 1)
    # Some cases store distinct sequence parameters for a minority of machines.
    if not candidates and count >= 16:
        for match in re.finditer(rb"[1234]+", data):
            if match.end() - match.start() >= count:
                first_code: int = max(match.start(), earliest + 40 * count)
                first_code = (first_code + 3) & ~3
                for code_start in range(first_code, match.end() - count + 1, 4):
                    position = code_start - 40 * count
                    angle_start = (code_start + count + 3) & ~3
                    if angle_start + 4 * count <= len(data):
                        values = struct.unpack_from(f"<{10 * count}f", data, position)
                        angles = struct.unpack_from(f"<{count}f", data, angle_start)
                        resistance_matches: int = sum(values[index] == ordered[index][1] for index in range(count))
                        machine_by_index: dict[int, dict[str, Any]] = {item["record_index"]: item for item in generators}
                        reactance_matches: int = sum(values[count + index] == machine_by_index[index + 1]["source_x"]
                                                     for index in range(count))
                        if (4 * resistance_matches >= 3 * count and 2 * reactance_matches >= count
                                and all(math.isfinite(value) and abs(value) < 1e12 for value in values)
                                and all(math.isfinite(value) and abs(value) <= 3600 for value in angles)):
                            candidates.append(position)
                        else:
                            pass
                    else:
                        pass
            else:
                pass
    else:
        pass
    if len(candidates) == 1:
        return candidates[0]
    else:
        return None


def read_double_voltages(data: bytes, buses: list[dict[str, Any]], start: int) -> list[tuple[float, float]] | None:
    """Read a double-precision voltage copy if it agrees with every decoded bus.

    :param data: Complete SAV contents.
    :param buses: Bus records in stored order.
    :param start: Candidate array offset.
    :return: Rectangular components, or None if the candidate is inconsistent.
    """
    count: int = len(buses)
    if start < 0 or start + 16 * count > len(data):
        return None
    else:
        components: tuple[float, ...] = struct.unpack_from(f"<{2 * count}d", data, start)
    result: list[tuple[float, float]] = list()
    for index, bus in enumerate(buses):
        real: float = components[2 * index]
        imag: float = components[2 * index + 1]
        voltage: float | None = bus.get("voltage_pu", None)
        angle: float | None = bus.get("angle_deg", None)
        if (not math.isfinite(real) or not math.isfinite(imag) or voltage is None or angle is None
                or abs(math.hypot(real, imag) - voltage) > 1e-5
                or abs(math.remainder(math.degrees(math.atan2(imag, real)) - angle, 360.0)) > 0.001):
            return None
        else:
            result.append((real, imag))
    return result


def read_area_transactions(data: bytes, areas: list[dict[str, Any]] | None, count: int,
                           earliest: int) -> tuple[list[dict[str, Any]] | None, int | None]:
    """Locate and resolve inter-area transaction arrays.

    :param data: Complete SAV bytes.
    :param areas: Validated area records in stored order.
    :param count: Candidate transaction count from the header.
    :param earliest: First possible table offset.
    :return: Transactions and the next aligned offset, or None where unknown.
    """
    if count == 0:
        return list(), None
    elif areas is None or count < 0 or count > len(data) // 13:
        return None, None
    else:
        candidates: list[int] = list()
    # Joint area indices, identifiers and values limit accidental matches.
    for position in range(earliest, len(data) - 13 * count + 1, 4):
        first: int = struct.unpack_from("<I", data, position)[0]
        if 0 < first <= len(areas):
            source_indices: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, position)
            target_indices: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, position + 4 * count)
            if (all(0 < value <= len(areas) for value in source_indices + target_indices)
                    and all(source_indices[index] != target_indices[index] for index in range(count))):
                amounts: tuple[float, ...] = struct.unpack_from(f"<{count}f", data, position + 8 * count)
                ids: bytes = data[position + 12 * count:position + 13 * count]
                if (all(math.isfinite(value) and abs(value) < 1e8 for value in amounts)
                        and all(33 <= value <= 126 for value in ids)
                        and len(set(zip(source_indices, target_indices, ids))) == count):
                    candidates.append(position)
                else:
                    pass
            else:
                pass
        else:
            pass
    if len(candidates) != 1:
        return None, None
    else:
        position = candidates[0]
    source_indices = struct.unpack_from(f"<{count}I", data, position)
    target_indices = struct.unpack_from(f"<{count}I", data, position + 4 * count)
    amounts = struct.unpack_from(f"<{count}f", data, position + 8 * count)
    ids = data[position + 12 * count:position + 13 * count]
    return [dict(from_area=areas[source_indices[index] - 1]["number"],
                 to_area=areas[target_indices[index] - 1]["number"],
                 id=chr(ids[index]), scheduled_transfer_mw=amounts[index]) for index in range(count)], (position + 13 * count + 3) & ~3


def read_induction_machines(data: bytes, buses: list[dict[str, Any]], count: int,
                            earliest: int, groups: tuple[list[dict[str, Any]], list[dict[str, Any]],
                                                         list[int], int] | None) -> list[dict[str, Any]] | None:
    """Recover induction machines from validated bus chains and parameter arrays.

    :param data: Complete SAV bytes.
    :param buses: Bus records in stored order.
    :param count: Candidate machine count from the header.
    :param earliest: First possible table offset.
    :param groups: Validated area, zone and owner tables, when available.
    :return: Machine records, or None if the table cannot be identified uniquely.
    """
    if count == 0:
        return list()
    elif count < 0 or count > len(data) // 142:
        return None
    else:
        candidates: list[tuple[int, tuple[int, ...], tuple[int, ...]]] = list()
    bus_count: int = len(buses)
    size: int = 4 * bus_count + 142 * count
    # The linked lists must account for every machine exactly once.
    for position in range(earliest, len(data) - size + 1, 4):
        next_start: int = position + 4 * bus_count
        first_flag: int = struct.unpack_from("<I", data, next_start + 4 * count)[0]
        if ((first_flag >> 3) & 3) in (1, 2):
            next_indices: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, next_start)
            flags: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, next_start + 4 * count)
            if (all(value <= count for value in next_indices)
                    and all(((value >> 3) & 3) in (1, 2) and ((value >> 9) & 7) <= 5
                            and ((value >> 7) & 3) in (1, 2) and ((value >> 13) & 3) in (1, 2)
                            and ((value >> 5) & 3) in (1, 2) for value in flags)):
                heads: tuple[int, ...] = struct.unpack_from(f"<{bus_count}I", data, position)
                if all(value <= count for value in heads):
                    seen: set[int] = set()
                    valid_chains: bool = True
                    for head in heads:
                        current: int = head
                        while current and current not in seen:
                            seen.add(current)
                            current = next_indices[current - 1]
                        if current:
                            valid_chains = False
                        else:
                            pass
                    id_start: int = next_start + 140 * count
                    ids: bytes = data[id_start:id_start + 2 * count]
                    bases: tuple[float, ...] = struct.unpack_from(f"<{2 * count}f", data, next_start + 20 * count)
                    if (valid_chains and len(seen) == count
                            and all(32 <= value <= 126 or value >= 128 for value in ids)
                            and all(math.isfinite(value) and 0 < value < 1e7 for value in bases[:count])
                            and all(math.isfinite(value) and 0 <= value < 1e7 for value in bases[count:])):
                        candidates.append((position, heads, next_indices))
                    else:
                        pass
                else:
                    pass
            else:
                pass
        else:
            pass
    if len(candidates) != 1:
        return None
    else:
        position, heads, next_indices = candidates[0]
    next_start = position + 4 * bus_count
    flags = struct.unpack_from(f"<{count}I", data, next_start + 4 * count)
    group_indices: tuple[int, ...] = struct.unpack_from(f"<{3 * count}I", data, next_start + 8 * count)
    values: tuple[float, ...] = struct.unpack_from(f"<{25 * count}f", data, next_start + 20 * count)
    # Slip is scalar; source impedance and current use interleaved complex values.
    trailing_values: tuple[float, ...] = struct.unpack_from(f"<{5 * count}f", data, next_start + 120 * count)
    if not all(math.isfinite(value) for value in values):
        return None
    else:
        machines: list[dict[str, Any]] = list()
    labels: tuple[str, ...] = ("base_power", "rated_kv", "power_setpoint", "stator_resistance", "stator_reactance",
                               "magnetizing_reactance", "rotor_1_resistance", "rotor_1_reactance",
                               "rotor_2_resistance", "rotor_2_reactance", "rotor_3_reactance",
                               "saturation_e1", "saturation_se1", "saturation_e2", "saturation_se2",
                               "current_ia1", "current_ia2", "reactance_multiplier", "torque_a", "torque_b",
                               "torque_d", "torque_e", "stored_inertia", "stored_active_power_pu",
                               "stored_reactive_power_pu")
    id_start = next_start + 140 * count
    for bus_index, head in enumerate(heads):
        current = head
        while current:
            index: int = current - 1
            machine: dict[str, Any] = dict(bus_number=buses[bus_index]["number"], record_index=current,
                                           encoded_bus_number=buses[bus_index]["encoded_number"],
                                           id=data[id_start + 2 * index:id_start + 2 * index + 2].decode("latin-1").strip(" "),
                                           stored_flags=flags[index], stored_area_index=group_indices[index],
                                           stored_zone_index=group_indices[count + index],
                                           stored_owner_index=group_indices[2 * count + index],
                                           status=flags[index] & 1, standard_code=(flags[index] >> 3) & 3,
                                           design_code=(flags[index] >> 9) & 7, torque_code=(flags[index] >> 7) & 3,
                                           base_power_code=(flags[index] >> 13) & 3,
                                           power_setpoint_code=(flags[index] >> 5) & 3,
                                           stored_slip=trailing_values[index] if math.isfinite(trailing_values[index]) else None,
                                           stored_source_impedance_real=trailing_values[count + 2 * index]
                                           if math.isfinite(trailing_values[count + 2 * index]) else None,
                                           stored_source_impedance_imag=trailing_values[count + 2 * index + 1]
                                           if math.isfinite(trailing_values[count + 2 * index + 1]) else None,
                                           stored_source_current_real=trailing_values[3 * count + 2 * index]
                                           if math.isfinite(trailing_values[3 * count + 2 * index]) else None,
                                           stored_source_current_imag=trailing_values[3 * count + 2 * index + 1]
                                           if math.isfinite(trailing_values[3 * count + 2 * index + 1]) else None)
            if groups is not None:
                area_index: int = group_indices[index]
                zone_index: int = group_indices[count + index]
                owner_index: int = group_indices[2 * count + index]
                machine["area"] = groups[0][area_index - 1]["number"] if 0 < area_index <= len(groups[0]) else None
                machine["zone"] = groups[1][zone_index - 1]["number"] if 0 < zone_index <= len(groups[1]) else None
                machine["owner"] = groups[2][owner_index - 1] if 0 < owner_index <= len(groups[2]) else None
            else:
                pass
            for column, label in enumerate(labels):
                machine[label] = values[column * count + index]
            machines.append(machine)
            current = next_indices[index]
    return machines


def read_correction_tables(data: bytes, start: int, end: int,
                           references: tuple[int, ...]) -> list[dict[str, Any]] | None:
    """Recover variable-length impedance correction arrays between validated tables.

    :param data: Complete SAV bytes.
    :param start: First correction-table count.
    :param end: End of correction-table payload.
    :param references: Stored per-transformer table indices.
    :return: Tables when the layout is unique, otherwise None.
    """
    if start == end and not any(references):
        return list()
    else:
        pass
    candidates: list[list[dict[str, Any]]] = list()
    counts: list[int] = list()
    for position in range(start, end, 4):
        count: int = struct.unpack_from("<I", data, position)[0]
        if count > 1000:
            break
        else:
            counts.append(count)
        table_count: int = len(counts)
        if (table_count >= max(references, default=0)
                and start + 8 * table_count + 12 * sum(counts) == end):
            flags: tuple[int, ...] = struct.unpack_from(f"<{table_count}I", data, start + 4 * table_count)
            offset: int = start + 8 * table_count
            tables: list[dict[str, Any]] = list()
            # Empty slots may contain space-filled flag storage in older cases.
            valid: bool = all(flag <= 1 if counts[index] else flag in (0, 1, 0x20202020)
                              for index, flag in enumerate(flags))
            for index, point_count in enumerate(counts):
                taps: tuple[float, ...] = struct.unpack_from(f"<{point_count}f", data, offset)
                offset += 4 * point_count
                factors: tuple[float, ...] = struct.unpack_from(f"<{2 * point_count}f", data, offset)
                offset += 8 * point_count
                if (not all(math.isfinite(value) for value in taps + factors)
                        or any(taps[item] >= taps[item + 1] for item in range(point_count - 1))):
                    valid = False
                else:
                    pass
                points: list[dict[str, float]] = [dict(tap_or_angle=taps[item], real=factors[2 * item],
                                                        imaginary=factors[2 * item + 1])
                                                  for item in range(point_count)]
                tables.append(dict(stored_index=index + 1, stored_flag=flags[index], points=points))
            if valid:
                candidates.append(tables)
            else:
                pass
        else:
            pass
    if len(candidates) == 1:
        return candidates[0]
    else:
        return None


def read_transformers(data: bytes, branches: list[dict[str, Any]] | None,
                      transformer_count: int, version: int,
                      buses: list[dict[str, Any]], three_winding_count: int | None) -> tuple[list[dict[str, Any]] | None,
                                                                                              list[dict[str, Any]] | None,
                                                                                              list[str] | None]:
    """Find transformer-to-branch mappings and identified winding tap arrays.

    :param data: Complete SAV bytes.
    :param branches: Previously validated branch records.
    :param transformer_count: Number of transformer records in the header.
    :param version: Observed SAV layout marker.
    :param buses: Bus records in SAV order.
    :param three_winding_count: Candidate count of three-winding transformers.
    :return: Transformer records, correction tables and custom vector names, or None where ambiguous.
    """
    if transformer_count == 0:
        return list(), None, None
    elif branches is None or transformer_count > len(branches):
        return None, None, None
    else:
        branch_count: int = len(branches)
    # A signed branch mapping must contain each transformer index exactly once.
    candidates: list[tuple[tuple[int, ...], tuple[int, ...], tuple[float, ...], int]] = list()
    end: int = len(data) - 4 * (branch_count + 3 * transformer_count)
    for position in range(0, end, 4):
        first: int = struct.unpack_from("<i", data, position)[0]
        flags_start: int = position + 4 * branch_count
        if abs(first) <= transformer_count and 1000 <= struct.unpack_from("<I", data, flags_start)[0] < 0x1000000:
            sample_count: int = min(transformer_count, 8)
            sample_flags: tuple[int, ...] = struct.unpack_from(f"<{sample_count}I", data, flags_start)
            last_flag: int = struct.unpack_from("<I", data, flags_start + 4 * (transformer_count - 1))[0]
            tap_first: float = struct.unpack_from("<f", data, flags_start + 4 * transformer_count)[0]
            tap_last: float = struct.unpack_from("<f", data, flags_start + 12 * transformer_count - 4)[0]
            if (all(1000 <= value < 0x1000000 for value in sample_flags) and 1000 <= last_flag < 0x1000000
                    and 0.01 < tap_first < 3 and 0.01 < tap_last < 3):
                mapping: tuple[int, ...] = struct.unpack_from(f"<{branch_count}i", data, position)
            else:
                mapping = tuple()
            if mapping and sorted(abs(value) for value in mapping if value) == list(range(1, transformer_count + 1)):
                flags: tuple[int, ...] = struct.unpack_from(f"<{transformer_count}I", data, flags_start)
                taps: tuple[float, ...] = struct.unpack_from(f"<{2 * transformer_count}f", data,
                                                            flags_start + 4 * transformer_count)
                if (all(1000 <= value < 0x1000000 for value in flags)
                        and all(math.isfinite(value) and 0.01 < value < 3 for value in taps)):
                    candidates.append((mapping, flags, taps, flags_start))
                else:
                    pass
            else:
                pass
        else:
            pass
    if len(candidates) != 1:
        return None, None, None
    else:
        mapping, flags, taps, table_start = candidates[0]
    nominal_values: tuple[float, ...] = tuple()
    phase_angles: tuple[float, ...] = tuple()
    correction_indices: tuple[int, ...] = tuple()
    older_names: bytes = b""
    if table_start + 28 * transformer_count <= len(data):
        possible_phase_angles: tuple[float, ...] = struct.unpack_from(f"<{transformer_count}f", data,
                                                                     table_start + 12 * transformer_count)
        possible_nominal: tuple[float, ...] = struct.unpack_from(f"<{3 * transformer_count}f", data,
                                                                 table_start + 16 * transformer_count)
        if all(math.isfinite(value) for value in possible_phase_angles):
            phase_angles = possible_phase_angles
        else:
            pass
        if all(math.isfinite(value) and 0 <= value < 1e8 for value in possible_nominal):
            nominal_values = possible_nominal
        else:
            pass
        if version == 28 and table_start + 40 * transformer_count <= len(data):
            possible_names: bytes = data[table_start + 28 * transformer_count:table_start + 40 * transformer_count]
            if all(32 <= value <= 126 or value >= 128 for value in possible_names):
                older_names = possible_names
            else:
                pass
        else:
            pass
        correction_offset: int = 40 if version == 28 else 28
        if table_start + (correction_offset + 4) * transformer_count <= len(data):
            possible_corrections: tuple[int, ...] = struct.unpack_from(f"<{transformer_count}I", data,
                                                                        table_start + correction_offset * transformer_count)
            if all(value <= 100000 for value in possible_corrections):
                correction_indices = possible_corrections
            else:
                pass
        else:
            pass
    else:
        pass
    control_candidates: list[int] = list()
    if version in (28, 29, 30):
        control_prefix: int = 12 if version == 30 else 8
        # Correction-table payloads vary in size, so validate the subsequent arrays together.
        for control_start in range(table_start + 28 * transformer_count,
                                   len(data) - 24 * transformer_count + 1, 4):
            first_steps: int = struct.unpack_from("<I", data, control_start + 20 * transformer_count)[0]
            first_mode: int = struct.unpack_from("<i", data, control_start - control_prefix * transformer_count)[0]
            if 1 <= first_steps <= 9999 and -4 <= first_mode <= 4:
                modes: tuple[int, ...] = struct.unpack_from(f"<{transformer_count}i", data,
                                                            control_start - control_prefix * transformer_count)
                if all(-4 <= value <= 4 for value in modes):
                    controlled: tuple[int, ...] = struct.unpack_from(f"<{transformer_count}i", data,
                                                                     control_start - (control_prefix - 4) * transformer_count)
                    step_counts: tuple[int, ...] = struct.unpack_from(f"<{transformer_count}I", data,
                                                                      control_start + 20 * transformer_count)
                    if (all(abs(value) <= len(buses) for value in controlled)
                            and all(1 <= value <= 9999 for value in step_counts)):
                        limits: tuple[float, ...] = struct.unpack_from(f"<{4 * transformer_count}f", data,
                                                                      control_start)
                        if (all(math.isfinite(value) and abs(value) < 1e7 for value in limits)
                                and sum(abs(value) > 0.01 for value in limits) >= 3 * transformer_count
                                and all(limits[index] >= limits[transformer_count + index]
                                        and limits[2 * transformer_count + index] >= limits[3 * transformer_count + index]
                                        for index in range(transformer_count))):
                            control_candidates.append(control_start)
                        else:
                            pass
                    else:
                        pass
                else:
                    pass
            else:
                pass
    else:
        pass
    if len(control_candidates) == 1:
        control_start = control_candidates[0]
        # The transformer's stored complex admittance precedes its control arrays.
        admittance_start: int = control_start - (20 if version == 30 else 16) * transformer_count
        transformer_admittances: tuple[float, ...] = struct.unpack_from(f"<{2 * transformer_count}f", data,
                                                                        admittance_start)
        modes = struct.unpack_from(f"<{transformer_count}i", data, control_start - control_prefix * transformer_count)
        controlled = struct.unpack_from(f"<{transformer_count}i", data,
                                        control_start - (control_prefix - 4) * transformer_count)
        control_nodes: tuple[int, ...] = (struct.unpack_from(f"<{transformer_count}i", data,
                                                            control_start - 4 * transformer_count)
                                          if version == 30 else tuple())
        limits = struct.unpack_from(f"<{4 * transformer_count}f", data, control_start)
        psalfa: tuple[float, ...] = struct.unpack_from(f"<{transformer_count}f", data,
                                                     control_start + 16 * transformer_count)
        step_counts = struct.unpack_from(f"<{transformer_count}I", data, control_start + 20 * transformer_count)
        vector_indices: tuple[int, ...] = tuple()
        if version in (29, 30) and control_start + 36 * transformer_count <= len(data):
            possible_vectors: tuple[int, ...] = struct.unpack_from(f"<{transformer_count}I", data,
                                                                   control_start + 32 * transformer_count)
            if all(value <= 52 for value in possible_vectors):
                vector_indices = possible_vectors
            else:
                pass
        else:
            pass
    else:
        vector_indices = tuple()
        pass
    three_indices: tuple[int, ...] = tuple()
    three_vectors: tuple[int, ...] = tuple()
    three_buses: tuple[int, ...] = tuple()
    three_statuses: tuple[int, ...] = tuple()
    three_meters: tuple[int, ...] = tuple()
    three_names: bytes = b""
    three_circuits: bytes = b""
    custom_vector_names: bytes = b""
    custom_vector_table: list[str] | None = list() if version == 30 and three_winding_count == 0 else None
    if version in (29, 30) and len(control_candidates) == 1 and three_winding_count is not None and three_winding_count > 0:
        three_index_start: int = control_start + 36 * transformer_count
        three_data_start: int = control_start + 40 * transformer_count
        three_vector_start: int = ((three_data_start + 24 * three_winding_count
                                    + 2 * three_winding_count + 3) & ~3) + 40 * three_winding_count
        if three_vector_start + 4 * three_winding_count <= len(data):
            candidate_three_indices: tuple[int, ...] = struct.unpack_from(f"<{transformer_count}I", data,
                                                                          three_index_start)
            candidate_three_vectors: tuple[int, ...] = struct.unpack_from(f"<{three_winding_count}I", data,
                                                                          three_vector_start)
            candidate_three_buses: tuple[int, ...] = struct.unpack_from(f"<{4 * three_winding_count}I", data,
                                                                         three_data_start)
            candidate_three_statuses: tuple[int, ...] = struct.unpack_from(f"<{three_winding_count}I", data,
                                                                            three_data_start + 16 * three_winding_count)
            candidate_three_meters: tuple[int, ...] = struct.unpack_from(f"<{three_winding_count}I", data,
                                                                          three_data_start + 20 * three_winding_count)
            group_counts: list[int] = [0] * three_winding_count
            for group_index in candidate_three_indices:
                if 0 < group_index <= three_winding_count:
                    group_counts[group_index - 1] += 1
                else:
                    pass
            if (all(value <= three_winding_count for value in candidate_three_indices)
                    and all(value == 3 for value in group_counts)
                    and all(0 < value <= len(buses) for value in candidate_three_buses)
                    and all(value <= 4 for value in candidate_three_statuses)
                    and all(0 < value <= len(buses) for value in candidate_three_meters)):
                three_indices = candidate_three_indices
                three_vectors = candidate_three_vectors
                three_buses = candidate_three_buses
                three_statuses = candidate_three_statuses
                three_meters = candidate_three_meters
                if version == 30:
                    custom_count: int = min(max(max(candidate_three_vectors) - 288, 0), 1000)
                    custom_start: int = three_vector_start + 4 * three_winding_count
                    custom_bytes: bytes = data[custom_start:custom_start + 9 * custom_count]
                    if (len(custom_bytes) == 9 * custom_count
                            and all(32 <= value <= 126 or value >= 128 for value in custom_bytes)):
                        custom_vector_names = custom_bytes
                        custom_vector_table = [custom_bytes[9 * index:9 * (index + 1)].decode("latin-1").rstrip(" ")
                                               for index in range(custom_count)]
                    else:
                        pass
                else:
                    pass
                circuit_start: int = three_data_start + 24 * three_winding_count
                names_start: int = (circuit_start + 2 * three_winding_count + 3) & ~3
                candidate_circuits: bytes = data[circuit_start:circuit_start + 2 * three_winding_count]
                candidate_names: bytes = data[names_start:names_start + 40 * three_winding_count]
                if (all(32 <= value <= 126 or value >= 128 for value in candidate_circuits)
                        and all(32 <= value <= 126 or value >= 128 for value in candidate_names)):
                    three_circuits = candidate_circuits
                    three_names = candidate_names
                else:
                    pass
            else:
                pass
        else:
            pass
    else:
        pass
    vector_groups: tuple[str, ...] = ("", "YNyn0", "YNyn6", "YNd1", "YNd11", "YNd5", "YNd7", "ZNd0", "ZNd1",
                                      "ZNd6", "ZNd7", "ZNyn1", "ZNyn11", "ZNyn5", "ZNyn7", "ZNy1", "ZNy11",
                                      "ZNy5", "ZNy7", "Dyn1", "Dyn11", "Dyn5", "Dyn7", "Dzn0", "Dzn1", "Dzn6",
                                      "Dzn7", "YNzn1", "YNzn11", "YNzn5", "YNzn7", "Yzn1", "Yzn11", "Yzn5",
                                      "Yzn7", "Dd0", "Dd6", "Dy1", "Dy11", "Dy5", "Dy7", "Yd1", "Yd11",
                                      "Yd5", "Yd7", "YNy0", "YNy6", "Yyn0", "Yyn6", "Yy0", "Yy6", "YNa0", "Ya0")
    # Negative mappings reverse the branch terminal order in the transformer table.
    transformers: list[dict[str, Any]] = list()
    for branch in branches:
        branch_index: int = branch["record_index"] - 1
        transform_index: int = mapping[branch_index]
        if transform_index:
            index: int = abs(transform_index) - 1
            first_bus: int = branch["from_bus"] if transform_index > 0 else branch["to_bus"]
            second_bus: int = branch["to_bus"] if transform_index > 0 else branch["from_bus"]
            transformer: dict[str, Any] = dict(from_bus=first_bus, to_bus=second_bus, id=branch["id"],
                                     from_encoded_bus=branch["from_encoded_bus"] if transform_index > 0 else branch["to_encoded_bus"],
                                     to_encoded_bus=branch["to_encoded_bus"] if transform_index > 0 else branch["from_encoded_bus"],
                                     status=branch["status"], record_index=index + 1,
                                     branch_record_index=branch_index + 1,
                                     stored_signed_index=transform_index, stored_flags=flags[index],
                                     stored_winding_input_code=flags[index] & 7,
                                     stored_impedance_input_code=(flags[index] >> 3) & 7,
                                     stored_magnetizing_input_code=(flags[index] >> 6) & 7,
                                     winding_1_tap_pu=taps[index],
                                     winding_2_tap_pu=taps[transformer_count + index],
                                     r_pu=branch["r_pu"], x_pu=branch["x_pu"],
                                     ratings_mva=branch.get("ratings_mva", None))
            if "name" in branch:
                transformer["name"] = branch["name"]
            elif older_names:
                transformer["name"] = older_names[12 * index:12 * (index + 1)].decode("latin-1").rstrip(" ")
            else:
                pass
            if "ownership" in branch:
                transformer["ownership"] = branch["ownership"]
            else:
                pass
            if all(field in branch for field in ("from_shunt_g_pu", "from_shunt_b_pu",
                                                  "to_shunt_g_pu", "to_shunt_b_pu")):
                first_side: str = "from" if transform_index > 0 else "to"
                second_side: str = "to" if transform_index > 0 else "from"
                transformer["winding_1_shunt_g_pu"] = branch[first_side + "_shunt_g_pu"]
                transformer["winding_1_shunt_b_pu"] = branch[first_side + "_shunt_b_pu"]
                transformer["winding_2_shunt_g_pu"] = branch[second_side + "_shunt_g_pu"]
                transformer["winding_2_shunt_b_pu"] = branch[second_side + "_shunt_b_pu"]
            else:
                pass
            if "metered_encoded_bus" in branch:
                metered_bus: int = branch["metered_encoded_bus"]
                transformer["metered_bus"] = branch["metered_bus"]
                transformer["metered_encoded_bus"] = metered_bus
                if transformer["from_encoded_bus"] != transformer["to_encoded_bus"]:
                    transformer["nonmetered_end"] = (2 if metered_bus == transformer["from_encoded_bus"] else
                                                    1 if metered_bus == transformer["to_encoded_bus"] else None)
                else:
                    transformer["nonmetered_end"] = None
            else:
                pass
            if nominal_values:
                transformer["winding_1_nominal_kv"] = nominal_values[index]
                transformer["winding_2_nominal_kv"] = nominal_values[transformer_count + index]
                transformer["stored_impedance_base_mva"] = nominal_values[2 * transformer_count + index]
            else:
                pass
            if phase_angles:
                transformer["stored_phase_shift_radians"] = phase_angles[index]
                transformer["phase_shift_degrees"] = math.degrees(phase_angles[index])
            else:
                pass
            if correction_indices:
                transformer["stored_correction_table_index"] = correction_indices[index]
            else:
                pass
            if len(control_candidates) == 1:
                admittance_real: float = transformer_admittances[2 * index]
                admittance_imag: float = transformer_admittances[2 * index + 1]
                transformer["stored_transformer_admittance_real"] = (admittance_real
                                                                      if math.isfinite(admittance_real) else None)
                transformer["stored_transformer_admittance_imag"] = (admittance_imag
                                                                      if math.isfinite(admittance_imag) else None)
                control_bus_index: int = controlled[index]
                transformer["control_mode"] = modes[index]
                transformer["control_enabled"] = modes[index] > 0
                transformer["controlled_quantity"] = ("voltage_pu" if abs(modes[index]) == 1 else
                                                       "reactive_power_mvar" if abs(modes[index]) == 2 else
                                                       "active_power_mw" if abs(modes[index]) == 3 else None)
                transformer["tap_or_angle_unit"] = ("pu" if abs(modes[index]) in (1, 2) else
                                                    "degrees" if abs(modes[index]) == 3 else None)
                transformer["controlled_bus"] = (buses[abs(control_bus_index) - 1]["number"]
                                                  if control_bus_index else None)
                transformer["stored_signed_control_bus_index"] = control_bus_index
                transformer["stored_control_node"] = control_nodes[index] if control_nodes else None
                transformer["controlled_max"] = limits[index]
                transformer["controlled_min"] = limits[transformer_count + index]
                transformer["tap_or_angle_max"] = limits[2 * transformer_count + index]
                transformer["tap_or_angle_min"] = limits[3 * transformer_count + index]
                transformer["stored_psalfa"] = psalfa[index] if math.isfinite(psalfa[index]) else None
                transformer["tap_positions"] = step_counts[index]
                if control_start + 32 * transformer_count <= len(data):
                    compensation: tuple[float, float] = struct.unpack_from("<2f", data,
                                                                          control_start + 24 * transformer_count + 8 * index)
                    if all(math.isfinite(value) for value in compensation):
                        transformer["load_drop_compensation_r_pu"] = compensation[0]
                        transformer["load_drop_compensation_x_pu"] = compensation[1]
                    else:
                        pass
                else:
                    pass
            else:
                pass
            if vector_indices:
                transformer["stored_vector_group_index"] = vector_indices[index]
                transformer["vector_group"] = vector_groups[vector_indices[index]]
            else:
                pass
            if three_indices and three_indices[index]:
                group_index: int = three_indices[index]
                transformer["stored_three_winding_index"] = group_index
                transformer["candidate_impedance_correction_method"] = (flags[index] >> 16) & 1
                transformer["stored_three_winding_vector_index"] = three_vectors[group_index - 1]
                vector_index: int = three_vectors[group_index - 1]
                if 289 <= vector_index <= 288 + len(custom_vector_names) // 9:
                    vector_offset: int = 9 * (vector_index - 289)
                    transformer["three_winding_vector_group"] = custom_vector_names[vector_offset:vector_offset + 9].decode("latin-1").rstrip(" ")
                    transformer["stored_custom_three_winding_vector_name"] = transformer["three_winding_vector_group"]
                else:
                    transformer["three_winding_vector_group"] = three_winding_vector_name(vector_index)
                transformer["stored_three_winding_bus_indices"] = three_buses[4 * (group_index - 1):4 * group_index]
                transformer["stored_three_winding_status"] = three_statuses[group_index - 1]
                transformer["three_winding_nonmetered_bus"] = buses[three_meters[group_index - 1] - 1]["number"]
                if three_names and three_circuits:
                    transformer["stored_three_winding_name"] = three_names[40 * (group_index - 1):40 * group_index].decode("latin-1").rstrip(" ")
                    transformer["stored_three_winding_id"] = three_circuits[2 * (group_index - 1):2 * group_index].decode("latin-1").strip(" ")
                else:
                    pass
            else:
                pass
            transformers.append(transformer)
        else:
            pass
    if len(control_candidates) == 1 and correction_indices:
        correction_tables: list[dict[str, Any]] | None = read_correction_tables(
            data, table_start + (correction_offset + 4) * transformer_count,
            control_start - (20 if version == 30 else 16) * transformer_count, correction_indices)
    else:
        correction_tables = None
    return transformers, correction_tables, custom_vector_table


def group_three_winding_transformers(buses: list[dict[str, Any]], transformers: list[dict[str, Any]] | None,
                                     declared_count: int) -> list[dict[str, Any]] | None:
    """Group transformer legs through identified hidden star buses.

    :param buses: Parsed bus records.
    :param transformers: Parsed transformer-leg records.
    :param declared_count: Candidate number of three-winding transformers.
    :return: Groups, or None when star buses or legs are inconsistent.
    """
    if transformers is None:
        return None
    else:
        star_buses: list[dict[str, Any]] = [bus for bus in buses
                                            if re.fullmatch(r"~{6}[0-9]{6}", bus["name"])]
    if len(star_buses) != declared_count:
        return None
    else:
        result: list[dict[str, Any]] = list()
    star_legs: dict[int, list[dict[str, Any]]] = {star["number"]: list() for star in star_buses}
    for leg in transformers:
        if leg["from_bus"] in star_legs:
            star_legs[leg["from_bus"]].append(leg)
        else:
            pass
        if leg["to_bus"] in star_legs and leg["to_bus"] != leg["from_bus"]:
            star_legs[leg["to_bus"]].append(leg)
        else:
            pass
    for star in star_buses:
        star_number: int = star["number"]
        legs: list[dict[str, Any]] = star_legs[star_number]
        if (len(legs) != 3 or len({leg["id"] for leg in legs}) != 1
                or any(leg["from_bus"] == star_number and leg["to_bus"] == star_number for leg in legs)):
            return None
        else:
            indexed_legs: dict[int, dict[str, Any]] = {leg["record_index"]: leg for leg in legs}
            legs = [indexed_legs[index] for index in sorted(indexed_legs)]
        windings: list[dict[str, Any]] = list()
        for leg in legs:
            terminal: int = leg["to_bus"] if leg["from_bus"] == star_number else leg["from_bus"]
            encoded: int = leg["to_encoded_bus"] if leg["from_bus"] == star_number else leg["from_encoded_bus"]
            windings.append(dict(bus=terminal, encoded_bus=encoded, transformer_record_index=leg["record_index"],
                                 branch_record_index=leg["branch_record_index"], status=leg["status"],
                                 star_leg_r_pu=leg["r_pu"], star_leg_x_pu=leg["x_pu"],
                                 winding_tap_pu=leg.get("winding_2_tap_pu" if leg["from_bus"] == star_number
                                                        else "winding_1_tap_pu", None),
                                 winding_nominal_kv=leg.get("winding_2_nominal_kv" if leg["from_bus"] == star_number
                                                            else "winding_1_nominal_kv", None),
                                 winding_shunt_g_pu=leg.get("winding_2_shunt_g_pu" if leg["from_bus"] == star_number
                                                          else "winding_1_shunt_g_pu", None),
                                 winding_shunt_b_pu=leg.get("winding_2_shunt_b_pu" if leg["from_bus"] == star_number
                                                          else "winding_1_shunt_b_pu", None),
                                 stored_winding_input_code=leg.get("stored_winding_input_code", None),
                                 stored_impedance_input_code=leg.get("stored_impedance_input_code", None),
                                 stored_magnetizing_input_code=leg.get("stored_magnetizing_input_code", None),
                                 control_mode=leg.get("control_mode", None),
                                 control_winding_bus=leg["from_bus"],
                                 control_enabled=leg.get("control_enabled", None),
                                 controlled_bus=leg.get("controlled_bus", None),
                                 stored_signed_control_bus_index=leg.get("stored_signed_control_bus_index", None),
                                 stored_control_node=leg.get("stored_control_node", None),
                                 controlled_quantity=leg.get("controlled_quantity", None),
                                 controlled_max=leg.get("controlled_max", None),
                                 controlled_min=leg.get("controlled_min", None),
                                 tap_or_angle_max=leg.get("tap_or_angle_max", None),
                                 tap_or_angle_min=leg.get("tap_or_angle_min", None),
                                 tap_or_angle_unit=leg.get("tap_or_angle_unit", None),
                                 tap_positions=leg.get("tap_positions", None),
                                 stored_psalfa=leg.get("stored_psalfa", None),
                                 stored_phase_shift_radians=leg.get("stored_phase_shift_radians", None),
                                 phase_shift_degrees=leg.get("phase_shift_degrees", None),
                                 stored_transformer_admittance_real=leg.get("stored_transformer_admittance_real", None),
                                 stored_transformer_admittance_imag=leg.get("stored_transformer_admittance_imag", None),
                                 stored_correction_table_index=leg.get("stored_correction_table_index", None),
                                 candidate_impedance_correction_method=leg.get("candidate_impedance_correction_method", None),
                                 load_drop_compensation_r_pu=leg.get("load_drop_compensation_r_pu", None),
                                 load_drop_compensation_x_pu=leg.get("load_drop_compensation_x_pu", None),
                                 ownership=leg.get("ownership", None),
                                 stored_impedance_base_mva=leg.get("stored_impedance_base_mva", None),
                                 ratings_mva=leg.get("ratings_mva", None)))
        # PSS/E encodes all-on, all-off, and each single-winding outage separately.
        statuses: tuple[int, ...] = tuple(winding["status"] for winding in windings)
        if statuses == (1, 1, 1):
            overall_status: int | None = 1
        elif statuses == (0, 0, 0):
            overall_status = 0
        elif statuses == (1, 0, 1):
            overall_status = 2
        elif statuses == (1, 1, 0):
            overall_status = 3
        elif statuses == (0, 1, 1):
            overall_status = 4
        else:
            overall_status = None
        transformer_group: dict[str, Any] = dict(star_bus=star_number, star_encoded_bus=star["encoded_number"],
                                                id=legs[0]["id"], name=legs[0].get("name", None),
                                                status=overall_status, windings=windings,
                                                star_voltage_pu=star.get("voltage_pu", None),
                                                star_angle_deg=star.get("angle_deg", None))
        if all(winding["ownership"] is not None and winding["ownership"] == windings[0]["ownership"]
               for winding in windings):
            transformer_group["ownership"] = windings[0]["ownership"]
        else:
            pass
        if all(winding["candidate_impedance_correction_method"] is not None
               and winding["candidate_impedance_correction_method"] == windings[0]["candidate_impedance_correction_method"]
               for winding in windings):
            transformer_group["candidate_impedance_correction_method"] = windings[0]["candidate_impedance_correction_method"]
        else:
            pass
        # The star equivalent gives pairwise impedance on the system base by adding the two legs.
        transformer_group["derived_pairwise_impedances_pu"] = [
            dict(winding_1=first + 1, winding_2=second + 1,
                 r_pu=(windings[first]["star_leg_r_pu"] + windings[second]["star_leg_r_pu"]
                       if windings[first]["star_leg_r_pu"] is not None and windings[second]["star_leg_r_pu"] is not None
                       else None),
                 x_pu=(windings[first]["star_leg_x_pu"] + windings[second]["star_leg_x_pu"]
                       if windings[first]["star_leg_x_pu"] is not None and windings[second]["star_leg_x_pu"] is not None
                       else None))
            for first, second in ((0, 1), (1, 2), (2, 0))]
        group_indexes: set[int | None] = {leg.get("stored_three_winding_index", None) for leg in legs}
        group_vectors: set[str | None] = {leg.get("three_winding_vector_group", None) for leg in legs}
        if len(group_indexes) == 1 and None not in group_indexes and len(group_vectors) == 1:
            transformer_group["stored_three_winding_index"] = legs[0]["stored_three_winding_index"]
            transformer_group["vector_group"] = legs[0]["three_winding_vector_group"]
            stored_buses: tuple[int, ...] = legs[0]["stored_three_winding_bus_indices"]
            stored_numbers: list[int] = [buses[index - 1]["number"] for index in stored_buses]
            if stored_numbers == [winding["bus"] for winding in windings] + [star_number]:
                transformer_group["stored_status"] = legs[0]["stored_three_winding_status"]
                transformer_group["nonmetered_bus"] = legs[0]["three_winding_nonmetered_bus"]
                if "stored_three_winding_name" in legs[0] and "stored_three_winding_id" in legs[0]:
                    transformer_group["name"] = legs[0]["stored_three_winding_name"]
                    transformer_group["id"] = legs[0]["stored_three_winding_id"]
                else:
                    pass
            else:
                pass
        else:
            pass
        result.append(transformer_group)
    return result


def read_groups(data: bytes, area_count: int, owner_count: int, zone_count: int,
                earliest: int, bus_types: tuple[int, ...]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[int], int] | None:
    """Recover area, zone and owner identifiers from their index tables.

    :param data: Complete SAV bytes.
    :param area_count: Number of area records.
    :param owner_count: Number of owner records.
    :param zone_count: Number of zone records.
    :param earliest: Earliest possible table offset.
    :param bus_types: Stored bus-type codes in bus order.
    :return: Areas, zones and owner numbers, or None for an ambiguous table.
    """
    if min(area_count, owner_count, zone_count) < 1 or max(area_count, owner_count, zone_count) > 10000:
        return None
    else:
        candidates: list[int] = list()
        extended_candidates: list[int] = list()
    # The sorted-order permutations make the adjacent ID tables recognizable.
    size: int = 8 * (area_count + owner_count + zone_count) + 12 * area_count + 12 * (area_count + zone_count)
    for position in range(earliest, len(data) - size + 1, 4):
        if 0 < struct.unpack_from("<I", data, position)[0] <= area_count:
            area_order: tuple[int, ...] = struct.unpack_from(f"<{area_count}I", data, position)
            if sorted(area_order) == list(range(1, area_count + 1)):
                area_ids: tuple[int, ...] = struct.unpack_from(f"<{area_count}I", data, position + 4 * area_count)
                owner_start: int = position + 8 * area_count
                owner_order: tuple[int, ...] = struct.unpack_from(f"<{owner_count}I", data, owner_start)
                owner_ids: tuple[int, ...] = struct.unpack_from(f"<{owner_count}I", data,
                                                               owner_start + 4 * owner_count)
                zone_start: int = owner_start + 8 * owner_count
                zone_order: tuple[int, ...] = struct.unpack_from(f"<{zone_count}I", data, zone_start)
                zone_ids: tuple[int, ...] = struct.unpack_from(f"<{zone_count}I", data, zone_start + 4 * zone_count)
                names_start: int = zone_start + 8 * zone_count + 12 * area_count
                group_names: bytes = data[names_start:names_start + 12 * (area_count + zone_count)]
                if (len(set(area_ids)) == area_count and all(0 < value <= 99999 for value in area_ids)
                        and sorted(owner_order) == list(range(1, owner_count + 1))
                        and len(set(owner_ids)) == owner_count and all(0 < value <= 99999 for value in owner_ids)
                        and sorted(zone_order) == list(range(1, zone_count + 1))
                        and len(set(zone_ids)) == zone_count and all(0 < value <= 99999 for value in zone_ids)
                        and all(area_ids[area_order[index] - 1] < area_ids[area_order[index + 1] - 1]
                                for index in range(area_count - 1))
                        and all(owner_ids[owner_order[index] - 1] < owner_ids[owner_order[index + 1] - 1]
                                for index in range(owner_count - 1))
                        and all(zone_ids[zone_order[index] - 1] < zone_ids[zone_order[index + 1] - 1]
                                for index in range(zone_count - 1))
                        and all(32 <= value <= 126 or value >= 128 for value in group_names)):
                    if all(32 <= value <= 126 for value in group_names):
                        candidates.append(position)
                    else:
                        extended_candidates.append(position)
                else:
                    pass
            else:
                pass
        else:
            pass
    if not candidates:
        candidates = extended_candidates
    else:
        pass
    if len(candidates) > 1:
        # Resolve small-table ambiguities using owner names and area value representations.
        checked_candidates: list[int] = list()
        for candidate in candidates:
            values_start: int = candidate + 8 * (area_count + owner_count + zone_count)
            swings: tuple[int, ...] = struct.unpack_from(f"<{area_count}I", data, values_start)
            area_values: tuple[float, ...] = struct.unpack_from(f"<{2 * area_count}f", data,
                                                                values_start + 4 * area_count)
            all_names_start: int = values_start + 12 * area_count
            all_names_end: int = all_names_start + 12 * (area_count + zone_count + owner_count)
            names: bytes = data[all_names_start:all_names_end]
            if (all(value <= len(bus_types) and (value == 0 or bus_types[value - 1] in (2, 3)) for value in swings)
                    and all(math.isfinite(value) and (value == 0 or abs(value) >= 1.1754943508222875e-38)
                            for value in area_values)
                    # Reject float interpretations of character data in otherwise ambiguous tables.
                    and all(value == 0 or 1e-12 <= value <= 1e6 for value in area_values[area_count:])
                    and len(names) == all_names_end - all_names_start
                    and all(32 <= value <= 126 or value >= 128 for value in names)):
                checked_candidates.append(candidate)
            else:
                pass
        candidates = checked_candidates
    else:
        pass
    if len(candidates) != 1:
        return None
    else:
        position = candidates[0]
    area_ids = struct.unpack_from(f"<{area_count}I", data, position + 4 * area_count)
    owner_start = position + 8 * area_count
    owner_ids = struct.unpack_from(f"<{owner_count}I", data, owner_start + 4 * owner_count)
    zone_start = owner_start + 8 * owner_count
    zone_ids = struct.unpack_from(f"<{zone_count}I", data, zone_start + 4 * zone_count)
    area_values_start: int = zone_start + 8 * zone_count
    swing_indices: tuple[int, ...] = struct.unpack_from(f"<{area_count}I", data, area_values_start)
    desired_interchange: tuple[float, ...] = struct.unpack_from(f"<{area_count}f", data,
                                                               area_values_start + 4 * area_count)
    interchange_tolerance: tuple[float, ...] = struct.unpack_from(f"<{area_count}f", data,
                                                                 area_values_start + 8 * area_count)
    names_start = area_values_start + 12 * area_count
    areas: list[dict[str, Any]] = [dict(number=area_ids[index], name=data[names_start + 12 * index:
                                  names_start + 12 * (index + 1)].decode("latin-1").rstrip(" "))
                                  for index in range(area_count)]
    # Preserve each area independently, including the original bits of non-finite values.
    for index in range(area_count):
        areas[index]["stored_swing_bus_index"] = swing_indices[index]
        for field, value, offset in (
                ("desired_interchange_pu", desired_interchange[index], area_values_start + 4 * (area_count + index)),
                ("interchange_tolerance_pu", interchange_tolerance[index], area_values_start + 4 * (2 * area_count + index))):
            areas[index][field] = value if math.isfinite(value) else None
            if not math.isfinite(value):
                areas[index][f"stored_{field}_bits"] = struct.unpack_from("<I", data, offset)[0]
            else:
                pass
    zone_names_start: int = names_start + 12 * area_count
    zones: list[dict[str, Any]] = [dict(number=zone_ids[index], name=data[zone_names_start + 12 * index:
                                  zone_names_start + 12 * (index + 1)].decode("latin-1").rstrip(" "))
                                  for index in range(zone_count)]
    return areas, zones, list(owner_ids), position


def read_facts(data: bytes, buses: list[dict[str, Any]], count: int,
               earliest: int, base_mva: float, owner_numbers: list[int] | None,
               version: int) -> list[dict[str, Any]] | None:
    """Find and decode FACTS arrays when their structure is unambiguous.

    :param data: Complete SAV contents.
    :param buses: Bus records in SAV order.
    :param count: Candidate FACTS record count from the header.
    :param earliest: Earliest possible table position.
    :param base_mva: System base for stored per-unit powers.
    :param owner_numbers: Resolved owner identifiers, when available.
    :param version: Observed SAV layout marker.
    :return: Decoded records, or None when the layout is not recognized.
    """
    if count < 1 or count > len(data) // 128:
        return None
    else:
        candidates: list[int] = list()
    integer_columns: int = 6 if version == 30 else 5
    integer_offset: int = 80 + 4 * integer_columns
    # Require both name arrays and independent bus, index and voltage checks.
    for match in re.finditer(rb"[\x20-\x7e\x80-\xff]+", data):
        if match.end() - match.start() >= 24 * count:
            first: int = (max(match.start(), earliest + (integer_offset + 8) * count) + 3) & ~3
            for position in range(first, match.end() - 24 * count + 1, 4):
                integers: tuple[int, ...] = struct.unpack_from(f"<{integer_columns * count}I", data,
                                                               position - integer_offset * count)
                if (all(0 < value <= len(buses) for value in integers[:count])
                        and all(value <= len(buses) for value in integers[count:2 * count])
                        and all(0 < value <= (len(owner_numbers) if owner_numbers is not None else 10000)
                                for value in integers[2 * count:3 * count])
                        and all(value <= len(buses) for value in integers[3 * count:4 * count])
                        and sorted(integers[4 * count:5 * count]) == list(range(1, count + 1))):
                    values: tuple[float, ...] = struct.unpack_from(f"<{20 * count}f", data,
                                                                  position - 80 * count)
                    names: list[bytes] = [data[position + 12 * index:position + 12 * (index + 1)].strip()
                                          for index in range(count)]
                    if (all(names) and len(set(names)) == count and all(math.isfinite(value) for value in values)
                            and all(0.5 < value < 2.0 for value in values[11 * count:14 * count])
                            and all(0.0 <= value <= 100.0 for value in values[19 * count:20 * count])):
                        candidates.append(position)
                    else:
                        pass
                else:
                    pass
        else:
            pass
    ascii_candidates: list[int] = [position for position in candidates
                                   if all(32 <= value <= 126 for value in data[position:position + 24 * count])]
    if ascii_candidates:
        candidates = ascii_candidates
    else:
        pass
    if len(candidates) != 1:
        return None
    else:
        position = candidates[0]
    integers = struct.unpack_from(f"<{integer_columns * count}I", data, position - integer_offset * count)
    stored_flags: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, position - (integer_offset + 8) * count)
    values = struct.unpack_from(f"<{20 * count}f", data, position - 80 * count)
    records: list[dict[str, Any]] = list()
    for index in range(count):
        from_index: int = integers[index]
        to_index: int = integers[count + index]
        regulated_index: int = integers[3 * count + index]
        records.append(dict(name=data[position + 12 * index:position + 12 * (index + 1)].decode("latin-1").strip(" "),
                            from_bus=buses[from_index - 1]["number"],
                            from_encoded_bus=buses[from_index - 1]["encoded_number"],
                            to_bus=buses[to_index - 1]["number"] if to_index else None,
                            to_encoded_bus=buses[to_index - 1]["encoded_number"] if to_index else None,
                            stored_mode=stored_flags[index] & 63, stored_flags=stored_flags[index],
                            mode=stored_flags[index] & 63,
                            stored_owner_index=integers[2 * count + index],
                            owner=owner_numbers[integers[2 * count + index] - 1] if owner_numbers is not None else None,
                            regulating_bus=buses[regulated_index - 1]["number"] if regulated_index else None,
                            stored_record_index=integers[4 * count + index],
                            stored_integer=integers[5 * count + index] if integer_columns == 6 else None,
                            stored_regulating_node=integers[5 * count + index] if integer_columns == 6 else None,
                            master_name=data[position + 12 * count + 12 * index:
                                             position + 12 * count + 12 * (index + 1)].decode("latin-1").strip(" "),
                            bridge_p_mw=values[index] * base_mva,
                            shunt_q_mvar=values[count + index] * base_mva,
                            sending_p_mw=values[2 * count + index] * base_mva,
                            sending_q_mvar=values[3 * count + index] * base_mva,
                            terminal_p_mw=values[4 * count + index] * base_mva,
                            terminal_q_mvar=values[5 * count + index] * base_mva,
                            desired_p_pu=values[9 * count + index],
                            desired_q_pu=values[10 * count + index],
                            desired_p_mw=values[9 * count + index] * base_mva,
                            desired_q_mvar=values[10 * count + index] * base_mva,
                            voltage_setpoint_pu=values[11 * count + index],
                            voltage_max_pu=values[12 * count + index],
                            voltage_min_pu=values[13 * count + index],
                            transfer_limit_pu=values[14 * count + index],
                            shunt_limit_pu=values[15 * count + index],
                            transfer_limit_mw=values[14 * count + index] * base_mva,
                            shunt_limit_mva=values[15 * count + index] * base_mva,
                            max_series_voltage_pu=values[16 * count + index],
                            max_series_current_mva=values[17 * count + index] * base_mva,
                            series_reactance_pu=(-1.0 / values[18 * count + index]
                                                 if values[18 * count + index] else None),
                            participation_percent=values[19 * count + index],
                            stored_real_values=[values[column * count + index] for column in range(20)]))
    return records


def read_two_terminal_dc(data: bytes, buses: list[dict[str, Any]], count: int,
                         earliest: int, version: int) -> list[dict[str, Any]] | None:
    """Decode the observed column-oriented two-terminal DC line table.

    :param data: Complete SAV contents.
    :param buses: Bus records in SAV order.
    :param count: Candidate DC line count from the header.
    :param earliest: Earliest possible table position.
    :param version: Observed SAV layout marker.
    :return: Decoded DC lines, or None when the layout is ambiguous.
    """
    if count < 1 or count > len(data) // 236:
        return None
    else:
        candidates: list[int] = list()
    integer_columns: int = 16 if version == 30 else 14
    integer_offset: int = 160 + 4 * integer_columns
    # A complete index permutation and valid terminals distinguish this table.
    for match in re.finditer(rb"[\x20-\x7e\x80-\xff]+", data):
        if match.end() - match.start() >= 12 * count:
            first: int = (max(match.start(), earliest + integer_offset * count) + 3) & ~3
            for position in range(first, match.end() - 12 * count + 1, 4):
                integers: tuple[int, ...] = struct.unpack_from(f"<{integer_columns * count}I", data,
                                                               position - integer_offset * count)
                if (all(0 < value <= len(buses) for value in integers[:2 * count])
                        and all(value <= 2 for value in integers[2 * count:3 * count])
                        and sorted(integers[(integer_columns - 1) * count:integer_columns * count])
                        == list(range(1, count + 1))):
                    values: tuple[float, ...] = struct.unpack_from(f"<{39 * count}f", data,
                                                                  position - 160 * count)
                    names: list[bytes] = [data[position + 12 * index:position + 12 * (index + 1)].strip()
                                          for index in range(count)]
                    if (all(names) and len(set(names)) == count and all(math.isfinite(value) for value in values)
                            and all(0 <= value < 100000 for value in values[12 * count:13 * count])
                            and all(0.01 <= value <= 100000 for value in values[14 * count:15 * count])):
                        candidates.append(position)
                    else:
                        pass
                else:
                    pass
        else:
            pass
    if len(candidates) > 1:
        candidates = [position for position in candidates
                      if all(32 <= value <= 126 or value >= 128 for value in data[position - 4 * count:position])]
    else:
        pass
    ascii_candidates: list[int] = [position for position in candidates
                                   if all(32 <= value <= 126 for value in data[position:position + 12 * count])]
    if ascii_candidates:
        candidates = ascii_candidates
    else:
        pass
    if len(candidates) != 1:
        return None
    else:
        position = candidates[0]
    integers = struct.unpack_from(f"<{integer_columns * count}I", data, position - integer_offset * count)
    values = struct.unpack_from(f"<{39 * count}f", data, position - 160 * count)
    records: list[dict[str, Any]] = list()
    for index in range(count):
        rectifier: int = integers[index]
        inverter: int = integers[count + index]
        records.append(dict(name=data[position + 12 * index:position + 12 * (index + 1)].decode("latin-1").strip(" "),
                            rectifier_bus=buses[rectifier - 1]["number"],
                            rectifier_encoded_bus=buses[rectifier - 1]["encoded_number"],
                            inverter_bus=buses[inverter - 1]["number"],
                            inverter_encoded_bus=buses[inverter - 1]["encoded_number"],
                            stored_mode=integers[2 * count + index],
                            rectifier_bridges=integers[3 * count + index],
                            inverter_bridges=integers[4 * count + index],
                            rectifier_transformer_id=data[position - 4 * count + 2 * index:
                                                          position - 4 * count + 2 * index + 2].decode("ascii", errors="replace").strip(),
                            inverter_transformer_id=data[position - 2 * count + 2 * index:
                                                         position - 2 * count + 2 * index + 2].decode("ascii", errors="replace").strip(),
                            candidate_rectifier_active_power_pu=values[index],
                            candidate_rectifier_reactive_power_pu=values[count + index],
                            candidate_inverter_active_power_pu=values[2 * count + index],
                            candidate_inverter_reactive_power_pu=values[3 * count + index],
                            stored_rectifier_firing_angle=values[4 * count + index],
                            stored_inverter_extinction_angle=values[5 * count + index],
                            stored_rectifier_dc_voltage=values[8 * count + index],
                            stored_inverter_dc_voltage=values[9 * count + index],
                            stored_dc_current=values[10 * count + index],
                            candidate_rectifier_dc_voltage_kv=values[8 * count + index] / 1000,
                            candidate_inverter_dc_voltage_kv=values[9 * count + index] / 1000,
                            candidate_dc_current_a=values[10 * count + index],
                            setpoint=values[11 * count + index],
                            setpoint_unit=("MW" if integers[2 * count + index] == 1 else
                                           "A" if integers[2 * count + index] == 2 else None),
                            power_order_end=("rectifier" if integers[2 * count + index] == 1
                                             and values[11 * count + index] > 0 else
                                             "inverter" if integers[2 * count + index] == 1
                                             and values[11 * count + index] < 0 else None),
                            line_resistance_ohm=values[12 * count + index],
                            compensating_resistance_ohm=values[13 * count + index],
                            scheduled_voltage_kv=values[14 * count + index],
                            mode_voltage_kv=values[15 * count + index],
                            current_margin=values[16 * count + index],
                            rectifier_tap_pu=values[6 * count + index],
                            inverter_tap_pu=values[7 * count + index],
                            rectifier_min_angle_degrees=values[17 * count + index],
                            rectifier_max_angle_degrees=values[18 * count + index],
                            inverter_min_angle_degrees=values[19 * count + index],
                            inverter_max_angle_degrees=values[20 * count + index],
                            rectifier_commutating_reactance_ohm=values[21 * count + index],
                            inverter_commutating_reactance_ohm=values[22 * count + index],
                            rectifier_base_voltage_kv=values[23 * count + index],
                            inverter_base_voltage_kv=values[24 * count + index],
                            rectifier_transformer_ratio=values[25 * count + index],
                            inverter_transformer_ratio=values[26 * count + index],
                            rectifier_max_tap_pu=values[27 * count + index],
                            rectifier_min_tap_pu=values[28 * count + index],
                            rectifier_tap_step_pu=values[29 * count + index],
                            inverter_max_tap_pu=values[30 * count + index],
                            inverter_min_tap_pu=values[31 * count + index],
                            inverter_tap_step_pu=values[32 * count + index],
                            rectifier_commutating_resistance_ohm=values[33 * count + index],
                            inverter_commutating_resistance_ohm=values[34 * count + index],
                            minimum_compounded_voltage_kv=values[35 * count + index],
                            rectifier_capacitor_reactance_ohm=values[36 * count + index],
                            inverter_capacitor_reactance_ohm=values[37 * count + index],
                            stored_ccc_acceleration_factor=values[38 * count + index],
                            ccc_acceleration_factor=values[38 * count + index],
                            ccc_iteration_limit=integers[(integer_columns - 2) * count + index],
                            stored_integer_values=[integers[column * count + index] for column in range(integer_columns)],
                            stored_real_values=[values[column * count + index] for column in range(39)]))
        # The saved-case descriptors store bus references as internal indices.
        dc_record: dict[str, Any] = records[-1]
        transformer_column: int = 10 if version == 30 else 8
        raw_meter_code: int = integers[5 * count + index]
        signed_meter_code: int = raw_meter_code if raw_meter_code < 0x80000000 else raw_meter_code - 0x100000000
        dc_record["stored_metered_end_code"] = signed_meter_code
        dc_record["metered_end"] = "rectifier" if signed_meter_code > 0 else "inverter"
        for field, column in (("rectifier_commutating_bus", 6), ("inverter_commutating_bus", 7),
                              ("rectifier_transformer_from_bus", transformer_column),
                              ("rectifier_transformer_to_bus", transformer_column + 1),
                              ("inverter_transformer_from_bus", transformer_column + 2),
                              ("inverter_transformer_to_bus", transformer_column + 3)):
            bus_index: int = integers[column * count + index]
            dc_record["stored_" + field + "_index"] = bus_index
            dc_record[field] = buses[bus_index - 1]["number"] if 0 < bus_index <= len(buses) else None
        if version == 30:
            dc_record["rectifier_commutating_node"] = integers[8 * count + index]
            dc_record["inverter_commutating_node"] = integers[9 * count + index]
        else:
            pass
    return records


def read_vsc_dc(data: bytes, buses: list[dict[str, Any]], count: int,
                earliest: int, version: int) -> list[dict[str, Any]] | None:
    """Decode VSC line and converter arrays when their structure is recognized.

    :param data: Complete SAV contents.
    :param buses: Bus records in SAV order.
    :param count: Candidate VSC line count.
    :param earliest: Earliest possible table offset.
    :param version: Observed SAV layout marker.
    :return: VSC lines, or None when identification is ambiguous.
    """
    if count < 1 or count > len(data) // 204:
        return None
    else:
        candidates: list[int] = list()
    converter_columns: int = 10 if version == 30 else 8
    converter_value_offset: int = 12 + 4 * converter_columns
    # Match the line permutation, both converter buses and control arrays.
    for match in re.finditer(rb"[\x20-\x7e\x80-\xff]+", data):
        if match.end() - match.start() >= 12 * count:
            first: int = (max(match.start(), earliest + 48 * count) + 3) & ~3
            last: int = min(match.end() - 12 * count, len(data) - (converter_value_offset + 104) * count)
            for position in range(first, last + 1, 4):
                line_ints: tuple[int, ...] = struct.unpack_from(f"<{6 * count}I", data, position - 48 * count)
                if (sorted(line_ints[5 * count:6 * count]) == list(range(1, count + 1))
                        and all(value <= 2 for value in line_ints[:count])):
                    line_values: tuple[float, ...] = struct.unpack_from(f"<{6 * count}f", data,
                                                                       position - 24 * count)
                    converter_ints: tuple[int, ...] = struct.unpack_from(f"<{converter_columns * count}I", data,
                                                                         position + 12 * count)
                    converter_values: tuple[float, ...] = struct.unpack_from(f"<{26 * count}f", data,
                                                                            position + converter_value_offset * count)
                    names: list[bytes] = [data[position + 12 * index:position + 12 * (index + 1)].strip()
                                          for index in range(count)]
                    if (all(names) and len(set(names)) == count
                            and all(0 < value <= len(buses) for value in converter_ints[:2 * count])
                            and all(value <= 2 for value in converter_ints[2 * count:6 * count])
                            and all(math.isfinite(value) for value in line_values + converter_values)
                            and all(0 <= value <= 100000 for value in line_values[count:2 * count])
                            and all(0 <= value <= 100 for value in converter_values[24 * count:26 * count])):
                        candidates.append(position)
                    else:
                        pass
                else:
                    pass
        else:
            pass
    ascii_candidates: list[int] = [position for position in candidates
                                   if all(32 <= value <= 126 for value in data[position:position + 12 * count])]
    if ascii_candidates:
        candidates = ascii_candidates
    else:
        pass
    if len(candidates) != 1:
        return None
    else:
        position = candidates[0]
    line_ints = struct.unpack_from(f"<{6 * count}I", data, position - 48 * count)
    line_values = struct.unpack_from(f"<{6 * count}f", data, position - 24 * count)
    converter_ints = struct.unpack_from(f"<{converter_columns * count}I", data, position + 12 * count)
    converter_values = struct.unpack_from(f"<{26 * count}f", data, position + converter_value_offset * count)
    records: list[dict[str, Any]] = list()
    for index in range(count):
        converters: list[dict[str, Any]] = list()
        for terminal in range(2):
            slot: int = 2 * index + terminal
            bus_index: int = converter_ints[slot]
            regulating_index: int = converter_ints[6 * count + slot]
            converters.append(dict(bus=buses[bus_index - 1]["number"],
                                   encoded_bus=buses[bus_index - 1]["encoded_number"],
                                   stored_type=converter_ints[2 * count + slot],
                                   stored_mode=converter_ints[4 * count + slot],
                                   dc_setpoint_unit=("kV" if converter_ints[2 * count + slot] == 1 else
                                                     "MW" if converter_ints[2 * count + slot] == 2 else None),
                                   ac_setpoint_kind=("voltage_pu" if converter_ints[4 * count + slot] == 1 else
                                                     "power_factor" if converter_ints[4 * count + slot] == 2 else None),
                                   regulating_bus=(buses[regulating_index - 1]["number"]
                                                   if 0 < regulating_index <= len(buses) else None),
                                   stored_regulating_bus_index=regulating_index,
                                   stored_regulating_node=(converter_ints[8 * count + slot]
                                                           if converter_columns == 10 else None),
                                   active_power_pu=converter_values[slot],
                                   reactive_power_pu=converter_values[2 * count + slot],
                                   dc_setpoint=converter_values[4 * count + slot],
                                   ac_setpoint=converter_values[6 * count + slot],
                                   loss_constant_kw=converter_values[8 * count + slot],
                                   loss_linear=converter_values[10 * count + slot],
                                   min_loss_kw=converter_values[12 * count + slot],
                                   max_mva=converter_values[14 * count + slot],
                                   max_current_a=converter_values[16 * count + slot],
                                   power_factor=converter_values[18 * count + slot],
                                   max_q_pu=converter_values[20 * count + slot],
                                   min_q_pu=converter_values[22 * count + slot],
                                   participation_percent=converter_values[24 * count + slot],
                                   stored_real_values=[converter_values[2 * count * column + slot]
                                                       for column in range(13)]))
        records.append(dict(name=data[position + 12 * index:position + 12 * (index + 1)].decode("latin-1").strip(" "),
                            stored_mode=line_ints[index], line_resistance_ohm=line_values[count + index],
                            candidate_dc_current_a=line_values[index],
                            ownership=[dict(stored_owner_index=line_ints[column * count + index],
                                            fraction=line_values[(column + 1) * count + index])
                                       for column in range(1, 5) if line_ints[column * count + index]],
                            stored_integer_values=[line_ints[column * count + index] for column in range(6)],
                            stored_real_values=[line_values[column * count + index] for column in range(6)],
                            converters=converters))
    return records


def read_generic_network_elements(data: bytes, buses: list[dict[str, Any]], owner_numbers: list[int] | None,
                                  count: int, version: int, earliest: int) -> tuple[list[dict[str, Any]] | None,
                                                                                     list[list[float]] | None,
                                                                                     list[int] | None]:
    """Locate generic network elements and preserve their model parameters.

    :param data: Complete SAV contents.
    :param buses: Validated bus records in stored order.
    :param owner_numbers: Owner identifiers in stored order, if known.
    :param count: Candidate device count from the header.
    :param version: Observed SAV layout marker.
    :param earliest: Earliest possible table position.
    :return: Devices, stored complex components and ordering, or None when ambiguous.
    """
    terminal_count: int = 2 if version == 28 else 6
    matrix_count: int = terminal_count * terminal_count
    fixed_words: int = terminal_count + 4
    fixed_size: int = count * (4 * fixed_words + 28 + 8 * matrix_count)
    if count <= 0 or count > len(data) // max(fixed_size // max(count, 1), 1):
        return None, None, None
    else:
        candidates: list[tuple[list[dict[str, Any]], list[list[float]], list[int]]] = list()
    # Names and model names bound the fixed arrays and provide a selective anchor.
    for match in re.finditer(rb"[\x20-\x7e\x80-\xff]+", data):
        if match.end() - match.start() >= 28 * count:
            first: int = (max(match.start(), earliest + 4 * fixed_words * count) + 3) & ~3
            for name_start in range(first, match.end() - 28 * count + 1, 4):
                start: int = name_start - 4 * fixed_words * count
                end: int = start + fixed_size
                if end + 12 * count <= len(data):
                    words: tuple[int, ...] = struct.unpack_from(f"<{fixed_words * count}I", data, start)
                    terminals: tuple[int, ...] = words[:terminal_count * count]
                    statuses: tuple[int, ...] = words[terminal_count * count:(terminal_count + 1) * count]
                    owners: tuple[int, ...] = words[(terminal_count + 1) * count:(terminal_count + 2) * count]
                    meters: tuple[int, ...] = words[(terminal_count + 2) * count:(terminal_count + 3) * count]
                    order: tuple[int, ...] = words[(terminal_count + 3) * count:]
                    names: list[bytes] = [data[name_start + 12 * index:name_start + 12 * (index + 1)]
                                          for index in range(count)]
                    model_start: int = name_start + 12 * count
                    models: list[bytes] = [data[model_start + 16 * index:model_start + 16 * (index + 1)]
                                           for index in range(count)]
                    if (all(value <= len(buses) for value in terminals + meters)
                            and all(value in (0, 1) for value in statuses)
                            and all(value <= (len(owner_numbers) if owner_numbers is not None else 10000)
                                    for value in owners)
                            and sorted(order) == list(range(1, count + 1))
                            and all(name.strip() for name in names) and all(model.strip() for model in models)
                            and len(set(names)) == count
                            and all(any(terminals[column * count + index] for column in range(terminal_count))
                                    for index in range(count))
                            and all(not meters[index] or meters[index] in
                                    (terminals[column * count + index] for column in range(terminal_count))
                                    for index in range(count))):
                        matrix_words: tuple[float, ...] = struct.unpack_from(f"<{2 * matrix_count * count}f", data,
                                                                            model_start + 16 * count)
                        if all(math.isfinite(value) for value in matrix_words):
                            devices: list[dict[str, Any]] = list()
                            cursor: int = end
                            valid: bool = True
                            for index in range(count):
                                if cursor + 12 <= len(data) and valid:
                                    real_count, integer_count, character_count = struct.unpack_from("<3I", data, cursor)
                                    cursor += 12
                                    payload_end: int = cursor + 4 * (real_count + integer_count) + 12 * character_count
                                    if payload_end <= len(data):
                                        real_values: tuple[float, ...] = struct.unpack_from(f"<{real_count}f", data, cursor)
                                        integers: tuple[int, ...] = struct.unpack_from(f"<{integer_count}i", data,
                                                                                        cursor + 4 * real_count)
                                        chars_start: int = cursor + 4 * (real_count + integer_count)
                                        characters: list[bytes] = [data[chars_start + 12 * item:chars_start + 12 * (item + 1)]
                                                                   for item in range(character_count)]
                                        if (all(math.isfinite(value) for value in real_values)
                                                and all(all(32 <= value <= 126 or value >= 128 for value in item)
                                                        for item in characters)):
                                            device_terminals: list[int] = [terminals[column * count + index]
                                                                          for column in range(terminal_count)]
                                            devices.append(dict(record_index=index + 1,
                                                name=names[index].decode("latin-1").rstrip(" "),
                                                model=models[index].decode("latin-1").rstrip(" "),
                                                status=statuses[index], stored_owner_index=owners[index],
                                                owner=owner_numbers[owners[index] - 1]
                                                if owner_numbers is not None and owners[index] else None,
                                                stored_terminal_indices=device_terminals,
                                                terminals=[buses[value - 1]["number"] if value else None
                                                           for value in device_terminals],
                                                encoded_terminals=[buses[value - 1]["encoded_number"] if value else None
                                                                   for value in device_terminals],
                                                stored_nonmetered_bus_index=meters[index],
                                                nonmetered_bus=buses[meters[index] - 1]["number"] if meters[index] else None,
                                                real_parameters=list(real_values), stored_integer_parameters=list(integers),
                                                integer_parameter_bus_numbers=[buses[value - 1]["number"]
                                                                               if 0 < value <= len(buses) else None
                                                                               for value in integers],
                                                integer_parameter_encoded_bus_numbers=[buses[value - 1]["encoded_number"]
                                                                                       if 0 < value <= len(buses) else None
                                                                                       for value in integers],
                                                character_parameters=[item.decode("latin-1").rstrip(" ") for item in characters]))
                                            cursor = payload_end
                                        else:
                                            valid = False
                                    else:
                                        valid = False
                                else:
                                    valid = False
                            if valid and len(devices) == count:
                                matrix: list[list[float]] = [list(matrix_words[index:index + 2])
                                                             for index in range(0, len(matrix_words), 2)]
                                candidates.append((devices, matrix, list(order)))
                            else:
                                pass
                        else:
                            pass
                    else:
                        pass
                else:
                    pass
        else:
            pass
    return candidates[0] if len(candidates) == 1 else (None, None, None)


def read_multi_terminal_dc(data: bytes, buses: list[dict[str, Any]], count: int,
                           earliest: int, base_mva: float, converter_capacity: int,
                           dc_bus_capacity: int, line_capacity: int) -> list[dict[str, Any]] | None:
    """Decode identifiable multi-terminal DC networks.

    :param data: Complete SAV contents.
    :param buses: Bus records in SAV order.
    :param count: Candidate multi-terminal network count.
    :param earliest: Earliest possible table offset.
    :param base_mva: System power base in MVA.
    :param converter_capacity: Stored allocation limit for converters per network.
    :param dc_bus_capacity: Stored allocation limit for DC buses per network.
    :param line_capacity: Stored allocation limit for DC lines per network.
    :return: Partial networks, or None when the layout is unrecognized.
    """
    if (count <= 0 or min(converter_capacity, dc_bus_capacity, line_capacity) <= 0
            or count * (44 + 88 * converter_capacity + 32 * dc_bus_capacity + 21 * line_capacity) > len(data)):
        return None
    elif count > 1:
        # PSSMDC reads each column for every network before advancing to the next column.
        network_candidates: list[list[dict[str, Any]]] = list()
        names_size: int = 12 * count
        for match in re.finditer(rb"[\x20-\x7e\x80-\xff]+", data):
            if match.end() - match.start() >= names_size:
                first: int = (max(match.start(), earliest + 32 * count) + 3) & ~3
                for names_start in range(first, match.end() - names_size + 1, 4):
                    header_start: int = names_start - 32 * count
                    words: tuple[int, ...] = struct.unpack_from(f"<{7 * count}I", data, header_start)
                    voltages: tuple[float, ...] = struct.unpack_from(f"<{count}f", data,
                                                                     header_start + 28 * count)
                    names: list[bytes] = [data[names_start + 12 * index:names_start + 12 * (index + 1)]
                                          for index in range(count)]
                    headers: list[list[int]] = [[words[column * count + index] for column in range(7)]
                                                for index in range(count)]
                    block_start: int = names_start + names_size
                    block_size: int = count * (88 * converter_capacity + 32 * dc_bus_capacity + 21 * line_capacity)
                    if (block_start + block_size <= len(data) and all(name.strip() for name in names)
                            and len(set(names)) == count
                            and all(1 <= row[0] <= converter_capacity and 1 <= row[1] <= dc_bus_capacity
                                    and 1 <= row[2] <= line_capacity and 1 <= row[3] <= row[0]
                                    and row[5] <= 4 for row in headers)
                            and all(math.isfinite(value) and 0.01 <= value <= 100000 for value in voltages)):
                        networks: list[dict[str, Any]] = list()
                        for index in range(count):
                            row: list[int] = headers[index]
                            # The single-network decoder expects a one-network ordering word.
                            normalized: bytearray = bytearray(struct.pack("<7If", *row[:6], 1, voltages[index]))
                            normalized.extend(names[index])
                            cursor: int = block_start
                            for columns, capacity in ((17, converter_capacity), (5, converter_capacity),
                                                      (2, dc_bus_capacity), (3, dc_bus_capacity)):
                                width: int = 4 * capacity
                                for column in range(columns):
                                    offset: int = cursor + (column * count + index) * width
                                    normalized.extend(data[offset:offset + width])
                                cursor += columns * count * width
                            offset = cursor + index * 12 * dc_bus_capacity
                            normalized.extend(data[offset:offset + 12 * dc_bus_capacity])
                            cursor += count * 12 * dc_bus_capacity
                            for column in range(5):
                                offset = cursor + (column * count + index) * 4 * line_capacity
                                normalized.extend(data[offset:offset + 4 * line_capacity])
                            cursor += 20 * count * line_capacity
                            offset = cursor + index * line_capacity
                            normalized.extend(data[offset:offset + line_capacity])
                            normalized.extend(b" " * ((-line_capacity) & 3))
                            decoded: list[dict[str, Any]] | None = read_multi_terminal_dc(
                                bytes(normalized), buses, 1, 0, base_mva, converter_capacity,
                                dc_bus_capacity, line_capacity)
                            if decoded is not None and len(decoded) == 1:
                                decoded[0]["stored_header"] = row
                                networks.append(decoded[0])
                            else:
                                pass
                        if len(networks) == count:
                            network_candidates.append(networks)
                        else:
                            pass
                    else:
                        pass
            else:
                pass
        return network_candidates[0] if len(network_candidates) == 1 else None
    else:
        candidates: list[tuple[int, int, int]] = list()
    # The network header precedes its name and sparse-capacity converter arrays.
    for match in re.finditer(rb"[\x20-\x7e\x80-\xff]+", data):
        if match.end() - match.start() >= 12:
            first: int = (max(match.start(), earliest + 32) + 3) & ~3
            for position in range(first, match.end() - 11, 4):
                header: tuple[int, ...] = struct.unpack_from("<7I", data, position - 32)
                voltage: float = struct.unpack_from("<f", data, position - 4)[0]
                converter_count: int = header[0]
                if (1 <= converter_count <= 1000 and 1 <= header[1] <= 10000
                        and 1 <= header[2] <= 10000 and 1 <= header[3] <= converter_count
                        and header[5] <= 4 and header[6] == 1 and 0.01 <= voltage <= 100000
                        and data[position:position + 12].strip()):
                    # The file stores spare converter slots; infer their capacity from arrays.
                    max_capacity: int = (len(data) - position - 12) // 88
                    for capacity in (converter_capacity,) if converter_count <= converter_capacity <= max_capacity else ():
                        start: int = position + 12
                        values: tuple[float, ...] = struct.unpack_from(f"<{17 * capacity}f", data, start)
                        ints: tuple[int, ...] = struct.unpack_from(f"<{5 * capacity}I", data,
                                                                  start + 68 * capacity)
                        if (all(0 < value <= len(buses) for value in ints[:converter_count])
                                and all(1 <= value <= 20 for value in ints[4 * capacity:4 * capacity + converter_count])
                                and all(math.isfinite(values[column * capacity + index])
                                        for column in range(17) for index in range(converter_count))
                                and all(0.1 < value < 2 for value in values[3 * capacity:3 * capacity + converter_count])
                                and all(0 < value <= 90 for value in values[7 * capacity:7 * capacity + converter_count])):
                            candidates.append((position, capacity, converter_count))
                        else:
                            pass
                else:
                    pass
        else:
            pass
    ascii_candidates: list[tuple[int, int, int]] = [candidate for candidate in candidates
                                                    if all(32 <= value <= 126
                                                           for value in data[candidate[0]:candidate[0] + 12])]
    if ascii_candidates:
        candidates = ascii_candidates
    else:
        pass
    if len(candidates) != 1:
        return None
    else:
        position, capacity, converter_count = candidates[0]
    header = struct.unpack_from("<7I", data, position - 32)
    values = struct.unpack_from(f"<{17 * capacity}f", data, position + 12)
    ints = struct.unpack_from(f"<{5 * capacity}I", data, position + 12 + 68 * capacity)
    # Preserve allocated converter slots, including spare slots that are not devices.
    converter_slots: list[dict[str, Any]] = list()
    for index in range(capacity):
        stored_reals: list[float | None] = list()
        nonfinite_bits: list[int | None] = list()
        for column in range(17):
            slot_index: int = column * capacity + index
            value: float = values[slot_index]
            stored_reals.append(value if math.isfinite(value) else None)
            nonfinite_bits.append(struct.unpack_from("<I", data, position + 12 + 4 * slot_index)[0]
                                  if not math.isfinite(value) else None)
        converter_slots.append(dict(stored_real_values=stored_reals,
                                    stored_real_nonfinite_bits=nonfinite_bits,
                                    stored_integer_values=[ints[column * capacity + index] for column in range(5)]))
    converters: list[dict[str, Any]] = list()
    for index in range(converter_count):
        bus_index: int = ints[index]
        converters.append(dict(bus=buses[bus_index - 1]["number"], encoded_bus=buses[bus_index - 1]["encoded_number"],
                               stored_control_code=ints[3 * capacity + index], bridges=ints[4 * capacity + index],
                               active_power_pu=values[index], reactive_power_pu=values[capacity + index],
                               active_power_mw=values[index] * base_mva,
                               reactive_power_mvar=values[capacity + index] * base_mva,
                               candidate_dc_current_a=values[4 * capacity + index],
                               tap_pu=values[3 * capacity + index], setpoint=values[5 * capacity + index],
                               setpoint_unit=("kV" if index + 1 in (header[3], header[4]) else
                                              "MW" if header[5] == 1 else "A" if header[5] == 2 else None),
                               min_angle_degrees=values[6 * capacity + index],
                               max_angle_degrees=values[7 * capacity + index],
                               max_tap_pu=values[8 * capacity + index], min_tap_pu=values[9 * capacity + index],
                               tap_step_pu=values[10 * capacity + index],
                               transformer_ratio=values[11 * capacity + index],
                               commutating_resistance_ohm=values[12 * capacity + index],
                               commutating_reactance_ohm=values[13 * capacity + index],
                               base_voltage_kv=values[14 * capacity + index],
                               margin=values[15 * capacity + index], participation_factor=values[16 * capacity + index],
                               stored_integer_values=[ints[column * capacity + index] for column in range(5)],
                               stored_real_values=[values[column * capacity + index] for column in range(17)]))
    # DC-bus arrays have a separate allocated capacity and fixed-width names.
    dc_bus_count: int = header[1]
    dc_start: int = position + 12 + 88 * capacity
    dc_candidates: list[int] = list()
    max_dc_capacity: int = (len(data) - dc_start) // 32
    for dc_capacity in (dc_bus_capacity,) if dc_bus_count <= dc_bus_capacity <= max_dc_capacity else ():
        dc_values: tuple[float, ...] = struct.unpack_from(f"<{2 * dc_capacity}f", data, dc_start)
        dc_ints: tuple[int, ...] = struct.unpack_from(f"<{3 * dc_capacity}I", data,
                                                      dc_start + 8 * dc_capacity)
        names_start: int = dc_start + 20 * dc_capacity
        names: list[bytes] = [data[names_start + 12 * index:names_start + 12 * (index + 1)]
                              for index in range(dc_bus_count)]
        if (all(math.isfinite(value) and 0 <= value < 1e8 for value in dc_values[:dc_bus_count])
                and all(math.isfinite(value) for value in dc_values[dc_capacity:dc_capacity + dc_bus_count])
                and all(0 < value <= 10000 for value in dc_ints[:dc_bus_count])
                and all(0 < value <= 10000 for value in dc_ints[dc_capacity:dc_capacity + dc_bus_count])
                and all(0 < value <= 10000 for value in dc_ints[2 * dc_capacity:2 * dc_capacity + dc_bus_count])
                and all(name.strip() and all(32 <= value <= 126 or value >= 128 for value in name) for name in names)):
            dc_candidates.append(dc_capacity)
        else:
            pass
    dc_buses: list[dict[str, Any]] | None = None
    dc_lines: list[dict[str, Any]] | None = None
    stored_dc_bus_slots: list[dict[str, Any]] | None = None
    stored_dc_line_slots: list[dict[str, Any]] | None = None
    if len(dc_candidates) == 1:
        dc_capacity = dc_candidates[0]
        dc_values = struct.unpack_from(f"<{2 * dc_capacity}f", data, dc_start)
        dc_ints = struct.unpack_from(f"<{3 * dc_capacity}I", data, dc_start + 8 * dc_capacity)
        names_start = dc_start + 20 * dc_capacity
        # Preserve allocated bus slots separately from the active DC buses.
        stored_dc_bus_slots = list()
        for index in range(dc_capacity):
            stored_reals = list()
            nonfinite_bits = list()
            for column in range(2):
                slot_index = column * dc_capacity + index
                value = dc_values[slot_index]
                stored_reals.append(value if math.isfinite(value) else None)
                nonfinite_bits.append(struct.unpack_from("<I", data, dc_start + 4 * slot_index)[0]
                                      if not math.isfinite(value) else None)
            stored_dc_bus_slots.append(dict(
                stored_real_values=stored_reals, stored_real_nonfinite_bits=nonfinite_bits,
                stored_integer_values=[dc_ints[column * dc_capacity + index] for column in range(3)],
                stored_name=data[names_start + 12 * index:names_start + 12 * (index + 1)].decode("latin-1")))
        dc_buses = list()
        for index in range(dc_bus_count):
            dc_buses.append(dict(record_index=index + 1,
                                 name=data[names_start + 12 * index:names_start + 12 * (index + 1)].decode("latin-1").strip(" "),
                                 stored_voltage=dc_values[index], grounding_resistance=dc_values[dc_capacity + index],
                                 candidate_voltage_kv=dc_values[index] / 1000,
                                 stored_area_index=dc_ints[index], stored_zone_index=dc_ints[dc_capacity + index],
                                 stored_owner_index=dc_ints[2 * dc_capacity + index]))
        for index in range(converter_count):
            dc_index: int = ints[capacity + index]
            converters[index]["stored_dc_bus_index"] = dc_index
            if 0 < dc_index <= dc_bus_count:
                converters[index]["dc_bus_name"] = dc_buses[dc_index - 1]["name"]
                if "converter_bus" not in dc_buses[dc_index - 1]:
                    dc_buses[dc_index - 1]["converter_bus"] = converters[index]["bus"]
                else:
                    dc_buses[dc_index - 1]["converter_bus"] = None
            else:
                converters[index]["dc_bus_name"] = None
        # This layout places line resistances before indexed line endpoints.
        line_count: int = header[2]
        resistance_start: int = names_start + 12 * dc_capacity
        line_start: int = resistance_start + 8 * line_capacity
        if line_start + 13 * line_capacity <= len(data):
            # Keep every allocated line slot without assuming it represents an active line.
            all_line_values: tuple[float, ...] = struct.unpack_from(f"<{2 * line_capacity}f", data, resistance_start)
            all_line_indices: tuple[int, ...] = struct.unpack_from(f"<{3 * line_capacity}I", data, line_start)
            stored_dc_line_slots = list()
            for index in range(line_capacity):
                stored_reals = list()
                nonfinite_bits = list()
                for column in range(2):
                    slot_index = column * line_capacity + index
                    value = all_line_values[slot_index]
                    stored_reals.append(value if math.isfinite(value) else None)
                    nonfinite_bits.append(struct.unpack_from("<I", data, resistance_start + 4 * slot_index)[0]
                                          if not math.isfinite(value) else None)
                stored_dc_line_slots.append(dict(
                    stored_real_values=stored_reals, stored_real_nonfinite_bits=nonfinite_bits,
                    stored_integer_values=[all_line_indices[column * line_capacity + index] for column in range(3)],
                    stored_circuit_id_byte=data[line_start + 12 * line_capacity + index]))
        else:
            pass
        if (line_count <= line_capacity <= len(data) // 20
                and line_start + 12 * line_capacity + line_count <= len(data)):
            resistance: tuple[float, ...] = struct.unpack_from(f"<{line_count}f", data, resistance_start)
            inductance: tuple[float, ...] = struct.unpack_from(f"<{line_count}f", data,
                                                               resistance_start + 4 * line_capacity)
            endpoints: tuple[int, ...] = struct.unpack_from(f"<{3 * line_capacity}I", data, line_start)
            circuit_ids: bytes = data[line_start + 12 * line_capacity:line_start + 12 * line_capacity + line_count]
            if (all(math.isfinite(value) and value >= 0 for value in resistance)
                    and all(math.isfinite(value) for value in inductance)
                    and all(0 < value <= dc_bus_count for value in endpoints[:line_count])
                    and all(0 < value <= dc_bus_count for value in endpoints[line_capacity:line_capacity + line_count])
                    and all(endpoints[2 * line_capacity + index] in (endpoints[index], endpoints[line_capacity + index])
                            for index in range(line_count))
                    and all(32 <= value <= 126 for value in circuit_ids)):
                dc_lines = list()
                for index in range(line_count):
                    from_index: int = endpoints[index]
                    to_index: int = endpoints[line_capacity + index]
                    metered_index: int = endpoints[2 * line_capacity + index]
                    dc_lines.append(dict(record_index=index + 1,
                                         from_dc_bus_index=from_index, to_dc_bus_index=to_index,
                                         from_dc_bus_name=dc_buses[from_index - 1]["name"],
                                         to_dc_bus_name=dc_buses[to_index - 1]["name"],
                                         circuit_id=chr(circuit_ids[index]).strip(),
                                         metered_dc_bus_index=metered_index,
                                         metered_dc_bus_name=dc_buses[metered_index - 1]["name"],
                                         resistance_ohm=resistance[index], inductance_mh=inductance[index]))
            else:
                pass
        else:
            pass
    else:
        pass
    return [dict(name=data[position:position + 12].decode("latin-1").strip(" "),
                 converter_count=converter_count, dc_bus_count=header[1], dc_line_count=header[2],
                 control_mode=header[5],
                 positive_voltage_control_bus=(converters[header[3] - 1]["bus"]
                                               if 0 < header[3] <= converter_count else None),
                 negative_voltage_control_bus=(converters[header[4] - 1]["bus"]
                                               if 0 < header[4] <= converter_count else None),
                 stored_header=list(header), mode_voltage_kv=struct.unpack_from("<f", data, position - 4)[0],
                 converters=converters, stored_converter_slots=converter_slots, dc_buses=dc_buses, dc_lines=dc_lines,
                 stored_dc_bus_slots=stored_dc_bus_slots, stored_dc_line_slots=stored_dc_line_slots)]


def read_fixed_shunts(data: bytes, buses: list[dict[str, Any]], shunt_count: int,
                      name_offset: int, base_mva: float) -> list[dict[str, Any]] | None:
    """Decode the fixed-shunt table immediately preceding the bus-name table.

    :param data: Complete SAV bytes.
    :param buses: Bus records in SAV order.
    :param shunt_count: Number of fixed shunt records.
    :param name_offset: Offset of the first bus name.
    :param base_mva: System power base in MVA.
    :return: Fixed shunts, or None if their structure is not recognized.
    """
    count: int = len(buses)
    if shunt_count == 0:
        return list()
    elif shunt_count > len(data) // 18:
        return None
    else:
        table_size: int = (4 * count + 18 * shunt_count + 3) & ~3
        start: int = name_offset - table_size
    if start < 0:
        return None
    else:
        heads: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, start)
        next_start: int = start + 4 * count
        nexts: tuple[int, ...] = struct.unpack_from(f"<{shunt_count}I", data, next_start)
        statuses: tuple[int, ...] = struct.unpack_from(f"<{shunt_count}I", data, next_start + 4 * shunt_count)
        values: tuple[float, ...] = struct.unpack_from(f"<{2 * shunt_count}f", data, next_start + 8 * shunt_count)
        ids_start: int = next_start + 16 * shunt_count
        ids: bytes = data[ids_start:ids_start + 2 * shunt_count]
    if (any(value > shunt_count for value in heads + nexts) or any(value not in (0, 1) for value in statuses)
            or any(not math.isfinite(value) for value in values) or any(value < 32 or value == 127 for value in ids)):
        return None
    else:
        result: list[dict[str, Any]] = list()
        seen: set[int] = set()
        valid: bool = True
    # Resolve the complete linked lists and reject cycles or missing records.
    for bus_index in range(count):
        pointer: int = heads[bus_index]
        while pointer and valid:
            if pointer in seen:
                valid = False
            else:
                seen.add(pointer)
                index: int = pointer - 1
                conductance: float = values[2 * index]
                susceptance: float = values[2 * index + 1]
                result.append(dict(bus_number=buses[bus_index]["number"], record_index=pointer,
                                   encoded_bus_number=buses[bus_index]["encoded_number"],
                                   id=ids[2 * index:2 * index + 2].decode("latin-1").strip(" "),
                                   status=statuses[index], g_pu=conductance, b_pu=susceptance,
                                   g_mw=conductance * base_mva, b_mvar=susceptance * base_mva))
                pointer = nexts[index]
    if not valid or len(seen) != shunt_count:
        return None
    else:
        return result


def valid_shunt_bounds(flags: int, lower: float, upper: float) -> bool:
    """Check switched-shunt bounds using the meaning of the control mode.

    :param flags: Packed switched-shunt flags.
    :param lower: Stored lower bound.
    :param upper: Stored upper bound.
    :return: Whether the values are plausible for table detection.
    """
    mode: int = flags & 15
    if mode == 0:
        # Locked devices do not use either stored control bound.
        return math.isfinite(lower) and math.isfinite(upper) and abs(lower) <= 1e6 and abs(upper) <= 1e6
    elif mode in (3, 4, 5, 6):
        return math.isfinite(lower) and math.isfinite(upper) and -1e6 <= lower <= upper <= 1e6
    else:
        return math.isfinite(lower) and math.isfinite(upper) and 0 <= lower <= upper <= 2


def read_switched_shunts(data: bytes, buses: list[dict[str, Any]], shunt_count: int,
                         version: int, earliest: int, area_start: int | None,
                         base_mva: float) -> list[dict[str, Any]] | None:
    """Recover switched shunts where their bus chains and arrays are identifiable.

    :param data: Complete SAV bytes.
    :param buses: Bus records in SAV order.
    :param shunt_count: Declared number of switched shunts.
    :param version: Observed SAV layout marker.
    :param earliest: Earliest possible table offset.
    :param area_start: Validated start of the following area table, if known.
    :param base_mva: System power base in MVA.
    :return: Switched shunt records, or None for an unsupported layout.
    """
    if shunt_count == 0:
        return list()
    elif shunt_count > len(data) // 100:
        return None
    else:
        count: int = len(buses)
        candidates: list[int] = list()
    expected_index_sum: int = shunt_count * (shunt_count + 1) // 2
    # Validate complete bus chains and the plausible voltage control bounds.
    for position in range(earliest, len(data) - 4 * (count + 20 * shunt_count), 4):
        sample_next_start: int = position + 4 * count
        sample_id_start: int = sample_next_start + 4 * shunt_count
        sample_flags_start: int = ((sample_id_start + 2 * shunt_count + 3) & ~3) if version == 30 else sample_id_start
        # A following area table anchors older shunt arrays, with optional sequence values.
        anchored: bool = version in (28, 29) and area_start in (sample_flags_start + 92 * shunt_count,
                                                                 sample_flags_start + 128 * shunt_count)
        sample_flag: int = struct.unpack_from("<I", data, sample_flags_start)[0]
        sample_high: float = struct.unpack_from("<f", data, sample_flags_start + 8 * shunt_count)[0]
        sample_low: float = struct.unpack_from("<f", data, sample_flags_start + 12 * shunt_count)[0]
        if (struct.unpack_from("<I", data, position)[0] <= shunt_count and sample_flag < 0x1000000
                and (sample_flag > 0 or version == 30 or anchored)
                and valid_shunt_bounds(sample_flag, sample_low, sample_high)):
            sample_count: int = min(shunt_count, 8)
            sample_flags: tuple[int, ...] = struct.unpack_from(f"<{sample_count}I", data, sample_flags_start)
            sample_highs: tuple[float, ...] = struct.unpack_from(f"<{sample_count}f", data,
                                                                 sample_flags_start + 8 * shunt_count)
            sample_lows: tuple[float, ...] = struct.unpack_from(f"<{sample_count}f", data,
                                                                sample_flags_start + 12 * shunt_count)
            head_samples: tuple[int, ...] = tuple(struct.unpack_from("<I", data, position + 4 * index)[0]
                                                 for index in (count // 4, count // 2, 3 * count // 4, count - 1))
            if (all(value < 0x1000000 and (value > 0 or version == 30 or anchored) for value in sample_flags)
                    and all(value <= shunt_count for value in head_samples)
                    and all(valid_shunt_bounds(flag, lower, upper)
                            for flag, upper, lower in zip(sample_flags, sample_highs, sample_lows))):
                heads: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, position)
            else:
                heads = tuple()
            if heads and all(value <= shunt_count for value in heads[:64]) and max(heads) <= shunt_count:
                next_start: int = position + 4 * count
                nexts: tuple[int, ...] = struct.unpack_from(f"<{shunt_count}I", data, next_start)
                id_start: int = next_start + 4 * shunt_count
                flags_start: int = ((id_start + 2 * shunt_count + 3) & ~3) if version == 30 else id_start
                # Complete chains use every index once across heads and next links.
                if (flags_start + 16 * shunt_count <= len(data)
                        and all(value <= shunt_count for value in nexts[:64]) and max(nexts) <= shunt_count
                        and sum(heads) + sum(nexts) == expected_index_sum):
                    flags: tuple[int, ...] = struct.unpack_from(f"<{shunt_count}I", data, flags_start)
                    high: tuple[float, ...] = struct.unpack_from(f"<{shunt_count}f", data,
                                                                flags_start + 8 * shunt_count)
                    low: tuple[float, ...] = struct.unpack_from(f"<{shunt_count}f", data,
                                                               flags_start + 12 * shunt_count)
                    ids: bytes = data[id_start:id_start + 2 * shunt_count] if version == 30 else b""
                    if (all(value < 0x1000000 and (value > 0 or version == 30 or anchored) for value in flags)
                            and all(valid_shunt_bounds(flag, lower, upper)
                                    for flag, upper, lower in zip(flags, high, low))
                            and all(32 <= value <= 126 or value >= 128 for value in ids)):
                        seen: set[int] = set()
                        valid: bool = True
                        for head in heads:
                            pointer: int = head
                            while pointer and valid:
                                if pointer in seen:
                                    valid = False
                                else:
                                    seen.add(pointer)
                                    pointer = nexts[pointer - 1]
                        if valid and len(seen) == shunt_count:
                            candidates.append(position)
                        else:
                            pass
                    else:
                        pass
                else:
                    pass
            else:
                pass
        else:
            pass
    direct_layout: bool = False
    if not candidates and version in (28, 29):
        # Older cases may have one shunt per bus and no next-index array.
        for position in range(earliest, len(data) - 4 * (count + 20 * shunt_count), 4):
            direct_flags_start: int = position + 4 * count
            direct_anchored: bool = area_start in (direct_flags_start + 92 * shunt_count,
                                                   direct_flags_start + 128 * shunt_count)
            first_flag: int = struct.unpack_from("<I", data, direct_flags_start)[0]
            first_high: float = struct.unpack_from("<f", data, direct_flags_start + 8 * shunt_count)[0]
            first_low: float = struct.unpack_from("<f", data, direct_flags_start + 12 * shunt_count)[0]
            if (first_flag < 0x1000000 and (first_flag > 0 or direct_anchored)
                    and valid_shunt_bounds(first_flag, first_low, first_high)
                    and struct.unpack_from("<I", data, position)[0] <= shunt_count):
                sample_count = min(shunt_count, 8)
                direct_sample_flags: tuple[int, ...] = struct.unpack_from(f"<{sample_count}I", data,
                                                                         direct_flags_start)
                direct_sample_high: tuple[float, ...] = struct.unpack_from(f"<{sample_count}f", data,
                                                                           direct_flags_start + 8 * shunt_count)
                direct_sample_low: tuple[float, ...] = struct.unpack_from(f"<{sample_count}f", data,
                                                                          direct_flags_start + 12 * shunt_count)
                direct_head_samples: tuple[int, ...] = tuple(struct.unpack_from("<I", data, position + 4 * index)[0]
                                                             for index in (count // 4, count // 2,
                                                                           3 * count // 4, count - 1))
                if (all(value < 0x1000000 and (value > 0 or direct_anchored) for value in direct_sample_flags)
                        and all(value <= shunt_count for value in direct_head_samples)
                        and all(valid_shunt_bounds(flag, lower, upper)
                                for flag, upper, lower in zip(direct_sample_flags, direct_sample_high, direct_sample_low))):
                    direct_heads: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, position)
                else:
                    direct_heads = tuple()
                if (direct_heads and sum(direct_heads) == expected_index_sum
                        and sorted(value for value in direct_heads if value) == list(range(1, shunt_count + 1))):
                    direct_flags: tuple[int, ...] = struct.unpack_from(f"<{shunt_count}I", data, direct_flags_start)
                    direct_high: tuple[float, ...] = struct.unpack_from(f"<{shunt_count}f", data,
                                                                        direct_flags_start + 8 * shunt_count)
                    direct_low: tuple[float, ...] = struct.unpack_from(f"<{shunt_count}f", data,
                                                                       direct_flags_start + 12 * shunt_count)
                    if (all(value < 0x1000000 for value in direct_flags)
                            and all(valid_shunt_bounds(flag, lower, upper)
                                    for flag, upper, lower in zip(direct_flags, direct_high, direct_low))):
                        candidates.append(position)
                    else:
                        pass
                else:
                    pass
            else:
                pass
        direct_layout = True
    else:
        pass
    if len(candidates) != 1:
        return None
    else:
        position = candidates[0]
    heads = struct.unpack_from(f"<{count}I", data, position)
    next_start = position + 4 * count
    nexts = (tuple(0 for _ in range(shunt_count)) if direct_layout
             else struct.unpack_from(f"<{shunt_count}I", data, next_start))
    id_start = next_start if direct_layout else next_start + 4 * shunt_count
    flags_start = ((id_start + 2 * shunt_count + 3) & ~3) if version == 30 else id_start
    flags = struct.unpack_from(f"<{shunt_count}I", data, flags_start)
    susceptibility: tuple[float, ...] = struct.unpack_from(f"<{shunt_count}f", data, flags_start + 4 * shunt_count)
    high = struct.unpack_from(f"<{shunt_count}f", data, flags_start + 8 * shunt_count)
    low = struct.unpack_from(f"<{shunt_count}f", data, flags_start + 12 * shunt_count)
    regulating_buses: tuple[int, ...] = struct.unpack_from(f"<{shunt_count}I", data,
                                                          flags_start + 16 * shunt_count)
    # Version 30 adds a regulating-node array before the participation values.
    regulating_nodes: tuple[int, ...] = (struct.unpack_from(f"<{shunt_count}I", data,
                                                            flags_start + 20 * shunt_count)
                                           if version == 30 else tuple())
    participation_start: int = flags_start + (24 if version == 30 else 20) * shunt_count
    participation: tuple[float, ...] = struct.unpack_from(f"<{shunt_count}f", data, participation_start)
    remote_device_indexes: tuple[int, ...] = struct.unpack_from(f"<{shunt_count}I", data,
                                                                participation_start + 4 * shunt_count)
    counts_start: int = flags_start + (8 if version == 30 else 7) * 4 * shunt_count
    if counts_start + 64 * shunt_count > len(data):
        return None
    else:
        steps: tuple[int, ...] = struct.unpack_from(f"<{8 * shunt_count}i", data, counts_start)
        increments: tuple[float, ...] = struct.unpack_from(f"<{8 * shunt_count}f", data,
                                                          counts_start + 32 * shunt_count)
    # Zero-sequence values are optional and end at the area table when present.
    zero_start: int = counts_start + 64 * shunt_count
    zero_values: tuple[float, ...] = tuple()
    if area_start == zero_start + 36 * shunt_count:
        candidate_zero: tuple[float, ...] = struct.unpack_from(f"<{9 * shunt_count}f", data, zero_start)
        if all(math.isfinite(value) for value in candidate_zero):
            zero_values = candidate_zero
        else:
            pass
    else:
        pass
    if (not all(math.isfinite(value) for value in susceptibility + increments + participation)
            or any(value > count for value in regulating_buses)):
        return None
    else:
        result: list[dict[str, Any]] = list()
    for bus_index in range(count):
        pointer = heads[bus_index]
        while pointer:
            index: int = pointer - 1
            block_status: list[int] | None = None
            if version == 30:
                block_status = list()
                active_blocks: bool = True
                for block in range(8):
                    if steps[8 * index + block] == 0:
                        active_blocks = False
                    else:
                        pass
                    block_status.append((flags[index] >> (11 + block)) & 1 if active_blocks else 0)
            else:
                pass
            shunt: dict[str, Any] = dict(bus_number=buses[bus_index]["number"], record_index=pointer,
                               encoded_bus_number=buses[bus_index]["encoded_number"],
                               id=data[id_start + 2 * index:id_start + 2 * index + 2].decode("latin-1").strip(" ")
                               if version == 30 else "1",
                               stored_flags=flags[index], stored_b_pu=susceptibility[index],
                               control_mode=flags[index] & 15,
                               adjustment_method=(flags[index] >> 8) & 1,
                               status=(flags[index] >> 6) & 1,
                               voltage_high_pu=high[index], voltage_low_pu=low[index],
                               regulating_bus=(buses[regulating_buses[index] - 1]["number"]
                                               if regulating_buses[index] else None),
                               regulating_encoded_bus=(buses[regulating_buses[index] - 1]["encoded_number"]
                                                       if regulating_buses[index] else None),
                               stored_regulating_node=regulating_nodes[index] if version == 30 else None,
                               participation_percent=participation[index], initial_b_pu=susceptibility[index],
                               stored_remote_device_index=remote_device_indexes[index],
                               steps=list(steps[8 * index:8 * (index + 1)]),
                               block_status=block_status,
                               step_b_pu=list(increments[8 * index:8 * (index + 1)]))
            shunt["control_high_pu"] = high[index]
            shunt["control_low_pu"] = low[index]
            if shunt["control_mode"] in (1, 2):
                shunt["control_quantity"] = "voltage"
            elif shunt["control_mode"] in (3, 4, 5, 6):
                shunt["control_quantity"] = "controlled_reactive_power_range"
            else:
                shunt["control_quantity"] = None
            if zero_values:
                shunt["stored_zero_sequence_b_pu"] = zero_values[index]
                shunt["stored_zero_sequence_step_b_pu"] = list(
                    zero_values[shunt_count + 8 * index:shunt_count + 8 * (index + 1)])
                shunt["stored_zero_sequence_b_mvar"] = zero_values[index] * base_mva
                shunt["zero_sequence_step_b_mvar"] = [value * base_mva for value in
                                                      zero_values[shunt_count + 8 * index:
                                                                  shunt_count + 8 * (index + 1)]]
            else:
                pass
            result.append(shunt)
            pointer = nexts[index]
    return result


def read_time_series_profiles(data: bytes, start: int) -> tuple[list[dict[str, Any]] | None, int | None]:
    """Find candidate time-series profiles at aligned offsets.

    :param data: Complete SAV bytes.
    :param start: Earliest possible candidate offset.
    :return: Candidate profiles and end offset, or None values when not unique.
    """
    candidates: list[tuple[list[dict[str, Any]], int]] = list()
    for position in range((start + 3) & ~3, len(data) - 352, 4):
        count: int = struct.unpack_from("<I", data, position)[0]
        end: int = position + 4 + 348 * count
        if 1 <= count and end <= len(data):
            names_start: int = position + 4
            first_name: bytes = data[names_start:names_start + 160]
            if first_name.strip() and all(32 <= value <= 126 or value >= 128 for value in first_name):
                elements_start: int = names_start + 160 * count
                numeric_start: int = elements_start + 160 * count
                # Check one field from each column before allocating complete candidate arrays.
                first_words: tuple[int, ...] = tuple(struct.unpack_from("<i", data, numeric_start + 4 * count * column)[0]
                                                       for column in range(5))
                if (1 <= first_words[0] <= 4 and first_words[1] in (0, 1) and first_words[2] > 0
                        and first_words[3] > 0 and 1 <= first_words[4] <= 4):
                    names: list[bytes] = [data[names_start + 160 * index:names_start + 160 * (index + 1)]
                                          for index in range(count)]
                    elements: list[bytes] = [data[elements_start + 160 * index:elements_start + 160 * (index + 1)]
                                             for index in range(count)]
                    integers: tuple[int, ...] = struct.unpack_from(f"<{5 * count}i", data, numeric_start)
                    reals: tuple[float, ...] = struct.unpack_from(f"<{2 * count}f", data, numeric_start + 20 * count)
                else:
                    names = list()
                    elements = list()
                    integers = tuple()
                    reals = tuple()
                if (names and len(set(names)) == count
                        and all(name.strip() and all(32 <= value <= 126 or value >= 128 for value in name) for name in names)
                        and all(element.strip() and all(32 <= value <= 126 or value >= 128 for value in element)
                                for element in elements)
                        and all(1 <= value <= 4 for value in integers[:count])
                        and all(value in (0, 1) for value in integers[count:2 * count])
                        and all(value > 0 for value in integers[2 * count:4 * count])
                        and all(1 <= value <= 4 for value in integers[4 * count:])
                        and all(math.isfinite(value) for value in reals)):
                    candidates.append(([dict(name=names[index].decode("latin-1").rstrip(" "),
                                            element_text=elements[index].decode("latin-1").rstrip(" "),
                                            stored_integer_values=[integers[column * count + index] for column in range(5)],
                                            stored_real_values=[reals[column * count + index] for column in range(2)],
                                            candidate_field_code=integers[index], candidate_status=integers[count + index],
                                            candidate_curve_set=integers[2 * count + index],
                                            candidate_curve_column=integers[3 * count + index],
                                            candidate_adjustment_mode=integers[4 * count + index],
                                            candidate_offset=reals[index], candidate_scale=reals[count + index])
                                       for index in range(count)], end))
                else:
                    pass
            else:
                pass
        else:
            pass
    return candidates[0] if len(candidates) == 1 else (None, None)


def read_time_series_curves(data: bytes, start: int, profiles: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Recover candidate curve-set metadata and point values following profiles.

    :param data: Complete SAV bytes.
    :param start: End of the recognized profile columns.
    :param profiles: Candidate profiles in stored order.
    :return: Curve sets and points, or None when the layout is unrecognized.
    """
    count: int = len(profiles)
    set_count_offset: int = start + 4 * count
    if set_count_offset + 4 > len(data):
        return None
    else:
        extra: tuple[int, ...] = struct.unpack_from(f"<{count}i", data, start)
        set_count: int = struct.unpack_from("<I", data, set_count_offset)[0]
        set_start: int = set_count_offset + 4
        values_count_offset: int = set_start + 176 * set_count
    if not 1 <= set_count <= (len(data) - set_start) // 176 or values_count_offset + 4 > len(data):
        return None
    else:
        identifiers: tuple[int, ...] = struct.unpack_from(f"<{set_count}I", data, set_start)
        names_start: int = set_start + 4 * set_count
        names: list[bytes] = [data[names_start + 160 * index:names_start + 160 * (index + 1)]
                              for index in range(set_count)]
        numeric_start: int = names_start + 160 * set_count
        integers: tuple[int, ...] = struct.unpack_from(f"<{2 * set_count}i", data, numeric_start)
        multipliers: tuple[float, ...] = struct.unpack_from(f"<{set_count}f", data, numeric_start + 8 * set_count)
        point_count: int = struct.unpack_from("<I", data, values_count_offset)[0]
        points_start: int = values_count_offset + 4
        if (len(set(identifiers)) != set_count or any(value == 0 for value in identifiers)
                or any(not name.strip() or any(value < 32 or value == 127 for value in name) for name in names)
                or not all(value > 0 for value in integers[:set_count])
                or not all(1 <= value <= 7 for value in integers[set_count:])
                or not all(math.isfinite(value) for value in multipliers)
                or point_count > (len(data) - points_start) // 16):
            return None
        else:
            words: tuple[int, ...] = struct.unpack_from(f"<{3 * point_count}I", data, points_start)
            values: tuple[float, ...] = struct.unpack_from(f"<{point_count}f", data, points_start + 12 * point_count)
            if (not all(value in identifiers for value in words[:point_count])
                    or not all(value > 0 for value in words[point_count:])
                    or not all(math.isfinite(value) for value in values)):
                return None
            else:
                sets: list[dict[str, Any]] = [dict(stored_id=identifiers[index],
                    stored_start_text=names[index].decode("latin-1").rstrip(" "),
                    stored_integer_values=[integers[index], integers[set_count + index]],
                    candidate_time_step=integers[index], candidate_interval_code=integers[set_count + index],
                    candidate_interval_multiplier=multipliers[index]) for index in range(set_count)]
                points: list[dict[str, Any]] = [dict(stored_curve_set=words[index],
                    stored_column=words[point_count + index], stored_point_index=words[2 * point_count + index],
                    stored_value=values[index]) for index in range(point_count)]
                return dict(stored_profile_extra_words=list(extra), candidate_curve_sets=sets, candidate_points=points,
                            candidate_following_offset=points_start + 16 * point_count)


def read_preceding_object_fields(data: bytes, filter_count: int | None, anchor: int | None) -> list[dict[str, Any]] | None:
    """Recover the observed object and field names using adjacent candidate blocks.

    :param data: Complete SAV bytes.
    :param filter_count: Number of records in the recognized filter suffix, when available.
    :param anchor: End of the recognized time-series point block, when available.
    :return: Candidate entries, or None when the preceding block is not uniquely recognized.
    """
    positions: list[tuple[int, int, bool]] = list()
    if anchor is not None and 0 <= anchor <= len(data) - 4:
        anchored_count: int = struct.unpack_from("<I", data, anchor)[0]
        if 1 <= anchored_count <= (len(data) - anchor - 4) // 324:
            positions.append((anchor, anchored_count, True))
        else:
            pass
    elif filter_count is not None:
        suffix_start: int = len(data) - (4 + 72 * filter_count + ((2 * filter_count + 3) & ~3))
        for count in range(1, max(0, (suffix_start - 4) // 324) + 1):
            start: int = suffix_start - 4 - 324 * count
            if struct.unpack_from("<I", data, start)[0] == count:
                positions.append((start, count, False))
            else:
                pass
    else:
        pass
    candidates: list[list[dict[str, Any]]] = list()
    for start, count, anchored in positions:
        if start + 4 + 324 * count <= len(data):
            names_start: int = start + 4
            fields_start: int = names_start + 160 * count
            flags_start: int = fields_start + 160 * count
            names: list[bytes] = [data[names_start + 160 * index:names_start + 160 * (index + 1)]
                                  for index in range(count)]
            fields: list[bytes] = [data[fields_start + 160 * index:fields_start + 160 * (index + 1)]
                                   for index in range(count)]
            flags: tuple[int, ...] = struct.unpack_from(f"<{count}i", data, flags_start)
            if (all(name.strip() and all(32 <= value <= 126 or value >= 128 for value in name) for name in names)
                    and all(field.strip() and all(32 <= value <= 126 or value >= 128 for value in field) for field in fields)
                    and (anchored or all(flag in (0, 1) for flag in flags))):
                candidates.append([dict(object_text=names[index].decode("latin-1").rstrip(" "),
                                        field_text=fields[index].decode("latin-1").rstrip(" "),
                                        stored_status_word=flags[index],
                                        candidate_status=flags[index] if flags[index] in (0, 1) else None)
                                   for index in range(count)])
            else:
                pass
        else:
            pass
    return candidates[0] if len(candidates) == 1 else None


def read_harmonic_current_tables(data: bytes) -> tuple[list[dict[str, Any]] | None, int | None]:
    """Find the observed harmonic current-source table block.

    :param data: Complete SAV bytes.
    :return: Candidate source tables and end offset, or None values when the layout is not unique.
    """
    candidates: list[tuple[list[dict[str, Any]], int]] = list()
    # Search aligned positions independently of the presence of passive filters.
    for position in range(0, len(data) - 56, 4):
        count: int = struct.unpack_from("<I", data, position)[0]
        names_start: int = position + 4 + 4 * count
        values_start: int = names_start + 52 * count
        if 1 <= count and values_start <= len(data):
            first_name: bytes = data[names_start:names_start + 40]
            prefix_count: int = min(count, 8)
            prefix: tuple[int, ...] = struct.unpack_from(f"<{prefix_count}I", data, position + 4)
            if (first_name.strip() and all(32 <= value <= 126 or value >= 128 for value in first_name)
                    and len(set(prefix)) == prefix_count and all(1 <= value <= count for value in prefix)):
                ordering: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, position + 4)
                if sum(ordering) == count * (count + 1) // 2:
                    names: list[bytes] = [data[names_start + 40 * index:names_start + 40 * (index + 1)]
                                          for index in range(count)]
                    fields: tuple[int, ...] = struct.unpack_from(f"<{3 * count}I", data, names_start + 40 * count)
                else:
                    names = list()
                    fields = tuple()
                if (names and sorted(ordering) == list(range(1, count + 1)) and len(set(names)) == count
                        and all(name.strip() and all(32 <= value <= 126 or value >= 128 for value in name)
                                for name in names)
                        and all(value <= 1 for value in fields[:2 * count])
                        and all(1 <= value <= len(data) // 12 for value in fields[2 * count:])):
                    cursor: int = values_start
                    tables: list[dict[str, Any]] = list()
                    valid: bool = True
                    for index in range(count):
                        points: int = fields[2 * count + index]
                        if cursor + 12 * points <= len(data):
                            values: tuple[float, ...] = struct.unpack_from(f"<{3 * points}f", data, cursor)
                            axis: tuple[float, ...] = values[:points]
                            if (all(math.isfinite(value) for value in values) and axis[0] == 1.0
                                    and all(axis[item] < axis[item + 1] for item in range(points - 1))):
                                tables.append(dict(name=names[index].decode("latin-1").rstrip(" "),
                                                   stored_order_index=ordering[index],
                                                   candidate_current_type=fields[index],
                                                   candidate_angle_option=fields[count + index],
                                                   points=[dict(harmonic_order=axis[item],
                                                                candidate_magnitude=values[points + item],
                                                                candidate_angle_degrees=values[2 * points + item])
                                                           for item in range(points)]))
                                cursor += 12 * points
                            else:
                                valid = False
                        else:
                            valid = False
                    if valid and len(tables) == count:
                        candidates.append((tables, cursor))
                    else:
                        pass
                else:
                    pass
            else:
                pass
        else:
            pass
    return candidates[0] if len(candidates) == 1 else (None, None)


def read_harmonic_equipment(data: bytes, start: int, devices: tuple[list[dict[str, Any]] | None, ...],
                            tables: list[dict[str, Any]]) -> tuple[dict[str, list[dict[str, Any]]] | None, int | None]:
    """Read candidate harmonic load, generator and induction-machine records.

    :param data: Complete SAV bytes.
    :param start: End of the recognized current-source table block.
    :param devices: Decoded base-case loads, generators and induction machines.
    :param tables: Recognized current-source tables in stored order.
    :return: Candidate groups and end offset, or None values for an unrecognized layout.
    """
    groups: dict[str, list[dict[str, Any]]] = dict()
    cursor: int = start
    valid: bool = True
    for category, base_devices, real_count in zip(("loads", "generators", "induction_machines"), devices, (3, 1, 1)):
        if valid and base_devices is not None and cursor + 4 <= len(data):
            count: int = struct.unpack_from("<I", data, cursor)[0]
            width: int = 20 + 4 * real_count
            if count <= len(base_devices) and cursor + 4 + count * (4 + width) <= len(data):
                indices: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, cursor + 4)
                record_start: int = cursor + 4 + 4 * count
                indexed: dict[int, dict[str, Any]] = {item["record_index"]: item for item in base_devices}
                records: list[dict[str, Any]] = list()
                if len(set(indices)) == count and all(index in indexed for index in indices):
                    identity_order: bool = indices == tuple(range(1, count + 1))
                    for index in range(count):
                        offset: int = record_start + width * index
                        integers: tuple[int, ...] = struct.unpack_from("<5i", data, offset)
                        reals: tuple[float, ...] = struct.unpack_from(f"<{real_count}f", data, offset + 20)
                        if integers[0] in (0, 1) and 0 <= integers[1] <= 100 and all(math.isfinite(value) for value in reals):
                            base: dict[str, Any] | None = indexed[indices[index]] if identity_order else None
                            source_index: int = integers[4]
                            record: dict[str, Any] = dict(stored_base_record_index=indices[index],
                                candidate_bus_number=base["bus_number"] if base is not None else None,
                                candidate_id=base["id"] if base is not None else None,
                                stored_integer_values=list(integers), stored_real_values=list(reals),
                                candidate_hstate=integers[0], candidate_htype=integers[1],
                                stored_impedance_table_index=integers[2], stored_voltage_source_index=integers[3],
                                stored_current_source_index=source_index, candidate_hquality=reals[0],
                                candidate_current_source_name=tables[source_index - 1]["name"]
                                if 0 < source_index <= len(tables) else None)
                            if real_count == 3:
                                record["candidate_hireg"] = reals[1]
                                record["candidate_hpk"] = reals[2]
                            else:
                                pass
                            records.append(record)
                        else:
                            valid = False
                    groups[category] = records
                    cursor = record_start + width * count
                else:
                    valid = False
            else:
                valid = False
        else:
            valid = False
    return (groups, cursor) if valid else (None, None)


def read_harmonic_branch_block(data: bytes, start: int, branches: list[dict[str, Any]],
                               transformers: list[dict[str, Any]] | None,
                               three_winding: list[dict[str, Any]] | None) -> dict[str, Any] | None:
    """Recover a candidate harmonic branch block following recognized equipment records.

    :param data: Complete SAV bytes.
    :param start: End of the preceding candidate harmonic equipment block.
    :param branches: Decoded base-case branches.
    :param transformers: Decoded transformer windings, when available.
    :param three_winding: Decoded three-winding transformers, when available.
    :return: Stored index words and records, or None when the block is not recognized.
    """
    if start + 8 > len(data):
        return None
    else:
        counts: tuple[int, ...] = struct.unpack_from("<2I", data, start)
        record_count: int = sum(counts)
        branch_count: int = len(branches)
        records_start: int = start + 8 + 4 * branch_count
    if (record_count == 0 or max(counts) > branch_count or record_count > branch_count
            or records_start + 20 * record_count > len(data)):
        return None
    else:
        indices: tuple[int, ...] = struct.unpack_from(f"<{branch_count}I", data, start + 8)
        records: list[dict[str, Any]] = list()
        valid: bool = all(value <= max(counts) for value in indices)
        for index in range(record_count):
            integers: tuple[int, ...] = struct.unpack_from("<4i", data, records_start + 20 * index)
            value: float = struct.unpack_from("<f", data, records_start + 20 * index + 16)[0]
            if integers[0] in (0, 1) and 0 <= integers[1] <= 100 and math.isfinite(value):
                records.append(dict(stored_integer_values=list(integers), stored_real_value=value,
                                    candidate_hstate=integers[0], candidate_htype=integers[1],
                                    candidate_hquality=value))
            else:
                valid = False
        if valid:
            result: dict[str, Any] = dict(stored_count_words=list(counts), stored_branch_index_words=list(indices),
                                          stored_records=records, candidate_branch_links=None,
                                          stored_three_winding_index_words=None, candidate_three_winding_links=None,
                                          candidate_following_offset=None)
            record_end: int = records_start + 20 * record_count
            if transformers is not None and three_winding is not None and record_end + 4 * len(three_winding) <= len(data):
                winding_indices: tuple[int, ...] = struct.unpack_from(f"<{len(three_winding)}I", data, record_end)
                result["stored_three_winding_index_words"] = list(winding_indices)
                transformer_branches: set[int] = {item["branch_record_index"] for item in transformers}
                branch_links: list[dict[str, Any]] = list()
                used_lines: set[int] = set()
                used_transformers: set[int] = set()
                links_valid: bool = True
                for branch in branches:
                    branch_index: int = branch["record_index"]
                    if 1 <= branch_index <= branch_count:
                        harmonic_index: int = indices[branch_index - 1]
                        is_transformer: bool = branch_index in transformer_branches
                        selected: set[int] = used_transformers if is_transformer else used_lines
                        limit: int = counts[1] if is_transformer else counts[0]
                        if harmonic_index and harmonic_index <= limit and harmonic_index not in selected:
                            selected.add(harmonic_index)
                            branch_links.append(dict(branch_record_index=branch_index,
                                                     candidate_record_index=harmonic_index,
                                                     candidate_record=records[(counts[0] if is_transformer else 0)
                                                                              + harmonic_index - 1]))
                        elif harmonic_index:
                            links_valid = False
                        else:
                            pass
                    else:
                        links_valid = False
                winding_links: list[dict[str, Any]] = list()
                for winding in three_winding:
                    winding_index: int = winding["stored_three_winding_index"]
                    if 1 <= winding_index <= len(winding_indices):
                        harmonic_index = winding_indices[winding_index - 1]
                        if harmonic_index and harmonic_index <= counts[1] and harmonic_index not in used_transformers:
                            used_transformers.add(harmonic_index)
                            winding_links.append(dict(stored_three_winding_index=winding_index,
                                                      candidate_record_index=harmonic_index,
                                                      candidate_record=records[counts[0] + harmonic_index - 1]))
                        elif harmonic_index:
                            links_valid = False
                        else:
                            pass
                    else:
                        links_valid = False
                if links_valid and len(used_lines) == counts[0] and len(used_transformers) == counts[1]:
                    result["candidate_branch_links"] = branch_links
                    result["candidate_three_winding_links"] = winding_links
                    result["candidate_following_offset"] = record_end + 4 * len(three_winding)
                else:
                    pass
            else:
                pass
            return result
        else:
            return None


def read_harmonic_dc_terminals(data: bytes, start: int, dc_lines: list[dict[str, Any]] | None,
                               vsc_lines: list[dict[str, Any]] | None,
                               tables: list[dict[str, Any]]) -> tuple[dict[str, list[dict[str, Any]]] | None, int | None]:
    """Recover candidate harmonic terminal records for DC and VSC lines.

    :param data: Complete SAV bytes.
    :param start: End of the recognized harmonic branch block.
    :param dc_lines: Decoded two-terminal DC lines.
    :param vsc_lines: Decoded VSC lines.
    :param tables: Recognized current-source tables in stored order.
    :return: Candidate terminal groups and end offset, or None values when unrecognized.
    """
    groups: dict[str, list[dict[str, Any]]] = dict()
    cursor: int = start
    valid: bool = True
    for category, lines in (("two_terminal_dc", dc_lines), ("vsc_dc", vsc_lines)):
        if valid and lines is not None and cursor + 4 <= len(data):
            count: int = struct.unpack_from("<I", data, cursor)[0]
            records_start: int = cursor + 4 + 4 * count
            if count == 2 * len(lines) and records_start + 12 * count <= len(data):
                indices: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, cursor + 4)
                if sorted(indices) == list(range(1, count + 1)):
                    records: list[dict[str, Any]] = list()
                    for index, stored_index in enumerate(indices):
                        fields: tuple[int, ...] = struct.unpack_from("<3i", data, records_start + 12 * index)
                        if fields[0] in (0, 1):
                            source_index: int = fields[2]
                            assignments: list[dict[str, Any]] = list()
                            # Both common array orders fit the supplied identity-index samples.
                            if indices == tuple(range(1, count + 1)):
                                for order, line_index, terminal in (
                                        ("interleaved", index // 2, index % 2),
                                        ("terminal_major", index % len(lines), index // len(lines))):
                                    line: dict[str, Any] = lines[line_index]
                                    bus: int | None = None
                                    if category == "two_terminal_dc":
                                        bus = line["rectifier_bus"] if terminal == 0 else line["inverter_bus"]
                                    elif category == "vsc_dc":
                                        bus = line["converters"][terminal]["bus"] if len(line["converters"]) == 2 else None
                                    else:
                                        pass
                                    assignments.append(dict(stored_order_hypothesis=order,
                                                            candidate_line_name=line["name"], candidate_bus_number=bus))
                            else:
                                pass
                            records.append(dict(stored_terminal_index=stored_index, stored_integer_values=list(fields),
                                                candidate_hstate=fields[0], stored_voltage_source_index=fields[1],
                                                stored_current_source_index=source_index,
                                                candidate_current_source_name=tables[source_index - 1]["name"]
                                                if 0 < source_index <= len(tables) else None,
                                                candidate_terminal_assignments=assignments))
                        else:
                            valid = False
                    groups[category] = records
                    cursor = records_start + 12 * count
                else:
                    valid = False
            else:
                valid = False
        else:
            valid = False
    return (groups, cursor) if valid else (None, None)


def read_harmonic_multi_dc_and_facts(data: bytes, start: int, networks: list[dict[str, Any]] | None,
                                     converter_capacity: int, facts: list[dict[str, Any]] | None,
                                     tables: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Recover candidate multi-terminal DC and FACTS harmonic data.

    :param data: Complete SAV bytes.
    :param start: End of the recognized two-terminal and VSC harmonic groups.
    :param networks: Decoded multi-terminal DC networks.
    :param converter_capacity: Allocated converter slots per network.
    :param facts: Decoded FACTS devices.
    :param tables: Recognized current-source tables in stored order.
    :return: Candidate harmonic groups, or None when the layout is unrecognized.
    """
    if networks is None or facts is None or converter_capacity < 0 or start + 4 > len(data):
        return None
    else:
        count: int = struct.unpack_from("<I", data, start)[0]
        slots: int = converter_capacity * len(networks)
        records_start: int = start + 4 + 4 * slots
    if count > slots or records_start + 12 * count + 4 > len(data):
        return None
    else:
        indices: tuple[int, ...] = struct.unpack_from(f"<{slots}I", data, start + 4)
        nonzero: list[int] = [value for value in indices if value]
        valid: bool = sorted(nonzero) == list(range(1, count + 1))
        multi_records: list[dict[str, Any]] = list()
        for index in range(count):
            words: tuple[int, ...] = struct.unpack_from("<3i", data, records_start + 12 * index)
            if words[0] in (0, 1):
                source_index: int = words[2]
                multi_records.append(dict(stored_integer_values=list(words), candidate_hstate=words[0],
                                          stored_voltage_source_index=words[1], stored_current_source_index=source_index,
                                          candidate_current_source_name=tables[source_index - 1]["name"]
                                          if 0 < source_index <= len(tables) else None))
            else:
                valid = False
        facts_start: int = records_start + 12 * count
        facts_count: int = struct.unpack_from("<I", data, facts_start)[0]
        facts_records_start: int = facts_start + 4 + 4 * len(facts)
        if facts_count <= len(facts) and facts_records_start + 24 * facts_count <= len(data):
            facts_indices: tuple[int, ...] = struct.unpack_from(f"<{len(facts)}I", data, facts_start + 4)
            if sorted(value for value in facts_indices if value) != list(range(1, facts_count + 1)):
                valid = False
            else:
                pass
            facts_records: list[dict[str, Any]] = list()
            for index in range(facts_count):
                offset: int = facts_records_start + 24 * index
                words = struct.unpack_from("<5i", data, offset)
                quality: float = struct.unpack_from("<f", data, offset + 20)[0]
                if words[0] in (0, 1) and math.isfinite(quality):
                    source_index = words[4]
                    facts_records.append(dict(stored_integer_values=list(words), stored_real_value=quality,
                                              candidate_hstate=words[0], candidate_hquality=quality,
                                              stored_current_source_index=source_index,
                                              candidate_current_source_name=tables[source_index - 1]["name"]
                                              if 0 < source_index <= len(tables) else None))
                else:
                    valid = False
            if valid:
                # Resolve only slots that correspond to an already decoded converter or FACTS device.
                for slot, harmonic_index in enumerate(indices):
                    if harmonic_index:
                        network: dict[str, Any] = networks[slot // converter_capacity]
                        converter_index: int = slot % converter_capacity
                        if converter_index < len(network["converters"]):
                            multi_records[harmonic_index - 1]["candidate_network_name"] = network["name"]
                            multi_records[harmonic_index - 1]["candidate_bus_number"] = network["converters"][converter_index]["bus"]
                        else:
                            pass
                    else:
                        pass
                for index, harmonic_index in enumerate(facts_indices):
                    if harmonic_index:
                        facts_records[harmonic_index - 1]["candidate_facts_name"] = facts[index]["name"]
                    else:
                        pass
                return dict(stored_converter_index_words=list(indices), multi_terminal_dc_records=multi_records,
                            stored_facts_index_words=list(facts_indices), facts_records=facts_records)
            else:
                return None
        else:
            return None


def read_trailing_named_records(data: bytes) -> list[dict[str, Any]] | None:
    """Recover the observed named record block at the end of some SAV files.

    :param data: Complete SAV bytes.
    :return: Stored records, or None when the trailing layout is not uniquely identified.
    """
    candidates: list[list[dict[str, Any]]] = list()
    # The observed suffix has an order permutation, 40-byte names and fixed-width values.
    for count in range(1, min(10000, (len(data) - 4) // 74) + 1):
        id_width: int = (2 * count + 3) & ~3
        start: int = len(data) - (4 + 48 * count + id_width + 24 * count)
        if start >= 0 and struct.unpack_from("<I", data, start)[0] == count:
            ordering: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, start + 4)
            names_start: int = start + 4 + 4 * count
            buses_start: int = names_start + 40 * count
            ids_start: int = buses_start + 4 * count
            records_start: int = ids_start + id_width
            bus_words: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, buses_start)
            names: list[bytes] = [data[names_start + 40 * index:names_start + 40 * (index + 1)]
                                  for index in range(count)]
            ids: list[bytes] = [data[ids_start + 2 * index:ids_start + 2 * (index + 1)]
                                for index in range(count)]
            parameter_words: list[tuple[int, ...]] = [struct.unpack_from("<3i", data, records_start + 24 * index)
                                                       for index in range(count)]
            default_names: bool = all(
                names[index] == (f"{bus_words[index]:06d}".encode("ascii") + ids[index]).ljust(40, b" ")
                for index in range(count)) if all(bus <= 999999 for bus in bus_words) else False
            plausible_parameters: bool = all(row[0] in (0, 1) and 0 <= row[1] <= 4 and 0 <= row[2] <= 3
                                             for row in parameter_words)
            if (sorted(ordering) == list(range(1, count + 1))
                    and all(0 < bus <= 999999 for bus in bus_words)
                    and all(identifier.strip() and all(32 <= value <= 126 for value in identifier) for identifier in ids)
                    and all(name.strip() and all(32 <= value <= 126 or value >= 128 for value in name) for name in names)
                    and len(set(names)) == count and (default_names or plausible_parameters)):
                records: list[dict[str, Any]] = list()
                for index in range(count):
                    offset: int = records_start + 24 * index
                    integers: tuple[int, ...] = struct.unpack_from("<3i", data, offset)
                    reals: tuple[float, ...] = struct.unpack_from("<3f", data, offset + 12)
                    records.append(dict(stored_order_index=ordering[index], name=names[index].decode("latin-1").rstrip(" "),
                                        stored_bus_number=bus_words[index], stored_id=ids[index].decode("ascii"),
                                        stored_integer_values=list(integers),
                                        stored_real_values=[value if math.isfinite(value) else None for value in reals],
                                        candidate_hstate=integers[0], candidate_czy=integers[1], candidate_cfg=integers[2],
                                        candidate_rg=reals[0] if math.isfinite(reals[0]) else None,
                                        candidate_xb1=reals[1] if math.isfinite(reals[1]) else None,
                                        candidate_xb2=reals[2] if math.isfinite(reals[2]) else None,
                                        stored_real_nonfinite_bits=[struct.unpack_from("<I", data, offset + 12 + 4 * column)[0]
                                                                    if not math.isfinite(value) else None
                                                                    for column, value in enumerate(reals)]))
                candidates.append(records)
            else:
                pass
        else:
            pass
    return candidates[0] if len(candidates) == 1 else None


def extract_sav(source: Path) -> dict[str, Any]:
    """Read the verified subset of a supported SAV binary without PSS/E.

    :param source: PSS/E SAV file.
    :return: Case metadata and identified electrical records.
    """
    data: bytes = source.read_bytes()
    # Restrict the parser to the observed layout and check all array boundaries.
    if len(data) >= 0x131c and data[:20] == b"FuP_pHySPCD%PTI_SFL_" and data[0xbb8:0xbbd] == b"LILL3":
        header: int = 0xbb8
        version: int = 30
        header_words: int = struct.unpack_from("<I", data, header + 36)[0]
        if not 0 <= header_words <= 32:
            raise ValueError("Unsupported SAV header word count")
        else:
            layout_shift: int = 4 * (header_words - 5)
        bus_start: int = 0x131c + layout_shift
        bus_count_offset: int = 0xc64 + layout_shift
        load_count_offset: int = 0xccc + layout_shift
        title_offset: int = 0xe24 + layout_shift
        base_offset_header: int = 0xbfc + layout_shift
        frequency_offset: int = 0xc34 + layout_shift
    elif data.startswith(b"LILL28") or data.startswith(b"FuP_pHySPCD%LILL28"):
        header = 0 if data.startswith(b"LILL28") else 12
        version = 28
        layout_shift = 0
        bus_start = header + 0x6dc
        bus_count_offset = header + 0x8c
        load_count_offset = header + 0xf4
        title_offset = header + 0x1e4
        base_offset_header = header + 0x2c
        frequency_offset = header + 0x64
    elif data.startswith(b"LILL29") or data.startswith(b"FuP_pHySPCD%LILL29"):
        header = 0 if data.startswith(b"LILL29") else 12
        version = 29
        layout_shift = 8
        bus_start = header + 0x730
        bus_count_offset = header + 0x94
        load_count_offset = header + 0xfc
        title_offset = header + 0x238
        base_offset_header = header + 0x2c
        frequency_offset = header + 0x64
    else:
        raise ValueError("Unsupported or truncated SAV header")
    if len(data) < bus_start:
        raise ValueError("Truncated SAV header")
    else:
        count: int = struct.unpack_from("<I", data, bus_count_offset)[0]
    logical_header_count: int = 37 if version == 30 else 33 if version == 29 else 31
    logical_header_start: int = title_offset - 4 * logical_header_count
    allocation_limits: tuple[int, ...] = struct.unpack_from("<10I", data, logical_header_start - 40)
    # Preserve the remaining logical options until their meanings are verified.
    logical_header_words: tuple[int, ...] = struct.unpack_from(f"<{logical_header_count}i", data, logical_header_start)
    sequence_flag: int = logical_header_words[0]
    non_divergence_flag: int = logical_header_words[1]
    if count < 1 or count > (len(data) - bus_start) // 24:
        raise ValueError("Invalid SAV bus count or truncated bus tables")
    else:
        encoded_numbers: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, bus_start)
        bus_types: tuple[int, ...] = struct.unpack_from(f"<{count}i", data, bus_start + count * 4)
    if any(number < (1000 if version == 30 else 1) for number in encoded_numbers):
        raise ValueError("Unsupported encoded bus numbers")
    else:
        name_offset: int = find_bus_names(data, count, bus_start)
    base_offset: int = name_offset + 12 * count
    nominal_kv: tuple[float, ...] = struct.unpack_from(f"<{count}f", data, base_offset)
    group_counts_start: int = header + (0x138 if version == 30 else 0x118) + layout_shift
    area_count: int
    owner_count: int
    zone_count: int
    area_count, owner_count, zone_count = struct.unpack_from("<III", data, group_counts_start)
    groups: tuple[list[dict[str, Any]], list[dict[str, Any]], list[int], int] | None = read_groups(
        data, area_count, owner_count, zone_count, name_offset + 16 * count, bus_types)
    owners: list[dict[str, Any]] | None = None
    if groups is not None:
        owner_names_start: int = (groups[3] + 8 * (area_count + owner_count + zone_count)
                                  + 12 * area_count + 12 * (area_count + zone_count))
        owner_names: bytes = data[owner_names_start:owner_names_start + 12 * owner_count]
        if len(owner_names) == 12 * owner_count and all(32 <= value <= 126 or value >= 128 for value in owner_names):
            owners = [dict(number=groups[2][index], name=owner_names[12 * index:12 * (index + 1)].decode("latin-1").rstrip(" "))
                      for index in range(owner_count)]
            # Retain the group membership words, including their unexplained high digits.
            membership_start: int = owner_names_start + 12 * owner_count
            membership_count: int = area_count + zone_count + owner_count
            if membership_start + 4 * membership_count <= len(data):
                membership_words: tuple[int, ...] = struct.unpack_from(f"<{membership_count}I", data,
                                                                       membership_start)
                membership_groups: tuple[list[dict[str, Any]], ...] = (groups[0], groups[1], owners)
                membership_offset: int = 0
                for membership_group in membership_groups:
                    membership_end: int = membership_offset + len(membership_group)
                    group_words: tuple[int, ...] = membership_words[membership_offset:membership_end]
                    candidate_counts_valid: bool = (count < 1000000 and all(word < 2000000 for word in group_words)
                                                    and sum(word % 1000000 for word in group_words) <= count)
                    for membership_item in membership_group:
                        membership_item["stored_bus_membership_word"] = membership_words[membership_offset]
                        if candidate_counts_valid:
                            membership_item["candidate_bus_membership_count"] = membership_words[membership_offset] % 1000000
                        else:
                            pass
                        membership_offset += 1
            else:
                pass
        else:
            pass
    else:
        pass
    group_indexes_start: int = name_offset + 16 * count
    if group_indexes_start + 12 * count > len(data):
        raise ValueError("Truncated bus group indexes")
    else:
        bus_groups: tuple[int, ...] = struct.unpack_from(f"<{3 * count}I", data, group_indexes_start)

    # These permutations follow the bus group indices in the descriptor table.
    stored_bus_index_arrays: dict[str, list[int]] | None = None
    bus_orders_start: int = group_indexes_start + 12 * count
    if bus_orders_start + 20 * count <= len(data):
        bus_order_words: tuple[int, ...] = struct.unpack_from(f"<{5 * count}I", data, bus_orders_start)
        bus_orders: list[tuple[int, ...]] = [bus_order_words[index * count:(index + 1) * count]
                                             for index in range(5)]
        if (all(sorted(order) == list(range(1, count + 1)) for order in bus_orders)
                and all(bus_orders[2][bus_orders[1][index] - 1] == index + 1 for index in range(count))
                and all(bus_orders[4][bus_orders[3][index] - 1] == index + 1 for index in range(count))):
            stored_bus_index_arrays = dict(Busord=list(bus_orders[0]), Alford=list(bus_orders[1]),
                                           Ordalf=list(bus_orders[2]), Busext=list(bus_orders[3]),
                                           Busint=list(bus_orders[4]))
        else:
            pass
    else:
        pass

    # Stored voltage components precede four float arrays of bus voltage limits.
    voltage_start: int = bus_start + 8 * count
    layouts: list[int] = list()
    for component_size in (4, 8):
        limit_start: int = voltage_start + 2 * component_size * count
        if limit_start + 16 * count <= name_offset:
            limits: tuple[float, ...] = struct.unpack_from(f"<{count * 4}f", data, limit_start)
            if (all(value == 0.0 or (math.isfinite(value) and 0.01 <= value <= 2.0) for value in limits)
                    and sum(value != 0.0 for value in limits) >= 2 * count):
                layouts.append(component_size)
            else:
                pass
        else:
            pass
    if len(layouts) == 1:
        size: int = layouts[0]
        tpe: str = "f" if size == 4 else "d"
        components: tuple[float, ...] = struct.unpack_from(f"<{count * 2}{tpe}", data, voltage_start)
        limit_start = voltage_start + 2 * size * count
        limits = struct.unpack_from(f"<{count * 4}f", data, limit_start)
        if not all(math.isfinite(value) for value in components):
            raise ValueError("Invalid bus voltage components")
        else:
            pass
    else:
        size = 0
        components = tuple()
        limits = tuple()

    section_next: tuple[int, ...] = tuple()
    section_original: tuple[int, ...] = tuple()
    section_numbers: tuple[int, ...] = tuple()
    if size and version in (29, 30):
        # Section links and original-bus indices follow the voltage limits in these layouts.
        section_start: int = voltage_start + 2 * size * count + 16 * count
        original_start: int = section_start + (8 if version == 29 else 4) * count
        if original_start + 4 * count <= len(data):
            candidate_next: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, section_start)
            candidate_original: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, original_start)
            if (all(value <= count for value in candidate_next)
                    and all(0 < value <= count for value in candidate_original)
                    and all(candidate_original[value - 1] == value for value in candidate_original)
                    and all(not value or candidate_original[value - 1] == candidate_original[index]
                            for index, value in enumerate(candidate_next))):
                section_next = candidate_next
                section_original = candidate_original
                if version == 29:
                    section_numbers = struct.unpack_from(f"<{count}I", data, section_start + 4 * count)
                else:
                    pass
            else:
                pass
        else:
            pass
    else:
        pass

    # Preserve the packed identifier and internal bus type until their variants are understood.
    buses: list[dict[str, Any]] = list()
    for index in range(count):
        name_bytes: bytes = data[name_offset + index * 12:name_offset + (index + 1) * 12]
        name: str = name_bytes.decode("latin-1").rstrip(" ")
        area_index: int = bus_groups[index]
        zone_index: int = bus_groups[count + index]
        owner_index: int = bus_groups[2 * count + index]
        bus: dict[str, Any] = dict(number=encoded_numbers[index] // 1000 if version == 30 else encoded_numbers[index],
                                   encoded_number=encoded_numbers[index], name=name,
                                   internal_type=bus_types[index], base_kv=nominal_kv[index],
                                   stored_area_index=area_index, stored_zone_index=zone_index,
                                   stored_owner_index=owner_index)
        if section_next:
            bus["stored_next_section_index"] = section_next[index]
            bus["stored_original_bus_index"] = section_original[index]
            bus["next_section_encoded_bus_number"] = (encoded_numbers[section_next[index] - 1]
                                                       if section_next[index] else None)
            bus["original_encoded_bus_number"] = encoded_numbers[section_original[index] - 1]
            if section_numbers:
                bus["stored_section_number_word"] = section_numbers[index]
            else:
                pass
        else:
            pass
        if groups is not None:
            if 1 <= area_index <= len(groups[0]):
                bus["area"] = groups[0][area_index - 1]["number"]
            else:
                pass
            if 1 <= zone_index <= len(groups[1]):
                bus["zone"] = groups[1][zone_index - 1]["number"]
            else:
                pass
            if 1 <= owner_index <= len(groups[2]):
                bus["owner"] = groups[2][owner_index - 1]
            else:
                pass
        else:
            pass
        if size:
            real: float = components[2 * index]
            imaginary: float = components[2 * index + 1]
            bus["stored_voltage_real"] = real
            bus["stored_voltage_imag"] = imaginary
            bus["voltage_pu"] = math.hypot(real, imaginary)
            bus["angle_deg"] = math.degrees(math.atan2(imaginary, real))
            bus["normal_high_pu"] = limits[index]
            bus["normal_low_pu"] = limits[count + index]
            bus["emergency_high_pu"] = limits[2 * count + index]
            bus["emergency_low_pu"] = limits[3 * count + index]
        else:
            pass
        buses.append(bus)

    system_base_mva: float = struct.unpack_from("<f", data, base_offset_header)[0]
    if groups is not None:
        for area in groups[0]:
            swing_index: int | None = area.get("stored_swing_bus_index", None)
            if swing_index is not None and swing_index <= count:
                area["swing_bus"] = buses[swing_index - 1]["number"] if swing_index else None
                area["swing_encoded_bus"] = buses[swing_index - 1]["encoded_number"] if swing_index else None
            else:
                pass
            desired: float | None = area["desired_interchange_pu"]
            tolerance: float | None = area["interchange_tolerance_pu"]
            area["desired_interchange_mw"] = desired * system_base_mva if desired is not None else None
            area["interchange_tolerance_mw"] = tolerance * system_base_mva if tolerance is not None else None
    else:
        pass

    # Validate every linked load index before reporting any load values.
    load_count: int = struct.unpack_from("<I", data, load_count_offset)[0]
    shunt_count: int = struct.unpack_from("<I", data, header + (0x134 if version == 30 else 0x114) + layout_shift)[0]
    # Nonempty fixed-shunt heads and records precede the bus-name table.
    load_table_end: int = (name_offset - ((4 * count + 18 * shunt_count + 3) & ~3)
                           if shunt_count else name_offset)
    loads: list[dict[str, Any]] | None = None
    load_status: str = "unsupported or ambiguous load layout"
    if load_count == 0:
        loads = list()
        load_status = "no load records"
    elif size and load_count <= (len(data) // 24):
        after_limits: int = voltage_start + 2 * size * count + 16 * count
        heads_start: int = after_limits + (12 * count if version == 29 else 8 * count if version == 30 else 0)
        next_start: int = heads_start + 4 * count
        values_start: int = next_start + 4 * load_count
        status_start: int = values_start + 24 * load_count
        load_ids_start: int = status_start + 16 * load_count
        if load_ids_start + 2 * load_count <= name_offset:
            heads: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, heads_start)
            next_load: tuple[int, ...] = struct.unpack_from(f"<{load_count}I", data, next_start)
            load_statuses: tuple[int, ...] = struct.unpack_from(f"<{load_count}i", data, status_start)
            load_groups: tuple[int, ...] = struct.unpack_from(f"<{3 * load_count}I", data,
                                                               status_start + 4 * load_count)
            load_ids: bytes = data[load_ids_start:load_ids_start + 2 * load_count]
            distributed_generation: tuple[float, ...] = tuple()
            distributed_flags: tuple[int, ...] = tuple()
            scaling_flags: bytes = b""
            interrupt_flags: bytes = b""
            load_types: list[str] | None = None
            if version in (28, 29, 30):
                flag_start: int = (load_ids_start + 2 * load_count + 3) & ~3
                padded_flags: int = (load_count + 3) & ~3
                distributed_start: int = flag_start + 2 * padded_flags
                possible_scaling: bytes = data[flag_start:flag_start + load_count]
                possible_interrupt: bytes = data[flag_start + padded_flags:flag_start + padded_flags + load_count]
                if (distributed_start <= load_table_end
                        and len(possible_scaling) == load_count and len(possible_interrupt) == load_count
                        and all(32 <= value <= 126 for value in possible_scaling + possible_interrupt)):
                    scaling_flags = possible_scaling
                    interrupt_flags = possible_interrupt
                else:
                    pass
                if distributed_start + 12 * load_count <= load_table_end and scaling_flags:
                    possible_generation: tuple[float, ...] = struct.unpack_from(f"<{2 * load_count}f", data, distributed_start)
                    possible_flags: tuple[int, ...] = struct.unpack_from(f"<{load_count}I", data,
                                                                         distributed_start + 8 * load_count)
                    if all(math.isfinite(value) for value in possible_generation) and all(value <= 1 for value in possible_flags):
                        distributed_generation = possible_generation
                        distributed_flags = possible_flags
                        # The optional load-type block follows a four-byte presence marker.
                        type_marker: int = distributed_start + 12 * load_count
                        type_size: int = load_table_end - type_marker
                        if version == 30 and type_size >= 4:
                            marker: int = struct.unpack_from("<I", data, type_marker)[0]
                            if marker == 0 and type_size == 4:
                                load_types = ["" for _ in range(load_count)]
                            elif marker != 0 and type_size == 4 + 12 * load_count:
                                type_bytes: bytes = data[type_marker + 4:load_table_end]
                                if all(32 <= value <= 126 for value in type_bytes):
                                    load_types = [type_bytes[12 * index:12 * (index + 1)].decode("ascii").rstrip()
                                                  for index in range(load_count)]
                                else:
                                    pass
                            else:
                                pass
                        else:
                            pass
                    else:
                        pass
                else:
                    pass
            else:
                pass
            candidate_loads: list[dict[str, Any]] = list()
            seen: set[int] = set()
            valid: bool = (all(value in (0, 1) for value in load_statuses)
                           and all(32 <= value <= 126 or value >= 128 for value in load_ids))
            for bus_index in range(count):
                load_index: int = heads[bus_index]
                while load_index and valid:
                    if load_index > load_count or load_index in seen:
                        valid = False
                    else:
                        seen.add(load_index)
                        values: tuple[float, ...] = struct.unpack_from("<6f", data,
                                                                       values_start + (load_index - 1) * 24)
                        finite_values: list[float | None] = [value if math.isfinite(value) else None for value in values]
                        load: dict[str, Any] = dict(bus_number=buses[bus_index]["number"],
                                                    encoded_bus_number=encoded_numbers[bus_index],
                                                    record_index=load_index,
                                                    id=load_ids[2 * (load_index - 1):2 * load_index].decode("latin-1").strip(" "),
                                                    status=load_statuses[load_index - 1],
                                                    stored_area_index=load_groups[load_index - 1],
                                                    stored_zone_index=load_groups[load_count + load_index - 1],
                                                    stored_owner_index=load_groups[2 * load_count + load_index - 1],
                                                    p_pu=finite_values[0], q_pu=finite_values[1],
                                                    p_mw=values[0] * system_base_mva if finite_values[0] is not None else None,
                                                    q_mvar=values[1] * system_base_mva if finite_values[1] is not None else None,
                                                    ip_pu=finite_values[2], iq_pu=finite_values[3],
                                                    yp_pu=finite_values[4], yq_pu=finite_values[5])
                        if any(value is None for value in finite_values):
                            load["stored_nonfinite_load_bits"] = [
                                struct.unpack_from("<I", data, values_start + (load_index - 1) * 24 + 4 * index)[0]
                                if finite_values[index] is None else None for index in range(6)]
                        else:
                            pass
                        if distributed_generation:
                            distributed_index: int = load_index - 1
                            load["distributed_generation_p_pu"] = distributed_generation[2 * distributed_index]
                            load["distributed_generation_q_pu"] = distributed_generation[2 * distributed_index + 1]
                            load["distributed_generation_p_mw"] = distributed_generation[2 * distributed_index] * system_base_mva
                            load["distributed_generation_q_mvar"] = distributed_generation[2 * distributed_index + 1] * system_base_mva
                            load["distributed_generation_enabled"] = bool(distributed_flags[distributed_index])
                            load["stored_distributed_generation_flag"] = distributed_flags[distributed_index]
                        else:
                            pass
                        if scaling_flags:
                            load["stored_scaling_flag_byte"] = scaling_flags[load_index - 1]
                            load["stored_interrupt_flag_byte"] = interrupt_flags[load_index - 1]
                            load["participates_in_scaling"] = scaling_flags[load_index - 1] == 32
                            load["interruptible"] = interrupt_flags[load_index - 1] != 78
                        else:
                            pass
                        if load_types is not None:
                            load["load_type"] = load_types[load_index - 1]
                        else:
                            pass
                        if groups is not None:
                            area_index = load_groups[load_index - 1]
                            zone_index = load_groups[load_count + load_index - 1]
                            owner_index = load_groups[2 * load_count + load_index - 1]
                            if 1 <= area_index <= len(groups[0]):
                                load["area"] = groups[0][area_index - 1]["number"]
                            else:
                                pass
                            if 1 <= zone_index <= len(groups[1]):
                                load["zone"] = groups[1][zone_index - 1]["number"]
                            else:
                                pass
                            if 1 <= owner_index <= len(groups[2]):
                                load["owner"] = groups[2][owner_index - 1]
                            else:
                                pass
                        else:
                            pass
                        candidate_loads.append(load)
                        load_index = next_load[load_index - 1]
            if valid and len(seen) == load_count:
                loads = candidate_loads
                load_status = "experimental linked-load layout"
            else:
                pass
        else:
            pass
    else:
        pass

    # Generator and branch tables are accepted only when all index chains agree.
    group_offset: int = header + (0xb0 if version == 30 else 0x90) + layout_shift
    generator_groups: int
    generator_count: int
    generator_groups, generator_count = struct.unpack_from("<II", data, group_offset)
    branch_count: int = struct.unpack_from("<I", data, group_offset + 8)[0]
    transformer_count: int = struct.unpack_from("<I", data, group_offset + 12)[0]
    base_mva: float = system_base_mva
    switched_shunt_count: int = struct.unpack_from("<I", data, header + (0xc0 if version == 30 else 0xa0) + layout_shift)[0]
    fixed_shunts: list[dict[str, Any]] | None = read_fixed_shunts(data, buses, shunt_count, name_offset, base_mva)
    earliest: int = name_offset + 16 * count
    switched_shunts: list[dict[str, Any]] | None = read_switched_shunts(data, buses, switched_shunt_count,
                                                                       version, earliest,
                                                                       groups[3] if groups is not None else None,
                                                                       base_mva)
    generator_owner_count: int | None = struct.unpack_from(
        "<I", data, header + (0x118 if version == 30 else 0xf8) + layout_shift)[0]
    wind_count: int = struct.unpack_from("<I", data, header + (0x130 if version == 30 else 0x110) + layout_shift)[0]
    generators: list[dict[str, Any]] | None = read_generators(data, buses, generator_groups, generator_count,
                                                               earliest, version, base_mva,
                                                               groups[2] if groups is not None else None,
                                                               generator_owner_count, wind_count)
    if switched_shunts is not None and generators is not None:
        # Mode 3 controls the plant at a bus, which may contain multiple machines.
        generators_by_bus: dict[int, list[dict[str, Any]]] = dict()
        for generator in generators:
            generator_bus: int = generator["encoded_bus_number"]
            plant: list[dict[str, Any]] | None = generators_by_bus.get(generator_bus, None)
            if plant is None:
                plant = list()
                generators_by_bus[generator_bus] = plant
            else:
                pass
            plant.append(dict(id=generator["id"], record_index=generator["record_index"]))
        for switched_shunt in switched_shunts:
            if switched_shunt["control_mode"] == 3:
                controlled_bus: int | None = switched_shunt["regulating_encoded_bus"]
                plant = generators_by_bus.get(controlled_bus, None) if controlled_bus is not None else None
                if plant is not None:
                    switched_shunt["controlled_generators"] = plant
                else:
                    pass
            else:
                pass
    else:
        pass
    branch_owner_count: int | None = struct.unpack_from(
        "<I", data, header + (0x11c if version == 30 else 0xfc) + layout_shift)[0]
    branches: list[dict[str, Any]] | None
    branch_metadata: dict[str, Any] | None
    branches, branch_metadata = read_branches(data, buses, branch_count, earliest, version, branch_owner_count,
                                              groups[2] if groups is not None else None)
    zero_impedance_count: int = struct.unpack_from("<I", data, bus_count_offset + 32)[0]
    zero_impedance_flows: list[dict[str, Any]] | None = list() if zero_impedance_count == 0 else None
    if groups is not None and branches is not None and 0 < zero_impedance_count <= branch_count:
        # The descriptor table places branch indices and complex flows after the group arrays.
        zero_start: int = groups[3] + 24 * (area_count + owner_count + zone_count) + 12 * area_count
        zero_end: int = zero_start + 4 * branch_count + 8 * zero_impedance_count
        if zero_end <= len(data):
            zero_indices: tuple[int, ...] = struct.unpack_from(f"<{branch_count}I", data, zero_start)
            zero_flows: tuple[float, ...] = struct.unpack_from(f"<{2 * zero_impedance_count}f", data,
                                                               zero_start + 4 * branch_count)
            if (sorted(value for value in zero_indices if value) == list(range(1, zero_impedance_count + 1))
                    and all(math.isfinite(value) for value in zero_flows)):
                for branch in branches:
                    zero_index: int = zero_indices[branch["record_index"] - 1]
                    if zero_index:
                        branch["candidate_zero_impedance_flow_index"] = zero_index
                        branch["stored_zero_impedance_flow_components"] = list(zero_flows[2 * zero_index - 2:
                                                                                        2 * zero_index])
                    else:
                        pass
                zero_impedance_flows = [branch for branch in branches
                                        if "stored_zero_impedance_flow_components" in branch]
            else:
                pass
        else:
            pass
    else:
        pass
    switch_total: int | None = (0 if version == 28 else struct.unpack_from(
        "<I", data, header + (0x16c if version == 30 else 0x14c) + layout_shift)[0])
    substation_links: int | None = (0 if version == 28 else struct.unpack_from(
        "<I", data, header + (0x168 if version == 30 else 0x148) + layout_shift)[0])
    switch_result: tuple[list[dict[str, Any]] | None, int | None] = (read_system_switches(
        data, branches, switch_total, substation_links, earliest)
        if switch_total is not None and substation_links is not None else (None, None))
    system_switches: list[dict[str, Any]] | None = switch_result[0]
    three_winding_count: int | None = struct.unpack_from(
        "<I", data, header + (0x124 if version == 30 else 0x104) + layout_shift)[0]
    transformer_result: tuple[list[dict[str, Any]] | None, list[dict[str, Any]] | None, list[str] | None] = read_transformers(
        data, branches, transformer_count, version, buses, three_winding_count)
    transformers: list[dict[str, Any]] | None = transformer_result[0]
    three_winding: list[dict[str, Any]] | None = (group_three_winding_transformers(buses, transformers,
                                                                                  three_winding_count)
                                                  if three_winding_count is not None else None)
    # The candidate count has only been correlated with the version-30 examples.
    facts_count: int | None = struct.unpack_from(
        "<I", data, header + (0x120 if version == 30 else 0x100) + layout_shift)[0]
    facts: list[dict[str, Any]] | None = (read_facts(data, buses, facts_count, earliest, base_mva,
                                                     groups[2] if groups is not None else None, version)
                                          if facts_count else list() if facts_count == 0 else None)
    dc_count: int | None = struct.unpack_from(
        "<I", data, header + (0xc4 if version == 30 else 0xa4) + layout_shift)[0]
    dc_lines: list[dict[str, Any]] | None = (read_two_terminal_dc(data, buses, dc_count, earliest, version)
                                              if dc_count else list() if dc_count == 0 else None)
    vsc_count: int | None = struct.unpack_from(
        "<I", data, header + (0x128 if version == 30 else 0x108) + layout_shift)[0]
    vsc_lines: list[dict[str, Any]] | None = (read_vsc_dc(data, buses, vsc_count, earliest, version)
                                               if vsc_count else list() if vsc_count == 0 else None)
    if vsc_lines is not None:
        for vsc_line in vsc_lines:
            for vsc_converter in vsc_line["converters"]:
                vsc_converter["active_power_mw"] = vsc_converter["active_power_pu"] * base_mva
                vsc_converter["reactive_power_mvar"] = vsc_converter["reactive_power_pu"] * base_mva
            for vsc_owner in vsc_line["ownership"]:
                vsc_owner_index: int = vsc_owner["stored_owner_index"]
                vsc_owner["owner"] = (groups[2][vsc_owner_index - 1]
                                      if groups is not None and 0 < vsc_owner_index <= len(groups[2]) else None)
    else:
        pass
    if switched_shunts is not None:
        for switched_shunt in switched_shunts:
            remote_index: int = switched_shunt["stored_remote_device_index"]
            if (switched_shunt["control_mode"] == 4 and vsc_lines is not None
                    and 0 < remote_index <= len(vsc_lines)):
                vsc: dict[str, Any] = vsc_lines[remote_index - 1]
                converter_matches: list[int] = [index + 1 for index, converter in enumerate(vsc["converters"])
                                                if converter["encoded_bus"] == switched_shunt["regulating_encoded_bus"]]
                if len(converter_matches) == 1:
                    switched_shunt["controlled_vsc_name"] = vsc["name"]
                    switched_shunt["controlled_vsc_converter"] = converter_matches[0]
                else:
                    pass
            elif (switched_shunt["control_mode"] == 6 and facts is not None
                  and 0 < remote_index <= len(facts)):
                facts_device: dict[str, Any] = facts[remote_index - 1]
                if facts_device["stored_record_index"] == remote_index:
                    switched_shunt["controlled_facts_name"] = facts_device["name"]
                else:
                    pass
            else:
                pass
    else:
        pass
    multi_dc_count: int | None = struct.unpack_from(
        "<I", data, header + (0xc8 if version == 30 else 0xa8) + layout_shift)[0]
    multi_dc: list[dict[str, Any]] | None = (read_multi_terminal_dc(data, buses, multi_dc_count, earliest, base_mva,
                                                                    allocation_limits[5], allocation_limits[6],
                                                                    allocation_limits[7])
                                              if multi_dc_count else list() if multi_dc_count == 0 else None)
    if multi_dc is not None and groups is not None:
        for network in multi_dc:
            network_buses: list[dict[str, Any]] | None = network["dc_buses"]
            if network_buses is not None:
                for dc_bus in network_buses:
                    dc_area: int = dc_bus["stored_area_index"]
                    dc_zone: int = dc_bus["stored_zone_index"]
                    dc_owner: int = dc_bus["stored_owner_index"]
                    dc_bus["area"] = groups[0][dc_area - 1]["number"] if 0 < dc_area <= len(groups[0]) else None
                    dc_bus["zone"] = groups[1][dc_zone - 1]["number"] if 0 < dc_zone <= len(groups[1]) else None
                    dc_bus["owner"] = groups[2][dc_owner - 1] if 0 < dc_owner <= len(groups[2]) else None
            else:
                pass
    else:
        pass
    induction_count: int | None = struct.unpack_from(
        "<I", data, header + (0x144 if version == 30 else 0x124) + layout_shift)[0]
    induction_machines: list[dict[str, Any]] | None = read_induction_machines(data, buses, induction_count, earliest, groups)
    # Preserve the distinction between no GNE records and an undecoded GNE table.
    gne_count: int | None = struct.unpack_from(
        "<I", data, header + (0x148 if version == 30 else 0x128) + layout_shift)[0]
    generic_network_elements: list[dict[str, Any]] | None = list() if gne_count == 0 else None
    generic_admittance: list[list[float]] | None = list() if gne_count == 0 else None
    generic_order: list[int] | None = list() if gne_count == 0 else None
    if gne_count is not None and gne_count > 0:
        generic_network_elements, generic_admittance, generic_order = read_generic_network_elements(
            data, buses, groups[2] if groups is not None else None, gne_count, version, earliest)
    else:
        pass
    if (version == 30 and logical_header_words[36] == 1 and substation_links == 0 and gne_count == 0
            and switch_result[1] is not None and generators is not None
            and switch_result[1] + 4 * generator_count <= len(data)):
        # With no intervening link or GNE arrays, ccnpnt follows the switch mapping.
        ccnpnt: tuple[int, ...] = struct.unpack_from(f"<{generator_count}i", data, switch_result[1])
        for generator in generators:
            generator["stored_ccnpnt"] = ccnpnt[generator["record_index"] - 1]
    else:
        pass
    multisection_count: int | None = struct.unpack_from(
        "<I", data, header + (0x108 if version == 30 else 0xe8) + layout_shift)[0]
    section_count: int | None = struct.unpack_from(
        "<I", data, header + (0x10c if version == 30 else 0xec) + layout_shift)[0]
    multisection_lines: list[dict[str, Any]] | None
    multisection_end: int | None
    multisection_lines, multisection_end = (read_multisection_lines(data, buses, branches, multisection_count,
                                                                   section_count, earliest)
                                              if multisection_count is not None and section_count is not None
                                              else (None, None))
    transaction_count: int | None = struct.unpack_from(
        "<I", data, header + (0x110 if version == 30 else 0xf0) + layout_shift)[0]
    transactions: list[dict[str, Any]] | None
    sequence_start: int | None
    nonconventional_earliest: int | None = None
    mutual_count: int | None = struct.unpack_from(
        "<I", data, header + (0xd0 if version == 30 else 0xb0) + layout_shift)[0]
    # The mutual-coupling descriptors are skipped when the sequence-data flag is zero.
    mutual_couplings: list[dict[str, Any]] | None = (
        list() if mutual_count == 0 and (version == 30 or sequence_flag == 0) else None)
    transactions, sequence_start = (read_area_transactions(data, groups[0] if groups is not None else None,
                                                           transaction_count, earliest)
                                    if transaction_count is not None else (None, None))
    if transaction_count == 0 and multisection_end is not None:
        sequence_start = multisection_end
    else:
        pass
    if version == 29 and transaction_count == 0 and multisection_end is not None:
        double_voltages: list[tuple[float, float]] | None = read_double_voltages(data, buses, multisection_end)
        if double_voltages is not None:
            # This region is voltage data, so it cannot also be the sequence table.
            sequence_start = None
            for bus_index, bus in enumerate(buses):
                real, imag = double_voltages[bus_index]
                bus["stored_voltage_double_real"] = real
                bus["stored_voltage_double_imag"] = imag
                bus["double_precision_voltage_pu"] = math.hypot(real, imag)
                bus["double_precision_angle_deg"] = math.degrees(math.atan2(imag, real))
        else:
            pass
    else:
        pass
    if (version == 30 and sequence_flag == 1 and transaction_count == 0 and multisection_count == 0
            and section_count == 0 and groups is not None and zero_impedance_flows is not None
            and generators is not None and generator_count > 0 and sequence_start is None):
        # The descriptor order anchors sequence arrays after the group and optional zero-flow arrays.
        candidate_start: int = groups[3] + 24 * (area_count + owner_count + zone_count) + 12 * area_count
        if zero_impedance_count:
            candidate_start += 4 * branch_count + 8 * zero_impedance_count
        else:
            pass
        candidate_codes_start: int = candidate_start + 40 * generator_count
        candidate_angles_start: int = (candidate_codes_start + generator_count + 3) & ~3
        if candidate_angles_start + 4 * generator_count <= len(data):
            candidate_values: tuple[float, ...] = struct.unpack_from(f"<{10 * generator_count}f", data, candidate_start)
            candidate_angles: tuple[float, ...] = struct.unpack_from(f"<{generator_count}f", data, candidate_angles_start)
            if (all(math.isfinite(value) and abs(value) < 1e12 for value in candidate_values)
                    and all(math.isfinite(value) and abs(value) <= 3600 for value in candidate_angles)):
                sequence_start = candidate_start
            else:
                pass
        else:
            pass
    else:
        pass
    sequence_start_anchored: bool = version == 30 and sequence_flag == 1 and sequence_start is not None
    if version == 30 and sequence_start is None and generators is not None:
        sequence_start = find_generator_sequence(data, generators, earliest)
    else:
        pass
    # Sequence arrays follow the aligned transaction identifiers in this observed layout.
    if sequence_start is not None and generators is not None and generator_count > 0:
        sequence_code_start: int = sequence_start + 40 * generator_count
        sequence_angle_start: int = (sequence_code_start + generator_count + 3) & ~3
        if sequence_angle_start + 4 * generator_count <= len(data):
            sequence_values: tuple[float, ...] = struct.unpack_from(f"<{10 * generator_count}f", data, sequence_start)
            sequence_codes: bytes = data[sequence_code_start:sequence_code_start + generator_count]
            sequence_angles: tuple[float, ...] = struct.unpack_from(f"<{generator_count}f", data, sequence_angle_start)
            if (all(math.isfinite(value) and abs(value) < 1e12 for value in sequence_values)
                    and (sequence_start_anchored or all(value in b"1234" for value in sequence_codes))
                    and all(math.isfinite(value) and abs(value) <= 3600 for value in sequence_angles)):
                for generator in generators:
                    index: int = generator["record_index"] - 1
                    generator["sequence_positive_resistance_pu"] = sequence_values[index]
                    generator["sequence_subtransient_reactance_pu"] = sequence_values[generator_count + index]
                    generator["sequence_transient_reactance_pu"] = sequence_values[2 * generator_count + index]
                    generator["sequence_synchronous_reactance_pu"] = sequence_values[3 * generator_count + index]
                    generator["sequence_negative_impedance_pu"] = list(sequence_values[4 * generator_count + 2 * index:
                                                                                       4 * generator_count + 2 * index + 2])
                    generator["sequence_zero_impedance_pu"] = list(sequence_values[6 * generator_count + 2 * index:
                                                                                   6 * generator_count + 2 * index + 2])
                    generator["sequence_grounding_impedance_pu"] = list(sequence_values[8 * generator_count + 2 * index:
                                                                                        8 * generator_count + 2 * index + 2])
                    generator["stored_sequence_grounding_code"] = chr(sequence_codes[index])
                    generator["sequence_grounding_code"] = (sequence_codes[index] - 48
                                                              if sequence_codes[index] in b"1234" else None)
                    generator["sequence_reference_angle_degrees"] = sequence_angles[index]
                # Load and fixed-shunt sequence arrays follow generator sequence data.
                sequence_load_start: int = sequence_angle_start + 4 * generator_count
                sequence_fixed_start: int = (sequence_load_start + 17 * load_count + 3) & ~3
                if sequence_fixed_start + 8 * shunt_count <= len(data):
                    sequence_load_values: tuple[float, ...] = struct.unpack_from(
                        f"<{4 * load_count}f", data, sequence_load_start)
                    load_grounding_codes: bytes = data[sequence_load_start + 16 * load_count:
                                                        sequence_load_start + 17 * load_count]
                    sequence_fixed_values: tuple[float, ...] = struct.unpack_from(
                        f"<{2 * shunt_count}f", data, sequence_fixed_start)
                    if len(sequence_load_values) == 4 * load_count and len(sequence_fixed_values) == 2 * shunt_count:
                        if loads is not None:
                            for load in loads:
                                load_index = load["record_index"] - 1
                                negative_offset: int = 2 * load_index
                                zero_offset: int = 2 * load_count + 2 * load_index
                                load["negative_sequence_power_pu"] = [
                                    value if math.isfinite(value) else None
                                    for value in sequence_load_values[negative_offset:negative_offset + 2]]
                                load["zero_sequence_power_pu"] = [
                                    value if math.isfinite(value) else None
                                    for value in sequence_load_values[zero_offset:zero_offset + 2]]
                                if any(not math.isfinite(sequence_load_values[offset])
                                       for offset in (negative_offset, negative_offset + 1, zero_offset, zero_offset + 1)):
                                    load["stored_sequence_nonfinite_bits"] = [
                                        struct.unpack_from("<I", data, sequence_load_start + 4 * offset)[0]
                                        if not math.isfinite(sequence_load_values[offset]) else None
                                        for offset in (negative_offset, negative_offset + 1, zero_offset, zero_offset + 1)]
                                else:
                                    pass
                                grounding_code: int = load_grounding_codes[load_index]
                                load["stored_sequence_grounding_code"] = chr(grounding_code)
                                load["sequence_grounding_code"] = grounding_code - 48 if grounding_code in b"012" else None
                        else:
                            pass
                        if fixed_shunts is not None:
                            for fixed_shunt in fixed_shunts:
                                fixed_index: int = fixed_shunt["record_index"] - 1
                                fixed_shunt["zero_sequence_admittance_pu"] = [
                                    value if math.isfinite(value) else None
                                    for value in sequence_fixed_values[2 * fixed_index:2 * fixed_index + 2]]
                                if any(not math.isfinite(value) for value in sequence_fixed_values[
                                        2 * fixed_index:2 * fixed_index + 2]):
                                    fixed_shunt["stored_zero_sequence_nonfinite_bits"] = [
                                        struct.unpack_from("<I", data, sequence_fixed_start + 4 * offset)[0]
                                        if not math.isfinite(sequence_fixed_values[offset]) else None
                                        for offset in (2 * fixed_index, 2 * fixed_index + 1)]
                                else:
                                    pass
                        else:
                            pass
                        # Two-winding sequence arrays follow the fixed-shunt values.
                        sequence_transformer_start: int = sequence_fixed_start + 8 * shunt_count
                        sequence_transformer_end: int = sequence_transformer_start + 44 * transformer_count
                        if transformers is not None and sequence_transformer_end <= len(data):
                            connection_codes: tuple[int, ...] = struct.unpack_from(
                                f"<{transformer_count}I", data, sequence_transformer_start)
                            transformer_sequence_values: tuple[float, ...] = struct.unpack_from(
                                f"<{10 * transformer_count}f", data,
                                sequence_transformer_start + 4 * transformer_count)
                            if all(math.isfinite(value) for value in transformer_sequence_values):
                                for transformer in transformers:
                                    transformer_index: int = transformer["record_index"] - 1
                                    ground_index: int = 4 * transformer_index
                                    series_index: int = 4 * transformer_count + 4 * transformer_index
                                    neutral_index: int = 8 * transformer_count + 2 * transformer_index
                                    transformer["sequence_connection_code"] = connection_codes[transformer_index]
                                    transformer["sequence_ground_impedances_pu"] = [
                                        list(transformer_sequence_values[ground_index:ground_index + 2]),
                                        list(transformer_sequence_values[ground_index + 2:ground_index + 4])]
                                    transformer["sequence_series_impedances_pu"] = [
                                        list(transformer_sequence_values[series_index:series_index + 2]),
                                        list(transformer_sequence_values[series_index + 2:series_index + 4])]
                                    transformer["sequence_neutral_impedance_pu"] = list(
                                        transformer_sequence_values[neutral_index:neutral_index + 2])
                                # Three-winding groups have separate three-terminal arrays.
                                three_sequence_start: int = sequence_transformer_end
                                three_sequence_end: int = three_sequence_start + 60 * three_winding_count
                                if three_winding is not None and three_sequence_end <= len(data):
                                    three_codes: tuple[int, ...] = struct.unpack_from(
                                        f"<{three_winding_count}I", data, three_sequence_start)
                                    three_values: tuple[float, ...] = struct.unpack_from(
                                        f"<{14 * three_winding_count}f", data,
                                        three_sequence_start + 4 * three_winding_count)
                                    if all(math.isfinite(value) for value in three_values):
                                        for three_transformer in three_winding:
                                            three_stored_index: int | None = three_transformer.get(
                                                "stored_three_winding_index", None)
                                            if three_stored_index is not None and 0 < three_stored_index <= three_winding_count:
                                                three_index: int = three_stored_index - 1
                                                three_ground: int = 6 * three_index
                                                three_series: int = 6 * three_winding_count + 6 * three_index
                                                three_neutral: int = 12 * three_winding_count + 2 * three_index
                                                three_transformer["sequence_connection_code"] = three_codes[three_index]
                                                three_transformer["sequence_ground_impedances_pu"] = [
                                                    list(three_values[three_ground + 2 * winding:
                                                                      three_ground + 2 * winding + 2])
                                                    for winding in range(3)]
                                                three_transformer["sequence_series_impedances_pu"] = [
                                                    list(three_values[three_series + 2 * winding:
                                                                      three_series + 2 * winding + 2])
                                                    for winding in range(3)]
                                                three_transformer["sequence_neutral_impedance_pu"] = list(
                                                    three_values[three_neutral:three_neutral + 2])
                                            else:
                                                pass
                                        # Induction-machine sequence parameters follow the three-winding arrays.
                                        if induction_machines is not None and induction_count is not None:
                                            induction_end: int = three_sequence_end + 40 * induction_count
                                            if induction_end <= len(data):
                                                induction_sequence: tuple[float, ...] = struct.unpack_from(
                                                    f"<{10 * induction_count}f", data, three_sequence_end)
                                                if all(math.isfinite(value) for value in induction_sequence):
                                                    for machine in induction_machines:
                                                        machine_index: int = machine["record_index"] - 1
                                                        machine["sequence_locked_rotor_ratio"] = induction_sequence[machine_index]
                                                        machine["sequence_resistance_reactance_ratio"] = induction_sequence[
                                                            induction_count + machine_index]
                                                        machine["sequence_transient_locked_rotor_ratio"] = induction_sequence[
                                                            2 * induction_count + machine_index]
                                                        machine["sequence_transient_resistance_reactance_ratio"] = induction_sequence[
                                                            3 * induction_count + machine_index]
                                                        machine["sequence_negative_locked_rotor_ratio"] = induction_sequence[
                                                            4 * induction_count + machine_index]
                                                        machine["sequence_negative_resistance_reactance_ratio"] = induction_sequence[
                                                            5 * induction_count + machine_index]
                                                        machine["candidate_sequence_grounding_impedance_code"] = (
                                                            machine["stored_flags"] >> 19) & 3
                                                        machine["candidate_sequence_grounded"] = bool(
                                                            (machine["stored_flags"] >> 22) & 1)
                                                        machine["sequence_zero_impedance_pu"] = list(induction_sequence[
                                                            6 * induction_count + 2 * machine_index:
                                                            6 * induction_count + 2 * machine_index + 2])
                                                        machine["stored_sequence_ground_impedance_pu"] = list(induction_sequence[
                                                            8 * induction_count + 2 * machine_index:
                                                            8 * induction_count + 2 * machine_index + 2])
                                                    branch_sequence_start: int | None = None
                                                    if version == 30 and mutual_count is not None:
                                                        mutual_couplings, branch_sequence_start = read_mutual_couplings(
                                                            data, buses, branches, induction_end, mutual_count)
                                                    else:
                                                        pass
                                                    # Branch sequence arrays follow a uniquely identified coupling table.
                                                    if branch_sequence_start is not None and branches is not None:
                                                        branch_sequence_end: int = branch_sequence_start + 28 * branch_count
                                                        if branch_sequence_end <= len(data):
                                                            branch_sequence_values: tuple[float, ...] = struct.unpack_from(
                                                                f"<{7 * branch_count}f", data, branch_sequence_start)
                                                            if all(math.isfinite(value) for value in branch_sequence_values):
                                                                for branch in branches:
                                                                    branch_index: int = branch["record_index"] - 1
                                                                    series_admittance: complex = complex(
                                                                        branch_sequence_values[2 * branch_index],
                                                                        branch_sequence_values[2 * branch_index + 1])
                                                                    terminal_start: int = 3 * branch_count + 4 * branch_index
                                                                    branch["stored_zero_sequence_series_admittance_pu"] = [
                                                                        series_admittance.real, series_admittance.imag]
                                                                    if series_admittance != 0:
                                                                        impedance: complex = -1 / series_admittance
                                                                        branch["zero_sequence_series_impedance_pu"] = [
                                                                            impedance.real, impedance.imag]
                                                                    else:
                                                                        branch["zero_sequence_series_impedance_pu"] = None
                                                                    branch["zero_sequence_charging_pu"] = 2 * branch_sequence_values[
                                                                        2 * branch_count + branch_index]
                                                                    branch["zero_sequence_from_shunt_pu"] = list(
                                                                        branch_sequence_values[terminal_start:terminal_start + 2])
                                                                    branch["zero_sequence_to_shunt_pu"] = list(
                                                                        branch_sequence_values[terminal_start + 2:terminal_start + 4])
                                                                # MOV current and compensation type follow the branch sequence arrays.
                                                                if branch_sequence_end + 5 * branch_count <= len(data):
                                                                    mov_currents: tuple[float, ...] = struct.unpack_from(
                                                                        f"<{branch_count}f", data, branch_sequence_end)
                                                                    compensation_codes: bytes = data[
                                                                        branch_sequence_end + 4 * branch_count:
                                                                        branch_sequence_end + 5 * branch_count]
                                                                    nonconventional_earliest = (branch_sequence_end + 5 * branch_count + 3) & ~3
                                                                    buses_by_encoded: dict[int, dict[str, Any]] = {
                                                                        bus["encoded_number"]: bus for bus in buses}
                                                                    for branch in branches:
                                                                        branch_index = branch["record_index"] - 1
                                                                        current: float = mov_currents[branch_index]
                                                                        code: int = compensation_codes[branch_index]
                                                                        branch["stored_mov_current_pu"] = current if math.isfinite(current) else None
                                                                        if not math.isfinite(current):
                                                                            branch["stored_mov_current_nonfinite_bits"] = struct.unpack_from(
                                                                                "<I", data, branch_sequence_end + 4 * branch_index)[0]
                                                                        else:
                                                                            pass
                                                                        branch["stored_series_compensation_code"] = chr(code)
                                                                        branch["series_compensation_type"] = code - 48 if 48 <= code <= 57 else None
                                                                        from_bus: dict[str, Any] | None = buses_by_encoded.get(
                                                                            branch["from_encoded_bus"], None)
                                                                        if (math.isfinite(current) and from_bus is not None
                                                                                and from_bus["base_kv"] > 0):
                                                                            branch["mov_current_ka"] = (
                                                                                current * base_mva /
                                                                                (math.sqrt(3.0) * from_bus["base_kv"]))
                                                                        else:
                                                                            branch["mov_current_ka"] = None
                                                                else:
                                                                    pass
                                                            else:
                                                                pass
                                                        else:
                                                            pass
                                                    else:
                                                        pass
                                                else:
                                                    pass
                                            else:
                                                pass
                                        else:
                                            pass
                                    else:
                                        pass
                                else:
                                    pass
                            else:
                                pass
                        else:
                            pass
                    else:
                        pass
                else:
                    pass
            else:
                pass
        else:
            pass
    else:
        pass
    # The fixed Ncstbl arrays immediately follow branch sequence data when no breaker table intervenes.
    ncs_descriptor_gate: int | None = struct.unpack_from(
        "<I", data, header + (0x15c if version == 30 else 0x13c) + layout_shift)[0]
    breaker_descriptor_gate: int | None = struct.unpack_from(
        "<I", data, header + (0x158 if version == 30 else 0x138) + layout_shift)[0]
    breaker_records: list[dict[str, Any]] | None = list() if breaker_descriptor_gate == 0 else None
    ncs_start: int | None = nonconventional_earliest
    if breaker_descriptor_gate and nonconventional_earliest is not None:
        breaker_count: int = breaker_descriptor_gate
        breaker_start: int = nonconventional_earliest
        breaker_id_start: int = breaker_start + 4 * count + 24 * breaker_count
        breaker_names_start: int = (breaker_id_start + 2 * breaker_count + 3) & ~3
        breaker_end: int = breaker_names_start + 12 * breaker_count
        if breaker_end <= len(data):
            breaker_bus_indices: tuple[int, ...] = struct.unpack_from(f"<{count}I", data, breaker_start)
            breaker_flags: tuple[int, ...] = struct.unpack_from(f"<{breaker_count}I", data,
                                                               breaker_start + 4 * count)
            breaker_values: tuple[float, ...] = struct.unpack_from(f"<{5 * breaker_count}f", data,
                                                                    breaker_start + 4 * count + 4 * breaker_count)
            breaker_ids: bytes = data[breaker_id_start:breaker_id_start + 2 * breaker_count]
            breaker_names: bytes = data[breaker_names_start:breaker_end]
            if (all(math.isfinite(value) for value in breaker_values)
                    and all(32 <= value <= 126 or value >= 128 for value in breaker_ids + breaker_names)):
                breaker_records = list()
                for index in range(breaker_count):
                    breaker_records.append(dict(record_index=index + 1, stored_flags=breaker_flags[index],
                                                stored_interrupting=breaker_values[index],
                                                stored_rating=breaker_values[breaker_count + index],
                                                stored_momentary=breaker_values[2 * breaker_count + index],
                                                stored_brprtm_values=list(breaker_values[
                                                    3 * breaker_count + 2 * index:3 * breaker_count + 2 * index + 2]),
                                                id=breaker_ids[2 * index:2 * index + 2].decode("latin-1").strip(" "),
                                                name=breaker_names[12 * index:12 * index + 12].decode("latin-1").rstrip(" ")))
                for index in range(count):
                    buses[index]["stored_breaker_index"] = breaker_bus_indices[index]
                ncs_start = breaker_end
            else:
                ncs_start = None
        else:
            ncs_start = None
    else:
        pass
    ncs_arrays_recovered: bool = False
    if (ncs_descriptor_gate and ncs_start is not None
            and generators is not None and ncs_start + 76 * generator_count <= len(data)):
        ncs_points: tuple[int, ...] = struct.unpack_from(f"<{generator_count}i", data, ncs_start)
        ncs_times: tuple[float, ...] = struct.unpack_from(f"<{6 * generator_count}f", data,
                                                           ncs_start + 4 * generator_count)
        ncs_factors: tuple[float, ...] = struct.unpack_from(f"<{12 * generator_count}f", data,
                                                             ncs_start + 28 * generator_count)
        if (all(-1 <= value <= 6 for value in ncs_points)
                and all(math.isfinite(value) for value in ncs_times + ncs_factors)):
            for generator in generators:
                ncs_index: int = generator["record_index"] - 1
                generator["stored_ncs_point_count"] = ncs_points[ncs_index]
                generator["stored_ncs_times"] = list(ncs_times[6 * ncs_index:6 * ncs_index + 6])
                generator["stored_ncs_factor_components"] = [
                    list(ncs_factors[12 * ncs_index + 2 * index:12 * ncs_index + 2 * index + 2])
                    for index in range(6)]
                if ncs_points[ncs_index] >= 0:
                    generator["ncs_time_characteristic_points"] = [
                        dict(time=ncs_times[6 * ncs_index + index],
                             active_factor=ncs_factors[12 * ncs_index + 2 * index],
                             reactive_factor=ncs_factors[12 * ncs_index + 2 * index + 1])
                        for index in range(ncs_points[ncs_index])]
                else:
                    pass
            ncs_arrays_recovered = True
        else:
            pass
    else:
        pass
    # The OPF descriptor group follows the fixed sequence and optional NCS arrays.
    opf_flag: int = logical_header_words[7]
    opf_header: dict[str, Any] | None = None
    opf_details: dict[str, Any] | None = None
    opf_descriptor_end: int | None = None
    opf_start: int | None = ncs_start
    if ncs_descriptor_gate:
        opf_start = ncs_start + 76 * generator_count if ncs_start is not None and ncs_arrays_recovered else None
    else:
        pass
    if opf_flag == 1 and opf_start is not None and opf_start + 268 + 28 * count <= len(data):
        opf_real: tuple[float, ...] = struct.unpack_from("<17f", data, opf_start)
        opf_integer: tuple[int, ...] = struct.unpack_from("<19i", data, opf_start + 68)
        opf_logical: tuple[int, ...] = struct.unpack_from("<31i", data, opf_start + 144)
        opf_bus_start: int = opf_start + 268
        opf_bus_values: tuple[float, ...] = struct.unpack_from(f"<{4 * count}f", data, opf_bus_start)
        opf_limit_types: tuple[int, ...] = struct.unpack_from(f"<{count}i", data, opf_bus_start + 16 * count)
        opf_rhs: tuple[float, ...] = struct.unpack_from(f"<{count}f", data, opf_bus_start + 20 * count)
        opf_bus_variables: tuple[int, ...] = struct.unpack_from(f"<{count}i", data, opf_bus_start + 24 * count)
        if all(value in (0, 1) for value in opf_logical):
            opf_header = dict(stored_real_words=[value if math.isfinite(value) else None for value in opf_real],
                              stored_integer_words=list(opf_integer), stored_logical_words=list(opf_logical),
                              stored_real_nonfinite_bits=[struct.unpack_from("<I", data, opf_start + 4 * index)[0]
                                                          if not math.isfinite(value) else None
                                                          for index, value in enumerate(opf_real)])
            for index, bus in enumerate(buses):
                # Retain independent bus columns even when one float is non-finite.
                for column, name in enumerate(("bvmax", "bvmin", "bvmxe", "bvmne", "rhslv")):
                    value: float = opf_rhs[index] if name == "rhslv" else opf_bus_values[column * count + index]
                    offset: int = opf_bus_start + 4 * ((5 if name == "rhslv" else column) * count + index)
                    bus[f"stored_opf_{name}"] = value if math.isfinite(value) else None
                    if not math.isfinite(value):
                        bus[f"stored_opf_{name}_bits"] = struct.unpack_from("<I", data, offset)[0]
                    else:
                        pass
                bus["stored_opf_lmvtyp"] = opf_limit_types[index]
                bus["stored_opf_bvar"] = opf_bus_variables[index]
            # Descriptor counts come from the OPF integer header's staging copy.
            variable_count: int = opf_integer[2]
            load_table_count: int = opf_integer[3]
            generator_table_count: int = opf_integer[4]
            mcnptr_count: int = opf_integer[5]
            rcmac_count: int = opf_integer[6]
            brlin_count: int = opf_integer[7]
            cost_table_count: int = opf_integer[8]
            cost_point_count: int = opf_integer[9]
            reserve_link_count: int = opf_integer[11]
            branch_flow_count: int = opf_integer[12]
            interface_count: int = opf_integer[13]
            interface_link_count: int = opf_integer[14]
            equation_count: int = opf_integer[15]
            equation_term_count: int = opf_integer[16]
            opf_sections: tuple[tuple[int, tuple[tuple[str, str], ...]], ...] = (
                (variable_count, (("Vrnext", "i"), ("Varid", "s"), ("Varadd", "f"), ("Varmax", "f"),
                                  ("Varmin", "f"), ("Varcst", "f"), ("Vrcstp", "i"), ("Varst", "i"), ("Vrcstb", "i"))),
                (load_count, (("Bsldtb", "i"),)),
                (load_table_count, (("Ebsltb", "i"), ("Ldmult", "f"), ("Ldmaxm", "f"), ("Ldminm", "f"),
                                    ("Ldratm", "f"), ("Mxratm", "f"), ("Mnratm", "f"), ("Ldcst", "f"),
                                    ("Ldcstp", "i"), ("Ldtbst", "i"), ("Ldcstb", "i"))),
                (generator_count, (("Dispch", "f"), ("Gentbl", "i"))),
                (generator_table_count, (("Epgtb", "i"), ("Mxpdsp", "f"), ("Mnpdsp", "f"), ("Pgncst", "f"),
                                         ("Pgcstp", "i"), ("Pgnst", "i"), ("Pgcstb", "i"))),
                (mcnptr_count, (("Mcnptr", "i"), ("Rtramp", "f"), ("Rtcapa", "f"))),
                (rcmac_count, (("Rcmac", "i"), ("Xdsyn", "f"), ("Ismax", "f"), ("Rpflg", "f"),
                               ("Rpfle", "f"), ("Qmax0", "f"), ("Rcstat", "i"))),
                (brlin_count, (("Brlin", "i"), ("Rctmlt", "f"), ("Mxrctm", "f"), ("Mnrctm", "f"),
                               ("Brncst", "f"), ("Brcstp", "i"), ("Brnst", "i"), ("Brcstb", "i"))),
                (cost_table_count, (("Tblnum", "i"), ("Tbltyp", "i"), ("Tbllbl", "t"), ("Tblcst", "f"),
                                    ("Numprs", "i"), ("Tblptr", "i"))),
                (cost_point_count, (("Tblprs", "c"),)),
                (15, (("Rtlimt", "f"), ("Period", "f"), ("Rsts", "i"), ("Rsfrst", "i"))),
                (reserve_link_count, (("Rsnext", "i"), ("Rsvunt", "i"))),
                (branch_flow_count, (("Bfllin", "i"), ("Brflid", "u"), ("Nmflmx", "f"), ("Nmflmn", "f"),
                                     ("Emrlmx", "f"), ("Emflmn", "f"), ("Flwtyp", "i"), ("Fllmtp", "i"),
                                     ("Flslv", "f"))),
                (interface_count, (("Inflid", "i"), ("Intlbl", "l"), ("Intfmx", "f"), ("Intfmn", "f"),
                                   ("Ifltyp", "i"), ("Ifllmt", "i"), ("Intfsl", "i"), ("Intptr", "i"))),
                (interface_link_count, (("Intnxt", "i"), ("Infbrn", "i"))),
                (equation_count, (("Ceqnid", "i"), ("Eqnlbl", "t"), ("Cslkmx", "f"), ("Cslkmn", "f"),
                                  ("Eqnptr", "i"))),
                (equation_term_count, (("Eqnnxt", "i"), ("Eqntyp", "i"), ("Eqnseq", "i"), ("Coeffc", "f"))),
                (dc_count if dc_count is not None else -1, (("Dcflmx", "f"), ("Dcflmn", "f"),
                                                            ("Dcvtmx", "f"), ("Dcvtmn", "f"))),
                (brlin_count, (("Brnominalx", "f"),)))
            opf_columns: dict[str, Any] = dict()
            opf_nonfinite_bits: dict[str, list[int | None]] = dict()
            opf_cursor: int = opf_bus_start + 28 * count
            opf_detail_valid: bool = True
            for opf_section_count, descriptors in opf_sections:
                if not 0 <= opf_section_count <= len(data) // 4:
                    opf_detail_valid = False
                else:
                    pass
                for descriptor, kind in descriptors:
                    width: int = (((2 * opf_section_count + 3) & ~3) if kind == "s" else
                                  ((opf_section_count + 3) & ~3) if kind == "u" else
                                  12 * opf_section_count if kind == "t" else
                                  32 * opf_section_count if kind == "l" else
                                  8 * opf_section_count if kind == "c" else 4 * opf_section_count)
                    if opf_detail_valid and opf_cursor + width <= len(data):
                        if kind in ("s", "t", "u", "l"):
                            string_width: int = 2 if kind == "s" else 1 if kind == "u" else 32 if kind == "l" else 12
                            opf_columns[descriptor] = [data[opf_cursor + string_width * index:
                                                            opf_cursor + string_width * (index + 1)]
                                                       .decode("latin-1").strip(" ") for index in range(opf_section_count)]
                        else:
                            numeric_count: int = 2 * opf_section_count if kind == "c" else opf_section_count
                            numeric_kind: str = "f" if kind == "c" else kind
                            column: tuple[Any, ...] = struct.unpack_from(f"<{numeric_count}{numeric_kind}", data, opf_cursor)
                            if numeric_kind == "f":
                                if any(not math.isfinite(value) for value in column):
                                    opf_nonfinite_bits[descriptor] = [
                                        struct.unpack_from("<I", data, opf_cursor + 4 * index)[0]
                                        if not math.isfinite(value) else None for index, value in enumerate(column)]
                                else:
                                    pass
                                finite_column: list[Any] = [value if math.isfinite(value) else None for value in column]
                            else:
                                finite_column = list(column)
                            opf_columns[descriptor] = ([finite_column[2 * index:2 * index + 2]
                                                        for index in range(opf_section_count)]
                                                       if kind == "c" else finite_column)
                        opf_cursor += width
                    else:
                        opf_detail_valid = False
            if opf_detail_valid:
                opf_descriptor_end = opf_cursor
                opf_details = dict(
                    variables=[{descriptor: opf_columns[descriptor][index]
                                for descriptor, _ in opf_sections[0][1]} for index in range(variable_count)],
                    load_tables=[{descriptor: opf_columns[descriptor][index]
                                  for descriptor, _ in opf_sections[2][1]} for index in range(load_table_count)],
                    generator_tables=[{descriptor: opf_columns[descriptor][index]
                                       for descriptor, _ in opf_sections[4][1]} for index in range(generator_table_count)],
                    mcnptr_records=[{descriptor: opf_columns[descriptor][index]
                                     for descriptor, _ in opf_sections[5][1]} for index in range(mcnptr_count)],
                    rcmac_records=[{descriptor: opf_columns[descriptor][index]
                                    for descriptor, _ in opf_sections[6][1]} for index in range(rcmac_count)],
                    brlin_records=[{descriptor: opf_columns[descriptor][index]
                                    for descriptor, _ in opf_sections[7][1]} for index in range(brlin_count)],
                    cost_tables=[{descriptor: opf_columns[descriptor][index]
                                  for descriptor, _ in opf_sections[8][1]} for index in range(cost_table_count)],
                    stored_cost_table_points=opf_columns["Tblprs"],
                    reserve_requirements=[{descriptor: opf_columns[descriptor][index]
                                           for descriptor, _ in opf_sections[10][1]} for index in range(15)],
                    reserve_unit_links=[{descriptor: opf_columns[descriptor][index]
                                         for descriptor, _ in opf_sections[11][1]} for index in range(reserve_link_count)],
                    branch_flow_limits=[{descriptor: opf_columns[descriptor][index]
                                         for descriptor, _ in opf_sections[12][1]} for index in range(branch_flow_count)],
                    interfaces=[{descriptor: opf_columns[descriptor][index]
                                 for descriptor, _ in opf_sections[13][1]} for index in range(interface_count)],
                    interface_branch_links=[{descriptor: opf_columns[descriptor][index]
                                             for descriptor, _ in opf_sections[14][1]} for index in range(interface_link_count)],
                    constraint_equations=[{descriptor: opf_columns[descriptor][index]
                                           for descriptor, _ in opf_sections[15][1]} for index in range(equation_count)],
                    constraint_terms=[{descriptor: opf_columns[descriptor][index]
                                       for descriptor, _ in opf_sections[16][1]} for index in range(equation_term_count)],
                    two_terminal_dc_limits=[{descriptor: opf_columns[descriptor][index]
                                             for descriptor, _ in opf_sections[17][1]}
                                            for index in range(dc_count if dc_count is not None else 0)],
                    stored_nonfinite_bits=opf_nonfinite_bits)
                for index, record in enumerate(opf_details["brlin_records"]):
                    record["Brnominalx"] = opf_columns["Brnominalx"][index]
                for table in opf_details["cost_tables"]:
                    point_start: int = table["Tblptr"] - 1
                    point_count: int = table["Numprs"]
                    if 0 <= point_start <= cost_point_count and 0 <= point_count <= cost_point_count - point_start:
                        table["stored_points"] = opf_columns["Tblprs"][point_start:point_start + point_count]
                    else:
                        table["stored_points"] = None
                # Preserve pointers and add candidate links only when their targets exist.
                for table in opf_details["generator_tables"]:
                    cost_index: int = table["Pgcstb"]
                    table["candidate_cost_table"] = (opf_details["cost_tables"][cost_index - 1]
                                                     if 0 < cost_index <= cost_table_count else None)
                generator_by_record: dict[int, dict[str, Any]] = ({item["record_index"]: item for item in generators}
                                                                  if generators is not None else dict())
                for records in (opf_details["mcnptr_records"], opf_details["rcmac_records"]):
                    for record in records:
                        machine_index: int = record["Mcnptr"] if "Mcnptr" in record else record["Rcmac"]
                        machine: dict[str, Any] | None = generator_by_record.get(machine_index, None)
                        record["candidate_generator"] = (dict(bus_number=machine["bus_number"], id=machine["id"],
                                                              record_index=machine_index) if machine is not None else None)
                branch_by_record: dict[int, dict[str, Any]] = ({item["record_index"]: item for item in branches}
                                                               if branches is not None else dict())
                for records in (opf_details["branch_flow_limits"], opf_details["interface_branch_links"]):
                    for record in records:
                        signed_index: int = record["Bfllin"] if "Bfllin" in record else record["Infbrn"]
                        linked_branch: dict[str, Any] | None = branch_by_record.get(abs(signed_index), None)
                        record["candidate_branch"] = (dict(record_index=abs(signed_index),
                                                           from_bus=linked_branch["from_bus"] if signed_index > 0 else linked_branch["to_bus"],
                                                           to_bus=linked_branch["to_bus"] if signed_index > 0 else linked_branch["from_bus"],
                                                           id=linked_branch["id"]) if linked_branch is not None else None)
                if loads is not None:
                    for load in loads:
                        load["stored_opf_bsldtb"] = opf_columns["Bsldtb"][load["record_index"] - 1]
                else:
                    pass
                if generators is not None:
                    for generator in generators:
                        generator_index: int = generator["record_index"] - 1
                        generator["stored_opf_dispch"] = opf_columns["Dispch"][generator_index]
                        generator["stored_opf_gentbl"] = opf_columns["Gentbl"][generator_index]
                        table_index: int = opf_columns["Gentbl"][generator_index]
                        generator["candidate_opf_generator_table"] = (
                            opf_details["generator_tables"][table_index - 1]
                            if 0 < table_index <= generator_table_count else None)
                else:
                    pass
            else:
                # Retain columns that were completely read before the first invalid section.
                opf_details = dict(stored_completed_columns=opf_columns, stored_nonfinite_bits=opf_nonfinite_bits)
        else:
            pass
    else:
        pass
    # LILL30 stores original network code arrays after the optional OPF descriptors.
    original_codes: dict[str, Any] | None = None
    original_start: int | None = (opf_start if opf_flag == 0 else opf_descriptor_end if opf_flag == 1 else None)
    if (version == 30 and original_start is None and sequence_flag == 0 and opf_flag == 0
            and transaction_count == 0 and multisection_count == 0 and section_count == 0
            and groups is not None and zero_impedance_flows is not None):
        # No intervening sequence or OPF arrays exist after the group and zero-flow descriptors.
        original_start = groups[3] + 24 * (area_count + owner_count + zone_count) + 12 * area_count
        if zero_impedance_count:
            original_start += 4 * branch_count + 8 * zero_impedance_count
        else:
            pass
    else:
        pass
    if (version == 30 and original_start is not None and vsc_count is not None and dc_count is not None
            and multi_dc_count is not None and facts_count is not None):
        original_count: int = count + branch_count + 3 * vsc_count + dc_count + multi_dc_count + facts_count
        if original_count <= (len(data) - original_start) // 4:
            original_words: tuple[int, ...] = struct.unpack_from(f"<{original_count}i", data, original_start)
            for index, bus in enumerate(buses):
                bus["stored_original_jcode"] = original_words[index]
            if branches is not None:
                for branch in branches:
                    branch["stored_original_icom"] = original_words[count + branch["record_index"] - 1]
            else:
                pass
            original_cursor: int = count + branch_count
            original_codes = dict(
                bus_codes=list(original_words[:count]),
                branch_codes=list(original_words[count:count + branch_count]),
                vsc_modes=list(original_words[original_cursor:original_cursor + vsc_count]),
                vsc_converter_types=list(original_words[original_cursor + vsc_count:original_cursor + 3 * vsc_count]),
                two_terminal_dc_modes=list(original_words[original_cursor + 3 * vsc_count:
                                                          original_cursor + 3 * vsc_count + dc_count]),
                multi_terminal_dc_modes=list(original_words[original_cursor + 3 * vsc_count + dc_count:
                                                            original_cursor + 3 * vsc_count + dc_count + multi_dc_count]),
                facts_statuses=list(original_words[original_cursor + 3 * vsc_count + dc_count + multi_dc_count:]))
            # Candidate associations follow the equipment tables' observed stored order.
            if vsc_lines is not None and len(vsc_lines) == vsc_count:
                for index, line in enumerate(vsc_lines):
                    line["candidate_stored_original_mode"] = original_codes["vsc_modes"][index]
                    if len(line["converters"]) == 2:
                        for terminal, converter in enumerate(line["converters"]):
                            converter["candidate_stored_original_type"] = original_codes["vsc_converter_types"][2 * index + terminal]
                    else:
                        pass
            else:
                pass
            if dc_lines is not None and len(dc_lines) == dc_count:
                for index, line in enumerate(dc_lines):
                    line["candidate_stored_original_mode"] = original_codes["two_terminal_dc_modes"][index]
            else:
                pass
            if multi_dc is not None and len(multi_dc) == multi_dc_count:
                for index, network in enumerate(multi_dc):
                    network["candidate_stored_original_mode"] = original_codes["multi_terminal_dc_modes"][index]
            else:
                pass
            if facts is not None and len(facts) == facts_count:
                for index, device in enumerate(facts):
                    device["candidate_stored_original_status"] = original_codes["facts_statuses"][index]
            else:
                pass
        else:
            pass
    else:
        pass
    # A unique exact match is useful evidence, but original codes can differ from current values.
    candidate_original_codes: dict[str, Any] | None = None
    if (version == 30 and original_codes is None and branches is not None and vsc_count is not None
            and dc_count is not None and multi_dc_count is not None and facts_count is not None):
        branch_statuses: list[int] = [0] * branch_count
        for branch in branches:
            branch_statuses[branch["record_index"] - 1] = branch["status"]
        candidate_bus_codes: list[int] = [abs(bus["internal_type"]) for bus in buses]
        candidate_pattern: bytes = struct.pack(f"<{count + branch_count}i", *candidate_bus_codes, *branch_statuses)
        candidate_position: int = data.find(candidate_pattern, earliest)
        following_count: int = 3 * vsc_count + dc_count + multi_dc_count + facts_count
        if (candidate_position >= 0 and candidate_position % 4 == 0
                and data.find(candidate_pattern, candidate_position + 1) < 0
                and candidate_position + len(candidate_pattern) + 4 * following_count <= len(data)):
            following: tuple[int, ...] = struct.unpack_from(f"<{following_count}i", data,
                                                            candidate_position + len(candidate_pattern))
            candidate_original_codes = dict(
                detection="unique_match_to_absolute_current_bus_codes_and_branch_statuses",
                bus_codes=candidate_bus_codes, branch_codes=branch_statuses,
                vsc_modes=list(following[:vsc_count]),
                vsc_converter_types=list(following[vsc_count:3 * vsc_count]),
                two_terminal_dc_modes=list(following[3 * vsc_count:3 * vsc_count + dc_count]),
                multi_terminal_dc_modes=list(following[3 * vsc_count + dc_count:
                                                      3 * vsc_count + dc_count + multi_dc_count]),
                facts_statuses=list(following[3 * vsc_count + dc_count + multi_dc_count:]))
        else:
            pass
    else:
        pass
    nonconventional_tables: list[dict[str, Any]] | None
    nonconventional_end: int | None
    nonconventional_tables, nonconventional_end = (
        read_nonconventional_tables(data, nonconventional_earliest)
        if nonconventional_earliest is not None else
        read_nonconventional_tables(data, earliest) if version == 30 else (None, None))
    nonconventional_machines: list[dict[str, Any]] | None = None
    if nonconventional_tables is not None and nonconventional_end is not None and generators is not None:
        stride: int = 4 + 4 * generator_count
        machine_end: int = nonconventional_end + 3 * stride + 12 * generator_count
        if machine_end <= len(data):
            markers: tuple[int, ...] = tuple(struct.unpack_from("<I", data, nonconventional_end + stride * index)[0]
                                              for index in range(3))
            modes: tuple[int, ...] = struct.unpack_from(f"<{generator_count}I", data, nonconventional_end + 4)
            positive_tables: tuple[int, ...] = struct.unpack_from(f"<{generator_count}I", data,
                                                                  nonconventional_end + stride + 4)
            negative_tables: tuple[int, ...] = struct.unpack_from(f"<{generator_count}I", data,
                                                                  nonconventional_end + 2 * stride + 4)
            machine_values: tuple[float, ...] = struct.unpack_from(f"<{3 * generator_count}f", data,
                                                                    nonconventional_end + 3 * stride)
            if markers == (1, 1, 1):
                # Keep every stored slot, including inactive or unrecognized sources.
                for generator in generators:
                    machine_index: int = generator["record_index"] - 1
                    stored_source: dict[str, Any] = dict(
                        type_code=modes[machine_index], positive_table_index=positive_tables[machine_index],
                        negative_table_index=negative_tables[machine_index])
                    for column, label in enumerate(("current_limit", "voltage_deadband_min", "voltage_deadband_max")):
                        value: float = machine_values[column * generator_count + machine_index]
                        stored_source[label] = value if math.isfinite(value) else None
                        if not math.isfinite(value):
                            stored_source[f"{label}_bits"] = struct.unpack_from(
                                "<I", data, nonconventional_end + 3 * stride
                                + 4 * (column * generator_count + machine_index))[0]
                        else:
                            pass
                    generator["stored_nonconventional_source"] = stored_source
            else:
                pass
            valid_machines: bool = (markers == (1, 1, 1) and all(value in (0, 1, 2) for value in modes)
                                    and all(math.isfinite(value) for value in machine_values))
            for index in range(generator_count):
                mode: int = modes[index]
                positive: int = positive_tables[index]
                negative: int = negative_tables[index]
                if (positive > len(nonconventional_tables) or negative > len(nonconventional_tables)
                        or (mode == 0 and (positive != 0 or negative != 0))
                        or (mode != 0 and positive == 0)
                        or (positive > 0 and nonconventional_tables[positive - 1]["stored_type_code"] != mode)
                        or (negative > 0 and nonconventional_tables[negative - 1]["stored_type_code"] != mode)):
                    valid_machines = False
                else:
                    pass
            if valid_machines:
                nonconventional_machines = list()
                for generator in generators:
                    machine_index = generator["record_index"] - 1
                    mode = modes[machine_index]
                    if mode:
                        positive = positive_tables[machine_index]
                        negative = negative_tables[machine_index]
                        source: dict[str, Any] = dict(
                            bus_number=generator["bus_number"], id=generator["id"],
                            generator_record_index=generator["record_index"], stored_type_code=mode,
                            characteristic_type="TIM" if mode == 1 else "VLT",
                            positive_table=nonconventional_tables[positive - 1]["name"] if positive else None,
                            negative_table=nonconventional_tables[negative - 1]["name"] if negative else None,
                            current_limit=machine_values[machine_index],
                            current_limit_pu=machine_values[machine_index],
                            voltage_deadband_min=machine_values[generator_count + machine_index],
                            voltage_deadband_max=machine_values[2 * generator_count + machine_index],
                            voltage_deadband_min_pu=machine_values[generator_count + machine_index],
                            voltage_deadband_max_pu=machine_values[2 * generator_count + machine_index])
                        nonconventional_machines.append(source)
                        generator["nonconventional_source"] = source
                    else:
                        pass
            else:
                pass
        else:
            pass
    else:
        pass
    substation_count: int | None = (0 if version == 28 else struct.unpack_from(
        "<I", data, header + (0x160 if version == 30 else 0x140) + layout_shift)[0])
    node_count: int | None = (0 if version == 28 else struct.unpack_from(
        "<I", data, header + (0x164 if version == 30 else 0x144) + layout_shift)[0])
    substations: list[dict[str, Any]] | None = (read_substations(data, buses, substation_count, earliest)
                                                if substation_count is not None else None)
    substation_nodes: list[dict[str, Any]] | None = (read_substation_nodes(data, buses, substations, node_count, earliest)
                                                      if node_count is not None else None)
    if substation_nodes is not None:
        # A bus section can be associated with multiple nodes, so preserve each reference.
        nodes_by_bus: dict[int, list[dict[str, int]]] = dict()
        for node in substation_nodes:
            node_bus: int = node["encoded_bus_number"]
            bus_nodes: list[dict[str, int]] | None = nodes_by_bus.get(node_bus, None)
            if bus_nodes is None:
                bus_nodes = list()
                nodes_by_bus[node_bus] = bus_nodes
            else:
                pass
            bus_nodes.append(dict(substation=node["substation"], number=node["number"]))
        for bus in buses:
            bus_nodes = nodes_by_bus.get(bus["encoded_number"], None)
            if bus_nodes is not None:
                bus["substation_nodes"] = bus_nodes
                bus["substation_numbers"] = sorted({item["substation"] for item in bus_nodes})
            else:
                pass
    else:
        pass
    substation_switches: list[dict[str, Any]] | None
    substation_switch_adjacency: dict[str, Any] | None
    substation_switches, substation_switch_adjacency = (
        read_substation_links(data, substation_nodes, branches, system_switches, switch_total,
                              substation_links, earliest)
        if switch_total is not None and substation_links is not None else (None, None))
    terminal_count: int | None = (0 if version == 28 else struct.unpack_from(
        "<I", data, header + (0x170 if version == 30 else 0x150) + layout_shift)[0])
    substation_terminals: list[dict[str, Any]] | None
    equipment_nodes_start: int | None
    substation_terminals, equipment_nodes_start = (
        read_substation_terminals(data, substation_nodes, len(buses), terminal_count, earliest)
        if terminal_count is not None else (None, None))
    stored_equipment_node_indices: dict[str, list[int]] | None = None
    equipment_node_reference_coverage: dict[str, dict[str, int]] | None = None
    equipment_node_indices_valid: bool = False
    equipment_node_references_resolved: bool = True
    if (equipment_nodes_start is not None and substation_nodes is not None and induction_count is not None
            and dc_count is not None and vsc_count is not None and facts_count is not None and multi_dc_count is not None):
        node_descriptors: list[tuple[str, int]] = [
            ("Brchnf", branch_count), ("Brchnt", branch_count), ("Machtm", generator_count),
            ("Loadtm", load_count), ("Shnttm", shunt_count), ("Swshtm", switched_shunt_count)]
        if version == 30:
            node_descriptors.extend([("Bvartm", shunt_count), ("Indmtm", induction_count),
                                     ("Dcrctm", dc_count), ("Dcintm", dc_count), ("Vscdtm", 2 * vsc_count),
                                     ("Facstm", facts_count), ("Facttm", facts_count),
                                     ("Ntdctm", allocation_limits[5] * multi_dc_count)])
        else:
            pass
        node_words: int = sum(descriptor_count for _, descriptor_count in node_descriptors)
        if node_words <= (len(data) - equipment_nodes_start) // 4:
            stored_equipment_node_indices = dict()
            node_cursor: int = equipment_nodes_start
            for descriptor, descriptor_count in node_descriptors:
                stored_equipment_node_indices[descriptor] = list(struct.unpack_from(
                    f"<{descriptor_count}I", data, node_cursor))
                node_cursor += 4 * descriptor_count
            equipment_node_indices_valid = all(
                value <= len(substation_nodes) for values in stored_equipment_node_indices.values() for value in values)
            matched_node_slots: dict[str, set[int]] = {descriptor: set() for descriptor, _ in node_descriptors}
            node_links: tuple[tuple[str, list[dict[str, Any]] | None, str, str], ...] = (
                ("Brchnf", branches, "from_bus", "from_node"), ("Brchnt", branches, "to_bus", "to_node"),
                ("Machtm", generators, "bus_number", "node"), ("Loadtm", loads, "bus_number", "node"),
                ("Shnttm", fixed_shunts, "bus_number", "node"),
                ("Swshtm", switched_shunts, "bus_number", "node"),
                ("Indmtm", induction_machines, "bus_number", "node"))
            for descriptor, devices, bus_field, label in node_links:
                if devices is not None and descriptor in stored_equipment_node_indices:
                    node_values: list[int] = stored_equipment_node_indices[descriptor]
                    for device in devices:
                        device_index: int = device["record_index"] - 1
                        if 0 <= device_index < len(node_values):
                            node_index: int = node_values[device_index]
                            device[f"stored_{label}_index"] = node_index
                            node: dict[str, Any] | None = (substation_nodes[node_index - 1]
                                                           if 0 < node_index <= len(substation_nodes) else None)
                            encoded_field: str = ("from_encoded_bus" if bus_field == "from_bus" else
                                                  "to_encoded_bus" if bus_field == "to_bus" else "encoded_bus_number")
                            encoded_bus: int | None = device.get(encoded_field, None)
                            device[f"candidate_substation_{label}"] = (
                                dict(record_index=node_index, substation=node["substation"], number=node["number"])
                                if (node is not None and node["bus_number"] == device[bus_field]
                                    and (encoded_bus is None or node["encoded_bus_number"] == encoded_bus)) else None)
                            if node_index and device[f"candidate_substation_{label}"] is None:
                                equipment_node_references_resolved = False
                            elif node_index:
                                matched_node_slots[descriptor].add(device_index)
                            else:
                                pass
                        else:
                            pass
                else:
                    pass
            extra_node_links: list[tuple[dict[str, Any], int, str, str, str, str, int]] = list()
            if dc_lines is not None and len(dc_lines) == dc_count and "Dcrctm" in stored_equipment_node_indices:
                for index, line in enumerate(dc_lines):
                    extra_node_links.append((line, stored_equipment_node_indices["Dcrctm"][index],
                                             "rectifier_bus", "rectifier_encoded_bus", "rectifier_node", "Dcrctm", index))
                    extra_node_links.append((line, stored_equipment_node_indices["Dcintm"][index],
                                             "inverter_bus", "inverter_encoded_bus", "inverter_node", "Dcintm", index))
            else:
                pass
            if vsc_lines is not None and len(vsc_lines) == vsc_count and "Vscdtm" in stored_equipment_node_indices:
                for index, line in enumerate(vsc_lines):
                    if len(line["converters"]) == 2:
                        for terminal, converter in enumerate(line["converters"]):
                            extra_node_links.append((converter, stored_equipment_node_indices["Vscdtm"][2 * index + terminal],
                                                     "bus", "encoded_bus", "node", "Vscdtm", 2 * index + terminal))
                    else:
                        pass
            else:
                pass
            if facts is not None and len(facts) == facts_count and "Facstm" in stored_equipment_node_indices:
                for index, device in enumerate(facts):
                    extra_node_links.append((device, stored_equipment_node_indices["Facstm"][index],
                                             "from_bus", "from_encoded_bus", "from_node", "Facstm", index))
                    extra_node_links.append((device, stored_equipment_node_indices["Facttm"][index],
                                             "to_bus", "to_encoded_bus", "to_node", "Facttm", index))
            else:
                pass
            if multi_dc is not None and len(multi_dc) == multi_dc_count and "Ntdctm" in stored_equipment_node_indices:
                for index, network in enumerate(multi_dc):
                    if len(network["converters"]) <= allocation_limits[5]:
                        for terminal, converter in enumerate(network["converters"]):
                            slot: int = index * allocation_limits[5] + terminal
                            extra_node_links.append((converter, stored_equipment_node_indices["Ntdctm"][slot],
                                                     "bus", "encoded_bus", "node", "Ntdctm", slot))
                    else:
                        pass
            else:
                pass
            for device, node_index, bus_field, encoded_field, label, descriptor, slot in extra_node_links:
                device[f"stored_{label}_index"] = node_index
                node = substation_nodes[node_index - 1] if 0 < node_index <= len(substation_nodes) else None
                encoded_bus = device.get(encoded_field, None)
                device[f"candidate_substation_{label}"] = (
                    dict(record_index=node_index, substation=node["substation"], number=node["number"])
                    if (node is not None and node["bus_number"] == device.get(bus_field, None)
                        and (encoded_bus is None or node["encoded_bus_number"] == encoded_bus)) else None)
                if node_index and device[f"candidate_substation_{label}"] is None:
                    equipment_node_references_resolved = False
                elif node_index:
                    matched_node_slots[descriptor].add(slot)
                else:
                    pass
            equipment_node_reference_coverage = dict()
            for descriptor, values in stored_equipment_node_indices.items():
                nonzero_count: int = sum(value != 0 for value in values)
                matched_count: int = len(matched_node_slots[descriptor])
                equipment_node_reference_coverage[descriptor] = dict(stored_nonzero=nonzero_count,
                                                                    matched=matched_count,
                                                                    unresolved=nonzero_count - matched_count)
                if matched_count != nonzero_count:
                    equipment_node_references_resolved = False
                else:
                    pass
        else:
            pass
    else:
        pass
    if substation_terminals is not None:
        # Resolve stored indices only when the referenced device agrees with the terminal bus.
        terminal_devices: dict[str, list[dict[str, Any]] | None] = dict(load=loads, generator=generators,
                                                                       fixed_shunt=fixed_shunts,
                                                                       switched_shunt=switched_shunts,
                                                                       induction_machine=induction_machines,
                                                                       branch_from=branches, branch_to=branches)
        terminal_indexes: dict[str, dict[int, dict[str, Any]]] = dict()
        for category, devices in terminal_devices.items():
            if devices is not None:
                terminal_indexes[category] = {device["record_index"]: device for device in devices}
            else:
                pass
        named_devices: dict[str, list[dict[str, Any]] | None] = dict(two_terminal_dc=dc_lines, vsc_dc=vsc_lines,
                                                                     facts=facts, multi_terminal_dc=multi_dc)
        for terminal in substation_terminals:
            category = terminal["equipment_category"]
            indexed_devices: dict[int, dict[str, Any]] | None = terminal_indexes.get(category, None)
            device: dict[str, Any] | None = (indexed_devices.get(terminal["stored_equipment_index"], None)
                                              if indexed_devices is not None else None)
            bus_field: str = ("from_bus" if category == "branch_from" else
                              "to_bus" if category == "branch_to" else "bus_number")
            encoded_field: str = ("from_encoded_bus" if category == "branch_from" else
                                  "to_encoded_bus" if category == "branch_to" else "encoded_bus_number")
            if (device is not None and device.get(bus_field, None) == terminal["bus_number"]
                    and device.get(encoded_field, None) == terminal["encoded_bus_number"]):
                terminal["equipment_id"] = device["id"]
                if category in ("branch_from", "branch_to"):
                    terminal["equipment_from_bus"] = device["from_bus"]
                    terminal["equipment_to_bus"] = device["to_bus"]
                else:
                    pass
            else:
                named: list[dict[str, Any]] | None = named_devices.get(category, None)
                named_index: int = terminal["stored_equipment_index"] - 1
                if named is not None and 0 <= named_index < len(named):
                    named_device: dict[str, Any] = named[named_index]
                    if category == "two_terminal_dc":
                        terminal_buses: list[tuple[int | None, int | None]] = [
                            (named_device["rectifier_bus"], named_device.get("rectifier_encoded_bus", None)),
                            (named_device["inverter_bus"], named_device.get("inverter_encoded_bus", None))]
                    elif category == "facts":
                        terminal_buses = [(named_device["from_bus"], named_device.get("from_encoded_bus", None)),
                                          (named_device["to_bus"], named_device.get("to_encoded_bus", None))]
                    else:
                        terminal_buses = [(converter["bus"], converter.get("encoded_bus", None))
                                          for converter in named_device["converters"]]
                    if (terminal["bus_number"], terminal["encoded_bus_number"]) in terminal_buses:
                        terminal["equipment_name"] = named_device["name"]
                    else:
                        pass
                else:
                    pass
            terminal["equipment_reference_status"] = ("matched_decoded_equipment"
                                                       if "equipment_id" in terminal or "equipment_name" in terminal
                                                       else "unresolved")
    else:
        pass

    # The Gauss-Seidel settings follow the system base in the observed headers.
    gauss_values: tuple[float, ...] = struct.unpack_from("<4f", data, base_offset_header + 4)
    gauss_seidel: dict[str, Any] | None = (dict(max_iterations=struct.unpack_from(
        "<I", data, header + (0xd4 if version == 30 else 0xb4) + layout_shift)[0],
        active_acceleration=gauss_values[0], reactive_acceleration=gauss_values[1],
        complex_acceleration=gauss_values[2], voltage_tolerance=gauss_values[3])
        if all(math.isfinite(value) for value in gauss_values) else None)
    # These adjacent stored values follow the order used by the saved-case routines.
    solver_values: tuple[float, ...] = struct.unpack_from("<24f", data, base_offset_header)
    misc_values: tuple[float, ...] = struct.unpack_from("<2f", data, base_offset_header - 8)
    iteration_start: int = header + (0xd4 if version == 30 else 0xb4) + layout_shift
    solver_iterations: tuple[int, ...] = struct.unpack_from("<3I", data, iteration_start)
    adjustment_iterations: tuple[int, ...] = struct.unpack_from("<2I", data, iteration_start + 120)
    solver_values_valid: bool = (all(math.isfinite(solver_values[index])
                                    for index in (5, 6, 7, 8, 9, 15, 16, 17, 19, 20, 21, 22, 23))
                                 and all(math.isfinite(value) for value in misc_values))
    candidate_solver_parameters: dict[str, Any] | None = (dict(
        newton=dict(max_iterations=solver_iterations[1], voltage_acceleration=solver_values[5],
                    stored_mismatch_tolerance_pu=solver_values[6],
                    candidate_mismatch_tolerance_mva=solver_values[6] * base_mva,
                    stored_reactive_mismatch_tolerance_pu=solver_values[22],
                    candidate_reactive_mismatch_tolerance_mvar=solver_values[22] * base_mva,
                    voltage_control_tolerance_pu=solver_values[21], max_voltage_change_pu=solver_values[19],
                    non_divergence_factor=solver_values[20]),
        switching_solution=dict(max_iterations=solver_iterations[2], acceleration=solver_values[7],
                                voltage_tolerance=solver_values[8]),
        adjustment=dict(threshold=solver_values[15], tap_acceleration=solver_values[16],
                        max_tap_change=solver_values[17], switched_shunt_band_percent=solver_values[23],
                        max_adjustment_cycles=adjustment_iterations[0],
                        max_induction_machine_switchings=adjustment_iterations[1]),
        max_voltage_change_threshold=misc_values[0],
        constant_power_voltage_breakpoint_pu=misc_values[1],
        zero_impedance_threshold_pu=solver_values[9]) if solver_values_valid else None)
    candidate_last_solution: dict[str, Any] | None = None
    candidate_sequence_data_present: bool | None = (sequence_flag == 1 if sequence_flag in (0, 1) else None)
    sequence_records_recovered: int = (sum("sequence_grounding_code" in generator for generator in generators)
                                       if generators is not None else 0)
    sequence_data_status: str = ("indicated_generator_sequence_partially_decoded"
                                 if candidate_sequence_data_present and sequence_records_recovered
                                 else "indicated_no_generator_sequence_fields_detected" if candidate_sequence_data_present else
                                 "not_indicated_by_header" if candidate_sequence_data_present is False else "unknown")
    if version in (29, 30):
        solution_method: int = struct.unpack_from("<i", data, iteration_start + 42 * 4)[0]
        solution_codes: tuple[int, ...] = struct.unpack_from("<8i", data, iteration_start + 44 * 4)
        solution_defaults: tuple[int, ...] = struct.unpack_from("<5i", data, iteration_start + 8 * 4)
        effective_codes: list[int | None] = [
            code if code < 100000000 else solution_defaults[index] if index < 5 else
            0 if index == 5 else 99 if index == 6 else 0 if solution_method == 4 else
            non_divergence_flag if non_divergence_flag in (0, 1) else None
            for index, code in enumerate(solution_codes)]
        candidate_last_solution = dict(
            stored_method_code=solution_method,
            method=("SOLV", "MSLV", "FNSL", "NSOL", "FDNS")[solution_method - 1]
            if 1 <= solution_method <= 5 else None,
            stored_ac_tap_adjustment=solution_codes[0], stored_area_interchange_adjustment=solution_codes[1],
            stored_phase_shift_adjustment=solution_codes[2], stored_dc_tap_adjustment=solution_codes[3],
            stored_switched_shunt_adjustment=solution_codes[4], stored_flat_start=solution_codes[5],
            stored_reactive_limit_option=solution_codes[6], stored_non_divergent_option=solution_codes[7],
            stored_non_divergence_state=non_divergence_flag,
            candidate_effective_ac_tap_adjustment=effective_codes[0],
            candidate_effective_area_interchange_adjustment=effective_codes[1],
            candidate_effective_phase_shift_adjustment=effective_codes[2],
            candidate_effective_dc_tap_adjustment=effective_codes[3],
            candidate_effective_switched_shunt_adjustment=effective_codes[4],
            candidate_effective_flat_start=effective_codes[5],
            candidate_effective_reactive_limit_option=effective_codes[6],
            candidate_effective_non_divergent_option=effective_codes[7])
    else:
        pass
    # Report GNE as unresolved only when its count is nonzero or unknown.
    unparsed_sections: list[str] = ["fields and unsupported layouts in decoded equipment tables",
                                    "other SAV records"]
    if ncs_descriptor_gate and not ncs_arrays_recovered:
        unparsed_sections.append("non-conventional source stored point, time and factor arrays")
    else:
        pass
    if breaker_descriptor_gate and breaker_records is None:
        unparsed_sections.append("breaker descriptor arrays")
    else:
        pass
    if opf_flag == 1:
        unparsed_sections.append("optimal power flow records beyond identified header and bus arrays"
                                 if opf_header is not None else "optimal power flow records and unrecognized header")
        if opf_header is not None and opf_descriptor_end is None:
            unparsed_sections.append("incomplete or invalid optimal power flow descriptor arrays")
        else:
            pass
    else:
        pass
    if version == 30 and original_codes is None:
        unparsed_sections.append("original network code arrays")
    else:
        pass
    if candidate_sequence_data_present and sequence_records_recovered < generator_count:
        unparsed_sections.append("generator sequence data indicated by header but not fully located")
    else:
        pass
    if zero_impedance_count > 0 and zero_impedance_flows is None:
        unparsed_sections.append("zero-impedance flow arrays with unsupported or invalid layout")
    else:
        pass
    if stored_bus_index_arrays is None:
        unparsed_sections.append("bus index arrays with unsupported or invalid layout")
    else:
        pass
    if branch_count > 0 and any("connected_branch_record_indices" not in bus for bus in buses):
        unparsed_sections.append("bidirectional branch adjacency with unsupported or invalid layout")
    else:
        pass
    if substations and any("bus_record_indices" not in substation for substation in substations):
        unparsed_sections.append("substation bus membership arrays with unsupported or invalid layout")
    else:
        pass
    if substation_nodes and any("substation_node_record_indices" not in bus for bus in buses):
        unparsed_sections.append("bus-to-substation-node chains with unsupported or invalid layout")
    else:
        pass
    if substation_nodes and (stored_equipment_node_indices is None or not equipment_node_indices_valid):
        unparsed_sections.append("equipment-to-substation-node arrays with unsupported or invalid layout")
    else:
        pass
    if not equipment_node_references_resolved:
        unparsed_sections.append("unmatched equipment-to-substation-node references")
    else:
        pass
    if (substation_switches and
            (substation_switch_adjacency is None or not substation_switch_adjacency["validated"])):
        unparsed_sections.append("bidirectional substation-switch adjacency with unsupported or invalid layout")
    else:
        pass
    if substation_terminals and any(terminal["equipment_category"] is None for terminal in substation_terminals):
        unparsed_sections.append("unknown substation terminal equipment types")
    else:
        pass
    if substation_terminals and any(terminal["stored_equipment_index"] == 0 for terminal in substation_terminals):
        unparsed_sections.append("substation terminals with zero equipment indices")
    else:
        pass
    if substation_terminals and any(terminal["equipment_reference_status"] == "unresolved"
                                    for terminal in substation_terminals):
        unparsed_sections.append("unresolved substation terminal equipment references")
    else:
        pass
    if (version == 30 and logical_header_words[36] == 1 and generator_count > 0
            and (generators is None or any("stored_ccnpnt" not in generator for generator in generators))):
        unparsed_sections.append("generator ccnpnt array with unsupported or unlocated layout")
    else:
        pass
    if version == 30 and logical_header_words[36] == 1 and gne_count is not None and gne_count > 0:
        unparsed_sections.append("GNE and ccnpnt coexistence layout not independently validated")
    else:
        pass
    if generic_network_elements is None:
        unparsed_sections.append("generic network elements when present or count unknown")
    else:
        pass
    # Counts report record detection only; individual fields may still be missing.
    system_switch_count: int | None = (switch_total - substation_links
                                       if switch_total is not None and substation_links is not None
                                       and switch_total >= substation_links else None)
    coverage_inputs: list[tuple[str, int | None, list[dict[str, Any]] | None, str]] = [
        ("buses", count, buses, "declared"), ("loads", load_count, loads, "declared"),
        ("generators", generator_count, generators, "declared"),
        ("branches", branch_count, branches, "declared"),
        ("zero_impedance_flows", zero_impedance_count, zero_impedance_flows, "candidate"),
        ("transformer_legs", transformer_count, transformers, "declared"),
        ("three_winding_transformers", three_winding_count, three_winding, "candidate"),
        ("fixed_shunts", shunt_count, fixed_shunts, "declared"),
        ("switched_shunts", switched_shunt_count, switched_shunts, "declared"),
        ("system_switches", system_switch_count, system_switches, "candidate"),
        ("breakers", breaker_descriptor_gate, breaker_records, "candidate"),
        ("multisection_lines", multisection_count, multisection_lines, "candidate"),
        ("area_transactions", transaction_count, transactions, "candidate"),
        ("areas", area_count, groups[0] if groups is not None else None, "candidate"),
        ("zones", zone_count, groups[1] if groups is not None else None, "candidate"),
        ("owners", owner_count, owners, "candidate"),
        ("mutual_couplings", mutual_count, mutual_couplings, "candidate"),
        ("facts_devices", facts_count, facts, "candidate"),
        ("two_terminal_dc_lines", dc_count, dc_lines, "candidate"),
        ("vsc_dc_lines", vsc_count, vsc_lines, "candidate"),
        ("multi_terminal_dc_networks", multi_dc_count, multi_dc, "candidate"),
        ("induction_machines", induction_count, induction_machines, "candidate"),
        ("generic_network_elements", gne_count, generic_network_elements, "candidate"),
        ("substations", substation_count, substations, "candidate"),
        ("substation_nodes", node_count, substation_nodes, "candidate"),
        ("substation_switches", substation_links, substation_switches, "candidate"),
        ("substation_terminals", terminal_count, substation_terminals, "candidate"),
        ("nonconventional_source_tables", None, nonconventional_tables, "unknown"),
        ("nonconventional_source_machines", None, nonconventional_machines, "unknown")]
    record_coverage: list[dict[str, Any]] = list()
    for category, expected_count, records, count_basis in coverage_inputs:
        recovered_count: int | None = len(records) if records is not None else None
        if records is None:
            detection: str = "unrecognized_or_unknown"
        elif expected_count is None:
            detection = "records_detected_count_unknown"
        elif recovered_count == expected_count:
            detection = "record_count_matches"
        else:
            detection = "record_count_mismatch"
        record_coverage.append(dict(category=category, count_basis=count_basis, expected_count=expected_count,
                                    recovered_count=recovered_count, detection=detection))
    sequence_coverage: list[dict[str, Any]] = list()
    sequence_inputs: list[tuple[str, list[dict[str, Any]] | None, str]] = [
        ("generators", generators, "sequence_positive_resistance_pu"),
        ("loads", loads, "negative_sequence_power_pu"),
        ("fixed_shunts", fixed_shunts, "zero_sequence_admittance_pu"),
        ("switched_shunts", switched_shunts, "stored_zero_sequence_b_pu"),
        ("branches", branches, "zero_sequence_charging_pu"),
        ("transformer_legs", transformers, "sequence_connection_code"),
        ("three_winding_transformers", three_winding, "sequence_connection_code"),
        ("induction_machines", induction_machines, "sequence_locked_rotor_ratio")]
    for category, records, field in sequence_inputs:
        sequence_coverage.append(dict(category=category,
                                      recovered_count=sum(field in record for record in records)
                                      if records is not None else None,
                                      record_count=len(records) if records is not None else None))
    trailing_named_records: list[dict[str, Any]] | None = read_trailing_named_records(data)
    time_series_profiles: list[dict[str, Any]] | None
    time_series_profile_end: int | None
    time_series_profiles, time_series_profile_end = read_time_series_profiles(data, 0)
    time_series_curves: dict[str, Any] | None = (
        read_time_series_curves(data, time_series_profile_end, time_series_profiles)
        if time_series_profile_end is not None and time_series_profiles is not None else None)
    if time_series_profiles is not None and time_series_curves is not None:
        # Keep point positions into the shared stored array so profiles can share curves.
        point_positions: dict[tuple[int, int], list[int]] = dict()
        point_ids: dict[tuple[int, int], set[int]] = dict()
        duplicate_curves: set[tuple[int, int]] = set()
        for point_position, point in enumerate(time_series_curves["candidate_points"]):
            curve_key: tuple[int, int] = (point["stored_curve_set"], point["stored_column"])
            if curve_key not in point_positions:
                point_positions[curve_key] = list()
                point_ids[curve_key] = set()
            else:
                pass
            point_positions[curve_key].append(point_position)
            if point["stored_point_index"] in point_ids[curve_key]:
                duplicate_curves.add(curve_key)
            else:
                point_ids[curve_key].add(point["stored_point_index"])
        for profile in time_series_profiles:
            profile_key: tuple[int, int] = (profile["candidate_curve_set"], profile["candidate_curve_column"])
            positions: list[int] | None = point_positions.get(profile_key, None)
            profile["candidate_curve_point_positions_zero_based"] = positions
            profile["candidate_curve_link_status"] = ("duplicate_point_indices" if profile_key in duplicate_curves else
                                                      "matched_stored_points" if positions is not None else "no_stored_points")
    else:
        pass
    preceding_object_fields: list[dict[str, Any]] | None = read_preceding_object_fields(
        data, len(trailing_named_records) if trailing_named_records is not None else None,
        time_series_curves["candidate_following_offset"] if time_series_curves is not None else None)
    harmonic_current_tables: list[dict[str, Any]] | None
    harmonic_current_end: int | None
    harmonic_current_tables, harmonic_current_end = read_harmonic_current_tables(data)
    harmonic_equipment: dict[str, list[dict[str, Any]]] | None
    harmonic_equipment_end: int | None
    harmonic_equipment, harmonic_equipment_end = (
        read_harmonic_equipment(data, harmonic_current_end, (loads, generators, induction_machines), harmonic_current_tables)
        if harmonic_current_end is not None and harmonic_current_tables is not None else (None, None))
    harmonic_branch_block: dict[str, Any] | None = (
        read_harmonic_branch_block(data, harmonic_equipment_end, branches, transformers, three_winding)
        if harmonic_equipment_end is not None and branches is not None else None)
    harmonic_dc_terminals: dict[str, list[dict[str, Any]]] | None
    harmonic_dc_end: int | None
    harmonic_dc_terminals, harmonic_dc_end = (
        read_harmonic_dc_terminals(data, harmonic_branch_block["candidate_following_offset"],
                                   dc_lines, vsc_lines, harmonic_current_tables)
        if (harmonic_branch_block is not None and harmonic_branch_block["candidate_following_offset"] is not None
            and harmonic_current_tables is not None) else (None, None))
    harmonic_multi_dc_and_facts: dict[str, Any] | None = (
        read_harmonic_multi_dc_and_facts(data, harmonic_dc_end, multi_dc, allocation_limits[5], facts,
                                        harmonic_current_tables)
        if harmonic_dc_end is not None and harmonic_current_tables is not None else None)
    # These auxiliary groups have no independently established global counts.
    auxiliary_coverage: list[tuple[str, list[dict[str, Any]] | None]] = [
        ("harmonic_passive_filters", trailing_named_records),
        ("harmonic_current_source_tables", harmonic_current_tables),
        ("harmonic_loads", harmonic_equipment["loads"] if harmonic_equipment is not None else None),
        ("harmonic_generators", harmonic_equipment["generators"] if harmonic_equipment is not None else None),
        ("harmonic_induction_machines", harmonic_equipment["induction_machines"] if harmonic_equipment is not None else None),
        ("harmonic_branch_records", harmonic_branch_block["stored_records"] if harmonic_branch_block is not None else None),
        ("harmonic_two_terminal_dc", harmonic_dc_terminals["two_terminal_dc"] if harmonic_dc_terminals is not None else None),
        ("harmonic_vsc_dc", harmonic_dc_terminals["vsc_dc"] if harmonic_dc_terminals is not None else None),
        ("harmonic_multi_terminal_dc", harmonic_multi_dc_and_facts["multi_terminal_dc_records"]
         if harmonic_multi_dc_and_facts is not None else None),
        ("harmonic_facts", harmonic_multi_dc_and_facts["facts_records"] if harmonic_multi_dc_and_facts is not None else None),
        ("time_series_profiles", time_series_profiles),
        ("time_series_curve_sets", time_series_curves["candidate_curve_sets"] if time_series_curves is not None else None),
        ("time_series_points", time_series_curves["candidate_points"] if time_series_curves is not None else None),
        ("object_field_entries", preceding_object_fields)]
    for category, records in auxiliary_coverage:
        record_coverage.append(dict(category=category, count_basis="unknown", expected_count=None,
                                    recovered_count=len(records) if records is not None else None,
                                    detection=("records_detected_count_unknown" if records else
                                               "empty_section_detected_count_unknown" if records is not None else
                                               "unrecognized_or_unknown")))
    return dict(format="experimental-psse-sav", source_sha256=hashlib.sha256(data).hexdigest(),
                layout_marker=version,
                stored_header_info=data[header:header + 36].decode("latin-1"),
                candidate_saved_timestamp_text=data[header + 13:header + 36].decode("latin-1").strip(),
                candidate_release=header_words if version == 30 else None,
                stored_point_revision_words=list(struct.unpack_from(f"<{header_words}i", data, header + 40))
                if version == 30 else None,
                description=data[title_offset:title_offset + 60].decode("latin-1").strip(),
                description_2=data[title_offset + 60:title_offset + 120].decode("latin-1").strip(),
                long_title_lines=[data[title_offset + 120 + 72 * index:title_offset + 120 + 72 * (index + 1)]
                                  .decode("latin-1").rstrip(" ") for index in range(16)],
                base_mva=base_mva,
                frequency_hz=struct.unpack_from("<f", data, frequency_offset)[0],
                gauss_seidel_parameters=gauss_seidel,
                candidate_solver_parameters=candidate_solver_parameters,
                candidate_last_solution=candidate_last_solution,
                stored_logical_header_words=list(logical_header_words),
                stored_allocation_limits=list(allocation_limits),
                candidate_zero_impedance_flow_count=zero_impedance_count,
                stored_sequence_data_flag=sequence_flag,
                candidate_sequence_data_present=candidate_sequence_data_present,
                stored_ncs_descriptor_gate=ncs_descriptor_gate,
                candidate_breaker_count=breaker_descriptor_gate, breakers=breaker_records,
                stored_opf_data_flag=opf_flag, optimal_power_flow_header=opf_header,
                optimal_power_flow_details=opf_details,
                stored_original_network_codes=original_codes,
                candidate_original_network_codes=candidate_original_codes,
                sequence_data_status=sequence_data_status,
                bus_count=count, voltage_component_bytes=size or None, buses=buses,
                stored_bus_index_arrays=stored_bus_index_arrays,
                areas=groups[0] if groups is not None else None,
                candidate_area_transaction_count=transaction_count, area_transactions=transactions,
                candidate_mutual_coupling_count=mutual_count, mutual_couplings=mutual_couplings,
                nonconventional_source_tables=nonconventional_tables,
                nonconventional_source_machines=nonconventional_machines,
                candidate_trailing_named_records=trailing_named_records,
                candidate_harmonic_passive_filters=trailing_named_records,
                candidate_preceding_object_fields=preceding_object_fields,
                candidate_time_series_profiles=time_series_profiles,
                candidate_time_series_curves=time_series_curves,
                candidate_harmonic_current_source_tables=harmonic_current_tables,
                candidate_harmonic_equipment=harmonic_equipment,
                candidate_harmonic_branch_block=harmonic_branch_block,
                candidate_harmonic_dc_terminals=harmonic_dc_terminals,
                candidate_harmonic_multi_dc_and_facts=harmonic_multi_dc_and_facts,
                zones=groups[1] if groups is not None else None,
                owner_numbers=groups[2] if groups is not None else None, owners=owners,
                declared_load_count=load_count, load_extraction=load_status, loads=loads,
                declared_generator_count=generator_count, generators=generators,
                candidate_wind_machine_count=wind_count,
                declared_branch_count=branch_count, branches=branches,
                branch_metadata=branch_metadata,
                system_switches=system_switches,
                candidate_multisection_line_count=multisection_count, candidate_line_section_count=section_count,
                multisection_lines=multisection_lines,
                candidate_substation_count=substation_count, substations=substations,
                candidate_substation_node_count=node_count, substation_nodes=substation_nodes,
                candidate_substation_link_count=substation_links, substation_switches=substation_switches,
                stored_substation_switch_adjacency=substation_switch_adjacency,
                candidate_substation_terminal_count=terminal_count, substation_terminals=substation_terminals,
                stored_equipment_node_indices=stored_equipment_node_indices,
                equipment_node_reference_coverage=equipment_node_reference_coverage,
                declared_transformer_count=transformer_count, transformers=transformers,
                impedance_correction_tables=transformer_result[1],
                stored_custom_three_winding_vector_names=transformer_result[2],
                candidate_three_winding_count=three_winding_count, three_winding_transformers=three_winding,
                declared_fixed_shunt_count=shunt_count, fixed_shunts=fixed_shunts,
                declared_switched_shunt_count=switched_shunt_count,
                switched_shunts=switched_shunts,
                candidate_facts_count=facts_count, facts_devices=facts,
                candidate_two_terminal_dc_count=dc_count, two_terminal_dc_lines=dc_lines,
                candidate_vsc_dc_count=vsc_count, vsc_dc_lines=vsc_lines,
                candidate_multi_terminal_dc_count=multi_dc_count, multi_terminal_dc_networks=multi_dc,
                candidate_induction_machine_count=induction_count,
                induction_machines=induction_machines,
                candidate_generic_network_element_count=gne_count,
                generic_network_elements=generic_network_elements,
                stored_generic_admittance_components=generic_admittance,
                stored_generic_network_order=generic_order,
                record_coverage=record_coverage, sequence_coverage=sequence_coverage,
                unparsed_sections=unparsed_sections)


def sav_to_raw_circuit(source: Path, logger: Logger) -> PsseCircuit:
    """Read a SAV file into VeraGrid's PSS/E RAW circuit model.

    :param source: PSS/E SAV file.
    :param logger: Receives extraction and mapping diagnostics.
    :return: Circuit containing the supported extracted records.
    """
    data: dict[str, Any] = extract_sav(source)
    circuit: SavCircuit = SavCircuit()
    circuit.extracted_data = data
    circuit.SBASE = data["base_mva"]
    circuit.BASFRQ = data["frequency_hz"]
    circuit.REV = 35
    base: float = circuit.SBASE
    # The SAV decoder exposes internal bus codes, whose sign is not yet understood.
    negative_bus_codes: int = 0
    unknown_bus_codes: int = 0
    encoded_nodes: int = 0
    for record in data["buses"]:
        bus: RawBus = RawBus()
        bus.I = record["number"]
        bus.NAME = record["name"]
        bus.BASKV = record["base_kv"]
        code: int = record["internal_type"]
        if code < 0:
            negative_bus_codes += 1
        else:
            pass
        if abs(code) in (1, 2, 3, 4):
            bus.IDE = abs(code)
        else:
            bus.IDE = 1
            unknown_bus_codes += 1
        if data["layout_marker"] == 30 and record["encoded_number"] % 1000:
            encoded_nodes += 1
        else:
            pass
        bus.AREA = record.get("area", 1)
        bus.ZONE = record.get("zone", 1)
        bus.OWNER = record.get("owner", 1)
        bus.VM = record.get("voltage_pu", 1.0)
        bus.VA = record.get("angle_deg", 0.0)
        bus.NVHI = record.get("normal_high_pu", 1.05)
        bus.NVLO = record.get("normal_low_pu", 0.95)
        bus.EVHI = record.get("emergency_high_pu", 1.1)
        bus.EVLO = record.get("emergency_low_pu", 0.9)
        circuit.buses.append(bus)
    if negative_bus_codes:
        logger.add_warning("Negative SAV internal bus types converted using absolute values; sign is not validated", value=negative_bus_codes)
    else:
        pass
    if unknown_bus_codes:
        logger.add_warning("Unrecognized SAV bus types treated as PQ buses", value=unknown_bus_codes)
    else:
        pass
    if encoded_nodes:
        logger.add_warning("SAV encoded bus node digits are not mapped to node-breaker topology", value=encoded_nodes)
    else:
        pass
    if len({bus.I for bus in circuit.buses}) != len(circuit.buses):
        logger.add_error("SAV has duplicate bus numbers; conversion is disabled to prevent merging distinct buses")
    else:
        pass
    for record in data.get("areas") or list():
        area: RawArea = RawArea()
        area.I = record["number"]
        area.ARNAME = record["name"]
        area.ISW = record.get("swing_bus") or 0
        area.PDES = record.get("desired_interchange_mw", 0.0)
        area.PTOL = record.get("interchange_tolerance_mw", 10.0)
        circuit.areas.append(area)
    for record in data.get("zones") or list():
        zone: RawZone = RawZone()
        zone.I = record["number"]
        zone.ZONAME = record["name"]
        circuit.zones.append(zone)
    for record in data.get("owners") or list():
        owner: RawOwner = RawOwner()
        owner.I = record["number"]
        owner.OWNAME = record["name"]
        circuit.owners.append(owner)
    # RAW load and shunt powers are in MW/Mvar, while SAV stores some fields in system pu.
    for record in data.get("loads") or list():
        load: RawLoad = RawLoad()
        load.I = record["bus_number"]
        load.ID = record["id"]
        load.STATUS = record["status"]
        load.AREA = record.get("area", 1)
        load.ZONE = record.get("zone", 1)
        load.OWNER = record.get("owner", 1)
        load.PL = record["p_mw"]
        load.QL = record["q_mvar"]
        load.IP = record.get("ip_pu", 0.0) * base
        load.IQ = record.get("iq_pu", 0.0) * base
        load.YP = record.get("yp_pu", 0.0) * base
        load.YQ = record.get("yq_pu", 0.0) * base
        load.DGENP = record.get("distributed_generation_p_mw", 0.0)
        load.DGENQ = record.get("distributed_generation_q_mvar", 0.0)
        load.DGENM = int(record.get("distributed_generation_enabled", False))
        load.SCALE = int(record.get("participates_in_scaling", True))
        load.INTRPT = int(record.get("interruptible", False))
        load.LOADTYPE = record.get("load_type", "")
        circuit.loads.append(load)
    for record in data.get("generators") or list():
        generator: RawGenerator = RawGenerator()
        generator.I = record["bus_number"]
        generator.ID = record["id"]
        generator.STAT = record["status"]
        generator.PG = record["p_mw"]
        generator.QG = record["q_mvar"]
        generator.QT = record["qmax_pu"] * base
        generator.QB = record["qmin_pu"] * base
        generator.PT = record["pmax_pu"] * base
        generator.PB = record["pmin_pu"] * base
        generator.MBASE = record["machine_base_mva"]
        generator.ZR = record.get("source_r", 0.0)
        generator.ZX = record.get("source_x", 0.0)
        generator.RT = record.get("transformer_r", 0.0)
        generator.XT = record.get("transformer_x", 0.0)
        generator.GTAP = record.get("transformer_tap", 1.0)
        generator.VS = record.get("voltage_setpoint_pu", 1.0)
        generator.IREG = record.get("regulating_bus") or 0
        generator.NREG = record.get("stored_regulating_node", 0)
        generator.RMPCT = record.get("participation_percent", 100.0)
        map_ownership(record, generator)
        circuit.generators.append(generator)
    for record in data.get("fixed_shunts") or list():
        shunt: RawFixedShunt = RawFixedShunt()
        shunt.I = record["bus_number"]
        shunt.ID = record["id"]
        shunt.STATUS = record["status"]
        shunt.GL = record["g_mw"]
        shunt.BL = record["b_mvar"]
        circuit.fixed_shunts.append(shunt)
    missing_block_status: int = 0
    for record in data.get("switched_shunts") or list():
        switched: RawSwitchedShunt = RawSwitchedShunt()
        switched.I = record["bus_number"]
        switched.ID = record["id"]
        switched.STAT = record["status"]
        switched.MODSW = record["control_mode"]
        switched.ADJM = record["adjustment_method"]
        switched.VSWHI = record["voltage_high_pu"]
        switched.VSWLO = record["voltage_low_pu"]
        switched.SWREM = record.get("regulating_bus") or 0
        switched.RMPCT = record["participation_percent"]
        switched.BINIT = record["initial_b_pu"] * base
        statuses: list[int] | None = record.get("block_status", None)
        if statuses is None:
            missing_block_status += 1
            statuses = [int(step != 0) for step in record["steps"]]
        else:
            pass
        for index in range(min(8, len(record["steps"]))):
            switched.set_block(index + 1, statuses[index], record["steps"][index],
                               record["step_b_pu"][index] * base)
        circuit.switched_shunts.append(switched)
    if missing_block_status:
        logger.add_warning("Switched shunt block status unavailable; nonempty blocks assumed enabled",
                           value=missing_block_status)
    else:
        pass
    # Branch tables also contain transformer and switch records: map each only once.
    transformer_records: list[dict[str, Any]] = data.get("transformers") or list()
    switch_records: list[dict[str, Any]] = data.get("system_switches") or list()
    branch_records: list[dict[str, Any]] = data.get("branches") or list()
    branch_by_index: dict[int, dict[str, Any]] = {item["record_index"]: item for item in branch_records}
    special_branches: set[int] = {record["branch_record_index"] for record in transformer_records}
    special_branches.update(record["branch_record_index"] for record in switch_records)
    for record in branch_records:
        if record["record_index"] in special_branches:
            pass
        else:
            branch: RawBranch = RawBranch()
            branch.I = record["from_bus"]
            branch.J = record["to_bus"]
            branch.CKT = record["id"]
            branch.ST = record["status"]
            branch.R = record["r_pu"]
            branch.X = record["x_pu"]
            branch.B = 2.0 * record["stored_shunt_half_pu"]
            branch.GI = record.get("from_shunt_g_pu", 0.0)
            branch.BI = record.get("from_shunt_b_pu", 0.0)
            branch.GJ = record.get("to_shunt_g_pu", 0.0)
            branch.BJ = record.get("to_shunt_b_pu", 0.0)
            branch.NAME = record.get("name", "")
            branch.LEN = record.get("length", 0.0)
            map_ownership(record, branch)
            ratings: dict[int, float] = dict(zip(record.get("rating_numbers") or list(),
                                                  record.get("ratings_mva") or list()))
            branch.RATE1 = ratings.get(1, 0.0)
            branch.RATE2 = ratings.get(2, 0.0)
            branch.RATE3 = ratings.get(3, 0.0)
            branch.RATE4 = ratings.get(4, 0.0)
            branch.RATE5 = ratings.get(5, 0.0)
            branch.RATE6 = ratings.get(6, 0.0)
            branch.RATE7 = ratings.get(7, 0.0)
            branch.RATE8 = ratings.get(8, 0.0)
            branch.RATE9 = ratings.get(9, 0.0)
            branch.RATE10 = ratings.get(10, 0.0)
            branch.RATE11 = ratings.get(11, 0.0)
            branch.RATE12 = ratings.get(12, 0.0)
            circuit.branches.append(branch)
    for record in transformer_records:
        transformer: RawTransformer = RawTransformer()
        transformer.I = record["from_bus"]
        transformer.J = record["to_bus"]
        transformer.K = 0
        transformer.CKT = record["id"]
        transformer.STAT = record["status"]
        transformer.NAME = record.get("name", "")
        transformer.windings = 2
        transformer.CW = 1
        transformer.CZ = 1
        transformer.CM = 1
        transformer.R1_2 = record["r_pu"]
        transformer.X1_2 = record["x_pu"]
        transformer.SBASE1_2 = base
        transformer.WINDV1 = record.get("winding_1_tap_pu", 1.0)
        transformer.WINDV2 = record.get("winding_2_tap_pu", 1.0)
        transformer.NOMV1 = record.get("winding_1_nominal_kv", 0.0)
        transformer.NOMV2 = record.get("winding_2_nominal_kv", 0.0)
        transformer.ANG1 = record.get("phase_shift_degrees", 0.0)
        transformer.MAG1 = record.get("winding_1_shunt_g_pu", 0.0)
        transformer.MAG2 = record.get("winding_1_shunt_b_pu", 0.0)
        transformer.COD1 = record.get("control_mode") or 0
        transformer.CONT1 = record.get("controlled_bus") or 0
        transformer.NODE1 = record.get("stored_control_node") or 0
        transformer.TAB1 = record.get("stored_correction_table_index") or 0
        transformer.RMA1 = record.get("tap_or_angle_max", 1.1)
        transformer.RMI1 = record.get("tap_or_angle_min", 0.9)
        transformer.VMA1 = record.get("controlled_max", 1.1)
        transformer.VMI1 = record.get("controlled_min", 0.9)
        transformer.NTP1 = record.get("tap_positions", 33)
        transformer.CR1 = record.get("load_drop_compensation_r_pu", 0.0)
        transformer.CX1 = record.get("load_drop_compensation_x_pu", 0.0)
        map_ownership(record, transformer)
        source_branch: dict[str, Any] | None = branch_by_index.get(record["branch_record_index"], None)
        if source_branch is not None:
            ratings = dict(zip(source_branch.get("rating_numbers") or list(), source_branch.get("ratings_mva") or list()))
            for number, value in ratings.items():
                if 1 <= number <= 12:
                    transformer.set_numbered_winding_rating(1, number, value)
                else:
                    pass
        else:
            pass
        circuit.transformers.append(transformer)
    for record in switch_records:
        switch: RawSystemSwitchingDevice = RawSystemSwitchingDevice()
        switch.version = 35
        switch.I = record["from_bus"]
        switch.J = record["to_bus"]
        switch.CKT = record["id"]
        switch.STATUS = record["status"]
        switch.NSTATUS = record.get("stored_normal_status", 1)
        switch.STYPE = record.get("switching_type", 1)
        switch.NAME = record.get("name", "")
        circuit.switches.append(switch)
    map_three_winding(data, circuit, logger)
    map_facts_and_machines(data, circuit, logger)
    map_dc_lines(data, circuit, logger)
    map_substations(data, circuit, logger)
    map_correction_tables(data, circuit)
    map_remaining_records(data, circuit, logger)
    # Coverage and unsupported sections remain explicit so the preview cannot imply a complete conversion.
    for coverage in data.get("record_coverage", list()):
        expected: int | None = coverage.get("expected_count", None)
        recovered: int | None = coverage.get("recovered_count", None)
        if expected is not None and expected != recovered:
            logger.add_warning("SAV section was not fully recovered", device_class=coverage["category"],
                               value=recovered, expected_value=expected)
        else:
            pass
    for section in data.get("unparsed_sections", list()):
        logger.add_warning("SAV data not fully decoded", value=str(section))
    logger.add_warning("Experimental SAV import: verify bus types, equipment and power flow against PSS/E")
    logger.add_info("SAV buses loaded", value=len(circuit.buses))
    return circuit


def main() -> None:
    """Extract SAV data into a new JSON file.

    :return: None.
    """
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="PSS/E SAV input")
    parser.add_argument("destination", type=Path, help="new JSON output file")
    args: argparse.Namespace = parser.parse_args()
    result: dict[str, Any] = extract_sav(args.source)
    with args.destination.open("x", encoding="utf-8") as output:
        json.dump(result, output, indent=2, ensure_ascii=False, allow_nan=False)
        output.write("\n")
    print(f"Extracted {result['bus_count']} bus records to {args.destination}")


if __name__ == "__main__":
    main()
else:
    pass
