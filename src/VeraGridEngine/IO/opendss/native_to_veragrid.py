# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Convert the supported native OpenDSS model subset to VeraGrid."""

import math
import re

import numpy as np

import VeraGridEngine.Devices as dev
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.enumerations import ExternalGridMode, ShuntConnectionType, WindingType, LoadModelType, ShuntControlMode
from VeraGridEngine.IO.opendss.native_parser import DSSCircuit, DSSObject, parse_opendss



def _kron_neutral(matrix: np.ndarray, n: int) -> np.ndarray:
    """Kron-reduce conductors after ABC, following OpenDSS conductor ordering.

    :param matrix: Complex or real conductor impedance/admittance matrix.
    :param n: Number of conductors represented by the matrix.
    :return: Reduced phase matrix.
    """
    phase_count = min(n, 3)
    phase = matrix[:phase_count, :phase_count].copy()
    if n > phase_count:
        phase_neutral = matrix[:phase_count, phase_count:]
        neutral_phase = matrix[phase_count:, :phase_count]
        neutral = matrix[phase_count:, phase_count:]
        try:
            phase = phase - phase_neutral @ np.linalg.solve(neutral, neutral_phase)
        except np.linalg.LinAlgError:
            pass
    return phase


def _positive_sequence(matrix: np.ndarray, n: int) -> complex:
    """Reduce a conductor matrix to positive sequence.

    :param matrix: Conductor matrix in row-major form.
    :param n: Number of conductors represented by the matrix.
    :return: Positive-sequence matrix value.
    """
    values = np.asarray(matrix, dtype=complex).reshape(n, n)
    phase_count = min(n, 3)
    phase = _kron_neutral(matrix=values, n=n)
    self_avg = np.trace(phase) / phase_count
    mutual_avg = ((phase.sum() - np.trace(phase)) / (phase_count * (phase_count - 1))
                  if phase_count > 1 else 0j)
    return complex(self_avg - mutual_avg)


def _zero_sequence(matrix: np.ndarray, n: int) -> complex:
    """Reduce a conductor matrix to its zero-sequence value.

    :param matrix: Conductor matrix in row-major form.
    :param n: Number of conductors represented by the matrix.
    :return: Zero-sequence matrix value.
    """
    values = np.asarray(matrix, dtype=complex).reshape(n, n)
    phase = _kron_neutral(matrix=values, n=n)
    return complex(phase.sum() / phase.shape[0])


def _record_matrix(line: dev.Line, zabc_pu: np.ndarray, yabc_pu: np.ndarray) -> None:
    """Store complete imported ABC series and shunt matrices in VeraGrid NABC form.

    :param line: VeraGrid line receiving the matrices.
    :param zabc_pu: ABC series impedance matrix in per-unit.
    :param yabc_pu: ABC shunt admittance matrix in per-unit.
    :return: None.
    """
    line.disable_auto_updates()
    ys = dev.AdmittanceMatrix(size=4)
    ys.values[1:4, 1:4] = np.linalg.pinv(zabc_pu, rcond=1e-12)
    ys.phA = ys.phB = ys.phC = True
    ysh = dev.AdmittanceMatrix(size=4)
    # VeraGrid stores line shunt matrices at 1e6 scale; the compiler converts
    # them back to per-unit when assembling the branch stamps.
    ysh.values[1:4, 1:4] = yabc_pu * 1e6
    ysh.phA = ysh.phB = ysh.phC = True
    line.ys = ys
    line.ysh = ysh



def _values(obj: DSSObject) -> dict[str, str]:
    """Return the last assignment to each property of an object.

    :param obj: Parsed OpenDSS object.
    :return: Property lookup.
    """
    values: dict[str, str] = dict()
    for key, value in obj.properties:
        values[key] = value
    return values


def _bus_name(value: str) -> str:
    """Normalize a terminal reference.

    :param value: Bus name, possibly with node suffixes.
    :return: Case-insensitive bus name.
    """
    return value.split('.', 1)[0].lower()


def _array(value: str) -> list[str]:
    """Read an OpenDSS array of simple values.

    :param value: Array text.
    :return: Individual values.
    """
    return [item for item in re.split(r'[\s,]+', value.strip('[](){} ')) if item]



def _number(value: str) -> float:
    """Evaluate a number or a basic OpenDSS reverse-Polish expression.

    :param value: Number or parenthesized expression.
    :return: Numeric value.
    """
    if value.startswith(('(', '[', '{')):
        stack: list[float] = list()
        for token in _array(value):
            if token in ('+', '-', '*', '/', '^', 'atan2'):
                if len(stack) < 2:
                    raise ValueError(f'Invalid RPN expression {value}')
                else:
                    right: float = stack.pop()
                    left: float = stack.pop()
                    if token == '+':
                        stack.append(left + right)
                    elif token == '-':
                        stack.append(left - right)
                    elif token == '*':
                        stack.append(left * right)
                    elif token == '/':
                        stack.append(left / right)
                    elif token == '^':
                        stack.append(left ** right)
                    else:
                        stack.append(math.degrees(math.atan2(left, right)))
            elif token.lower() == 'pi':
                stack.append(math.pi)
            elif token.lower() in ('sqrt', 'sqr', 'sin', 'cos', 'tan', 'asin', 'acos', 'atan', 'ln', 'log10', 'exp', 'inv'):
                if not stack:
                    raise ValueError(f'Invalid RPN expression {value}')
                else:
                    x: float = stack.pop()
                    operation: str = token.lower()
                    if operation == 'sqrt':
                        stack.append(math.sqrt(x))
                    elif operation == 'sqr':
                        stack.append(x * x)
                    elif operation == 'sin':
                        stack.append(math.sin(math.radians(x)))
                    elif operation == 'cos':
                        stack.append(math.cos(math.radians(x)))
                    elif operation == 'tan':
                        stack.append(math.tan(math.radians(x)))
                    elif operation == 'asin':
                        stack.append(math.degrees(math.asin(x)))
                    elif operation == 'acos':
                        stack.append(math.degrees(math.acos(x)))
                    elif operation == 'atan':
                        stack.append(math.degrees(math.atan(x)))
                    elif operation == 'ln':
                        stack.append(math.log(x))
                    elif operation == 'log10':
                        stack.append(math.log10(x))
                    elif operation == 'exp':
                        stack.append(math.exp(x))
                    else:
                        stack.append(1.0 / x)
            else:
                stack.append(float(token))
        if len(stack) != 1:
            raise ValueError(f'Invalid RPN expression {value}')
        else:
            return stack[0]
    else:
        return float(value)

