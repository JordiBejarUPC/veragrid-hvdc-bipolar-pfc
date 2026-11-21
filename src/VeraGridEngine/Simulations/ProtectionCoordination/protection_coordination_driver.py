# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Batch coordination of configured relays across short-circuit events."""

import math
import numpy as np
import pandas as pd

from VeraGridEngine.basic_structures import Logger, Mat, StrVec, IntVec
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Devices.Protection.relay_device import OvercurrentRelayDevice
from VeraGridEngine.Devices.Protection.fuse import FuseDevice
from VeraGridEngine.enumerations import DeviceType, SimulationTypes, StudyResultsType, ResultTypes
from VeraGridEngine.Simulations.driver_template import DriverTemplate
from VeraGridEngine.Simulations.results_table import ResultsTable
from VeraGridEngine.Simulations.results_template import ResultsTemplate, ResultsProperty
from VeraGridEngine.Simulations.ShortCircuitStudies.short_circuit_driver import ShortCircuitDriver
from VeraGridEngine.Simulations.ProtectionCoordination.protection_coordination import (
    RelayFaultResult, FuseFaultResult, evaluate_device_fault, evaluate_fuse_fault, coordination_margin,
    coordination_primary_clearing_time, coordination_backup_operating_time,
)


class CoordinationPair:
    """A primary, backup, and minimum margin after primary fault clearing."""

    __slots__ = ('primary', 'backup', 'minimum_margin')

    def __init__(self, primary: OvercurrentRelayDevice | FuseDevice, backup: OvercurrentRelayDevice | FuseDevice,
                 minimum_margin: float) -> None:
        """Set the devices and required time margin.

        :param primary: Primary relay.
        :param backup: Backup relay.
        :param minimum_margin: Required clearing-time margin in seconds.
        :return: None.
        """
        if primary is backup or not math.isfinite(minimum_margin) or minimum_margin < 0.0:
            raise ValueError('A pair needs distinct relays and a finite nonnegative margin')
        else:
            self.primary: OvercurrentRelayDevice | FuseDevice = primary
            self.backup: OvercurrentRelayDevice | FuseDevice = backup
            self.minimum_margin: float = minimum_margin


class CoordinationResult:
    """One pair's result for one fault, including unoperated relays."""

    __slots__ = ('fault_index', 'pair', 'primary', 'backup', 'primary_grading_clearing_time',
                 'backup_grading_operating_time', 'phase_margins', 'margin', 'coordinated')

    def __init__(self, fault_index: int, pair: CoordinationPair, primary: RelayFaultResult,
                 backup: RelayFaultResult) -> None:
        """Compute the margin only when the required operations are available.

        Fuses monitoring the same branch terminal are compared phase by phase.
        Unequal pole pickups leave the aggregate margin indeterminate.

        :param fault_index: Index of the simulated fault.
        :param pair: Primary and backup definition.
        :param primary: Primary relay result.
        :param backup: Backup relay result.
        :return: None.
        """
        self.fault_index: int = fault_index
        self.pair: CoordinationPair = pair
        self.primary: RelayFaultResult = primary
        self.backup: RelayFaultResult = backup
        self.primary_grading_clearing_time: float | None = coordination_primary_clearing_time(primary)
        self.backup_grading_operating_time: float | None = coordination_backup_operating_time(backup)
        self.phase_margins: tuple[float | None, ...] | None = None
        self.margin: float | None = coordination_margin(primary, backup)
        if (isinstance(pair.primary, FuseDevice) and isinstance(pair.backup, FuseDevice)
                and isinstance(primary, FuseFaultResult) and isinstance(backup, FuseFaultResult)
                and pair.primary.device is pair.backup.device and pair.primary.terminal_to == pair.backup.terminal_to):
            margins: list[float | None] = list()
            mismatch: bool = False
            for primary_time, backup_time in zip(primary.clearing_times, backup.melting_times):
                if primary_time is not None and backup_time is not None:
                    margins.append(backup_time - primary_time)
                elif primary_time is None and backup_time is None:
                    margins.append(None)
                else:
                    margins.append(None)
                    mismatch = True
            self.phase_margins = tuple(margins)
            available: list[tuple[float, int]] = [(margin, index) for index, margin in enumerate(margins)
                                                   if margin is not None]
            if mismatch or not available:
                self.margin = None
            else:
                limiting_phase: int
                self.margin, limiting_phase = min(available)
                self.primary_grading_clearing_time = primary.clearing_times[limiting_phase]
                self.backup_grading_operating_time = backup.melting_times[limiting_phase]
        else:
            pass
        self.coordinated: bool | None = (None if self.margin is None else self.margin >= pair.minimum_margin)


