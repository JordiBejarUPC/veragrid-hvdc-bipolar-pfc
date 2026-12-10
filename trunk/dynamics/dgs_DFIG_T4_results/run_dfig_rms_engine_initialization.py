# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Import the DFIG RMS v5 and simulate it with one of the engine's initialization methods.

Shared by ``run_dfig_rms_consistent_newton.py`` and ``run_dfig_rms_auto.py``.

The DGS is imported with the current parser and nothing is changed in memory.
The power flow is solved and the engine's standard RMS driver initializes the
model with the requested method and simulates five seconds without events,
with the engine's own Backward Euler integrator.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List

import numpy as np

import VeraGridEngine.api as gce
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Devices.Events.rms_events_group import RmsEventsGroup
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.IO.dgs.dgs_to_veragrid import dgs_to_circuit
from VeraGridEngine.Simulations.Rms.rms_driver import RmsSimulationDriver
from VeraGridEngine.Simulations.Rms.rms_options import RmsOptions
from VeraGridEngine.Utils.Symbolic.symbolic import Var
from VeraGridEngine.enumerations import DynamicSimulationMode, RmsInitializationMethod


def run_with_initialization(method: RmsInitializationMethod, output: Path, tolerance: float = 1e-6) -> None:
    """
    Import the DFIG, initialize it with one engine method and simulate five seconds.

    :param method: Engine initialization method.
    :param output: Artifact destination.
    :param tolerance: Residual tolerance of the RMS simulation.
    :return: None. The report is printed and saved as ``result.json``.
    """
    repository: Path = Path(__file__).resolve().parents[3]
    output.mkdir(parents=True, exist_ok=True)
    reference: Path = repository / 'trunk/dynamics/DFIG_RMS_v5_powerfactory_reference'
    import_logger: Logger = Logger()
    grid: MultiCircuit = dgs_to_circuit(str(reference / 'DFIG_RMS_v5_Export_complete.dgs'),
                                        use_dynamic_information=True,
                                        dynamic_simulation_mode=DynamicSimulationMode.RMS, logger_=import_logger)

    # Simulate without events: imported groups are switched off and an empty one is added.
    group: RmsEventsGroup
    for group in grid.rms_events_groups:
        group.active = False
    grid.add_rms_events_group(RmsEventsGroup(name='DFIG without events'))

    pf: gce.PowerFlowResults = gce.power_flow(grid)
    print(f'POWER FLOW converged={bool(pf.converged)}', flush=True)
    assert pf.converged

    options: RmsOptions = RmsOptions(time_step=0.001, simulation_time=5.0, tolerance=tolerance,
                                     use_block_string_cache=False, initialization_method=method)
    driver: RmsSimulationDriver = RmsSimulationDriver(grid=grid, options=options, pf_results=pf)
    report: Dict[str, object] = dict(initialization_method=str(method))
    error_message: str = ''
    try:
        driver.run()
    except RuntimeError as error:
        # The engine raises when the initialization does not converge.
        error_message = str(error)

    if error_message != '':
        report['finished'] = False
        report['error'] = error_message
    elif driver.results is None:
        report['finished'] = False
        report['error'] = 'The driver produced no results'
    else:
        group_index: int = len(grid.rms_events_groups) - 1
        values: np.ndarray = driver.results.values[:, :, group_index]
        accepted: np.ndarray = np.all(np.isfinite(values), axis=1)
        report['finished'] = True
        report['well_initialized'] = bool(driver.results.well_initialized[group_index])
        report['converged'] = bool(driver.results.converged[group_index])
        report['samples'] = int(values.shape[0])
        report['accepted_samples'] = int(np.count_nonzero(accepted))
        # The DC-link voltage is the integrator state with the largest initial value.
        dc_columns: List[int] = list()
        variable: Var
        for variable in driver.results.variables:
            if variable.name == '1/s__x':
                dc_columns.append(driver.results.uid2idx[variable.uid])
            else:
                pass
        if len(dc_columns) > 0 and report['accepted_samples'] > 0:
            dc_column: int = dc_columns[int(np.argmax(np.abs(values[0, dc_columns])))]
            dc_values: np.ndarray = values[accepted, dc_column]
            report['Vdc_initial'] = float(dc_values[0])
            report['Vdc_min'] = float(np.min(dc_values))
            report['Vdc_max'] = float(np.max(dc_values))
            report['Vdc_final'] = float(dc_values[-1])
            np.savetxt(output / 'Vdc.csv', dc_values, header='Vdc_V', comments='')
        else:
            pass
    driver.logger.to_csv(output / 'diagnostics.csv')
    (output / 'result.json').write_text(json.dumps(report, indent=2))
    print(f'RESULT {json.dumps(report)}', flush=True)