def _matrix(value: str, size: int) -> np.ndarray:
    """Read a symmetric lower-triangular OpenDSS matrix.

    :param value: Matrix text.
    :param size: Number of conductors.
    :return: Symmetric matrix.
    """
    rows: list[str] = value.strip('[](){} ').split('|')
    result: np.ndarray = np.zeros((size, size), dtype=float)
    if len(rows) != size:
        raise ValueError(f'Expected {size} matrix rows, got {len(rows)}')
    else:
        for row, text in enumerate(rows):
            entries: list[str] = _array(text)
            if len(entries) not in (row + 1, size):
                raise ValueError(f'Invalid symmetric matrix row {row + 1}')
            else:
                for column, entry in enumerate(entries):
                    result[row, column] = float(entry)
                    result[column, row] = float(entry)
    return result


def _windings(obj: DSSObject) -> list[dict[str, str]]:
    """Resolve array and active-winding assignments in their original order.

    :param obj: Transformer object.
    :return: Winding properties in winding order.
    """
    windings: list[dict[str, str]] = [dict(), dict()]
    selected: int = 0
    for key, value in obj.properties:
        if key == 'windings':
            count: int = int(value)
            if count > len(windings):
                windings.extend(dict() for _ in range(count - len(windings)))
            else:
                windings = windings[:count]
        elif key == 'wdg':
            selected = int(value) - 1
        elif key in ('bus', 'kv', 'kva', 'conn', '%r', 'tap'):
            if 0 <= selected < len(windings):
                windings[selected][key] = value
            else:
                pass
        elif key in ('buses', 'kvs', 'kvas', 'conns', '%rs', 'taps'):
            field: str = {'buses': 'bus', 'kvs': 'kv', 'kvas': 'kva', 'conns': 'conn', '%rs': '%r', 'taps': 'tap'}[key]
            for index, item in enumerate(_array(value)):
                if index < len(windings):
                    windings[index][field] = item
                else:
                    pass
        else:
            pass
    return windings


def _line_values(circuit: DSSCircuit, obj: DSSObject, logger: Logger) -> dict[str, str]:
    """Apply line-code properties at the point where they are assigned.

    :param circuit: Parsed model.
    :param obj: Line being converted.
    :param logger: Diagnostic destination.
    :return: Effective supported properties.
    """
    values: dict[str, str] = dict()
    for index, (key, value) in enumerate(obj.properties):
        if key == 'linecode':
            code_properties: list[tuple[str, str]] | None = obj.linecode_states.get(index, None)
            if code_properties is None:
                logger.add_warning(msg='Line references missing LineCode', device=obj.name, value=value, device_class='OpenDSS import')
                values['invalid'] = 'yes'
            else:
                code_values: dict[str, str] = dict(code_properties)
                for field in ('r1', 'x1', 'r0', 'x0', 'c1', 'c0', 'rmatrix', 'xmatrix', 'cmatrix', 'normamps', 'units', 'nphases', 'basefreq'):
                    if field in code_values:
                        values[field] = code_values[field]
                    else:
                        pass
                values['phases'] = code_values.get('nphases', '3')
                values['codeunits'] = code_values.get('units', 'none')
                values['linecode'] = value
        elif key == 'phases' and ('rmatrix' in values or 'xmatrix' in values) and value != values.get('phases', value):
            logger.add_warning(msg='OpenDSS ignores phase changes after a matrix line code', device=obj.name, device_class='OpenDSS import')
        else:
            values[key] = value
    return values



def _geometry_templates(circuit: DSSCircuit, grid: dev.MultiCircuit, logger: Logger) -> dict[str, dev.OverheadLineType]:
    """Build supported reduced overhead geometries using VeraGrid's line model.

    :param circuit: Parsed OpenDSS objects.
    :param grid: Circuit receiving physical wire and tower templates.
    :param logger: Diagnostic destination.
    :return: Computed geometries indexed by name.
    """
    units: dict[str, float] = {'mi': 1.609344, 'kft': 0.3048, 'km': 1.0, 'm': 0.001,
                               'ft': 0.0003048, 'in': 0.0000254, 'cm': 0.00001}
    wires: dict[str, dev.Wire] = dict()
    geometries: dict[str, dev.OverheadLineType] = dict()
    for obj in circuit.objects.values():
        if obj.class_name == 'wiredata':
            values: dict[str, str] = _values(obj)
            resistance_unit: float | None = units.get(values.get('runits', '').lower(), None)
            gmr_unit: float | None = units.get(values.get('gmrunits', '').lower(), None)
            radius_unit: float | None = units.get(values.get('radunits', '').lower(), None)
            if resistance_unit is None or gmr_unit is None or radius_unit is None or 'gmrac' not in values or ('rac' not in values and 'rdc' not in values) or ('diam' not in values and 'radius' not in values):
                logger.add_warning(msg='WireData has incomplete geometry or units', device=obj.name, device_class='OpenDSS import')
            else:
                diameter: float = _number(values['diam']) if 'diam' in values else 2 * _number(values['radius'])
                wire: dev.Wire = dev.Wire(name=obj.name, r=_number(values.get('rac', values.get('rdc', '0'))) / resistance_unit,
                    gmr=_number(values['gmrac']) * gmr_unit * 1e6, diameter=diameter * radius_unit * 1e6,
                    max_current=_number(values.get('normamps', '0')) / 1000)
                wires[obj.name] = wire
                grid.add_wire(obj=wire)
        else:
            pass
    for obj in circuit.objects.values():
        if obj.class_name == 'linegeometry':
            values = _values(obj)
            count: int = int(values.get('nconds', '3'))
            phase_count: int = int(values.get('nphases', '3'))
            conductors: list[dict[str, str]] = [dict() for _ in range(count)]
            selected: int = 0
            for key, value in obj.properties:
                if key == 'cond':
                    selected = int(value) - 1
                elif key in ('wire', 'x', 'h', 'units') and 0 <= selected < count:
                    conductors[selected][key] = value
                else:
                    pass
            if phase_count != 3 or count < 3 or (count > 3 and values.get('reduce', 'no').lower() not in ('yes', 'y', 'true', '1')):
                logger.add_warning(msg='Only reduced three-phase overhead geometry is supported', device=obj.name, device_class='OpenDSS import')
            else:
                tower: dev.OverheadLineType = dev.OverheadLineType(name=obj.name, frequency=grid.fBase)
                valid: bool = True
                for index, conductor in enumerate(conductors):
                    item: dev.Wire | None = wires.get(conductor.get('wire', '').lower(), None)
                    coordinate_unit: float | None = units.get(conductor.get('units', '').lower(), None)
                    if item is None or coordinate_unit is None or 'x' not in conductor or 'h' not in conductor:
                        valid = False
                    else:
                        tower.add_wire_relationship(wire=item, xpos=_number(conductor['x']) * coordinate_unit * 1000,
                            ypos=_number(conductor['h']) * coordinate_unit * 1000, phase=index + 1 if index < 3 else 0)
                if valid:
                    tower.compute()
                    if tower.z_abc is not None and tower.y_abc is not None and tower.z_abc.shape == (3, 3):
                        geometries[obj.name] = tower
                        grid.add_overhead_line(obj=tower)
                    else:
                        logger.add_warning(msg='LineGeometry could not be calculated', device=obj.name, device_class='OpenDSS import')
                else:
                    logger.add_warning(msg='LineGeometry has incomplete conductor data', device=obj.name, device_class='OpenDSS import')
        else:
            pass
    return geometries

