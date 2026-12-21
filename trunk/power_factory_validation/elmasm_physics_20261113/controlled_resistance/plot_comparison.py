"""Overlay actual native resistance-controller and speed-feedback trajectories."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np


def main() -> None:
    """Compare both orientations across all native rotor circuits.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    figure, axes = plt.subplots(4, 3, figsize=(13, 12), sharex=True)
    for row, selectors in enumerate(((0, 0), (0, 1), (1, 0), (1, 1))):
        for motor, color in enumerate(('tab:blue', 'tab:orange')):
            label: str = 'rradd_m' + str(motor) + '_c' + str(selectors[0]) + '_d' + str(selectors[1])
            native: np.ndarray = np.genfromtxt(root / 'native' / (label + '_step_powerfactory.csv'), delimiter=',', names=True)
            local: np.ndarray = np.genfromtxt(root / 'step_31us' / (label + '_veragrid.csv'), delimiter=',', names=True)
            sign: float = -1.0 if motor else 1.0
            for column, field in enumerate(('p_mw', 'speed', 'rradd')):
                native_values: np.ndarray = native[field].copy()
                local_values: np.ndarray = local[field].copy()
                if column == 0:
                    native_values = sign * (native_values - native_values[0])
                    local_values = local_values - local_values[0]
                else:
                    pass
                orientation: str = 'motor' if motor else 'generator'
                axes[row, column].plot(native['time_s'], native_values, color=color, linewidth=1.3, label='PF ' + orientation)
                axes[row, column].plot(local['time_s'], local_values, color=color, linestyle='--', linewidth=.9, label='VG ' + orientation)
                axes[row, column].set_ylabel(('Change in P injection [MW]', 'Speed [pu]', 'Extra rotor resistance [pu]')[column])
                axes[row, column].set_title('Double cage=' + str(selectors[0]) + ', displacement=' + str(selectors[1]))
                axes[row, column].grid(alpha=.25)
    axes[0, 0].legend(fontsize=8)
    for column in range(3):
        axes[3, column].set_xlabel('Time [s]')
    figure.suptitle('ElmComp rotor-resistance command: PowerFactory vs VeraGrid')
    figure.tight_layout()
    figure.savefig(root / 'comparison.png', dpi=150)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
