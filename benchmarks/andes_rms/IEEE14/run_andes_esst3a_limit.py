"""Run ANDES IEEE14 with an ESST3A LAW2 upper limit in the disturbance range."""
from pathlib import Path
import sys
from typing import Any

import numpy as np
import openpyxl
import pandas as pd

# Use the audited local ANDES checkout.
sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes
from benchmarks.dynamics_andes.RMS.generate_andes_rms_results import configure_andes_system
from benchmarks.dynamics_andes.RMS.generate_andes_rms_results import disable_andes_case_events
from benchmarks.dynamics_andes.RMS.generate_andes_rms_results import perturb_first_andes_speed_state
from benchmarks.dynamics_andes.RMS.generate_andes_rms_results import select_andes_initial_outputs


def main() -> None:
    """Save a modified workbook and the ANDES event trajectories.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    source: Path = root.parent / 'GENROU_saturation/ieee14_full.xlsx'
    case: Path = root / 'ieee14_esst3a_limit.xlsx'
    destination: Path = root / 'event_esst3a_limit/ANDES'
    workbook: Any = openpyxl.load_workbook(source)
    sheet: Any = workbook['ESST3A']
    columns: dict[str, int] = dict((str(cell.value), cell.column) for cell in sheet[1])
    matches: int = 0
    for row in range(2, sheet.max_row + 1):
        if sheet.cell(row, columns['idx']).value == 'ESST3A_2':
            sheet.cell(row, columns['VMMAX']).value = 0.43595
            matches += 1
        else:
            pass
    assert matches == 1
    workbook.save(case)
    system: Any = andes.load(str(case), default_config=True, setup=False, autogen_stale=False)
    configure_andes_system(system, 'IEEE14', 0.001, 2.0, 1e-6, 1000)
    disable_andes_case_events(system, 2.0)
    assert bool(system.setup()) and bool(system.PFlow.run()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    assert float(system.ESST3A.LAW2_y.v[0]) < 0.43595
    initial_states, initial_algebraics = select_andes_initial_outputs(system)
    state_labels: list[str] = list(system.dae.x_name_output)
    algebraic_labels: list[str] = list(system.dae.y_name_output)
    system.TDS.config.tf = 0.2
    assert bool(system.TDS.run(no_summary=True)) and bool(system.TDS.converged)
    perturb_first_andes_speed_state(system, 1e-4, 'omega GENROU 1')
    event_states, event_algebraics = select_andes_initial_outputs(system)
    system.TDS.config.tf = 2.0
    success: bool = bool(system.TDS.run(no_summary=True))
    times: np.ndarray = np.concatenate((np.zeros(1), np.asarray(system.dae.ts.t, dtype=float)))
    states: np.ndarray = np.vstack((initial_states, np.asarray(system.dae.ts.x, dtype=float)))
    algebraics: np.ndarray = np.vstack((initial_algebraics, np.asarray(system.dae.ts.y, dtype=float)))
    print('Raw ANDES result:', success, 'converged:', system.TDS.converged,
          'busted:', system.TDS.busted, 'last stored time:', times[-1], 'error:', system.TDS.err_msg,
          flush=True)
    event_index: int = int(np.argmin(np.abs(times - 0.2)))
    assert abs(times[event_index] - 0.2) < 1e-10
    states[event_index, :] = event_states
    algebraics[event_index, :] = event_algebraics
    pd.DataFrame(states, columns=state_labels).assign(time_s=times).to_csv(
        destination / 'state_trajectory_raw.csv', index=False,
    )
    pd.DataFrame(algebraics, columns=algebraic_labels).assign(time_s=times).to_csv(
        destination / 'algebraic_trajectory_raw.csv', index=False,
    )
    pd.DataFrame(list((('success', str(success)), ('converged', str(bool(system.TDS.converged))),
                       ('samples', str(times.size)), ('final_time_s', repr(float(times[-1]))),
                       ('VMMAX', '0.43595'))), columns=['metric', 'value']).to_csv(
        destination / 'metadata.csv', index=False,
    )
    print('ANDES success', success, 'converged', system.TDS.converged, 'samples', times.size,
          'LAW2 maximum', np.max(states[:, state_labels.index('LAW2_y ESST3A 2')]))


if __name__ == '__main__':
    main()
else:
    pass