def native_opendss_to_veragrid(path: str, logger: Logger | None = None) -> dev.MultiCircuit | None:
    """Import supported objects from an OpenDSS master script.

    The conversion is a balanced approximation; consult diagnostics for
    unsupported properties, phase topology and control behavior.

    :param path: OpenDSS master file.
    :param logger: Optional destination for diagnostics.
    :return: VeraGrid circuit, or None if the entry file cannot form a circuit.
    """
    import_logger: Logger = logger if logger is not None else Logger()
    previous_errors: int = import_logger.error_count()
    circuit: DSSCircuit = parse_opendss(path, import_logger)
    if import_logger.error_count() > previous_errors:
        return None
    else:
        pass
    source: DSSObject | None = None
    for obj in circuit.objects.values():
        if obj.class_name == 'circuit':
            source = obj
        else:
            pass
    if source is None:
        import_logger.add_error(msg='No circuit was defined; this may be a component file. Select the OpenDSS master or another script that creates a circuit', value=path, device_class='OpenDSS import')
        return None
    else:
        pass
    frequency: float = float(circuit.options.get('defaultbasefrequency', '60'))
    grid: dev.MultiCircuit = dev.MultiCircuit(name=source.name if source is not None else 'OpenDSS', fbase=frequency)
    buses: dict[str, dev.Bus] = dict()
    if source is not None:
        source_values: dict[str, str] = _values(source)
        source_bus: str = _bus_name(source_values.get('bus1', 'sourcebus'))
        bus: dev.Bus = dev.Bus(name=source_bus, Vnom=_number(source_values.get('basekv', '115')))
        buses[source_bus] = bus
        grid.add_bus(obj=bus)
        internal_bus: dev.Bus = dev.Bus(name=f'{source_bus}__opendss_source', Vnom=bus.Vnom, is_slack=True)
        grid.add_bus(obj=internal_bus)
        grid.add_external_grid(bus=internal_bus, api_obj=dev.ExternalGrid(name='source', Vm=_number(source_values.get('pu', '1')), Va=math.radians(_number(source_values.get('angle', '0'))), mode=ExternalGridMode.VD))
        _convert_source_impedance(source_values, bus, internal_bus, grid, import_logger)
    else:
        import_logger.add_error(msg='No OpenDSS circuit source was defined', device_class='OpenDSS import')
    geometries: dict[str, dev.OverheadLineType] = _geometry_templates(circuit, grid, import_logger)
    # Collect buses before resolving voltage bases and constructing equipment.
    for obj in circuit.objects.values():
        values: dict[str, str] = _values(obj)
        terminals: list[str] = list()
        if obj.class_name in ('line', 'load', 'capacitor'):
            terminals = [values.get('bus1', ''), values.get('bus2', '')]
        elif obj.class_name == 'transformer':
            terminals = [winding.get('bus', '') for winding in _windings(obj)]
        else:
            pass
        for terminal in terminals:
            bus_name: str = _bus_name(terminal)
            if bus_name and bus_name not in buses:
                bus = dev.Bus(name=bus_name, Vnom=0.0)
                buses[bus_name] = bus
                grid.add_bus(obj=bus)
            else:
                pass
    # Winding ratings establish approximate bases; OpenDSS solves to determine them.
    legal_bases: list[float] = [_number(item) for item in _array(circuit.options.get('voltagebases', '[]'))]
    for obj in circuit.objects.values():
        if obj.class_name == 'transformer':
            phases: int = int(_values(obj).get('phases', '3'))
            for winding in _windings(obj):
                winding_bus: dev.Bus | None = buses.get(_bus_name(winding.get('bus', '')), None)
                if winding_bus is not None and 'kv' in winding:
                    winding_kv: float = _number(winding['kv'])
                    if phases == 1 and winding.get('conn', 'wye').lower() in ('wye', 'y', 'ln'):
                        winding_kv *= math.sqrt(3.0)
                    else:
                        pass
                    if legal_bases:
                        nearest: float = legal_bases[0]
                        for candidate in legal_bases:
                            if abs(candidate - winding_kv) < abs(nearest - winding_kv):
                                nearest = candidate
                            else:
                                pass
                        winding_kv = nearest
                    else:
                        pass
                    if winding_bus.Vnom == 0:
                        winding_bus.Vnom = winding_kv
                    else:
                        pass
                else:
                    pass
        else:
            pass
    for iteration in range(len(buses)):
        changed: bool = False
        for obj in circuit.objects.values():
            if obj.class_name == 'line':
                values = _values(obj)
                bus_from: dev.Bus | None = buses.get(_bus_name(values.get('bus1', '')), None)
                bus_to: dev.Bus | None = buses.get(_bus_name(values.get('bus2', '')), None)
                if bus_from is not None and bus_to is not None:
                    if bus_from.Vnom > 0 and bus_to.Vnom == 0:
                        bus_to.Vnom = bus_from.Vnom
                        changed = True
                    elif bus_to.Vnom > 0 and bus_from.Vnom == 0:
                        bus_from.Vnom = bus_to.Vnom
                        changed = True
                    else:
                        pass
                else:
                    pass
            else:
                pass
        if not changed:
            break
        else:
            pass
    capacitor_controls: dict[str, list[DSSObject]] = dict()
    for control in circuit.objects.values():
        if control.class_name == 'capcontrol':
            control_values: dict[str, str] = _values(control)
            capacitor_name: str = control_values.get('capacitor', '').lower().removeprefix('capacitor.')
            if control_values.get('enabled', 'yes').lower() not in ('no', 'n', 'false', '0'):
                capacitor_controls.setdefault(capacitor_name, list()).append(control)
                if f'capacitor.{capacitor_name}' not in circuit.objects:
                    import_logger.add_warning(msg='Capacitor control references a missing capacitor', device=control.name, value=capacitor_name, device_class='OpenDSS import')
                else:
                    pass
            else:
                pass
        else:
            pass
    for obj in circuit.objects.values():
        values = _values(obj)
        try:
            if obj.class_name == 'line':
                _convert_line(circuit, obj, buses, grid, import_logger, geometries)
            elif obj.class_name == 'load':
                _convert_load(obj, buses, grid, import_logger)
            elif obj.class_name == 'transformer':
                _convert_transformer(obj, buses, grid, import_logger)
            elif obj.class_name == 'capacitor':
                capacitor_bus: dev.Bus | None = buses.get(_bus_name(values.get('bus1', '')), None)
                if capacitor_bus is not None:
                    kvar: float = _number(values.get('kvar', '1200')) / 1000.0
                    capacitor_phases: int = int(values.get('phases', '3'))
                    capacitor_nodes: list[int] = [int(item) for item in values.get('bus1', '').split('.')[1:] if item.isdigit() and int(item) in (1, 2, 3)]
                    if not capacitor_nodes:
                        capacitor_nodes = list(range(1, capacitor_phases + 1))
                    else:
                        capacitor_nodes = capacitor_nodes[:capacitor_phases]
                    phase_b: list[float] = [0.0, 0.0, 0.0]
                    for phase in capacitor_nodes:
                        phase_b[phase - 1] = kvar / len(capacitor_nodes)
                    controls: list[DSSObject] = capacitor_controls.get(obj.name, list())
                    control_values = _values(controls[0]) if len(controls) == 1 else dict()
                    control_type: str = control_values.get('type', 'current').lower()
                    states: list[str] = _array(values.get('states', '[1]'))
                    voltage_control: bool = (len(controls) == 1 and control_type in ('voltage', 'v')
                                             and capacitor_phases == 3 and len(capacitor_nodes) == 3
                                             and int(values.get('numsteps', '1')) == 1 and len(states) == 1)
                    if voltage_control:
                        monitored: DSSObject | None = circuit.objects.get(control_values.get('element', '').lower(), None)
                        terminal: str = control_values.get('terminal', '1')
                        monitored_name: str = control_values.get('vbus', '')
                        if not monitored_name and monitored is not None:
                            monitored_name = _values(monitored).get('bus' + terminal, '')
                        else:
                            pass
                        monitored_bus: dev.Bus | None = buses.get(_bus_name(monitored_name), None)
                        if monitored_bus is None:
                            monitored_bus = capacitor_bus
                            import_logger.add_warning(msg='Capacitor control monitored bus could not be resolved', device=controls[0].name, value=monitored_name, device_class='OpenDSS import')
                        else:
                            pass
                        ptratio: float = _number(control_values.get('ptratio', '60'))
                        voltage_base: float = monitored_bus.Vnom * 1000.0 / math.sqrt(3.0)
                        if values.get('conn', 'wye').lower() in ('d', 'delta', 'll'):
                            voltage_base *= math.sqrt(3.0)
                        else:
                            pass
                        if voltage_base <= 0.0:
                            raise ValueError('Capacitor control monitored bus has no voltage base')
                        else:
                            pass
                        vmin: float = _number(control_values.get('onsetting', '300')) * ptratio / voltage_base
                        vmax: float = _number(control_values.get('offsetting', '200')) * ptratio / voltage_base
                        controlled: dev.ControllableShunt = dev.ControllableShunt(name=obj.name, number_of_steps=1,
                            step=int(float(states[0]) != 0.0), b_per_step=kvar, Bmin=0.0, Bmax=kvar,
                            B=kvar if float(states[0]) != 0.0 else 0.0, control_mode=ShuntControlMode.Discrete,
                            vmin=vmin, vmax=vmax, control_bus=monitored_bus,
                            active=values.get('enabled', 'yes').lower() not in ('no', 'n', 'false', '0'))
                        controlled.conn = ShuntConnectionType.Delta if values.get('conn', 'wye').lower() in ('d', 'delta', 'll') else ShuntConnectionType.GroundedStar
                        grid.add_controllable_shunt(bus=capacitor_bus, api_obj=controlled)
                        import_logger.add_warning(msg='Capacitor voltage control is approximate: phase measurement, delays and three-phase switching are not modeled', device=controls[0].name, device_class='OpenDSS import')
                        if monitored_bus is not capacitor_bus:
                            import_logger.add_warning(msg='Discrete shunt control currently measures its local bus', device=controls[0].name, value=monitored_bus.name, device_class='OpenDSS import')
                        else:
                            pass
                    else:
                        if len(states) == 1 and float(states[0]) == 0.0:
                            kvar = 0.0
                            phase_b = [0.0, 0.0, 0.0]
                        else:
                            pass
                        capacitor: dev.Shunt = dev.Shunt(name=obj.name, B=kvar, B1=phase_b[0], B2=phase_b[1], B3=phase_b[2], active=values.get('enabled', 'yes').lower() not in ('no', 'n', 'false', '0'))
                        capacitor.phA, capacitor.phB, capacitor.phC = 1 in capacitor_nodes, 2 in capacitor_nodes, 3 in capacitor_nodes
                        capacitor.conn = ShuntConnectionType.Delta if values.get('conn', 'wye').lower() in ('d', 'delta', 'll') else ShuntConnectionType.GroundedStar
                        grid.add_shunt(bus=capacitor_bus, api_obj=capacitor)
                        if controls:
                            import_logger.add_warning(msg='Capacitor switching controls are not preserved', device=obj.name, value=control_type, device_class='OpenDSS import')
                        else:
                            pass
                else:
                    import_logger.add_warning(msg='Capacitor has no bus', device=obj.name, device_class='OpenDSS import')
            elif obj.class_name not in ('circuit', 'linecode', 'linegeometry', 'wiredata', 'capcontrol'):
                import_logger.add_warning(msg='Unsupported OpenDSS object', device=f'{obj.class_name}.{obj.name}', device_class='OpenDSS import')
            else:
                pass
        except (ValueError, ZeroDivisionError, np.linalg.LinAlgError) as error:
            import_logger.add_error(msg='Cannot convert OpenDSS object', device=f'{obj.class_name}.{obj.name}', value=str(error), device_class='OpenDSS import')
    return grid



