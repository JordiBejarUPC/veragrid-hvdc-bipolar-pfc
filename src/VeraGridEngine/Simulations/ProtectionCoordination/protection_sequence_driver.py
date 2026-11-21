# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Driver and report for network-aware protection operation sequences."""

import math
import numpy as np

from VeraGridEngine.basic_structures import StrVec, Vec, Mat
from VeraGridEngine.Devices.Branches.switch import Switch
from VeraGridEngine.Devices.Protection.relay_device import OvercurrentRelayDevice
from VeraGridEngine.Devices.Protection.fuse import FuseDevice
from VeraGridEngine.enumerations import DeviceType, ResultTypes, SimulationTypes, StudyResultsType, MethodShortCircuit
from VeraGridEngine.Simulations.driver_template import DriverTemplate
from VeraGridEngine.Simulations.results_table import ResultsTable
from VeraGridEngine.Simulations.results_template import ResultsProperty, ResultsTemplate
from VeraGridEngine.Simulations.ShortCircuitStudies.short_circuit_driver import ShortCircuitDriver
from VeraGridEngine.Simulations.ProtectionCoordination.relay_trip_sequence import (RelayTripEvent,
    RelayTripSequence, simulate_relay_trips, simulate_phase_trips)


class ProtectionSequenceResults(ResultsTemplate):
    """Ordered relay and breaker events from a switching study."""

    __slots__ = ('labels', 'times', 'fault_state', 'switch_names', 'switch_idtags', 'switch_states')
    LOCAL_RESULTS_DECLARATIONS: tuple[ResultsProperty, ...] = (
        ResultsProperty(name='labels', tpe=StrVec, old_names=list(), expandable=False),
        ResultsProperty(name='times', tpe=Vec, old_names=list(), expandable=False),
        ResultsProperty(name='fault_state', tpe=Vec, old_names=list(), expandable=False),
        ResultsProperty(name='switch_names', tpe=StrVec, old_names=list(), expandable=False),
        ResultsProperty(name='switch_idtags', tpe=StrVec, old_names=list(), expandable=False),
        ResultsProperty(name='switch_states', tpe=Mat, old_names=list(), expandable=False),
    )

    def __init__(self, events: list[RelayTripEvent], fault_name: str = '') -> None:
        """Create an exportable trace from the sequence events.

        :param events: Ordered events.
        :param fault_name: Simulated fault name.
        :return: None.
        """
        ResultsTemplate.__init__(self, name='Protection operation sequence',
                                 available_results={ResultTypes.SystemResults: [ResultTypes.ProtectionSequenceReport,
                                                                               ResultTypes.ProtectionSequenceFinalState,
                                                                               ResultTypes.ProtectionSequenceSwitchStates]},
                                 time_array=None, clustering_results=None,
                                 study_results_type=StudyResultsType.ProtectionSequence)
        labels: list[str] = list()
        for event in events:
            if event.relay is None or event.breaker is None:
                labels.append(f'{fault_name} | {event.action.value}')
            else:
                target: str = ', '.join(item.value for item in event.targets)
                suffix: str = f' | {target}' if target else ''
                labels.append(f'{fault_name} | {event.action.value} | {event.relay.name} | {event.breaker.name}{suffix}')
        self.labels: StrVec = np.array(labels, dtype=str)
        self.times: Vec = np.array([event.time for event in events], dtype=float)
        self.fault_state: Vec = np.array([], dtype=float)
        self.switch_names: StrVec = np.array([], dtype=str)
        self.switch_idtags: StrVec = np.array([], dtype=str)
        self.switch_states: Mat = np.empty((0, 0), dtype=float)

    def mdl(self, result_type: ResultTypes) -> ResultsTable:
        """Return the ordered event table.

        :param result_type: Requested result type.
        :return: Event time table.
        """
        if result_type == ResultTypes.ProtectionSequenceReport:
            return ResultsTable(data=self.times, columns=np.array(['Time (s)']), index=self.labels,
                                title=result_type.value, cols_device_type=DeviceType.NoDevice,
                                idx_device_type=DeviceType.NoDevice, units='s')
        elif result_type == ResultTypes.ProtectionSequenceFinalState:
            labels: StrVec = (np.array(['Fault present', 'Fault network may be energized'], dtype=str)
                              if len(self.fault_state) == 2 else np.array([], dtype=str))
            return ResultsTable(data=self.fault_state, columns=np.array(['Yes (1) / no (0)']), index=labels,
                                title=result_type.value, cols_device_type=DeviceType.NoDevice,
                                idx_device_type=DeviceType.NoDevice)
        elif result_type == ResultTypes.ProtectionSequenceSwitchStates:
            states: Mat = self.switch_states if self.switch_states.size else np.empty((0, 3), dtype=float)
            return ResultsTable(data=states, columns=np.array(['A closed', 'B closed', 'C closed']),
                                index=self.switch_names, title=result_type.value,
                                cols_device_type=DeviceType.NoDevice, idx_device_type=DeviceType.SwitchDevice)
        else:
            raise ValueError('Unknown protection sequence result type')