class ProtectionCoordinationResults(ResultsTemplate):
    """Tabular coordination results for the standard VeraGrid results interface."""

    __slots__ = ('labels', 'values', 'fuse_labels', 'fuse_values', 'negative_values', 'voltage_values', 'power_values', 'negative_voltage_values', 'directional_values', 'distance_values', 'distance_zone_values', 'grading_version',
                 'phase_pair_labels', 'phase_pair_values')
    LOCAL_RESULTS_DECLARATIONS: tuple[ResultsProperty, ...] = (
        ResultsProperty(name='labels', tpe=StrVec, old_names=list(), expandable=False),
        ResultsProperty(name='values', tpe=Mat, old_names=list(), expandable=False),
        ResultsProperty(name='fuse_labels', tpe=StrVec, old_names=list(), expandable=False),
        ResultsProperty(name='fuse_values', tpe=Mat, old_names=list(), expandable=False),
        ResultsProperty(name='negative_values', tpe=Mat, old_names=list(), expandable=False),
        ResultsProperty(name='voltage_values', tpe=Mat, old_names=list(), expandable=False),
        ResultsProperty(name='power_values', tpe=Mat, old_names=list(), expandable=False),
        ResultsProperty(name='negative_voltage_values', tpe=Mat, old_names=list(), expandable=False),
        ResultsProperty(name='directional_values', tpe=Mat, old_names=list(), expandable=False),
        ResultsProperty(name='distance_values', tpe=Mat, old_names=list(), expandable=False),
        ResultsProperty(name='distance_zone_values', tpe=Mat, old_names=list(), expandable=False),
        ResultsProperty(name='grading_version', tpe=IntVec, old_names=list(), expandable=False),
        ResultsProperty(name='phase_pair_labels', tpe=StrVec, old_names=list(), expandable=False),
        ResultsProperty(name='phase_pair_values', tpe=Mat, old_names=list(), expandable=False),
    )

    def __init__(self, rows: list[CoordinationResult], fault_names: StrVec) -> None:
        """Build one numeric table row for each evaluated fault and pair.

        :param rows: Evaluated pairs.
        :param fault_names: Names of short-circuit events.
        :return: None.
        """
        ResultsTemplate.__init__(self, name='Protection coordination',
                                 available_results={ResultTypes.SystemResults: [ResultTypes.ProtectionCoordinationReport,
                                                                               ResultTypes.ProtectionFusePhaseReport,
                                                                               ResultTypes.ProtectionFusePairReport,
                                                                               ResultTypes.ProtectionNegativeSequenceReport,
                                                                               ResultTypes.ProtectionVoltageReport,
                                                                               ResultTypes.ProtectionPowerReport,
                                                                               ResultTypes.ProtectionNegativeVoltageReport,
                                                                               ResultTypes.ProtectionDirectionalReport,
                                                                               ResultTypes.ProtectionDistanceReport,
                                                                               ResultTypes.ProtectionDistanceZonesReport,
                                                                               ResultTypes.ProtectionSensitivityReport]},
                                 time_array=None, clustering_results=None,
                                 study_results_type=StudyResultsType.ProtectionCoordination)
        self.labels: StrVec = np.array([f'{fault_names[row.fault_index]} | {row.pair.primary.name} | {row.pair.backup.name}'
                                        for row in rows], dtype=str)
        self.grading_version: IntVec = np.array([3], dtype=int)
        # Missing operations remain NaN so they cannot be mistaken for successful grading.
        self.values: Mat = np.full((len(rows), 9), np.nan, dtype=float)
        self.negative_values: Mat = np.full((len(rows), 4), np.nan, dtype=float)
        self.voltage_values: Mat = np.full((len(rows), 8), np.nan, dtype=float)
        self.power_values: Mat = np.full((len(rows), 4), np.nan, dtype=float)
        self.negative_voltage_values: Mat = np.full((len(rows), 4), np.nan, dtype=float)
        self.directional_values: Mat = np.full((len(rows), 12), np.nan, dtype=float)
        self.distance_values: Mat = np.full((len(rows), 36), np.nan, dtype=float)
        self.distance_zone_values: Mat = np.full((len(rows), 36), np.nan, dtype=float)
        for index, row in enumerate(rows):
            for offset, result in enumerate((row.primary, row.backup)):
                for zone_index, times in enumerate((result.distance_times, result.distance_zone2_times,
                                                     result.distance_zone3_times)):
                    for loop, operating_time in enumerate(times):
                        if operating_time is not None:
                            self.distance_zone_values[index, offset * 18 + zone_index * 6 + loop] = operating_time
                        else:
                            pass
                for loop, impedance in enumerate(result.distance_impedances):
                    if impedance is not None:
                        self.distance_values[index, offset * 18 + loop * 3] = impedance.real
                        self.distance_values[index, offset * 18 + loop * 3 + 1] = impedance.imag
                    else:
                        pass
                    loop_time: float | None = result.distance_times[loop]
                    if loop_time is not None:
                        self.distance_values[index, offset * 18 + loop * 3 + 2] = loop_time
                    else:
                        pass
                for phase, current in enumerate(result.directional_currents_a):
                    self.directional_values[index, offset * 6 + phase * 2] = current
                    phase_time: float | None = result.directional_times[phase]
                    if phase_time is not None:
                        self.directional_values[index, offset * 6 + phase * 2 + 1] = phase_time
                    else:
                        pass
                if result.negative_voltage_pu is not None:
                    self.negative_voltage_values[index, offset * 2] = result.negative_voltage_pu
                else:
                    pass
                if result.negative_voltage_time is not None:
                    self.negative_voltage_values[index, offset * 2 + 1] = result.negative_voltage_time
                else:
                    pass
                if result.active_power_kw is not None:
                    self.power_values[index, offset * 2] = result.active_power_kw
                else:
                    pass
                if result.reverse_power_time is not None:
                    self.power_values[index, offset * 2 + 1] = result.reverse_power_time
                else:
                    pass
                voltage_results: tuple[float | None, ...] = (result.minimum_voltage_pu, result.maximum_voltage_pu,
                                                               result.undervoltage_time, result.overvoltage_time)
                for column, value in enumerate(voltage_results):
                    if value is not None:
                        self.voltage_values[index, offset * 4 + column] = value
                    else:
                        pass
            self.values[index, 0] = row.primary.phase_current_a
            self.values[index, 1] = row.primary.ground_current_a
            self.values[index, 2] = row.backup.phase_current_a
            self.values[index, 3] = row.backup.ground_current_a
            primary_clearing: float | None = row.primary_grading_clearing_time
            self.values[index, 4] = np.nan if primary_clearing is None else primary_clearing
            backup_time: float | None = row.backup_grading_operating_time
            self.values[index, 5] = np.nan if backup_time is None else backup_time
            self.values[index, 6] = np.nan if row.margin is None else row.margin
            self.values[index, 7] = row.pair.minimum_margin
            self.values[index, 8] = np.nan if row.coordinated is None else float(row.coordinated)
            if not isinstance(row.pair.primary, FuseDevice):
                self.negative_values[index, 0] = row.primary.negative_current_a
                if row.primary.negative_time is not None:
                    self.negative_values[index, 1] = row.primary.negative_time
                else:
                    pass
            else:
                pass
            if not isinstance(row.pair.backup, FuseDevice):
                self.negative_values[index, 2] = row.backup.negative_current_a
                if row.backup.negative_time is not None:
                    self.negative_values[index, 3] = row.backup.negative_time
                else:
                    pass
            else:
                pass
        # A fuse may appear in many pairs; show its phase predictions only once per fault.
        fuse_rows: list[tuple[int, FuseDevice, FuseFaultResult]] = list()
        seen: set[tuple[int, str]] = set()
        for row in rows:
            for device, result in ((row.pair.primary, row.primary), (row.pair.backup, row.backup)):
                if isinstance(device, FuseDevice) and isinstance(result, FuseFaultResult):
                    key: tuple[int, str] = (row.fault_index, device.idtag)
                    if key not in seen:
                        seen.add(key)
                        fuse_rows.append((row.fault_index, device, result))
                    else:
                        pass
                else:
                    pass
        self.fuse_labels: StrVec = np.array([f'{fault_names[index]} | {device.name}'
                                             for index, device, result in fuse_rows], dtype=str)
        self.fuse_values: Mat = np.full((len(fuse_rows), 9), np.nan, dtype=float)
        for index, (fault_index, device, result) in enumerate(fuse_rows):
            for phase in range(3):
                self.fuse_values[index, 3 * phase] = result.phase_currents_a[phase]
                if result.melting_times[phase] is not None:
                    self.fuse_values[index, 3 * phase + 1] = result.melting_times[phase]
                    self.fuse_values[index, 3 * phase + 2] = result.clearing_times[phase]
                else:
                    pass
        phase_rows: list[tuple[CoordinationResult, int]] = [(row, phase) for row in rows
                                                             if row.phase_margins is not None for phase in range(3)]
        self.phase_pair_labels: StrVec = np.array([
            f'{fault_names[row.fault_index]} | {row.pair.primary.name} | {row.pair.backup.name} | phase {"ABC"[phase]}'
            for row, phase in phase_rows], dtype=str)
        self.phase_pair_values: Mat = np.full((len(phase_rows), 7), np.nan, dtype=float)
        for index, (row, phase) in enumerate(phase_rows):
            if isinstance(row.primary, FuseFaultResult) and isinstance(row.backup, FuseFaultResult):
                primary_time: float | None = row.primary.clearing_times[phase]
                backup_time = row.backup.melting_times[phase]
                self.phase_pair_values[index, 0] = np.nan if primary_time is None else primary_time
                self.phase_pair_values[index, 1] = np.nan if backup_time is None else backup_time
                self.phase_pair_values[index, 3] = row.pair.minimum_margin
                self.phase_pair_values[index, 5] = float(primary_time is not None)
                self.phase_pair_values[index, 6] = float(backup_time is not None)
                if primary_time is not None and backup_time is not None:
                    phase_margin: float = backup_time - primary_time
                    self.phase_pair_values[index, 2] = phase_margin
                    self.phase_pair_values[index, 4] = float(phase_margin >= row.pair.minimum_margin)
                else:
                    pass
            else:
                pass

    def mdl(self, result_type: ResultTypes) -> ResultsTable:
        """Return the coordination table for display or export.

        :param result_type: Requested result type.
        :return: Results table.
        """
        if result_type == ResultTypes.ProtectionCoordinationReport:
            columns: StrVec = np.array(['Primary phase (A)', 'Primary ground (A)', 'Backup phase (A)',
                                        'Backup ground (A)', 'Primary grading clear (s)',
                                        'Backup grading trip or fuse melt (s)',
                                        'Margin (s)', 'Required margin (s)', 'Coordinated (unchanged fault)'], dtype=str)
            if len(self.grading_version) != 1 or self.grading_version[0] != 3:
                # Earlier reports did not check whether fuse-pole pickups correspond.
                values: Mat = self.values.copy()
                values[:, (4, 6, 8)] = np.nan
                title: str = result_type.value + ' (legacy grading; rerun the study)'
            else:
                values = self.values
                title = result_type.value
            return ResultsTable(data=values, columns=columns, index=self.labels,
                                title=title, cols_device_type=DeviceType.NoDevice,
                                idx_device_type=DeviceType.NoDevice)
        elif result_type == ResultTypes.ProtectionFusePhaseReport:
            columns = np.array(['A current (A)', 'A melt (s)', 'A clear (s)',
                                'B current (A)', 'B melt (s)', 'B clear (s)',
                                'C current (A)', 'C melt (s)', 'C clear (s)'], dtype=str)
            return ResultsTable(data=self.fuse_values, columns=columns, index=self.fuse_labels,
                                title=result_type.value, cols_device_type=DeviceType.NoDevice,
                                idx_device_type=DeviceType.NoDevice)
        elif result_type == ResultTypes.ProtectionFusePairReport:
            columns = np.array(['Primary clear (s)', 'Backup melt (s)', 'Margin (s)', 'Required margin (s)',
                                'Coordinated', 'Primary operates (1=yes)', 'Backup operates (1=yes)'], dtype=str)
            return ResultsTable(data=self.phase_pair_values, columns=columns, index=self.phase_pair_labels,
                                title=result_type.value, cols_device_type=DeviceType.NoDevice,
                                idx_device_type=DeviceType.NoDevice)
        elif result_type == ResultTypes.ProtectionNegativeSequenceReport:
            columns = np.array(['Primary I2 (A)', 'Primary trip (s)', 'Backup I2 (A)', 'Backup trip (s)'], dtype=str)
            return ResultsTable(data=self.negative_values, columns=columns, index=self.labels,
                                title=result_type.value, cols_device_type=DeviceType.NoDevice,
                                idx_device_type=DeviceType.NoDevice)
        elif result_type == ResultTypes.ProtectionVoltageReport:
            columns = np.array(['Primary minimum (p.u.)', 'Primary maximum (p.u.)', 'Primary 27 (s)',
                                'Primary 59 (s)', 'Backup minimum (p.u.)', 'Backup maximum (p.u.)',
                                'Backup 27 (s)', 'Backup 59 (s)'], dtype=str)
            return ResultsTable(data=self.voltage_values, columns=columns, index=self.labels,
                                title=result_type.value, cols_device_type=DeviceType.NoDevice,
                                idx_device_type=DeviceType.NoDevice)
        elif result_type == ResultTypes.ProtectionPowerReport:
            columns = np.array(['Primary power (kW)', 'Primary 32R (s)', 'Backup power (kW)',
                                'Backup 32R (s)'], dtype=str)
            return ResultsTable(data=self.power_values, columns=columns, index=self.labels,
                                title=result_type.value, cols_device_type=DeviceType.NoDevice,
                                idx_device_type=DeviceType.NoDevice)
        elif result_type == ResultTypes.ProtectionNegativeVoltageReport:
            columns = np.array(['Primary V2 (p.u.)', 'Primary 47 (s)', 'Backup V2 (p.u.)',
                                'Backup 47 (s)'], dtype=str)
            return ResultsTable(data=self.negative_voltage_values, columns=columns, index=self.labels,
                                title=result_type.value, cols_device_type=DeviceType.NoDevice,
                                idx_device_type=DeviceType.NoDevice)
        elif result_type == ResultTypes.ProtectionDirectionalReport:
            columns = np.array(['Primary A (A)', 'Primary A 67 (s)', 'Primary B (A)', 'Primary B 67 (s)',
                                'Primary C (A)', 'Primary C 67 (s)', 'Backup A (A)', 'Backup A 67 (s)',
                                'Backup B (A)', 'Backup B 67 (s)', 'Backup C (A)', 'Backup C 67 (s)'], dtype=str)
            return ResultsTable(data=self.directional_values, columns=columns, index=self.labels,
                                title=result_type.value, cols_device_type=DeviceType.NoDevice,
                                idx_device_type=DeviceType.NoDevice)
        elif result_type == ResultTypes.ProtectionDistanceReport:
            columns = np.array([f'{role} {loop} {quantity}' for role in ('Primary', 'Backup')
                                for loop in ('AG', 'BG', 'CG', 'AB', 'BC', 'CA')
                                for quantity in ('R (Ω)', 'X (Ω)', '21 (s)')], dtype=str)
            return ResultsTable(data=self.distance_values, columns=columns, index=self.labels,
                                title=result_type.value, cols_device_type=DeviceType.NoDevice,
                                idx_device_type=DeviceType.NoDevice)
        elif result_type == ResultTypes.ProtectionDistanceZonesReport:
            columns = np.array([f'{role} zone {zone} {loop} (s)' for role in ('Primary', 'Backup')
                                for zone in (1, 2, 3) for loop in ('AG', 'BG', 'CG', 'AB', 'BC', 'CA')], dtype=str)
            return ResultsTable(data=self.distance_zone_values, columns=columns, index=self.labels,
                                title=result_type.value, cols_device_type=DeviceType.NoDevice,
                                idx_device_type=DeviceType.NoDevice)
        elif result_type == ResultTypes.ProtectionSensitivityReport:
            columns = np.array(['Primary operates (1=yes)', 'Backup operates (1=yes)'], dtype=str)
            return ResultsTable(data=np.isfinite(self.values[:, 4:6]).astype(float), columns=columns,
                                index=self.labels, title=result_type.value, cols_device_type=DeviceType.NoDevice,
                                idx_device_type=DeviceType.NoDevice)
        else:
            raise ValueError('Unknown protection coordination result type')

    def parse_saved_data(self, grid: MultiCircuit, data_dict: dict[str, pd.DataFrame | np.ndarray],
                         logger: Logger) -> None:
        """Restore a report with a number of rows independent of the current circuit.

        :param grid: Circuit associated with the saved report.
        :param data_dict: Saved arrays.
        :param logger: Loading diagnostics.
        :return: None.
        """
        # A new driver has no report rows, while saved studies may have any count.
        legacy_grading: bool = 'grading_version' not in data_dict
        self.values = np.empty((0, 0), dtype=float)
        self.fuse_values = np.empty((0, 0), dtype=float)
        self.negative_values = np.empty((0, 0), dtype=float)
        self.voltage_values = np.empty((0, 0), dtype=float)
        self.power_values = np.empty((0, 0), dtype=float)
        self.negative_voltage_values = np.empty((0, 0), dtype=float)
        self.directional_values = np.empty((0, 0), dtype=float)
        self.distance_values = np.empty((0, 0), dtype=float)
        self.distance_zone_values = np.empty((0, 0), dtype=float)
        self.phase_pair_values = np.empty((0, 0), dtype=float)
        ResultsTemplate.parse_saved_data(self, grid=grid, data_dict=data_dict, logger=logger)
        if legacy_grading:
            self.grading_version = np.array([0], dtype=int)
        else:
            pass
        if self.values.size == 0:
            self.values = np.empty((0, 9), dtype=float)
        else:
            pass
        if self.fuse_values.size == 0:
            self.fuse_values = np.empty((0, 9), dtype=float)
        else:
            pass
        if self.negative_values.size == 0:
            self.negative_values = np.full((len(self.labels), 4), np.nan, dtype=float)
        else:
            pass
        if self.voltage_values.size == 0:
            self.voltage_values = np.full((len(self.labels), 8), np.nan, dtype=float)
        else:
            pass
        if self.power_values.size == 0:
            self.power_values = np.full((len(self.labels), 4), np.nan, dtype=float)
        else:
            pass
        if self.negative_voltage_values.size == 0:
            self.negative_voltage_values = np.full((len(self.labels), 4), np.nan, dtype=float)
        else:
            pass
        if self.directional_values.size == 0:
            self.directional_values = np.full((len(self.labels), 12), np.nan, dtype=float)
        else:
            pass
        if self.distance_values.size == 0:
            self.distance_values = np.full((len(self.labels), 36), np.nan, dtype=float)
        else:
            pass
        if self.distance_zone_values.size == 0:
            self.distance_zone_values = np.full((len(self.labels), 36), np.nan, dtype=float)
        else:
            pass
        if self.phase_pair_values.size == 0:
            self.phase_pair_values = np.empty((0, 7), dtype=float)
        else:
            pass