def _convert_source_impedance(values: dict[str, str], bus: dev.Bus, internal_bus: dev.Bus, grid: dev.MultiCircuit, logger: Logger) -> None:
    """Attach source sequence impedances for the short-circuit compiler.

    :param values: Source property lookup.
    :param bus: Source bus.
    :param internal_bus: Internal ideal source bus.
    :param grid: Destination circuit.
    :param logger: Diagnostic destination.
    """
    zbase: float = bus.Vnom ** 2 / grid.Sbase
    if any(field in values for field in ('r1', 'x1', 'r0', 'x0', 'r2', 'x2')):
        r1: float = _number(values.get('r1', '1.65'))
        x1: float = _number(values.get('x1', '6.6'))
        r0: float = _number(values.get('r0', '1.9'))
        x0: float = _number(values.get('x0', '5.7'))
        r2: float = _number(values.get('r2', str(r1)))
        x2: float = _number(values.get('x2', str(x1)))
    else:
        mva3: float = _number(values.get('mvasc3', '2000'))
        mva1: float = _number(values.get('mvasc1', '2100'))
        ratio1: float = _number(values.get('x1r1', '4'))
        ratio0: float = _number(values.get('x0r0', '3'))
        x1 = bus.Vnom ** 2 / mva3 / math.sqrt(1 + 1 / ratio1 ** 2)
        r1 = x1 / ratio1
        r2, x2 = r1, x1
        a: float = 1 + ratio0 ** 2
        b: float = 4 * (r1 + x1 * ratio0)
        c: float = 4 * (r1 ** 2 + x1 ** 2) - (3 * bus.Vnom ** 2 / mva1) ** 2
        r0 = (-b + math.sqrt(b * b - 4 * a * c)) / (2 * a)
        x0 = r0 * ratio0
    grid.add_line(obj=dev.Line(name='OpenDSS source impedance', bus_from=internal_bus, bus_to=bus,
        r=r1 / zbase, x=x1 / zbase, r2=r2 / zbase, x2=x2 / zbase, r0=r0 / zbase, x0=x0 / zbase))
    # The internal generator supplies the ideal voltage behind the source impedance.
    grid.add_generator(bus=internal_bus, api_obj=dev.Generator(name='OpenDSS ideal source', P=0.0, vset=_number(values.get('pu', '1')),
        r1=1e-10, x1=1e-10, r2=1e-10, x2=1e-10, r0=1e-10, x0=1e-10))
    unsupported: set[str] = set(values) & {'isc3', 'isc1', 'z1', 'z2', 'z0', 'puz1', 'puz2', 'puz0'}
    if unsupported:
        logger.add_warning(msg='Source impedance properties not mapped', device=bus.name, value=sorted(unsupported), device_class='OpenDSS import')
    else:
        pass


