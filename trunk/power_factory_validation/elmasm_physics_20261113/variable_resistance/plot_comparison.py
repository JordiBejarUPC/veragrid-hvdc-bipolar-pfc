"""Inspect native/local integration refinement for the fastest fixed-slip cases."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np


def main() -> None:
    """Plot the 4% slip clearing transient without hiding the original native samples.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    figure, axes = plt.subplots(2, 3, figsize=(13, 7), sharex=True)
    for motor in (0, 1):
        label: str = 'variable_m' + str(motor) + '_slip4_sat0'
        native: np.ndarray = np.genfromtxt(root / 'native' / (label + '_fault_powerfactory.csv'), delimiter=',', names=True)
        coarse: np.ndarray = np.genfromtxt(root / 'native_1ms' / (label + '_fault_powerfactory.csv'), delimiter=',', names=True)
        local_path: Path = next((root / 'fault_31us').glob(label + '_*_veragrid.csv'))
        old_path: Path = next((root / 'fault_eighth').glob(label + '_*_veragrid.csv'))
        local: np.ndarray = np.genfromtxt(local_path, delimiter=',', names=True)
        old: np.ndarray = np.genfromtxt(old_path, delimiter=',', names=True)
        for column, field in enumerate(('P', 'Q', 'Vm')):
            native_field: str = ('p_mw', 'q_mvar', 'voltage_pu')[column]
            sign: float = -1.0 if motor and column < 2 else 1.0
            axes[motor, column].plot(native['time_s'], sign * native[native_field], color='black', linewidth=1.5, label='PF 125 µs')
            axes[motor, column].plot(coarse['time_s'], sign * coarse[native_field], color='tab:gray', marker='o', markersize=3, linewidth=.8, label='PF 1 ms')
            axes[motor, column].plot(old['time_s'], old['Native_asynchronous_machine_' + field], color='tab:orange', linewidth=1., label='VG 125 µs')
            axes[motor, column].plot(local['time_s'], local['Native_asynchronous_machine_' + field], color='tab:blue', linestyle='--', linewidth=1., label='VG 31.25 µs')
            axes[motor, column].set_xlim(.2, .212)
            axes[motor, column].grid(alpha=.25)
            axes[motor, column].set_ylabel(('P injection [MW]', 'Q injection [MVAr]', 'Voltage [pu]')[column])
            axes[motor, column].set_title(('Motor' if motor else 'Generator') + ', 4% initial slip')
            axes[motor, column].set_xlabel('Time [s]')
    axes[0, 0].legend(fontsize=8)
    figure.suptitle('Fixed-slip variable resistance: fault-clearing integration study')
    figure.tight_layout()
    figure.savefig(root / 'comparison.png', dpi=170)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
