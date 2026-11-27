"""Convert PSS/E multi-terminal DC networks to native VeraGrid topology."""

import math
from typing import Any
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Devices.Substation.bus import Bus
from VeraGridEngine.Devices.Branches.dc_line import DcLine
from VeraGridEngine.Devices.Branches.vsc import VSC
from VeraGridEngine.enumerations import ConverterControlType
from VeraGridEngine.IO.raw.psse_circuit import PsseCircuit
from VeraGridEngine.IO.raw.versioned.base.multi_terminal_dc import RawMultiTerminalDCConverter, RawMultiTerminalDCBus, RawMultiTerminalDCLink


def map_multi_terminal_networks(circuit: PsseCircuit, grid: MultiCircuit, buses: dict[str, Bus],
                                representative: dict[int, Bus], logger: Logger) -> None:
    """Build DC buses, lines and converter equivalents for supported PSS/E networks.

    :param circuit: Inspected PSS/E circuit.
    :param grid: Destination VeraGrid circuit.
    :param buses: Native buses keyed by PSS/E bus or bus:node code.
    :param representative: Fallback node buses keyed by PSS/E bus number.
    :param logger: Receives mapping diagnostics.
    :return: None.
    """
    terminal_nodes: dict[tuple[int, str], set[int]] = dict()
    for terminal in circuit.equipment_terminals:
        if terminal.TYPE == "N" and terminal.NI > 0:
            terminal_key: tuple[int, str] = (terminal.IBUS, terminal.EQID.strip())
            if terminal_key not in terminal_nodes:
                terminal_nodes[terminal_key] = set()
            else:
                pass
            terminal_nodes[terminal_key].add(terminal.NI)
        else:
            pass
    for network in circuit.multi_terminal_dc_networks:
        raw_buses: list[RawMultiTerminalDCBus] = [item for item in circuit.multi_terminal_dc_buses if item.NAME == network.NAME]
        raw_lines: list[RawMultiTerminalDCLink] = [item for item in circuit.multi_terminal_dc_links if item.NAME == network.NAME]
        raw_converters: list[RawMultiTerminalDCConverter] = [item for item in circuit.multi_terminal_dc_converters if item.NAME == network.NAME]
        dc_records: list[dict[str, Any]] = [dict(record_index=item.IDC, name=item.DCNAME,
                                                 candidate_voltage_kv=item.saved_voltage_kv,
                                                 grounding_resistance=item.RGRND) for item in raw_buses]
        names: dict[int, str] = {item.IDC: item.DCNAME for item in raw_buses}
        lines: list[dict[str, Any]] = [dict(record_index=index, from_dc_bus_index=item.IDC, to_dc_bus_index=item.JDC,
                                           from_dc_bus_name=names.get(item.IDC, ""),
                                           to_dc_bus_name=names.get(item.JDC, ""), circuit_id=item.CKT,
                                           resistance_ohm=item.RDC, inductance_mh=item.LDC)
                                       for index, item in enumerate(raw_lines, start=1)]
        converters: list[dict[str, Any]] = list()
        unsaved_q: int = 0
        for item in raw_converters:
            linked_buses: list[int] = [bus.IDC for bus in raw_buses if bus.IB == item.IB and item.IB != 0]
            dc_index: int | None = item.saved_dc_bus_index
            if dc_index is None and len(linked_buses) == 1:
                dc_index = linked_buses[0]
            else:
                pass
            if item.saved_q_mvar is None:
                unsaved_q += 1
            else:
                pass
            converters.append(dict(bus=item.IB, stored_dc_bus_index=dc_index, stored_control_code=item.CNVCOD,
                                   setpoint=item.SETVL,
                                   setpoint_unit="kV" if item.IB in (network.VCONV, network.VCONVN) and item.IB != 0
                                   else "MW" if network.MDC == 1 else "A",
                                   active_power_mw=item.saved_p_mw if item.saved_p_mw is not None else
                                   item.SETVL if network.MDC == 1 else float("nan"),
                                   reactive_power_mvar=item.saved_q_mvar if item.saved_q_mvar is not None else 0.0,
                                   candidate_substation_node=dict(number=item.saved_ac_node) if item.saved_ac_node is not None else None,
                                   bridges=item.N, tap_pu=item.TAP, min_angle_degrees=item.ANGMN, max_angle_degrees=item.ANGMX))
        # Do not create a partial topology when the binary layout was not fully decoded.
        if (len(dc_records) != network.NDCBS
                or len(lines) != network.NDCLN or len(converters) != network.NCONV):
            logger.add_error("Multi-terminal DC topology is incomplete; network not converted", device=network.NAME)
        elif network.VCONVN != 0 or any(item.IDC2 != 0 for item in raw_buses):
            logger.add_error("Multi-terminal DC negative-pole topology is not decoded; network not converted", device=network.NAME)
        elif network.MDC not in (1, 2):
            logger.add_error("Multi-terminal DC network control mode is unsupported; network not converted",
                             device=network.NAME, value=network.MDC)
        else:
            indices: set[int] = {item["record_index"] for item in dc_records}
            voltage_controllers: list[dict[str, Any]] = [item for item in converters if item.get("setpoint_unit") == "kV"]
            ac_buses: list[Bus] = list()
            missing_terminal: bool = False
            fallback_count: int = 0
            for converter in converters:
                number: int = converter["bus"]
                nodes: set[int] = terminal_nodes.get((number, network.NAME), set())
                candidate: dict[str, Any] | None = converter.get("candidate_substation_node", None)
                if candidate is not None:
                    target: Bus | None = buses.get(f"{number}:{candidate['number']}", None)
                elif len(nodes) == 1:
                    target = buses.get(f"{number}:{next(iter(nodes))}", None)
                elif len(nodes) > 1:
                    target = None
                else:
                    target = buses.get(str(number), None)
                    if target is None:
                        target = representative.get(number, None)
                        if target is not None:
                            fallback_count += 1
                        else:
                            pass
                    else:
                        pass
                if target is None:
                    missing_terminal = True
                else:
                    ac_buses.append(target)
            valid_lines: bool = all(item["from_dc_bus_index"] in indices and item["to_dc_bus_index"] in indices
                                    and item["from_dc_bus_index"] != item["to_dc_bus_index"]
                                    and math.isfinite(item["resistance_ohm"]) and item["resistance_ohm"] > 0
                                    for item in lines)
            valid_converters: bool = all(item.get("stored_dc_bus_index") in indices
                                         and item.get("stored_control_code", -1) >= 0
                                         and all(math.isfinite(item[key]) for key in
                                                 ("setpoint", "active_power_mw", "reactive_power_mvar"))
                                         for item in converters)
            reachable: set[int] = set()
            if valid_lines and valid_converters and len(voltage_controllers) == 1:
                # Reject disconnected DC islands, which would lack a voltage reference.
                adjacency: dict[int, list[int]] = {index: list() for index in indices}
                for item in lines:
                    adjacency[item["from_dc_bus_index"]].append(item["to_dc_bus_index"])
                    adjacency[item["to_dc_bus_index"]].append(item["from_dc_bus_index"])
                pending: list[int] = [voltage_controllers[0]["stored_dc_bus_index"]]
                while pending:
                    current: int = pending.pop()
                    if current not in reachable and current in adjacency:
                        reachable.add(current)
                        pending.extend(adjacency[current])
                    else:
                        pass
            else:
                pass
            if (len(indices) != len(dc_records) or not valid_lines or not valid_converters or missing_terminal
                    or len(voltage_controllers) != 1 or voltage_controllers[0]["setpoint"] <= 0
                    or reachable != indices
                    or not math.isfinite(circuit.SBASE) or circuit.SBASE <= 0):
                logger.add_error("Multi-terminal DC topology or controls cannot be validated; network not converted",
                                 device=network.NAME)
            else:
                # The PSS/E voltage-controlling station supplies the common DC voltage base.
                voltage_base: float = voltage_controllers[0]["setpoint"]
                impedance_base: float = voltage_base * voltage_base / circuit.SBASE
                dc_buses: dict[int, Bus] = dict()
                for item in dc_records:
                    saved_voltage: float | None = item.get("candidate_voltage_kv", None)
                    initial_voltage: float = (saved_voltage / voltage_base
                                              if saved_voltage is not None and math.isfinite(saved_voltage)
                                              and saved_voltage > 0 else 1.0)
                    dc_bus: Bus = Bus(name=f"{network.NAME} / {item['name']}",
                                      code=f"SAV-MTDC:{network.NAME}:{item['record_index']}",
                                      Vnom=voltage_base, Vm0=initial_voltage, is_dc=True)
                    grid.add_bus(dc_bus)
                    dc_buses[item["record_index"]] = dc_bus
                for item in lines:
                    line: DcLine = DcLine(name=f"{network.NAME} / {item['from_dc_bus_name']}–{item['to_dc_bus_name']} {item['circuit_id']}",
                                          code=f"SAV-MTDC:{network.NAME}:line:{item['record_index']}",
                                          bus_from=dc_buses[item["from_dc_bus_index"]],
                                          bus_to=dc_buses[item["to_dc_bus_index"]],
                                          r=item["resistance_ohm"] / impedance_base)
                    line.comment = f"SAV multi-terminal DC line; inductance {item['inductance_mh']} mH"
                    grid.add_dc_line(line)
                current_mode_count: int = 0
                for index, item in enumerate(converters):
                    if item["setpoint_unit"] == "kV":
                        control: ConverterControlType = ConverterControlType.Vm_dc
                        control_value: float = item["setpoint"] / voltage_base
                    elif item["setpoint_unit"] == "MW":
                        control = ConverterControlType.Pac
                        control_value = item["setpoint"]
                    else:
                        # VeraGrid has no equivalent DC-current control; retain the saved AC power.
                        control = ConverterControlType.Pac
                        control_value = item["active_power_mw"]
                        current_mode_count += 1
                    converter: VSC = VSC(name=f"{network.NAME} / converter {index + 1}",
                                         code=f"SAV-MTDC:{network.NAME}:converter:{index + 1}",
                                         bus_from=dc_buses[item["stored_dc_bus_index"]], bus_to=ac_buses[index],
                                         active=True,
                                         # SAV LCC fields have no validated mapping to VSC loss coefficients.
                                         alpha1=0.0, alpha2=0.0, alpha3=0.0,
                                         control1=control, control1_val=control_value,
                                         control2=ConverterControlType.Qac, control2_val=item["reactive_power_mvar"])
                    converter.comment = (f"SAV LCC equivalent; control code {item['stored_control_code']}, "
                                         f"bridges {item['bridges']}, tap {item['tap_pu']}, "
                                         f"angle limits {item['min_angle_degrees']}–{item['max_angle_degrees']} deg")
                    grid.add_vsc(converter)
                logger.add_warning("Multi-terminal LCC controls approximated by VSC controls with saved reactive power",
                                   device=network.NAME, value=len(converters))
                if unsaved_q:
                    logger.add_warning("Multi-terminal converter reactive power is not available; zero assumed",
                                       device=network.NAME, value=unsaved_q)
                else:
                    pass
                logger.add_warning("LCC-to-VSC loss coefficients are not established; converter losses set to zero",
                                   device=network.NAME, value=len(converters))
                logger.add_warning("Multi-terminal DC line status is not decoded; lines assumed in service",
                                   device=network.NAME)
                if current_mode_count:
                    logger.add_warning("DC-current-controlled converters use saved active power instead",
                                       device=network.NAME, value=current_mode_count)
                else:
                    pass
                if fallback_count:
                    logger.add_warning("Multi-terminal converter node not resolved; using representative bus",
                                       device=network.NAME, value=fallback_count)
                else:
                    pass
                if any(item.get("inductance_mh", 0.0) != 0.0 for item in lines):
                    logger.add_warning("DC line inductance is retained in comments but not applied to the static model",
                                       device=network.NAME)
                else:
                    pass
                if any(item.get("grounding_resistance", 0.0) != 0.0 for item in dc_records):
                    logger.add_warning("Multi-terminal DC bus grounding resistance is not represented",
                                       device=network.NAME)
                else:
                    pass