def _record_phase_line(branch: dev.Line, impedance: np.ndarray, admittance: np.ndarray, nodes: list[int]) -> None:
    """Store phase-specific series and shunt matrices on a VeraGrid line.

    :param branch: Destination branch.
    :param impedance: Series impedance on the system base.
    :param admittance: Total shunt admittance on the system base.
    :param nodes: OpenDSS phase numbers in conductor order.
    """
    branch.disable_auto_updates()
    series: dev.AdmittanceMatrix = dev.AdmittanceMatrix(size=4)
    shunt: dev.AdmittanceMatrix = dev.AdmittanceMatrix(size=4)
    inverse: np.ndarray = np.linalg.pinv(impedance, rcond=1e-12)
    for row, phase_row in enumerate(nodes):
        for column, phase_column in enumerate(nodes):
            series.values[phase_row, phase_column] = inverse[row, column]
            shunt.values[phase_row, phase_column] = admittance[row, column] * 1e6
    series.phA = shunt.phA = 1 in nodes
    series.phB = shunt.phB = 2 in nodes
    series.phC = shunt.phC = 3 in nodes
    branch.ys = series
    branch.ysh = shunt

def _convert_line(circuit: DSSCircuit, obj: DSSObject, buses: dict[str, dev.Bus], grid: dev.MultiCircuit, logger: Logger, geometries: dict[str, dev.OverheadLineType]) -> None:
    """Convert a line with sequence or symmetric phase matrix parameters.

    :param circuit: Parsed model.
    :param obj: Line definition.
    :param buses: Bus lookup.
    :param grid: Destination circuit.
    :param logger: Diagnostic destination.
    :param geometries: Computed overhead line templates.
    """
    values: dict[str, str] = _line_values(circuit, obj, logger)
    bus_from: dev.Bus | None = buses.get(_bus_name(values.get('bus1', '')), None)
    bus_to: dev.Bus | None = buses.get(_bus_name(values.get('bus2', '')), None)
    unsupported: set[str] = set(values) - {'bus1', 'bus2', 'phases', 'nphases', 'r1', 'x1', 'c1', 'r0', 'x0', 'c0', 'rmatrix', 'xmatrix', 'cmatrix', 'basefreq', 'length', 'units', 'normamps', 'enabled', 'linecode', 'switch', 'codeunits', 'geometry'}
    if bus_from is None or bus_to is None or bus_from.Vnom <= 0 or unsupported:
        logger.add_warning(msg='Line skipped: missing bus or voltage, or unsupported properties', device=obj.name, value=sorted(unsupported), device_class='OpenDSS import')
    else:
        phases: int = int(values.get('phases', values.get('nphases', '3')))
        length: float = _number(values.get('length', '1'))
        # Line length and line-code impedance can use different length units.
        units_to_km: dict[str, float] = {'mi': 1.609344, 'kft': 0.3048, 'km': 1.0, 'm': 0.001, 'ft': 0.0003048, 'in': 0.0000254, 'cm': 0.00001}
        line_units: str = values.get('units', 'none').lower()
        code_units: str = values.get('codeunits', line_units).lower()
        if line_units != code_units and code_units != 'none' and line_units != 'none':
            if line_units not in units_to_km or code_units not in units_to_km:
                raise ValueError(f'Unsupported length units {line_units}/{code_units}')
            else:
                length *= units_to_km[line_units] / units_to_km[code_units]
        else:
            pass
        zbase: float = bus_from.Vnom ** 2 / grid.Sbase
        if phases > 3:
            logger.add_warning(msg='Line skipped: conductor model is unsupported', device=obj.name, value=phases, device_property='phases', device_class='OpenDSS import')
        elif 'geometry' in values:
            tower: dev.OverheadLineType | None = geometries.get(values['geometry'].lower(), None)
            geometry_unit: float | None = units_to_km.get(line_units, None)
            if tower is None or geometry_unit is None or tower.z_abc is None or tower.y_abc is None:
                logger.add_warning(msg='Line skipped: unsupported geometry or units', device=obj.name, device_class='OpenDSS import')
            else:
                length_km: float = _number(values.get('length', '1')) * geometry_unit
                z_matrix: np.ndarray = tower.z_abc * length_km / zbase
                y_matrix: np.ndarray = tower.y_abc * length_km * zbase
                z1: complex = _positive_sequence(z_matrix, 3)
                z0: complex = _zero_sequence(z_matrix, 3)
                y1: complex = _positive_sequence(y_matrix, 3)
                rating_ka: float = _number(values['normamps']) / 1000 if 'normamps' in values else (float(tower.Imax[0]) if tower.Imax is not None else 0.0)
                branch: dev.Line = dev.Line(bus_from=bus_from, bus_to=bus_to, name=obj.name,
                    r=z1.real, x=z1.imag, b=y1.imag, r0=z0.real, x0=z0.imag,
                    r2=z1.real, x2=z1.imag, length=length_km, template=tower,
                    rate=rating_ka * bus_from.Vnom * math.sqrt(3),
                    active=values.get('enabled', 'yes').lower() not in ('no', 'n', 'false', '0'))
                _record_matrix(branch, z_matrix, y_matrix)
                grid.add_line(obj=branch)
                logger.add_warning(msg='Line geometry uses VeraGrid Carson and capacitance models', device=obj.name, device_class='OpenDSS import')
        elif values.get('switch', 'no').lower() in ('yes', 'y', 'true', '1'):
            grid.add_switch(obj=dev.Switch(bus_from=bus_from, bus_to=bus_to, name=obj.name, active=values.get('enabled', 'yes').lower() not in ('no', 'n', 'false', '0')))
            logger.add_warning(msg='Line switch impedance is neglected', device=obj.name, device_class='OpenDSS import')
        elif 'rmatrix' in values and 'xmatrix' in values:
            resistance: np.ndarray = _matrix(values['rmatrix'], phases)
            reactance: np.ndarray = _matrix(values['xmatrix'], phases)
            if 'cmatrix' in values:
                capacitance: np.ndarray = _matrix(values['cmatrix'], phases)
            else:
                # LineCode starts with the sequence capacitance matrix even
                # when only its series matrices are subsequently replaced.
                c1: float = _number(values.get('c1', '3.4'))
                c0: float = _number(values.get('c0', '1.6'))
                capacitance = np.full((phases, phases), (c0 - c1) / 3.0)
                np.fill_diagonal(capacitance, (2.0 * c1 + c0) / 3.0)
            impedance: np.ndarray = resistance + 1j * reactance
            z1: complex = _positive_sequence(impedance, phases) * length / zbase
            z0: complex = _zero_sequence(impedance, phases) * length / zbase
            c1: float = _positive_sequence(capacitance, phases).real
            branch: dev.Line = dev.Line(bus_from=bus_from, bus_to=bus_to, name=obj.name, r=z1.real, x=z1.imag,
                                        b=2 * math.pi * grid.fBase * c1 * 1e-9 * length * zbase,
                                        rate=_number(values.get('normamps', '400')) * bus_from.Vnom * math.sqrt(3) / 1000,
                                        active=values.get('enabled', 'yes').lower() not in ('no', 'n', 'false', '0'))
            branch.R0, branch.X0 = z0.real, z0.imag
            branch.R2, branch.X2 = branch.R, branch.X
            if phases == 3:
                _record_matrix(branch, impedance * length / zbase, 1j * 2 * math.pi * grid.fBase * capacitance * 1e-9 * length * zbase)
            else:
                from_nodes: list[int] = [int(item) for item in values.get('bus1', '').split('.')[1:] if item.isdigit() and int(item) in (1, 2, 3)]
                to_nodes: list[int] = [int(item) for item in values.get('bus2', '').split('.')[1:] if item.isdigit() and int(item) in (1, 2, 3)]
                if not from_nodes:
                    from_nodes = list(range(1, phases + 1))
                else:
                    pass
                if not to_nodes:
                    to_nodes = list(range(1, phases + 1))
                else:
                    pass
                if len(from_nodes) == phases and from_nodes == to_nodes:
                    _record_phase_line(branch, impedance * length / zbase,
                                       1j * 2 * math.pi * grid.fBase * capacitance * 1e-9 * length * zbase,
                                       from_nodes)
                else:
                    logger.add_warning(msg='Line conductor mapping cannot be represented', device=obj.name, device_class='OpenDSS import')
                logger.add_warning(msg='Balanced power flow uses an equivalent for this line', device=obj.name, value=phases, device_property='phases', device_class='OpenDSS import')
            grid.add_line(obj=branch)
        elif 'r1' in values and 'x1' in values:
            branch = dev.Line(bus_from=bus_from, bus_to=bus_to, name=obj.name,
                              r=_number(values['r1']) * length / zbase, x=_number(values['x1']) * length / zbase,
                              b=2 * math.pi * grid.fBase * _number(values.get('c1', '3.4')) * 1e-9 * length * zbase,
                              rate=_number(values.get('normamps', '400')) * bus_from.Vnom * math.sqrt(3) / 1000,
                              active=values.get('enabled', 'yes').lower() not in ('no', 'n', 'false', '0'))
            branch.R0 = _number(values.get('r0', values['r1'])) * length / zbase
            branch.X0 = _number(values.get('x0', values['x1'])) * length / zbase
            branch.R2, branch.X2 = branch.R, branch.X
            if phases < 3:
                from_nodes: list[int] = [int(item) for item in values.get('bus1', '').split('.')[1:] if item.isdigit() and int(item) in (1, 2, 3)]
                to_nodes: list[int] = [int(item) for item in values.get('bus2', '').split('.')[1:] if item.isdigit() and int(item) in (1, 2, 3)]
                if not from_nodes:
                    from_nodes = list(range(1, phases + 1))
                else:
                    pass
                if not to_nodes:
                    to_nodes = list(range(1, phases + 1))
                else:
                    pass
                if len(from_nodes) == phases and from_nodes == to_nodes:
                    z1: complex = complex(_number(values['r1']), _number(values['x1']))
                    z0: complex = z1 if phases == 1 else complex(_number(values.get('r0', values['r1'])), _number(values.get('x0', values['x1'])))
                    c1: float = _number(values.get('c1', '3.4'))
                    c0: float = c1 if phases == 1 else _number(values.get('c0', str(c1)))
                    z_matrix: np.ndarray = np.full((phases, phases), (z0 - z1) / 3.0, dtype=complex)
                    np.fill_diagonal(z_matrix, (2 * z1 + z0) / 3.0)
                    c_matrix: np.ndarray = np.full((phases, phases), (c0 - c1) / 3.0, dtype=float)
                    np.fill_diagonal(c_matrix, (2 * c1 + c0) / 3.0)
                    _record_phase_line(branch, z_matrix * length / zbase,
                                       1j * 2 * math.pi * grid.fBase * c_matrix * 1e-9 * length * zbase,
                                       from_nodes)
                else:
                    logger.add_warning(msg='Line conductor mapping cannot be represented', device=obj.name, device_class='OpenDSS import')
            else:
                pass
            grid.add_line(obj=branch)
        else:
            logger.add_warning(msg='Line skipped: missing supported impedance definition', device=obj.name, device_class='OpenDSS import')