class ProtectionCoordinationDriver(DriverTemplate):
    """Evaluate explicit primary/backup pairs for solved sequence or phase faults."""

    __slots__ = ('short_circuit', 'pairs', 'coordination_results')
    name = 'Protection coordination'
    tpe = SimulationTypes.ProtectionCoordination_run

    def __init__(self, short_circuit: ShortCircuitDriver, pairs: list[CoordinationPair]) -> None:
        """Attach an existing short-circuit study and the pairs to check.

        :param short_circuit: Completed short-circuit study.
        :param pairs: Explicitly configured relay pairs.
        :return: None.
        """
        DriverTemplate.__init__(self, grid=short_circuit.grid)
        self.short_circuit: ShortCircuitDriver = short_circuit
        self.pairs: list[CoordinationPair] = pairs
        self.coordination_results: list[CoordinationResult] = list()
        self.results: ProtectionCoordinationResults = ProtectionCoordinationResults(list(), short_circuit.results.sc_names)

    def run(self) -> None:
        """Evaluate each pair for each fault; log invalid configurations.

        :return: None.
        """
        self.tic()
        self._is_running = True
        self.coordination_results = list()
        relays: list[OvercurrentRelayDevice] = self.grid.get_elements_by_type(DeviceType.OvercurrentRelayDevice)
        fuses: list[FuseDevice] = self.grid.get_elements_by_type(DeviceType.FuseDevice)
        reclosers: list[OvercurrentRelayDevice] = self.grid.get_elements_by_type(DeviceType.RecloserDevice)
        # Pairs must use canonical devices from this grid, not stale copied objects.
        for pair in self.pairs:
            if ((pair.primary not in relays and pair.primary not in fuses and pair.primary not in reclosers)
                    or (pair.backup not in relays and pair.backup not in fuses and pair.backup not in reclosers)):
                self.logger.add_error('Coordination pair contains a device outside the studied circuit')
            else:
                for fault_index in range(len(self.grid.short_circuit_event)):
                    try:
                        if isinstance(pair.primary, FuseDevice):
                            primary: RelayFaultResult = evaluate_fuse_fault(self.short_circuit, pair.primary, fault_index)
                        else:
                            primary = evaluate_device_fault(self.short_circuit, pair.primary, fault_index)
                        if isinstance(pair.backup, FuseDevice):
                            backup: RelayFaultResult = evaluate_fuse_fault(self.short_circuit, pair.backup, fault_index)
                        else:
                            backup = evaluate_device_fault(self.short_circuit, pair.backup, fault_index)
                        self.coordination_results.append(CoordinationResult(fault_index, pair, primary, backup))
                    except ValueError as error:
                        self.logger.add_error('Cannot evaluate protection coordination', device=pair.primary.name,
                                              value=str(error))
        self._is_running = False
        self.results = ProtectionCoordinationResults(self.coordination_results, self.short_circuit.results.sc_names)
        self.toc()
