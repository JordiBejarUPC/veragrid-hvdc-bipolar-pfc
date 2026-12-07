# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Import T4 RMS CSC Simple and simulate it with the standard RMS driver.

Run this file with the repository root and ``src`` configured as Python source
roots, as ``run_t4_rms.py``.

Unlike ``run_t4_rms.py``, no T4-specific initialization is applied: no
initializer is rewritten, no seed is installed and the engine's own Backward
Euler integrator is used. The explicit initialization is checked when the
events group is compiled and, when it is not at rest, the RMS problem applies
the relaxed initialization of ``Simulations/Rms/initialization.py``.

Only two data corrections of the export are kept, as in ``run_t4_rms.py``: the
missing ``ccap`` of the DC capacitor and the converter reactive order of the
PowerFactory reference.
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
from VeraGridEngine.enumerations import DynamicSimulationMode, RmsInitializationMethod, VarPowerFlowReferenceType
from trunk.dynamics.dgs_DFIG_T4_results.run_t4_rms import prepare_dgs


def main(output_directory: Path | None = None, simulation_time: float = 5.0, time_step: float = 0.001,
         tolerance: float = 1e-6) -> None:
    """
    Run T4 through the driver; the RMS problem falls back to the relaxed initialization.

    :param output_directory: Artifact destination, or None for the local result folder.
    :param simulation_time: Simulated time (s).
    :param time_step: Integration step (s).
    :param tolerance: Residual tolerance of the RMS simulation.
    :return: None. The report is printed and saved as ``result.json``.
    """
    repository: Path = Path(__file__).resolve().parents[3]
    reference: Path = repository / 'trunk/dynamics/T4_RMS_CSC_Simple_powerfactory_reference'
    output: Path = (Path(__file__).resolve().parent / 'T4_RMS_relaxed_initialization'
                    if output_directory is None else output_directory.resolve())
    output.mkdir(parents=True, exist_ok=True)

    # Import the export with its missing capacitor value supplied in an output copy.
    import_logger: Logger = Logger()
    source: Path = prepare_dgs(reference / 'T4_RMS_CSC_Simple_mdlWIP_complete.dgs', output)
    grid: MultiCircuit = dgs_to_circuit(str(source), use_dynamic_information=True,
                                        dynamic_simulation_mode=DynamicSimulationMode.RMS, logger_=import_logger)

    # Converter reactive order of the PowerFactory reference (data correction, not initialization).
    native: Dict = json.loads((reference / '02_power_flow.json').read_text())['0']['power_flow']
    reactor_q: float = 0.0
    row: Dict
    for row in native['ElmSind']:
        if row['name'] == 'Series Reactor':
            reactor_q = float(row['values']['m:Q:bus2'])
        else:
            pass
    converter: gce.VSC = grid.get_vsc()[0]
    converter.control2_val = -reactor_q

    # Simulate without events: imported groups are switched off and an empty one is added.
    group: RmsEventsGroup
    for group in grid.rms_events_groups:
        group.active = False
    grid.add_rms_events_group(RmsEventsGroup(name='T4 without events'))

    pf: gce.PowerFlowResults = gce.power_flow(grid)
    print(f'POWER FLOW converged={bool(pf.converged)}', flush=True)
    assert pf.converged

    options: RmsOptions = RmsOptions(time_step=time_step, simulation_time=simulation_time, tolerance=tolerance,
                                     use_block_string_cache=False,
                                     initialization_method=RmsInitializationMethod.Explicit)
    driver: RmsSimulationDriver = RmsSimulationDriver(grid=grid, options=options, pf_results=pf)
    report: Dict[str, object] = dict(source=str(source))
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

        # DC voltage between poles, selected by the physical bus names.
        poles: List[int] = list()
        name: str
        for name in ('DC+', 'DC-'):
            bus: gce.Bus
            for bus in grid.buses:
                if bus.name == name:
                    poles.append(driver.results.uid2idx[bus.rms_model.external_mapping[
                        VarPowerFlowReferenceType.Vdc].uid])
                else:
                    pass
        if len(poles) == 2 and report['accepted_samples'] > 0:
            span: np.ndarray = values[accepted, poles[0]] - values[accepted, poles[1]]
            report['Vdc_span_initial'] = float(span[0])
            report['Vdc_span_min'] = float(np.min(span))
            report['Vdc_span_max'] = float(np.max(span))
            report['Vdc_span_final'] = float(span[-1])
            np.savetxt(output / 'Vdc.csv', span, header='Vdc_span_pu', comments='')
        else:
            pass
    driver.logger.to_csv(output / 'diagnostics.csv')
    (output / 'result.json').write_text(json.dumps(report, indent=2))
    print(f'RESULT {json.dumps(report)}', flush=True)


if __name__ == '__main__':
    main()
else:
    pass