def _convert_load(obj: DSSObject, buses: dict[str, dev.Bus], grid: dev.MultiCircuit, logger: Logger) -> None:
    """Convert a load to its balanced nominal P/Q equivalent.

    :param obj: Load definition.
    :param buses: Bus lookup.
    :param grid: Destination circuit.
    :param logger: Diagnostic destination.
    """
    values: dict[str, str] = _values(obj)
    bus: dev.Bus | None = buses.get(_bus_name(values.get('bus1', '')), None)
    if bus is None:
        logger.add_warning(msg='Load has no bus', device=obj.name, device_class='OpenDSS import')
    else:
        p: float = _number(values.get('kw', '10')) / 1000.0
        pf: float = _number(values.get('pf', '0.88'))
        q: float = _number(values['kvar']) / 1000.0 if 'kvar' in values else p * math.tan(math.acos(abs(pf))) * (1 if pf >= 0 else -1)
        phase_count: int = int(values.get('phases', '3'))
        nodes: list[int] = [int(item) for item in values.get('bus1', '').split('.')[1:] if item.isdigit() and int(item) in (1, 2, 3)]
        if not nodes:
            nodes = list(range(1, phase_count + 1))
        else:
            pass
        connection: str = values.get('conn', 'wye').lower()
        if connection in ('delta', 'd', 'll') and phase_count == 1 and len(nodes) >= 2:
            pairs: dict[frozenset[int], int] = {frozenset((1, 2)): 1, frozenset((2, 3)): 2, frozenset((1, 3)): 3}
            phase: int = pairs.get(frozenset(nodes[:2]), 0)
            nodes = [phase] if phase else list()
        else:
            nodes = nodes[:phase_count]
        phase_p: list[float] = [0.0, 0.0, 0.0]
        phase_q: list[float] = [0.0, 0.0, 0.0]
        if nodes:
            for phase in nodes:
                phase_p[phase - 1] = p / len(nodes)
                phase_q[phase - 1] = q / len(nodes)
        else:
            logger.add_warning(msg='Load has unsupported phase connection', device=obj.name, device_class='OpenDSS import')
        model: int = int(values.get('model', '1'))
        nominal_voltage: float = _number(values.get('kv', str(bus.Vnom)))
        if phase_count == 1 and connection not in ('delta', 'd', 'll'):
            nominal_voltage *= math.sqrt(3.0)
        else:
            pass
        scale: float = bus.Vnom / nominal_voltage if nominal_voltage > 0 else 1.0
        if model in (3, 4):
            alpha: float = 0.0 if model == 3 else _number(values.get('cvrwatts', '1'))
            beta: float = 2.0 if model == 3 else _number(values.get('cvrvars', '2'))
            p_scale: float = scale ** alpha
            q_scale: float = scale ** beta
            load: dev.Load = dev.Load(name=obj.name, P=p * p_scale, Q=q * q_scale,
                P1=phase_p[0] * p_scale, P2=phase_p[1] * p_scale, P3=phase_p[2] * p_scale,
                Q1=phase_q[0] * q_scale, Q2=phase_q[1] * q_scale, Q3=phase_q[2] * q_scale,
                load_model=LoadModelType.EXPONENTIAL, alpha=alpha, beta=beta,
                active=values.get('enabled', 'yes').lower() not in ('no', 'n', 'false', '0'))
        elif model == 2:
            scale *= scale
            load: dev.Load = dev.Load(name=obj.name, G=p * scale, B=-q * scale,
                G1=phase_p[0] * scale, G2=phase_p[1] * scale, G3=phase_p[2] * scale,
                B1=-phase_q[0] * scale, B2=-phase_q[1] * scale, B3=-phase_q[2] * scale,
                active=values.get('enabled', 'yes').lower() not in ('no', 'n', 'false', '0'))
        elif model == 5:
            load = dev.Load(name=obj.name, Ir=p * scale, Ii=-q * scale,
                Ir1=phase_p[0] * scale, Ir2=phase_p[1] * scale, Ir3=phase_p[2] * scale,
                Ii1=-phase_q[0] * scale, Ii2=-phase_q[1] * scale, Ii3=-phase_q[2] * scale,
                active=values.get('enabled', 'yes').lower() not in ('no', 'n', 'false', '0'))
        else:
            load = dev.Load(name=obj.name, P=p, Q=q, P1=phase_p[0], P2=phase_p[1], P3=phase_p[2],
                            Q1=phase_q[0], Q2=phase_q[1], Q3=phase_q[2],
                            active=values.get('enabled', 'yes').lower() not in ('no', 'n', 'false', '0'))
        load.conn = ShuntConnectionType.Delta if connection in ('delta', 'd', 'll') else ShuntConnectionType.GroundedStar
        load.phA, load.phB, load.phC = 1 in nodes, 2 in nodes, 3 in nodes
        grid.add_load(bus=bus, api_obj=load)
        if model not in (1, 2, 3, 4, 5):
            logger.add_warning(msg='Load model approximated by constant P/Q', device=obj.name, value=model, device_property='model', device_class='OpenDSS import')
        elif model in (1, 3, 4, 5):
            logger.add_warning(msg='OpenDSS voltage-limit fallback is not modeled', device=obj.name, device_class='OpenDSS import')
        else:
            pass
        unsupported: set[str] = set(values) - {'bus1', 'phases', 'kv', 'kw', 'kvar', 'pf', 'enabled', 'conn', 'model', 'cvrwatts', 'cvrvars'}
        if unsupported:
            logger.add_warning(msg='Load properties not mapped', device=obj.name, value=sorted(unsupported), device_class='OpenDSS import')
        else:
            pass


