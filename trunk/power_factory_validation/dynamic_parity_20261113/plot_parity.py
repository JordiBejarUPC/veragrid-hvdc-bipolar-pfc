"""Render raw physical trajectories without offsets, fitted gains or rescaling."""
import json
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np

from trunk.power_factory_validation.dynamic_parity_20261113.summarize_parity import read_trace


def main() -> None:
    """Overlay representative validated native and imported event responses.

    :return: None.
    """
    directory: Path = Path(__file__).resolve().parent
    previous: Path = directory.parent / 'native_contract_validation_20261113'
    classical: dict[str, Any] = json.loads((directory / 'classical_fixed/validation.json').read_text())[0]
    maga: dict[str, Any] = json.loads((directory / 'maga_fixed.json').read_text())
    pss: dict[str, Any] = next(row for row in json.loads((directory / 'synchronous_fixed_fault/validation.json').read_text())
                               if Path(row['file']).stem == 'syn_pss')
    cases: tuple = (
        ('ElmLod nonlinear delay', previous / 'elmlod_native/load_nonlinear_delay.csv',
         previous / 'elmlod_fault_comparison/load_nonlinear_delay_veragrid.csv',
         ('load_p_mw', 'load_q_mvar', 'voltage_pu'), ('load_p_mw', 'load_q_mvar', 'voltage_pu')),
        ('Classical synchronous machine', directory / 'classical_native/syn_classical_contract_fault_powerfactory.csv',
         Path(classical['trace']), ('p_mw', 'q_mvar', 'voltage_pu'), ('G2_P', 'G2_Q', 'G2_Vm')),
        ('AVR + PSS after ownership fix', directory / 'synchronous_native/syn_pss_fault_powerfactory.csv',
         Path(pss['trace']), ('p_mw', 'q_mvar', 'voltage_pu'), ('G2_P', 'G2_Q', 'G2_Vm')),
        ('Mag-A reference step after fix', directory / 'maga_native/syn_maga_step_powerfactory.csv',
         directory / maga['trace'], ('p_mw', 'q_mvar', 'voltage_pu'),
         ('G2__p_mw', 'G2__q_mvar', 'G2__voltage_pu')),
    )
    figure: Any
    axes: np.ndarray
    figure, axes = plt.subplots(4, 3, figsize=(14, 11), constrained_layout=True)
    row_index: int
    case: tuple
    for row_index, case in enumerate(cases):
        title: str
        native_path: Path
        local_path: Path
        native_names: tuple
        local_names: tuple
        title, native_path, local_path, native_names, local_names = case
        native: np.ndarray = read_trace(native_path)
        local: np.ndarray = read_trace(local_path)
        column_index: int
        native_name: str
        local_name: str
        units: str
        for column_index, (native_name, local_name, units) in enumerate(zip(native_names, local_names, ('P [MW]', 'Q [MVAr]', 'Voltage [pu]'))):
            axis: Any = axes[row_index, column_index]
            axis.plot(native['time_s'], native[native_name], color='black', linewidth=1.5, label='PowerFactory')
            axis.plot(local['time_s'], local[local_name], color='#008c95', linestyle='--', linewidth=1.2, label='VeraGrid, 1 ms')
            axis.set_xlim(0., .4)
            axis.set_ylabel(units)
            axis.set_title(title, fontsize=10)
            axis.grid(alpha=.2)
            axis.set_xlabel('Time [s]')
    axes[0, 0].legend(fontsize=8)
    figure.suptitle('Native DGS event trajectories — direct physical values', fontsize=14)
    figure.savefig(directory / 'trajectory_overlays.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
