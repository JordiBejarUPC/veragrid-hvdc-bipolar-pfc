"""Plot native and imported option combinations from retained reference traces."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np


def main() -> None:
    """Overlay the four rotor circuits and three saturation selections.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    for motor in (0, 1):
        figure, axes = plt.subplots(4, 3, figsize=(13, 12), sharex=True)
        for row, selectors in enumerate(((0, 0), (0, 1), (1, 0), (1, 1))):
            cage: int = selectors[0]
            displacement: int = selectors[1]
            for saturation, color in enumerate(('tab:blue', 'tab:orange', 'tab:green')):
                label: str = 'asm_m' + str(motor) + '_c' + str(cage) + '_d' + str(displacement) + '_s' + str(saturation)
                native: np.ndarray = np.genfromtxt(root / 'native' / (label + '_fault_powerfactory.csv'), delimiter=',', names=True)
                path: Path = next((root / 'fault_eighth').glob(label + '_*_veragrid.csv'))
                local: np.ndarray = np.genfromtxt(path, delimiter=',', names=True)
                for column, field in enumerate(('P', 'Q', 'Vm')):
                    sign: float = -1.0 if motor == 1 and column < 2 else 1.0
                    native_field: str = ('p_mw', 'q_mvar', 'voltage_pu')[column]
                    axes[row, column].plot(native['time_s'], sign * native[native_field], color=color, linewidth=1.3, label=('PF saturation ' + str(saturation)))
                    axes[row, column].plot(local['time_s'], local['Native_asynchronous_machine_' + field], color=color, linestyle='--', linewidth=.9, label=('VG saturation ' + str(saturation)))
                    axes[row, column].grid(alpha=.25)
                    axes[row, column].set_ylabel(('P injection [MW]', 'Q injection [MVAr]', 'Voltage [pu]')[column])
                    axes[row, column].set_title('Double cage=' + str(cage) + ', displacement=' + str(displacement))
            for column in range(3):
                axes[3, column].set_xlabel('Time [s]')
        axes[0, 0].legend(fontsize=7, ncol=2)
        figure.suptitle(('Motor' if motor == 1 else 'Generator') + ': PowerFactory vs VeraGrid, 0.125 ms backward Euler')
        figure.tight_layout()
        figure.savefig(root / ('motor.png' if motor == 1 else 'generator.png'), dpi=150)
        plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