class ProtectionSequenceDriver(DriverTemplate):
    """Run a relay and recloser sequence on one short-circuit event."""

    __slots__ = ('short_circuit', 'relays', 'fault_index', 'sequence', '_fault_clear_time')
    name = 'Protection operation sequence'
    tpe = SimulationTypes.ProtectionSequence_run

    def __init__(self, short_circuit: ShortCircuitDriver, relays: list[OvercurrentRelayDevice | FuseDevice],
                 fault_index: int, fault_clear_time: float | None = None) -> None:
        """Set the source fault study and selected devices.

        :param short_circuit: Completed short-circuit study.
        :param relays: Relays and reclosers to simulate.
        :param fault_index: Index of the fault event.
        :param fault_clear_time: Fault clearing time in seconds, or None for a permanent fault.
        :return: None.
        """
        DriverTemplate.__init__(self, grid=short_circuit.grid)
        self.short_circuit: ShortCircuitDriver = short_circuit
        self.relays: list[OvercurrentRelayDevice | FuseDevice] = relays
        self.fault_index: int = fault_index
        self.fault_clear_time = fault_clear_time
        self.sequence: RelayTripSequence | None = None
        self.results: ProtectionSequenceResults = ProtectionSequenceResults(list())

    @property
    def fault_clear_time(self) -> float | None:
        """Return the configured fault clearing time.

        :return: Seconds from fault inception, or None for a permanent fault.
        """
        return self._fault_clear_time

    @fault_clear_time.setter
    def fault_clear_time(self, value: float | None) -> None:
        """Validate and set the fault clearing time.

        :param value: Nonnegative finite seconds, or None for a permanent fault.
        :return: None.
        """
        if value is None:
            self._fault_clear_time = None
        elif isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value >= 0.0:
            self._fault_clear_time = float(value)
        else:
            raise ValueError('Fault clearing time must be finite and nonnegative')

    def run(self) -> None:
        """Execute the sequence and publish the trace.

        :return: None.
        """
        self.tic()
        self._is_running = True
        try:
            self.report_text('Calculating protection operation sequence...')
            if self.fault_index < 0 or self.fault_index >= len(self.grid.short_circuit_event):
                raise ValueError('Fault index is outside the study')
            elif any(not isinstance(device, (OvercurrentRelayDevice, FuseDevice)) for device in self.relays):
                raise ValueError('The sequence contains an unsupported protection device')
            elif self.grid.short_circuit_event[self.fault_index].method == MethodShortCircuit.phases:
                fuses: list[FuseDevice] = [device for device in self.relays if isinstance(device, FuseDevice)]
                phase_relays: list[OvercurrentRelayDevice] = [device for device in self.relays
                                                             if isinstance(device, OvercurrentRelayDevice)]
                self.sequence = simulate_phase_trips(self.short_circuit, fuses, self.fault_index, phase_relays,
                                                     self.fault_clear_time)
            elif all(isinstance(device, OvercurrentRelayDevice) for device in self.relays):
                relays: list[OvercurrentRelayDevice] = [device for device in self.relays
                                                       if isinstance(device, OvercurrentRelayDevice)]
                self.sequence = simulate_relay_trips(self.short_circuit, relays, self.fault_index, self.fault_clear_time)
            else:
                raise ValueError('Fuse pole sequences require phase-domain faults')
            self.results = ProtectionSequenceResults(self.sequence.events, self.grid.short_circuit_event[self.fault_index].name)
            self.results.fault_state = np.array([self.sequence.fault_active, self.sequence.fault_energized], dtype=float)
            selected_switches: set[str] = {relay.breaker.idtag for relay in self.relays if relay.breaker is not None}
            switches: list[Switch] = [switch for switch in self.sequence.final_grid.switch_devices
                                      if switch.idtag in selected_switches]
            self.results.switch_names = np.array([f'{switch.name} ({switch.idtag})' for switch in switches], dtype=str)
            self.results.switch_idtags = np.array([switch.idtag for switch in switches], dtype=str)
            self.results.switch_states = np.array([[switch.active and switch.phase_a_closed,
                                                    switch.active and switch.phase_b_closed,
                                                    switch.active and switch.phase_c_closed]
                                                   for switch in switches], dtype=float).reshape(-1, 3)
        finally:
            self._is_running = False
            self.toc()
