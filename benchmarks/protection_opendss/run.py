# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Compare VeraGrid protection models with an independently executed OpenDSS-C.

Run as ``python -m benchmarks.protection_opendss.run --opendss PATH``.
"""
import argparse
import csv
import hashlib
import json
import math
import platform
import re
import subprocess
import tempfile
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path

import numpy as np

from VeraGridEngine.api import MultiCircuit, Bus, Line, Switch, Generator, ShortCircuitEvent, FaultType, OvercurrentRelayDevice, ProtectionTimeMode, FuseDevice, RecloserDevice, MethodShortCircuit, PhasesShortCircuit
from VeraGridEngine.Devices.Protection.time_current_curve import TimeCurrentCurve
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowDriver
from VeraGridEngine.Simulations.PowerFlow.power_flow_options import PowerFlowOptions
from VeraGridEngine.Simulations.PowerFlow3ph.power_flow_driver_3ph import PowerFlowDriver3Ph
from VeraGridEngine.Simulations.ProtectionCoordination.negative_sequence import NegativeSequenceElement
from VeraGridEngine.Simulations.ProtectionCoordination.directional_overcurrent import directional_phase_times
from VeraGridEngine.Simulations.ProtectionCoordination.distance_protection import distance_loop_results
from VeraGridEngine.Simulations.ProtectionCoordination.protection_sequence_driver import ProtectionSequenceDriver
from VeraGridEngine.Simulations.ProtectionCoordination.protection_coordination_driver import ProtectionCoordinationDriver, CoordinationPair
from VeraGridEngine.Simulations.ProtectionCoordination.relay_trip_sequence import RelayTripAction
from VeraGridEngine.Simulations.ProtectionCoordination.overcurrent import OvercurrentElement
from VeraGridEngine.Simulations.ProtectionCoordination.protection_coordination import evaluate_device_fault, evaluate_fuse_fault, RelayFaultResult, FuseFaultResult
from VeraGridEngine.Simulations.ProtectionCoordination.recloser_sequence import calculate_recloser_sequence, RecloserAction
from VeraGridEngine.Simulations.ShortCircuitStudies.short_circuit_driver import ShortCircuitDriver
from VeraGridEngine.Simulations.ShortCircuitStudies.short_circuit_options import ShortCircuitOptions


class Family(Enum):
    """Independently compared protection functions."""

    ELECTRICAL = 'fault currents'
    END_TO_END = 'relay sequence end-to-end'
    COORDINATION = 'primary-backup coordination'
    RECLOSER_END_TO_END = 'recloser sequence end-to-end'
    REVERSE_POWER = '32 reverse power'
    DIRECTIONAL = '67 directional overcurrent'
    DISTANCE = '21 distance'
    PHASE_INVERSE = '51 phase inverse'
    GROUND_INVERSE = '51N ground inverse'
    PHASE_DEFINITE = '50/51 phase definite'
    GROUND_DEFINITE = '50N/51N ground definite'
    PHASE_INSTANTANEOUS = '50 phase instantaneous'
    GROUND_INSTANTANEOUS = '50N ground instantaneous'
    NEGATIVE_CURRENT = '46 negative current'
    NEGATIVE_VOLTAGE = '47 negative voltage'
    UNDERVOLTAGE = '27 undervoltage'
    OVERVOLTAGE = '59 overvoltage'
    FUSE = 'fuse melting'
    FUSE_SEQUENCE = 'fuse sequence end-to-end'
    FUSE_RECLOSER = 'fuse-recloser coordination sequence'
    RECLOSER = 'recloser sequence'


class ComparisonStatus(Enum):
    """Outcome of an individual comparison."""

    PASS = 'PASS'
    DIFFERENT = 'DIFFERENT'
    ERROR = 'ERROR'


class Fault(Enum):
    """Faults implemented by both benchmark networks."""

    THREE_PHASE = 'three-phase'
    GROUND = 'phase A to ground'
    LINE_LINE = 'phase B to phase C'


class BenchmarkCase:
    """One reproducible network and protection configuration."""

    __slots__ = ('name', 'family', 'fault', 'resistance', 'pickup', 'delay', 'breaker', 'multiplier', 'instant', 'shots', 'fast_shots', 'angle', 'terminal', 'backup_pickup', 'required_margin', 'fuse_time')

    def __init__(self, name: str, family: Family, fault: Fault, resistance: float = 0.01,
                 pickup: float = 1000.0, delay: float = 0.0, breaker: float = 0.0,
                 multiplier: float = 1.0, instant: float = 0.0, shots: int = 1, fast_shots: int = 1,
                 angle: float = 90.0, terminal: int = 1, backup_pickup: float = 0.0,
                 required_margin: float = 0.3, fuse_time: float = 0.3) -> None:
        """Record a benchmark case with physical currents in amperes and time in seconds.

        :param name: Stable case identifier.
        :param family: Protection function under comparison.
        :param fault: Electrical fault type.
        :param resistance: Fault resistance in ohms per phase.
        :param pickup: Pickup or rated current in amperes; percentage for 47.
        :param delay: Definite-time or fuse delay in seconds.
        :param breaker: Relay breaker time in seconds.
        :param multiplier: Inverse curve time dial or 46 I-squared-t limit.
        :param instant: Instantaneous current threshold in amperes.
        :param shots: Number of recloser operations before lockout.
        :param fast_shots: Number of fast recloser operations.
        :param angle: Directional boundary angle in degrees.
        :param terminal: Monitored OpenDSS terminal number.
        :param backup_pickup: Backup relay phase pickup in amperes.
        :param required_margin: Minimum coordination margin in seconds.
        :param fuse_time: Constant fuse melting time for a coordinated sequence.
        :return: None.
        """
        self.name: str = name
        self.family: Family = family
        self.fault: Fault = fault
        self.resistance: float = resistance
        self.pickup: float = pickup
        self.delay: float = delay
        self.breaker: float = breaker
        self.multiplier: float = multiplier
        self.instant: float = instant
        self.shots: int = shots
        self.fast_shots: int = fast_shots
        self.angle: float = angle
        self.terminal: int = terminal
        self.backup_pickup: float = backup_pickup
        self.required_margin: float = required_margin
        self.fuse_time: float = fuse_time


class DssObservation:
    """Independently solved OpenDSS currents, voltages and event log."""

    __slots__ = ('currents', 'voltages', 'source_voltages', 'events', 'commands', 'stdout', 'secondary')

    def __init__(self, currents: np.ndarray, voltages: np.ndarray, source_voltages: np.ndarray, events: list[tuple[float, str, str]],
                 commands: list[str], stdout: str) -> None:
        """Store one OpenDSS execution.

        :param currents: Three feeder terminal phasors in amperes.
        :param voltages: Three load-bus voltage phasors in volts.
        :param source_voltages: Three source-bus voltage phasors in volts.
        :param events: Logged time, device and action.
        :param commands: Exact OpenDSS commands.
        :param stdout: Console transcript.
        :return: None.
        """
        self.currents: np.ndarray = currents
        self.voltages: np.ndarray = voltages
        self.source_voltages: np.ndarray = source_voltages
        self.events: list[tuple[float, str, str]] = events
        self.commands: list[str] = commands
        self.stdout: str = stdout
        self.secondary: DssObservation | None = None


class Comparison:
    """A comparison with an explicit tolerance and outcome."""

    __slots__ = ('case', 'family', 'metric', 'unit', 'dss', 'veragrid', 'tolerance', 'status', 'note')

    def __init__(self, case: BenchmarkCase, metric: str, unit: str, dss: float | None,
                 veragrid: float | None, absolute: float, relative: float, note: str = '') -> None:
        """Compare two numbers, including an explicit no-operation outcome.

        :param case: Benchmark case.
        :param metric: Measured quantity.
        :param unit: Engineering unit.
        :param dss: OpenDSS value, or None when no operation occurred.
        :param veragrid: VeraGrid value, or None when no operation occurred.
        :param absolute: Absolute comparison tolerance.
        :param relative: Relative comparison tolerance.
        :param note: Interpretation or known model difference.
        :return: None.
        """
        self.case: str = case.name
        self.family: Family = case.family
        self.metric: str = metric
        self.unit: str = unit
        self.dss: float | None = dss
        self.veragrid: float | None = veragrid
        self.tolerance: float = absolute if dss is None else max(absolute, relative * abs(dss))
        if dss is None and veragrid is None:
            self.status: ComparisonStatus = ComparisonStatus.PASS
        elif dss is None or veragrid is None:
            self.status = ComparisonStatus.DIFFERENT
        elif abs(dss - veragrid) <= self.tolerance:
            self.status = ComparisonStatus.PASS
        else:
            self.status = ComparisonStatus.DIFFERENT
        self.note: str = note


def make_cases() -> list[BenchmarkCase]:
    """Create the fault, timing, pickup and recloser comparison matrix.

    :return: Deterministically ordered cases.
    """
    cases: list[BenchmarkCase] = list()
    for fault in (Fault.THREE_PHASE, Fault.GROUND, Fault.LINE_LINE):
        for resistance in (0.001, 0.01, 0.2):
            cases.append(BenchmarkCase(f'fault_{fault.name.lower()}_{resistance:g}', Family.ELECTRICAL, fault, resistance))
    for fault in (Fault.THREE_PHASE, Fault.GROUND):
        for pickup in (1000.0, 30000.0):
            for resistance in (0.001, 0.2):
                cases.append(BenchmarkCase(f'end_to_end_{fault.name.lower()}_{pickup:g}_{resistance:g}',
                                           Family.END_TO_END, fault, resistance, pickup=pickup, breaker=0.04))
        for setting in (90.0, 270.0, 45.0, 135.0):
            cases.append(BenchmarkCase(f'directional_{fault.name.lower()}_{setting:g}', Family.DIRECTIONAL,
                                       fault, pickup=1000.0, delay=0.2, breaker=0.03, angle=setting))
        for setting in (0.2, 0.7, 2.0):
            cases.append(BenchmarkCase(f'distance_{fault.name.lower()}_{setting:g}', Family.DISTANCE,
                                       fault, pickup=setting, delay=0.2, breaker=0.03))
    for fault in (Fault.THREE_PHASE, Fault.GROUND):
        for primary_pickup, backup_pickup in ((1000.0, 10000.0), (10000.0, 1000.0), (1000.0, 30000.0)):
            cases.append(BenchmarkCase(f'coordination_{fault.name.lower()}_{primary_pickup:g}_{backup_pickup:g}',
                                       Family.COORDINATION, fault, pickup=primary_pickup, required_margin=0.3,
                                       breaker=0.04, multiplier=0.5, backup_pickup=backup_pickup))
    for fault in (Fault.THREE_PHASE, Fault.GROUND):
        for terminal in (1.0, 2.0):
            for pickup in (1.0, 100000.0):
                cases.append(BenchmarkCase(f'reverse_power_{fault.name.lower()}_terminal_{terminal:g}_{pickup:g}',
                                           Family.REVERSE_POWER, fault, pickup=pickup, delay=0.2,
                                           breaker=0.03, terminal=int(terminal)))
    for family, fault in ((Family.PHASE_INVERSE, Fault.THREE_PHASE), (Family.GROUND_INVERSE, Fault.GROUND),
                          (Family.PHASE_DEFINITE, Fault.THREE_PHASE), (Family.GROUND_DEFINITE, Fault.GROUND)):
        for pickup in (1000.0, 10000.0, 18000.0, 30000.0):
            for dial in (0.5, 1.5):
                definite: bool = family in (Family.PHASE_DEFINITE, Family.GROUND_DEFINITE)
                suffix: str = f'delay_{dial:g}' if definite else f'dial_{dial:g}'
                cases.append(BenchmarkCase(f'{family.name.lower()}_{pickup:g}_{suffix}', family, fault,
                                           pickup=pickup, delay=dial if definite else 0.0, breaker=0.04, multiplier=dial))
    for instant in (10000.0, 30000.0):
        for breaker in (0.0, 0.05):
            cases.append(BenchmarkCase(f'instant_{instant:g}_breaker_{breaker:g}', Family.PHASE_INSTANTANEOUS,
                                       Fault.THREE_PHASE, pickup=1000.0, instant=instant, breaker=breaker))
    for instant in (5000.0, 20000.0):
        for breaker in (0.0, 0.05):
            cases.append(BenchmarkCase(f'ground_instant_{instant:g}_breaker_{breaker:g}', Family.GROUND_INSTANTANEOUS,
                                       Fault.GROUND, pickup=1000.0, instant=instant, breaker=breaker))
    analytical_current: float = (12470.0 / math.sqrt(3.0)) / abs(complex(0.13, 0.3))
    for multiple in (0.999, 1.001, 1.999, 2.001, 9.999, 10.001):
        cases.append(BenchmarkCase(f'phase_curve_boundary_{multiple:g}', Family.PHASE_INVERSE, Fault.THREE_PHASE,
                                   pickup=analytical_current / multiple, breaker=0.04))
    for fault in (Fault.THREE_PHASE, Fault.GROUND):
        for pickup in (1000.0, 5000.0, 30000.0):
            for delay in (0.0, 0.15):
                cases.append(BenchmarkCase(f'46_{fault.name.lower()}_{pickup:g}_{delay:g}', Family.NEGATIVE_CURRENT,
                                           fault, pickup=pickup, delay=delay, breaker=0.03, multiplier=1.0))
    for fault in (Fault.THREE_PHASE, Fault.GROUND):
        cases.append(BenchmarkCase(f'undervoltage_no_pickup_{fault.name.lower()}', Family.UNDERVOLTAGE,
                                   fault, resistance=0.2, pickup=0.01, breaker=0.03))
    for family in (Family.UNDERVOLTAGE, Family.OVERVOLTAGE, Family.NEGATIVE_VOLTAGE):
        for fault in (Fault.THREE_PHASE, Fault.GROUND):
            for resistance in (0.001, 0.2):
                cases.append(BenchmarkCase(f'{family.name.lower()}_{fault.name.lower()}_{resistance:g}', family,
                                           fault, resistance, pickup=2.0, delay=0.2, breaker=0.03))
    for fault in (Fault.THREE_PHASE, Fault.GROUND):
        for fuse_time in (0.05, 0.3):
            cases.append(BenchmarkCase(f'fuse_recloser_{fault.name.lower()}_{fuse_time:g}',
                                       Family.FUSE_RECLOSER, fault, pickup=1000.0, shots=3, fuse_time=fuse_time))
    for fault in (Fault.THREE_PHASE, Fault.GROUND):
        for pickup in (1000.0, 30000.0):
            for resistance in (0.01, 0.2):
                cases.append(BenchmarkCase(f'fuse_sequence_{fault.name.lower()}_{pickup:g}_{resistance:g}',
                                           Family.FUSE_SEQUENCE, fault, resistance, pickup=pickup, delay=0.05))
    for fault in (Fault.THREE_PHASE, Fault.GROUND):
        for pickup in (1000.0, 10000.0, 30000.0):
            for delay in (0.0, 0.05):
                cases.append(BenchmarkCase(f'fuse_{fault.name.lower()}_{pickup:g}_{delay:g}', Family.FUSE,
                                           fault, pickup=pickup, delay=delay))
    for shots in (2, 3, 4):
        cases.append(BenchmarkCase(f'recloser_end_to_end_{shots}_shots', Family.RECLOSER_END_TO_END,
                                   Fault.THREE_PHASE, pickup=1000.0, shots=shots, fast_shots=1))
    for shots in (2, 3, 4):
        for fast_shots in (1, 2):
            cases.append(BenchmarkCase(f'recloser_{shots}_shots_{fast_shots}_fast', Family.RECLOSER,
                                       Fault.THREE_PHASE, pickup=1000.0, shots=shots, fast_shots=fast_shots))
    return cases


def dss_commands(case: BenchmarkCase) -> list[str]:
    """Build an OpenDSS case from an explicit, shared physical network.

    :param case: Benchmark definition.
    :return: Ordered command-line commands.
    """
    feeder_end: str = 'junction' if case.family == Family.FUSE_RECLOSER else 'loadbus'
    commands: list[str] = ['clear', 'new circuit.protection basekv=12.47 pu=1 phases=3',
                           'edit vsource.source r1=0.02 x1=0.1 r0=0.04 x0=0.2',
                           f'new line.feeder bus1=sourcebus bus2={feeder_end} phases=3 r1=0.1 x1=0.2 r0=0.3 x0=0.6 length=1']
    if case.family == Family.FUSE_RECLOSER:
        commands.append('new line.lateral bus1=junction bus2=loadbus phases=3 r1=0.1 x1=0.2 r0=0.3 x0=0.6 length=1')
    else:
        pass
    if case.fault == Fault.THREE_PHASE:
        commands.append(f'new fault.f bus1=loadbus phases=3 r={case.resistance:g}')
    elif case.fault == Fault.LINE_LINE:
        commands.append(f'new fault.f bus1=loadbus.2 bus2=loadbus.3 phases=1 r={case.resistance:g}')
    else:
        commands.append(f'new fault.f bus1=loadbus.1 bus2=loadbus.0 phases=1 r={case.resistance:g}')
    commands.append('new tcc_curve.fast npts=4 c_array=[1,2,10,100] t_array=[4,1,0.2,0.05]')
    commands.append('new tcc_curve.slow npts=4 c_array=[1,2,10,100] t_array=[8,2,0.4,0.1]')
    voltage_thresholds: str = '0.001,0.005,0.01' if case.family == Family.UNDERVOLTAGE and case.pickup == 0.01 else '0.2,0.8,1.1'
    commands.append(f'new tcc_curve.voltage npts=3 c_array=[{voltage_thresholds}] t_array=[0.1,0.3,0.5]')
    if case.family in (Family.PHASE_INVERSE, Family.GROUND_INVERSE, Family.PHASE_DEFINITE,
                        Family.GROUND_DEFINITE, Family.PHASE_INSTANTANEOUS, Family.GROUND_INSTANTANEOUS, Family.END_TO_END):
        phase: bool = case.family in (Family.PHASE_INVERSE, Family.PHASE_DEFINITE, Family.PHASE_INSTANTANEOUS, Family.END_TO_END)
        pickup: str = f'phasecurve=fast phasetrip={case.pickup:g} groundtrip=0 tdphase={case.multiplier:g}' if phase else f'groundcurve=fast groundtrip={case.pickup:g} phasetrip=0 tdground={case.multiplier:g}'
        delay: float = case.delay if case.family in (Family.PHASE_DEFINITE, Family.GROUND_DEFINITE) else 0.0
        instant: str = f'phaseinst={case.instant:g}' if phase else f'groundinst={case.instant:g}'
        commands.append(f'new relay.r monitoredobj=line.feeder monitoredterm=1 switchedobj=line.feeder type=current {pickup} delay={delay:g} {instant} breakertime={case.breaker:g} shots=1 eventlog=yes debugtrace=yes')
    elif case.family == Family.REVERSE_POWER:
        commands.append(f'new relay.r monitoredobj=line.feeder monitoredterm={case.terminal} switchedobj=line.feeder type=reversepower phaseinst={case.pickup:g} delay={case.delay:g} breakertime={case.breaker:g} shots=1 eventlog=yes debugtrace=yes')
    elif case.family == Family.DIRECTIONAL:
        commands.append(f'new relay.r monitoredobj=line.feeder monitoredterm=1 switchedobj=line.feeder type=doc doc_tiltanglelow={case.angle:g} doc_tripsettinglow={case.pickup:g} doc_p1blocking=no delay={case.delay:g} breakertime={case.breaker:g} shots=1 eventlog=yes debugtrace=yes')
    elif case.family == Family.DISTANCE:
        commands.append(f'new relay.r monitoredobj=line.feeder monitoredterm=1 switchedobj=line.feeder type=distance z1mag={case.pickup:g} z1ang=64 z0mag=2.1 z0ang=68 mphase=0.7 mground=0.7 delay={case.delay:g} breakertime={case.breaker:g} shots=1 eventlog=yes debugtrace=yes')
    elif case.family == Family.NEGATIVE_CURRENT:
        commands.append(f'new relay.r monitoredobj=line.feeder monitoredterm=1 switchedobj=line.feeder type=46 46baseamps={case.pickup:g} 46%pickup=20 46isqt={case.multiplier:g} delay={case.delay:g} breakertime={case.breaker:g} shots=1 eventlog=yes debugtrace=yes')
    elif case.family == Family.NEGATIVE_VOLTAGE:
        commands.append(f'new relay.r monitoredobj=line.feeder monitoredterm=2 switchedobj=line.feeder type=47 kvbase=12.47 47%pickup={case.pickup:g} delay={case.delay:g} breakertime={case.breaker:g} shots=1 eventlog=yes debugtrace=yes')
    elif case.family in (Family.UNDERVOLTAGE, Family.OVERVOLTAGE):
        curve: str = 'undervoltcurve' if case.family == Family.UNDERVOLTAGE else 'overvoltcurve'
        commands.append(f'new relay.r monitoredobj=line.feeder monitoredterm=2 switchedobj=line.feeder type=voltage {curve}=voltage kvbase=12.47 breakertime={case.breaker:g} shots=1 eventlog=yes debugtrace=yes')
    elif case.family == Family.FUSE_RECLOSER:
        commands.append('new tcc_curve.groupfast npts=2 c_array=[1,100] t_array=[0.1,0.1]')
        commands.append('new tcc_curve.groupslow npts=2 c_array=[1,100] t_array=[0.6,0.6]')
        commands.append(f'new tcc_curve.groupfuse npts=2 c_array=[1,100] t_array=[{case.fuse_time:g},{case.fuse_time:g}]')
        commands.append('new recloser.r monitoredobj=line.feeder monitoredterm=1 switchedobj=line.feeder phasefast=groupfast phasedelayed=groupslow phasetrip=1000 numfast=1 shots=3 recloseintervals=[0.5,1]')
        commands.append('new fuse.f monitoredobj=line.lateral monitoredterm=1 switchedobj=line.lateral fusecurve=groupfuse ratedcurrent=1000 delay=0')
    elif case.family in (Family.FUSE, Family.FUSE_SEQUENCE):
        commands.append(f'new fuse.f monitoredobj=line.feeder monitoredterm=1 switchedobj=line.feeder fusecurve=fast ratedcurrent={case.pickup:g} delay={case.delay:g}')
    elif case.family in (Family.RECLOSER, Family.RECLOSER_END_TO_END):
        intervals: str = ','.join(str(value) for value in [0.5, 1.0, 1.5][:case.shots - 1])
        commands.append(f'new recloser.r monitoredobj=line.feeder monitoredterm=1 switchedobj=line.feeder phasefast=fast phasedelayed=slow phasetrip={case.pickup:g} numfast={case.fast_shots} shots={case.shots} recloseintervals=[{intervals}]')
    else:
        pass
    commands.extend(['set maxcontroliter=100', 'set controlmode=off', 'solve', 'export currents', 'export voltages',
                     'set controlmode=event', 'solve', 'export eventlog'])
    return commands


def read_phasors(values: list[str], starts: tuple[int, int, int], angle_offset: int) -> np.ndarray:
    """Convert magnitude/angle export columns into complex phase phasors.

    :param values: CSV row.
    :param starts: Magnitude column for each phase.
    :param angle_offset: Angle column offset from the magnitude.
    :return: Three complex phasors.
    """
    return np.array([float(values[index]) * np.exp(1j * np.deg2rad(float(values[index + angle_offset])))
                     for index in starts], dtype=complex)


def run_dss(executable: Path, case: BenchmarkCase) -> DssObservation:
    """Run a clean OpenDSS process and read its exports.

    :param executable: Path to the OpenDSS-C console.
    :param case: Configuration to execute.
    :return: Independent measurements and event log.
    """
    commands: list[str] = dss_commands(case)
    with tempfile.TemporaryDirectory(prefix='veragrid_opendss_protection_') as temporary:
        directory: Path = Path(temporary)
        process = subprocess.run([str(executable), *commands], cwd=directory, capture_output=True, text=True, timeout=45, check=False)
        current_file: Path = directory / 'protection_EXP_CURRENTS.csv'
        voltage_file: Path = directory / 'protection_EXP_VOLTAGES.csv'
        event_file: Path = directory / 'protection_EXP_EventLog.csv'
        if (process.returncode != 0 or not current_file.is_file() or not voltage_file.is_file() or not event_file.is_file()
                or 'Unknown parameter' in process.stdout or 'Error:' in process.stdout):
            raise RuntimeError(f'OpenDSS case {case.name} failed ({process.returncode}): {process.stdout[-1600:]} {process.stderr[-800:]}')
        else:
            pass
        with current_file.open(newline='') as file:
            current_rows: list[list[str]] = list(csv.reader(file))
        with voltage_file.open(newline='') as file:
            voltage_rows: list[list[str]] = list(csv.reader(file))
        feeder: list[str] = next(row for row in current_rows if row[0].strip().lower() == 'line.feeder')
        bus: list[str] = next(row for row in voltage_rows if row[0].strip().lower() == 'loadbus')
        source_bus: list[str] = next(row for row in voltage_rows if row[0].strip().lower() == 'sourcebus')
        currents: np.ndarray = read_phasors(feeder, (1, 3, 5), 1)
        voltages: np.ndarray = read_phasors(bus, (3, 7, 11), 1)
        source_voltages: np.ndarray = read_phasors(source_bus, (3, 7, 11), 1)
        events: list[tuple[float, str, str]] = list()
        for line in event_file.read_text().splitlines():
            match: re.Match[str] | None = re.search(r'Hour=(\d+), Sec=([^,]+),.*?Element=(.*?), Action=(.*)$', line)
            if match is not None:
                events.append((3600.0 * int(match.group(1)) + float(match.group(2)), match.group(3).strip().lower(), match.group(4).strip().upper()))
            else:
                pass
        if any(command.startswith('new relay.r ') for command in commands) and not any(
                device == 'relay.r' and 'RECALCELEMENTDATA' in action for time, device, action in events):
            raise RuntimeError(f'OpenDSS did not initialize the requested relay for {case.name}')
        else:
            pass
        return DssObservation(currents, voltages, source_voltages, events, commands, process.stdout)


def curve(slow: bool = False) -> TimeCurrentCurve:
    """Create the same tabulated characteristic supplied to OpenDSS.

    :param slow: Whether to use the delayed recloser curve.
    :return: VeraGrid time-current curve.
    """
    result: TimeCurrentCurve = TimeCurrentCurve()
    result.parse([[1.0, 8.0 if slow else 4.0], [2.0, 2.0 if slow else 1.0],
                  [10.0, 0.4 if slow else 0.2], [100.0, 0.1 if slow else 0.05]])
    return result


def solve_network(case: BenchmarkCase) -> ShortCircuitDriver:
    """Solve the equivalent network independently in VeraGrid.

    :param case: Fault definition with ohmic resistance.
    :return: Completed VeraGrid short-circuit driver.
    """
    voltage: float = 12.47
    system_base: float = 100.0
    impedance_base: float = voltage * voltage / system_base
    circuit: MultiCircuit = MultiCircuit(name=case.name, Sbase=system_base)
    source: Bus = circuit.add_bus(Bus(name='source', Vnom=voltage, is_slack=True))
    load: Bus = circuit.add_bus(Bus(name='load', Vnom=voltage))
    circuit.add_generator(source, Generator(name='source', r1=0.02 / impedance_base, x1=0.1 / impedance_base,
                                             r2=0.02 / impedance_base, x2=0.1 / impedance_base,
                                             r0=0.04 / impedance_base, x0=0.2 / impedance_base))
    circuit.add_line(Line(name='feeder', bus_from=source, bus_to=load, r=0.1 / impedance_base,
                          x=0.2 / impedance_base, r2=0.1 / impedance_base, x2=0.2 / impedance_base,
                          r0=0.3 / impedance_base, x0=0.6 / impedance_base))
    fault_type: FaultType = (FaultType.LLLG if case.fault == Fault.THREE_PHASE else
                             FaultType.LL if case.fault == Fault.LINE_LINE else FaultType.LG)
    circuit.add_short_circuit_event(ShortCircuitEvent(device=load, fault_type=fault_type,
                                                       r_fault=case.resistance / impedance_base))
    options: PowerFlowOptions = PowerFlowOptions()
    power_flow: PowerFlowDriver = PowerFlowDriver(circuit, options)
    power_flow.run()
    short_circuit: ShortCircuitDriver = ShortCircuitDriver(circuit, ShortCircuitOptions(), options, power_flow.results, None)
    short_circuit.run()
    if power_flow.logger.has_errors() or short_circuit.logger.has_errors():
        raise RuntimeError(f'VeraGrid fault case failed: {power_flow.logger} {short_circuit.logger}')
    else:
        pass
    return short_circuit


def fault_currents(case: BenchmarkCase) -> np.ndarray:
    """Return independently solved feeder phase-current magnitudes.

    :param case: Fault definition.
    :return: Three phase currents in amperes.
    """
    short_circuit: ShortCircuitDriver = solve_network(case)
    system_base: float = 100.0
    voltage: float = 12.47
    zero: complex = short_circuit.results.If0[0, 0]
    positive: complex = short_circuit.results.If1[0, 0]
    negative: complex = short_circuit.results.If2[0, 0]
    rotation: complex = complex(-0.5, math.sqrt(3.0) / 2.0)
    phase: np.ndarray = np.array([zero + positive + negative,
                                  zero + rotation * rotation * positive + rotation * negative,
                                  zero + rotation * positive + rotation * rotation * negative], dtype=complex)
    return np.abs(phase) * system_base * 1000.0 / (math.sqrt(3.0) * voltage)



def end_to_end_relay(case: BenchmarkCase) -> tuple[float, list[tuple[float, RelayTripAction]]]:
    """Run an independently solved fault and native relay switching sequence.

    :param case: Fault and relay settings.
    :return: Maximum feeder current and recorded sequence events.
    """
    voltage: float = 12.47
    system_base: float = 100.0
    impedance_base: float = voltage * voltage / system_base
    circuit: MultiCircuit = MultiCircuit(name=case.name, Sbase=system_base)
    source: Bus = circuit.add_bus(Bus(name='source', Vnom=voltage, is_slack=True))
    middle: Bus = circuit.add_bus(Bus(name='breaker terminal', Vnom=voltage))
    load: Bus = circuit.add_bus(Bus(name='load', Vnom=voltage))
    circuit.add_generator(source, Generator(name='source', r1=0.02 / impedance_base, x1=0.1 / impedance_base,
                                             r2=0.02 / impedance_base, x2=0.1 / impedance_base,
                                             r0=0.04 / impedance_base, x0=0.2 / impedance_base))
    feeder: Line = Line(name='feeder', bus_from=source, bus_to=middle, r=0.1 / impedance_base,
                        x=0.2 / impedance_base, r2=0.1 / impedance_base, x2=0.2 / impedance_base,
                        r0=0.3 / impedance_base, x0=0.6 / impedance_base)
    circuit.add_line(feeder)
    breaker: Switch = Switch(name='breaker', bus_from=middle, bus_to=load, r=1e-7, x=1e-7)
    breaker.reducible = False
    circuit.add_switch(breaker)
    fault_type: FaultType = (FaultType.LLLG if case.fault == Fault.THREE_PHASE else
                             FaultType.LL if case.fault == Fault.LINE_LINE else FaultType.LG)
    circuit.add_short_circuit_event(ShortCircuitEvent(device=load, fault_type=fault_type,
                                                       r_fault=case.resistance / impedance_base))
    if case.family == Family.RECLOSER_END_TO_END:
        recloser: RecloserDevice = RecloserDevice(name='recloser', device=feeder)
        recloser.breaker = breaker
        recloser.phase_pickup = case.pickup
        recloser.breaker_time = case.breaker
        recloser.reclose_count = case.shots - 1
        recloser.fast_shots = case.fast_shots
        recloser.interval_1 = 0.5
        recloser.interval_2 = 1.0
        recloser.interval_3 = 1.5
        recloser.phase_delayed_curve.parse([[1.0, 8.0], [2.0, 2.0], [10.0, 0.4], [100.0, 0.1]])
        relay: OvercurrentRelayDevice = recloser
    else:
        relay = OvercurrentRelayDevice(name='relay', device=feeder, breaker=breaker,
                                       phase_pickup=case.pickup, breaker_time=case.breaker)
    relay.phase_mode = ProtectionTimeMode.Inverse
    relay.phase_curve.parse([[1.0, 4.0], [2.0, 1.0], [10.0, 0.2], [100.0, 0.05]])
    relay.phase_time_multiplier = case.multiplier
    circuit.add_element(relay)
    options: PowerFlowOptions = PowerFlowOptions()
    power_flow: PowerFlowDriver = PowerFlowDriver(circuit, options)
    power_flow.run()
    short_circuit: ShortCircuitDriver = ShortCircuitDriver(circuit, ShortCircuitOptions(), options, power_flow.results, None)
    short_circuit.run()
    if power_flow.logger.has_errors() or short_circuit.logger.has_errors():
        raise RuntimeError(f'VeraGrid fault case failed: {power_flow.logger} {short_circuit.logger}')
    else:
        pass
    zero: complex = short_circuit.results.If0[0, 0]
    positive: complex = short_circuit.results.If1[0, 0]
    negative: complex = short_circuit.results.If2[0, 0]
    rotation: complex = complex(-0.5, math.sqrt(3.0) / 2.0)
    phases: np.ndarray = np.array([zero + positive + negative,
                                   zero + rotation * rotation * positive + rotation * negative,
                                   zero + rotation * positive + rotation * rotation * negative], dtype=complex)
    current: float = float(np.max(np.abs(phases)) * system_base * 1000.0 / (math.sqrt(3.0) * voltage))
    driver: ProtectionSequenceDriver = ProtectionSequenceDriver(short_circuit, [relay], 0)
    driver.run()
    if driver.logger.has_errors() or driver.sequence is None:
        raise RuntimeError(f'VeraGrid switching sequence failed: {driver.logger}')
    else:
        return current, [(event.time, event.action) for event in driver.sequence.events]


def end_to_end_fuse(case: BenchmarkCase) -> list[tuple[float, RelayTripAction]]:
    """Run a phase-domain fault and native fuse pole switching sequence.

    :param case: Fault and fuse settings.
    :return: Recorded sequence events.
    """
    voltage: float = 12.47
    impedance_base: float = voltage * voltage / 100.0
    circuit: MultiCircuit = MultiCircuit(name=case.name, Sbase=100.0)
    source: Bus = circuit.add_bus(Bus(name='source', Vnom=voltage, is_slack=True))
    middle: Bus = circuit.add_bus(Bus(name='fuse terminal', Vnom=voltage))
    load: Bus = circuit.add_bus(Bus(name='load', Vnom=voltage))
    circuit.add_generator(source, Generator(name='source', r1=0.02 / impedance_base, x1=0.1 / impedance_base,
                                             r2=0.02 / impedance_base, x2=0.1 / impedance_base,
                                             r0=0.04 / impedance_base, x0=0.2 / impedance_base))
    feeder: Line = Line(name='feeder', bus_from=source, bus_to=middle, r=0.1 / impedance_base,
                        x=0.2 / impedance_base, r2=0.1 / impedance_base, x2=0.2 / impedance_base,
                        r0=0.3 / impedance_base, x0=0.6 / impedance_base)
    circuit.add_line(feeder)
    breaker: Switch = Switch(name='fuse poles', bus_from=middle, bus_to=load, r=1e-7, x=1e-7)
    breaker.reducible = False
    circuit.add_switch(breaker)
    fault_type: FaultType = (FaultType.LLLG if case.fault == Fault.THREE_PHASE else
                             FaultType.LL if case.fault == Fault.LINE_LINE else FaultType.LG)
    phases: PhasesShortCircuit = PhasesShortCircuit.abc if case.fault == Fault.THREE_PHASE else PhasesShortCircuit.a
    circuit.add_short_circuit_event(ShortCircuitEvent(device=load, fault_type=fault_type,
        method=MethodShortCircuit.phases, phases=phases, r_fault=case.resistance / impedance_base))
    fuse: FuseDevice = FuseDevice(name='fuse', device=feeder, breaker=breaker,
                                  rated_current=case.pickup, delay=case.delay)
    fuse.curve.parse([[1.0, 4.0], [2.0, 1.0], [10.0, 0.2], [100.0, 0.05]])
    circuit.add_element(fuse)
    options: PowerFlowOptions = PowerFlowOptions()
    power_flow: PowerFlowDriver3Ph = PowerFlowDriver3Ph(circuit, options)
    power_flow.run()
    short_circuit: ShortCircuitDriver = ShortCircuitDriver(circuit, ShortCircuitOptions(), options, None, power_flow.results)
    short_circuit.run()
    if power_flow.logger.has_errors() or short_circuit.logger.has_errors():
        raise RuntimeError(f'VeraGrid phase fault case failed: {power_flow.logger} {short_circuit.logger}')
    else:
        pass
    driver: ProtectionSequenceDriver = ProtectionSequenceDriver(short_circuit, [fuse], 0)
    driver.run()
    if driver.logger.has_errors() or driver.sequence is None:
        raise RuntimeError(f'VeraGrid fuse sequence failed: {driver.logger}')
    else:
        return [(event.time, event.action) for event in driver.sequence.events]


def end_to_end_fuse_recloser(case: BenchmarkCase) -> list[tuple[float, RelayTripAction, str]]:
    """Run a phase fault with an upstream recloser and downstream fuse.

    :param case: Fault and fuse melting settings.
    :return: Recorded protection and switch operations.
    """
    voltage: float = 12.47
    impedance_base: float = voltage * voltage / 100.0
    circuit: MultiCircuit = MultiCircuit(name=case.name, Sbase=100.0)
    source: Bus = circuit.add_bus(Bus(name='source', Vnom=voltage, is_slack=True))
    feeder_end: Bus = circuit.add_bus(Bus(name='feeder end', Vnom=voltage))
    junction: Bus = circuit.add_bus(Bus(name='junction', Vnom=voltage))
    lateral_end: Bus = circuit.add_bus(Bus(name='lateral end', Vnom=voltage))
    load: Bus = circuit.add_bus(Bus(name='load', Vnom=voltage))
    circuit.add_generator(source, Generator(name='source', r1=0.02 / impedance_base, x1=0.1 / impedance_base,
                                             r2=0.02 / impedance_base, x2=0.1 / impedance_base,
                                             r0=0.04 / impedance_base, x0=0.2 / impedance_base))
    feeder: Line = Line(name='feeder', bus_from=source, bus_to=feeder_end, r=0.1 / impedance_base,
                        x=0.2 / impedance_base, r2=0.1 / impedance_base, x2=0.2 / impedance_base,
                        r0=0.3 / impedance_base, x0=0.6 / impedance_base)
    lateral: Line = Line(name='lateral', bus_from=junction, bus_to=lateral_end, r=0.1 / impedance_base,
                         x=0.2 / impedance_base, r2=0.1 / impedance_base, x2=0.2 / impedance_base,
                         r0=0.3 / impedance_base, x0=0.6 / impedance_base)
    circuit.add_line(feeder)
    circuit.add_line(lateral)
    recloser_switch: Switch = Switch(name='recloser switch', bus_from=feeder_end, bus_to=junction, r=1e-7, x=1e-7)
    fuse_switch: Switch = Switch(name='fuse poles', bus_from=lateral_end, bus_to=load, r=1e-7, x=1e-7)
    recloser_switch.reducible = False
    fuse_switch.reducible = False
    circuit.add_switch(recloser_switch)
    circuit.add_switch(fuse_switch)
    fault_type: FaultType = FaultType.LLLG if case.fault == Fault.THREE_PHASE else FaultType.LG
    phases: PhasesShortCircuit = PhasesShortCircuit.abc if case.fault == Fault.THREE_PHASE else PhasesShortCircuit.a
    circuit.add_short_circuit_event(ShortCircuitEvent(device=load, fault_type=fault_type,
        method=MethodShortCircuit.phases, phases=phases, r_fault=case.resistance / impedance_base))
    recloser: RecloserDevice = RecloserDevice(name='recloser', device=feeder)
    recloser.breaker = recloser_switch
    recloser.phase_pickup = 1000.0
    recloser.breaker_time = 0.0
    recloser.phase_mode = ProtectionTimeMode.Inverse
    recloser.fast_shots = 1
    recloser.reclose_count = 2
    recloser.interval_1 = 0.5
    recloser.interval_2 = 1.0
    recloser.phase_curve.parse([[1.0, 0.1], [100.0, 0.1]])
    recloser.phase_delayed_curve.parse([[1.0, 0.6], [100.0, 0.6]])
    fuse: FuseDevice = FuseDevice(name='fuse', device=lateral, breaker=fuse_switch, rated_current=1000.0)
    fuse.curve.parse([[1.0, case.fuse_time], [100.0, case.fuse_time]])
    circuit.add_element(recloser)
    circuit.add_element(fuse)
    options: PowerFlowOptions = PowerFlowOptions()
    power_flow: PowerFlowDriver3Ph = PowerFlowDriver3Ph(circuit, options)
    power_flow.run()
    short_circuit: ShortCircuitDriver = ShortCircuitDriver(circuit, ShortCircuitOptions(), options, None, power_flow.results)
    short_circuit.run()
    if power_flow.logger.has_errors() or short_circuit.logger.has_errors():
        raise RuntimeError(f'VeraGrid coordinated fault case failed: {power_flow.logger} {short_circuit.logger}')
    else:
        pass
    driver: ProtectionSequenceDriver = ProtectionSequenceDriver(short_circuit, [recloser, fuse], 0)
    driver.run()
    if driver.logger.has_errors() or driver.sequence is None:
        raise RuntimeError(f'VeraGrid coordinated sequence failed: {driver.logger}')
    else:
        return [(event.time, event.action, event.relay.name if event.relay is not None else '')
                for event in driver.sequence.events]

def first_operation(observation: DssObservation, device: str, keyword: str) -> float | None:
    """Find the first matching real OpenDSS operation in the exported event log.

    :param observation: OpenDSS measurement and event records.
    :param device: Lowercase device name.
    :param keyword: Uppercase action substring.
    :return: Time in seconds, or None when no operation occurred.
    """
    found: list[float] = [time for time, element, action in observation.events if element == device and keyword in action]
    return min(found) if found else None


def calculate_case(case: BenchmarkCase, observation: DssObservation) -> list[Comparison]:
    """Compare one independently observed OpenDSS case to VeraGrid.

    :param case: Case settings.
    :param observation: OpenDSS results for that exact case.
    :return: Metric-by-metric comparisons.
    """
    comparisons: list[Comparison] = list()
    phase_current: float = float(np.max(np.abs(observation.currents)))
    ground_current: float = float(abs(np.sum(observation.currents)))
    rotation: complex = complex(-0.5, math.sqrt(3.0) / 2.0)
    negative_current: float = float(abs((observation.currents[0] + rotation * rotation * observation.currents[1]
                                        + rotation * observation.currents[2]) / 3.0))
    negative_voltage: float = float(abs((observation.voltages[0] + rotation * rotation * observation.voltages[1]
                                        + rotation * observation.voltages[2]) / 3.0) / (12470.0 / math.sqrt(3.0)))
    if case.family == Family.ELECTRICAL:
        solved: np.ndarray = fault_currents(case)
        for phase in range(3):
            comparisons.append(Comparison(case, f'phase {"ABC"[phase]} current', 'A',
                                          float(abs(observation.currents[phase])), float(solved[phase]), 0.05, 0.001,
                                          'Independent network solutions; includes OpenDSS CSV rounding.'))
    elif case.family == Family.END_TO_END:
        engine_current, sequence_events = end_to_end_relay(case)
        openings: list[float] = [time for time, action in sequence_events if action == RelayTripAction.OPEN]
        engine_opening: float | None = min(openings) if openings else None
        comparisons.append(Comparison(case, 'maximum phase current', 'A', phase_current, engine_current, 0.05, 0.001,
                                      'Both electrical networks are solved independently.'))
        comparisons.append(Comparison(case, 'first opening', 's', first_operation(observation, 'relay.r', 'OPENED'),
                                      engine_opening, 0.002, 0.003,
                                      'Full VeraGrid fault and switching driver; negligible-impedance switch included.'))
    elif case.family == Family.COORDINATION:
        if observation.secondary is None:
            raise RuntimeError('The backup OpenDSS run is missing')
        else:
            pass
        short_circuit: ShortCircuitDriver = solve_network(case)
        primary: OvercurrentRelayDevice = OvercurrentRelayDevice(name='primary', device=short_circuit.grid.lines[0],
                                                                   phase_pickup=case.pickup, breaker_time=case.breaker)
        backup: OvercurrentRelayDevice = OvercurrentRelayDevice(name='backup', device=short_circuit.grid.lines[0],
                                                                  phase_pickup=case.backup_pickup, breaker_time=case.breaker)
        for device, dial in ((primary, case.multiplier), (backup, 1.5)):
            device.phase_mode = ProtectionTimeMode.Inverse
            device.phase_curve.parse([[1.0, 4.0], [2.0, 1.0], [10.0, 0.2], [100.0, 0.05]])
            device.phase_time_multiplier = dial
            short_circuit.grid.add_element(device)
        study: ProtectionCoordinationDriver = ProtectionCoordinationDriver(
            short_circuit, [CoordinationPair(primary, backup, case.required_margin)])
        study.run()
        if study.logger.has_errors() or len(study.coordination_results) != 1:
            raise RuntimeError(f'VeraGrid coordination calculation failed: {study.logger}')
        else:
            result = study.coordination_results[0]
        primary_open: float | None = first_operation(observation, 'relay.r', 'OPENED')
        backup_open: float | None = first_operation(observation.secondary, 'relay.r', 'OPENED')
        dss_margin: float | None = None if primary_open is None or backup_open is None else backup_open - case.breaker - primary_open
        comparisons.append(Comparison(case, 'coordination margin', 's', dss_margin, result.margin, 0.002, 0.003,
                                      'Primary and backup run separately at the same unchanged fault; backup breaker delay is excluded.'))
        dss_coordinated: float | None = None if dss_margin is None else float(dss_margin >= case.required_margin)
        comparisons.append(Comparison(case, 'coordination decision', '1=yes; 0=no', dss_coordinated,
                                      None if result.coordinated is None else float(result.coordinated), 0.0, 0.0))
    elif case.family == Family.REVERSE_POWER:
        terminal: int = case.terminal
        monitored_voltage: np.ndarray = observation.source_voltages if terminal == 1 else observation.voltages
        monitored_current: np.ndarray = observation.currents if terminal == 1 else -observation.currents
        dss_power: float = float(np.sum((monitored_voltage * np.conj(monitored_current)).real) / 1000.0)
        short_circuit: ShortCircuitDriver = solve_network(case)
        relay: OvercurrentRelayDevice = OvercurrentRelayDevice(device=short_circuit.grid.lines[0], phase_enabled=False)
        relay.terminal_to = terminal == 2
        relay.reverse_power_enabled = True
        relay.reverse_power_pickup = case.pickup
        relay.reverse_power_delay = case.delay
        relay.breaker_time = case.breaker
        evaluated: RelayFaultResult = evaluate_device_fault(short_circuit, relay, 0)
        comparisons.append(Comparison(case, 'terminal active power', 'kW', dss_power, evaluated.active_power_kw,
                                      5.0, 0.01, 'OpenDSS voltage angle export is rounded to 0.1 degree.'))
        comparisons.append(Comparison(case, 'first opening', 's', first_operation(observation, 'relay.r', 'OPENED'),
                                      None if evaluated.reverse_power_time is None else evaluated.reverse_power_time + case.breaker,
                                      0.002, 0.003, 'Independent electrical solutions and native reverse-power element.'))
    elif case.family == Family.DIRECTIONAL:
        device: OvercurrentRelayDevice = OvercurrentRelayDevice()
        device.directional_low_angle = case.angle
        device.directional_low_current = case.pickup
        device.directional_delay = case.delay
        device.directional_power_blocking = False
        directional_times: tuple[float | None, ...] = directional_phase_times(
            device, tuple(observation.source_voltages), tuple(observation.currents), 1.0, 0)
        times: list[float] = [value for value in directional_times if value is not None and value > 0.0]
        comparisons.append(Comparison(case, 'first opening', 's', first_operation(observation, 'relay.r', 'OPENED'),
                                      min(times) + case.breaker if times else None, 0.002, 0.003,
                                      'Uses source-terminal OpenDSS phasors; power blocking disabled.'))
    elif case.family == Family.DISTANCE:
        device = OvercurrentRelayDevice()
        device.distance_z1_magnitude = case.pickup
        device.distance_z1_angle = 64.0
        device.distance_z0_magnitude = 2.1
        device.distance_z0_angle = 68.0
        device.distance_phase_reach = 0.7
        device.distance_ground_reach = 0.7
        device.distance_delay = case.delay
        base_voltage: float = 12470.0 / math.sqrt(3.0)
        base_current: float = 100000000.0 / (math.sqrt(3.0) * 12470.0)
        impedance_base: float = 12.47 * 12.47 / 100.0
        impedances, distance_times = distance_loop_results(device, tuple(observation.source_voltages / base_voltage),
                                                           tuple(observation.currents / base_current), impedance_base, base_current)
        times = [value for value in distance_times if value is not None and value > 0.0]
        comparisons.append(Comparison(case, 'first opening', 's', first_operation(observation, 'relay.r', 'OPENED'),
                                      min(times) + case.breaker if times else None, 0.002, 0.003,
                                      'Uses source-terminal OpenDSS phasors and rectangular zone-one characteristic.'))
    elif case.family in (Family.PHASE_INVERSE, Family.GROUND_INVERSE, Family.PHASE_DEFINITE,
                          Family.GROUND_DEFINITE, Family.PHASE_INSTANTANEOUS, Family.GROUND_INSTANTANEOUS):
        definite: bool = case.family in (Family.PHASE_DEFINITE, Family.GROUND_DEFINITE)
        element: OvercurrentElement = OvercurrentElement(pickup=case.pickup, curve=curve(),
                                                           time_multiplier=case.multiplier,
                                                           definite_time=case.delay if definite else None,
                                                           instantaneous_pickup=case.instant if case.instant > 0.0 else None)
        measured: float = ground_current if case.family in (Family.GROUND_INVERSE, Family.GROUND_DEFINITE, Family.GROUND_INSTANTANEOUS) else phase_current
        trip: float | None = element.operating_time(measured)
        clearing: float | None = None if trip is None else trip + case.breaker
        note: str = 'OpenDSS current comes from its exported pre-operation feeder solution.'
        if case.family in (Family.PHASE_INSTANTANEOUS, Family.GROUND_INSTANTANEOUS) and case.breaker > 0.0:
            note += ' OpenDSS-C adds breaker time inside its instantaneous logic and again when queueing.'
        else:
            pass
        comparisons.append(Comparison(case, 'first opening', 's', first_operation(observation, 'relay.r', 'OPENED'),
                                      clearing, 0.001, 0.003, note))
    elif case.family == Family.NEGATIVE_CURRENT:
        element_46: NegativeSequenceElement = NegativeSequenceElement(case.pickup * 0.2, case.pickup, case.multiplier, case.delay)
        time_46: float | None = element_46.operating_time(negative_current)
        comparisons.append(Comparison(case, 'first opening', 's', first_operation(observation, 'relay.r', 'OPENED'),
                                      None if time_46 is None else time_46 + case.breaker, 0.001, 0.003,
                                      'Negative sequence is reconstructed from exported OpenDSS current phasors.'))
    elif case.family in (Family.NEGATIVE_VOLTAGE, Family.UNDERVOLTAGE, Family.OVERVOLTAGE):
        short_circuit = solve_network(case)
        relay = OvercurrentRelayDevice(device=short_circuit.grid.lines[0], phase_enabled=False)
        relay.terminal_to = True
        relay.breaker_time = case.breaker
        if case.family == Family.NEGATIVE_VOLTAGE:
            relay.negative_voltage_enabled = True
            relay.negative_voltage_pickup = case.pickup / 100.0
            relay.negative_voltage_delay = case.delay
        elif case.family == Family.UNDERVOLTAGE:
            relay.undervoltage_enabled = True
            points: list[list[float]] = [[0.001, 0.1], [0.005, 0.3], [0.01, 0.5]] if case.pickup == 0.01 else [[0.2, 0.1], [0.8, 0.3], [1.1, 0.5]]
            relay.undervoltage_curve.parse(points)
        else:
            relay.overvoltage_enabled = True
            relay.overvoltage_curve.parse([[0.2, 0.1], [0.8, 0.3], [1.1, 0.5]])
        evaluated = evaluate_device_fault(short_circuit, relay, 0)
        if case.family == Family.NEGATIVE_VOLTAGE:
            voltage_time: float | None = evaluated.negative_voltage_time
            comparisons.append(Comparison(case, 'negative sequence voltage', 'p.u.', negative_voltage,
                                          evaluated.negative_voltage_pu, 0.002, 0.005,
                                          'OpenDSS angle export is rounded to 0.1 degree.'))
        elif case.family == Family.UNDERVOLTAGE:
            voltage_time = evaluated.undervoltage_time
        else:
            voltage_time = evaluated.overvoltage_time
        comparisons.append(Comparison(case, 'first opening', 's', first_operation(observation, 'relay.r', 'OPENED'),
                                      None if voltage_time is None else voltage_time + case.breaker, 0.001, 0.003,
                                      'Independent network solutions and native VeraGrid voltage element.'))
    elif case.family == Family.FUSE_RECLOSER:
        coordinated_events: list[tuple[float, RelayTripAction, str]] = end_to_end_fuse_recloser(case)
        for action, label in ((RelayTripAction.OPEN, 'OPENED'), (RelayTripAction.CLOSE, 'CLOSED')):
            dss_times: list[float] = [time for time, device, text in observation.events
                                      if device == 'recloser.r' and label in text]
            engine_times: list[float] = [time for time, event_action, device in coordinated_events
                                         if device == 'recloser' and event_action == action]
            comparisons.append(Comparison(case, f'recloser {action.value} count', 'events', float(len(dss_times)),
                                          float(len(engine_times)), 0.0, 0.0))
            for index in range(max(len(dss_times), len(engine_times))):
                comparisons.append(Comparison(case, f'recloser {action.value} {index + 1}', 's',
                    dss_times[index] if index < len(dss_times) else None,
                    engine_times[index] if index < len(engine_times) else None, 0.002, 0.003,
                    'Independent phase-domain solutions; both protections operate in the same simulation.'))
        for phase, action in enumerate((RelayTripAction.FUSE_A, RelayTripAction.FUSE_B, RelayTripAction.FUSE_C)):
            engine_times = [time for time, event_action, device in coordinated_events if device == 'fuse' and event_action == action]
            comparisons.append(Comparison(case, f'fuse phase {"ABC"[phase]} opens', 's',
                first_operation(observation, 'fuse.f', f'PHASE {phase + 1} BLOWN'),
                min(engine_times) if engine_times else None, 0.002, 0.003,
                'Includes changed phase currents after earlier switch operations.'))
    elif case.family == Family.FUSE_SEQUENCE:
        fuse_events: list[tuple[float, RelayTripAction]] = end_to_end_fuse(case)
        for phase_index, action in enumerate((RelayTripAction.FUSE_A, RelayTripAction.FUSE_B, RelayTripAction.FUSE_C)):
            phase_times: list[float] = [time for time, event_action in fuse_events if event_action == action]
            comparisons.append(Comparison(case, f'phase {"ABC"[phase_index]} pole opens', 's',
                                          first_operation(observation, 'fuse.f', f'PHASE {phase_index + 1} BLOWN'),
                                          min(phase_times) if phase_times else None, 0.002, 0.003,
                                          'Independent phase-domain fault and pole-by-pole switching sequence.'))
    elif case.family == Family.FUSE:
        short_circuit = solve_network(case)
        fuse: FuseDevice = FuseDevice(device=short_circuit.grid.lines[0], rated_current=case.pickup, delay=case.delay)
        fuse.curve.parse([[1.0, 4.0], [2.0, 1.0], [10.0, 0.2], [100.0, 0.05]])
        fuse_result: FuseFaultResult = evaluate_fuse_fault(short_circuit, fuse, 0)
        times = [value for value in fuse_result.clearing_times if value is not None]
        comparisons.append(Comparison(case, 'first pole opens', 's', first_operation(observation, 'fuse.f', 'BLOWN'),
                                      min(times) if times else None, 0.001, 0.003,
                                      'Independent fault solve; first operation only because later pole currents change.'))
    elif case.family in (Family.RECLOSER, Family.RECLOSER_END_TO_END):
        fast: OvercurrentElement = OvercurrentElement(pickup=case.pickup, curve=curve())
        slow: OvercurrentElement = OvercurrentElement(pickup=case.pickup, curve=curve(slow=True))
        intervals: list[float] = [0.5, 1.0, 1.5][:case.shots - 1]
        events = calculate_recloser_sequence([phase_current] * case.shots, [ground_current] * case.shots,
                                              fast, slow, None, None, case.fast_shots, intervals, 0.0)
        calculated: list[tuple[float, RecloserAction]] = [(event.time, event.action) for event in events
                                                           if event.action in (RecloserAction.OPEN, RecloserAction.CLOSE)]
        engine_locked: bool = any(event.action == RecloserAction.LOCKOUT for event in events)
        if case.family == Family.RECLOSER_END_TO_END:
            engine_current, sequence_events = end_to_end_relay(case)
            calculated = [(time, RecloserAction.OPEN if action == RelayTripAction.OPEN else RecloserAction.CLOSE)
                          for time, action in sequence_events if action in (RelayTripAction.OPEN, RelayTripAction.CLOSE)]
            engine_locked = any(action == RelayTripAction.LOCKOUT for time, action in sequence_events)
            comparisons.append(Comparison(case, 'maximum phase current', 'A', phase_current, engine_current, 0.05, 0.001,
                                          'Independently solved fault with a negligible-impedance switch.'))
        else:
            pass
        observed: list[tuple[float, RecloserAction]] = list()
        for event_time, device, action in observation.events:
            if device == 'recloser.r' and 'OPENED' in action:
                observed.append((event_time, RecloserAction.OPEN))
            elif device == 'recloser.r' and action == 'CLOSED':
                observed.append((event_time, RecloserAction.CLOSE))
            else:
                pass
        comparisons.append(Comparison(case, 'switching event count', 'events', float(len(observed)),
                                      float(len(calculated)), 0.0, 0.0))
        dss_locked: bool = any(device == 'recloser.r' and 'LOCKED OUT' in action
                               for time, device, action in observation.events)
        comparisons.append(Comparison(case, 'lockout', '1=yes; 0=no', float(dss_locked),
                                      float(engine_locked), 0.0, 0.0))
        for index in range(max(len(observed), len(calculated))):
            dss_event: tuple[float, RecloserAction] | None = observed[index] if index < len(observed) else None
            engine_event: tuple[float, RecloserAction] | None = calculated[index] if index < len(calculated) else None
            comparisons.append(Comparison(case, f'event {index + 1} action', '1=open; 2=close',
                                          None if dss_event is None else float(1 if dss_event[1] == RecloserAction.OPEN else 2),
                                          None if engine_event is None else float(1 if engine_event[1] == RecloserAction.OPEN else 2),
                                          0.0, 0.0))
            comparisons.append(Comparison(case, f'event {index + 1} time', 's',
                                          None if dss_event is None else dss_event[0],
                                          None if engine_event is None else engine_event[0], 0.002, 0.003,
                                          'Constant current on each closed shot; fault remains present.'))
    else:
        pass
    return comparisons


def write_results(output: Path, cases: list[BenchmarkCase], comparisons: list[Comparison],
                  observations: list[DssObservation | None], executable: Path, version: str) -> None:
    """Write detailed comparisons, reproducible inputs and a readable summary.

    :param output: Output directory.
    :param cases: Executed cases.
    :param comparisons: Metric-by-metric comparisons.
    :param observations: OpenDSS observations in case order.
    :param executable: Executable used for the comparison.
    :param version: OpenDSS version banner.
    :return: None.
    """
    output.mkdir(parents=True, exist_ok=True)
    with (output / 'comparisons.csv').open('w', newline='') as file:
        writer = csv.writer(file, lineterminator='\n')
        writer.writerow(['case', 'family', 'metric', 'unit', 'opendss', 'veragrid', 'tolerance', 'status', 'note'])
        for result in comparisons:
            writer.writerow([result.case, result.family.value, result.metric, result.unit,
                             '' if result.dss is None else f'{result.dss:.12g}',
                             '' if result.veragrid is None else f'{result.veragrid:.12g}',
                             f'{result.tolerance:.12g}', result.status.value, result.note])
    with (output / 'opendss_observations.jsonl').open('w') as file:
        for case, observation in zip(cases, observations):
            if observation is not None:
                row: dict[str, object] = {'case': case.name, 'family': case.family.value, 'commands': observation.commands,
                                          'currents_a': [[float(value.real), float(value.imag)] for value in observation.currents],
                                          'load_voltages_v': [[float(value.real), float(value.imag)] for value in observation.voltages],
                                          'source_voltages_v': [[float(value.real), float(value.imag)] for value in observation.source_voltages],
                                          'events': observation.events}
                if observation.secondary is not None:
                    row['backup_commands'] = observation.secondary.commands
                    row['backup_events'] = observation.secondary.events
                else:
                    pass
                file.write(json.dumps(row, ensure_ascii=False) + '\n')
            else:
                file.write(json.dumps({'case': case.name, 'error': 'Execution failed; see comparisons.csv'}) + '\n')
    lines: list[str] = ['# OpenDSS protection benchmark results', '', f'- Executable: `{executable}`',
                        f'- OpenDSS banner: `{version}`', f'- Cases: {len(cases)}',
                        f'- Comparisons: {len(comparisons)}',
                        f'- Passed: {sum(result.status == ComparisonStatus.PASS for result in comparisons)}',
                        f'- Different: {sum(result.status == ComparisonStatus.DIFFERENT for result in comparisons)}',
                        f'- Execution errors: {sum(result.status == ComparisonStatus.ERROR for result in comparisons)}', '',
                        '| Function | Cases | Comparisons | Pass | Different | Error |',
                        '|---|---:|---:|---:|---:|---:|']
    for family in Family:
        selected: list[Comparison] = [result for result in comparisons if result.family == family]
        count: int = sum(case.family == family for case in cases)
        if count:
            lines.append(f'| {family.value} | {count} | {len(selected)} | '
                         f'{sum(result.status == ComparisonStatus.PASS for result in selected)} | '
                         f'{sum(result.status == ComparisonStatus.DIFFERENT for result in selected)} | '
                         f'{sum(result.status == ComparisonStatus.ERROR for result in selected)} |')
        else:
            pass
    lines.extend(['', '## Differences and errors', ''])
    mismatches: list[Comparison] = [result for result in comparisons if result.status != ComparisonStatus.PASS]
    if mismatches:
        lines.extend(['| Case | Metric | OpenDSS | VeraGrid | Tolerance | Note |', '|---|---|---:|---:|---:|---|'])
        for result in mismatches:
            dss: str = 'no operation' if result.dss is None else f'{result.dss:.8g}'
            veragrid: str = 'no operation' if result.veragrid is None else f'{result.veragrid:.8g}'
            note: str = result.note.replace('|', '/').replace('\n', ' ')
            lines.append(f'| {result.case} | {result.metric} ({result.unit}) | {dss} | {veragrid} | {result.tolerance:.4g} | {note} |')
    else:
        lines.append('No differences or execution errors in the covered cases.')
    lines.extend(['', '## Interpretation', '',
                  'Fault-current cases solve equivalent networks independently. Phase/ground overcurrent, 46, directional and isolated recloser timings use measurements exported by OpenDSS as shared inputs, isolating the protection algorithm from network-solver differences. Voltage, reverse-power, fuse and end-to-end sequence cases also solve the VeraGrid network independently. Recloser cases use a persistent fault; the isolated recloser calculation assumes the same current on each closed shot.',
                  '', 'The time comparisons use the event log, which prints five significant digits. OpenDSS current exports are rounded; reconstructed residual and negative-sequence phasors also inherit the exported angle precision. Tolerances are recorded for each metric in `comparisons.csv`.',
                  '', 'This is a benchmark of the listed models and cases, not a certification or a claim that all OpenDSS protection features are equivalent. See the parent README for coverage, assumptions, unsupported features and reproduction instructions.', ''])
    (output / 'summary.md').write_text('\n'.join(lines))
    executable_hash: str = hashlib.sha256(executable.read_bytes()).hexdigest()
    revision_process = subprocess.run(['git', '-C', str(executable.parent), 'rev-parse', 'HEAD'],
                                      capture_output=True, text=True, check=False)
    opendss_dirty = subprocess.run(['git', '-C', str(executable.parent), 'status', '--porcelain', '--untracked-files=no'],
                                   capture_output=True, text=True, check=False)
    repository_root: Path = Path(__file__).resolve().parents[2]
    veragrid_process = subprocess.run(['git', '-C', str(repository_root), 'rev-parse', 'HEAD'],
                                     capture_output=True, text=True, check=False)
    dirty_process = subprocess.run(['git', '-C', str(repository_root), 'status', '--porcelain', '--untracked-files=no'],
                                  capture_output=True, text=True, check=False)
    metadata: dict[str, object] = {
        'generated_utc': datetime.now(timezone.utc).isoformat(), 'opendss_version': version,
        'opendss_executable': str(executable), 'opendss_executable_sha256': executable_hash,
        'opendss_source_revision': revision_process.stdout.strip() if revision_process.returncode == 0 else '',
        'opendss_source_modified': bool(opendss_dirty.stdout.strip()),
        'veragrid_revision': veragrid_process.stdout.strip() if veragrid_process.returncode == 0 else '',
        'veragrid_worktree_modified': bool(dirty_process.stdout.strip()),
        'python': platform.python_version(), 'platform': platform.platform(), 'numpy': np.__version__,
    }
    (output / 'environment.json').write_text(json.dumps(metadata, indent=2) + '\n')


def main() -> int:
    """Run the selected case matrix and write inspectable benchmark artifacts.

    :return: Zero unless the executable is missing or strict comparison fails.
    """
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--opendss', type=Path, default=Path('/home/santi/Git/GitHub/OpenDSS-C/OpenDSSC'),
                        help='Path to the independently built OpenDSS-C console')
    parser.add_argument('--output', type=Path, default=Path(__file__).resolve().parent / 'results',
                        help='Directory for CSV, event observations, and summary')
    parser.add_argument('--case', default='', help='Run cases whose names contain this text')
    parser.add_argument('--strict', action='store_true', help='Return a nonzero exit status for any difference or error')
    args: argparse.Namespace = parser.parse_args()
    executable: Path = args.opendss.expanduser().resolve()
    if not executable.is_file():
        print(f'OpenDSS executable not found: {executable}')
        return 2
    else:
        pass
    cases: list[BenchmarkCase] = [case for case in make_cases() if args.case.lower() in case.name.lower()]
    if not cases:
        print(f'No benchmark cases match: {args.case}')
        return 2
    else:
        pass
    comparisons: list[Comparison] = list()
    observations: list[DssObservation | None] = list()
    version: str = 'Unknown'
    for case_index, case in enumerate(cases):
        try:
            if case.family == Family.COORDINATION:
                primary_case: BenchmarkCase = BenchmarkCase(case.name + '_primary', Family.PHASE_INVERSE, case.fault,
                    case.resistance, pickup=case.pickup, breaker=case.breaker, multiplier=case.multiplier)
                backup_case: BenchmarkCase = BenchmarkCase(case.name + '_backup', Family.PHASE_INVERSE, case.fault,
                    case.resistance, pickup=case.backup_pickup, breaker=case.breaker, multiplier=1.5)
                observation: DssObservation = run_dss(executable, primary_case)
                observation.secondary = run_dss(executable, backup_case)
            else:
                observation = run_dss(executable, case)
            observations.append(observation)
            for line in observation.stdout.splitlines():
                if 'OpenDSS console Version' in line:
                    version = line.strip(' *')
                else:
                    pass
            comparisons.extend(calculate_case(case, observation))
        except (RuntimeError, ValueError, TypeError, IndexError, OSError, subprocess.TimeoutExpired, StopIteration) as error:
            if len(observations) <= case_index:
                observations.append(None)
            else:
                pass
            failure: Comparison = Comparison(case, 'execution', '', None, None, 0.0, 0.0, str(error))
            failure.status = ComparisonStatus.ERROR
            comparisons.append(failure)
        print(f'{len(observations)}/{len(cases)} {case.name}', flush=True)
    write_results(args.output, cases, comparisons, observations, executable, version)
    failures: int = sum(result.status != ComparisonStatus.PASS for result in comparisons)
    print(f'{len(cases)} cases; {len(comparisons)} comparisons; {failures} differences or errors. Results: {args.output}')
    if args.strict and failures:
        return 1
    else:
        return 0


if __name__ == '__main__':
    raise SystemExit(main())