def _convert_transformer(obj: DSSObject, buses: dict[str, dev.Bus], grid: dev.MultiCircuit, logger: Logger) -> None:
    """Convert two-winding transformers to balanced fixed-tap equivalents.

    :param obj: Transformer definition.
    :param buses: Bus lookup.
    :param grid: Destination circuit.
    :param logger: Diagnostic destination.
    """
    values: dict[str, str] = _values(obj)
    windings: list[dict[str, str]] = _windings(obj)
    if len(windings) != 2:
        logger.add_warning(msg='Only two transformer windings are supported', device=obj.name, device_class='OpenDSS import')
    else:
        bus_from: dev.Bus | None = buses.get(_bus_name(windings[0].get('bus', '')), None)
        bus_to: dev.Bus | None = buses.get(_bus_name(windings[1].get('bus', '')), None)
        if bus_from is None or bus_to is None or bus_from.Vnom <= 0 or bus_to.Vnom <= 0:
            logger.add_warning(msg='Transformer has missing bus or voltage', device=obj.name, device_class='OpenDSS import')
        else:
            sn: float = _number(windings[0].get('kva', '1000')) / 1000.0
            pct_r: float = _number(values.get('%loadloss', str(_number(windings[0].get('%r', '0.2')) + _number(windings[1].get('%r', '0.2')))))
            phase_count: int = int(values.get('phases', '3'))
            winding_connection: str = windings[0].get('conn', 'wye').lower()
            phase_scale: float = 1.0 / 3.0 if phase_count == 1 and winding_connection not in ('d', 'delta', 'll') else 1.0
            resistance: float = pct_r / 100 * grid.Sbase / sn * phase_scale
            reactance: float = _number(values.get('xhl', '7')) / 100 * grid.Sbase / sn * phase_scale
            conn_from: WindingType = WindingType.Delta if windings[0].get('conn', 'wye').lower() in ('d', 'delta', 'll') else WindingType.GroundedStar
            conn_to: WindingType = WindingType.Delta if windings[1].get('conn', 'wye').lower() in ('d', 'delta', 'll') else WindingType.GroundedStar
            branch: dev.Transformer2W = dev.Transformer2W(bus_from=bus_from, bus_to=bus_to, name=obj.name,
                HV=bus_from.Vnom, LV=bus_to.Vnom, nominal_power=sn, rate=sn,
                r=resistance, x=reactance, r2=resistance, x2=reactance, r0=resistance, x0=reactance,
                conn_f=conn_from, conn_t=conn_to,
                tap_module=_number(windings[0].get('tap', '1')) / _number(windings[1].get('tap', '1')))
            if phase_count == 1:
                from_phases: list[int] = [int(item) for item in windings[0].get('bus', '').split('.')[1:] if item.isdigit() and int(item) in (1, 2, 3)]
                to_phases: list[int] = [int(item) for item in windings[1].get('bus', '').split('.')[1:] if item.isdigit() and int(item) in (1, 2, 3)]
                if not from_phases:
                    from_phases = [1]
                else:
                    pass
                if not to_phases:
                    to_phases = [1]
                else:
                    pass
                if from_phases == to_phases and len(from_phases) in (1, 2):
                    branch.phases = np.array(sorted(from_phases), dtype=int)
                else:
                    logger.add_warning(msg='Transformer has unsupported phase mapping', device=obj.name, device_class='OpenDSS import')
            else:
                pass
            grid.add_transformer2w(obj=branch)
            logger.add_warning(msg='Transformer phase shift, grounding details and regulator controls may differ from OpenDSS', device=obj.name, device_class='OpenDSS import')
