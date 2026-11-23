"""Plot native PowerFactory and imported ElmTr3 RMS trajectories."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np


def main() -> None:
    """Write terminal waveform overlays and fault residuals.

    :return: None.
    """
    directory: Path = Path(__file__).resolve().parent
    reference: Path = Path(__file__).resolve().parents[3] / 'src/tests/data/grids/DGS/native_elmtr3_pf2024_20261120'
    scenario: str
    for scenario in ('baseline', 'fault'):
        native: np.ndarray = np.genfromtxt(reference / ('elmtr3_' + scenario + '_powerfactory.csv'),
                                          delimiter=',', names=True)
        local: np.ndarray = np.genfromtxt(directory / ('tr3_' + scenario + '_veragrid.csv'),
                                         delimiter=',', names=True)
        figure: plt.Figure
        axes: np.ndarray
        figure, axes = plt.subplots(3, 3, figsize=(14, 9), sharex=True, layout='constrained')
        row: int
        side: str
        for row, (prefix, suffix, label) in enumerate((('v_', '_pu', 'Voltage (pu)'),
                                                       ('p_', '_mw', 'Active power (MW)'),
                                                       ('q_', '_mvar', 'Reactive power (MVAr)'))):
            for column, side in enumerate(('hv', 'mv', 'lv')):
                field: str = prefix + side + suffix
                axes[row, column].plot(native['time_s'], native[field], label='PowerFactory', linewidth=2)
                axes[row, column].plot(local['time_s'], local[field], label='VeraGrid', linestyle='--')
                axes[row, column].set_ylabel(label)
                if row == 0:
                    axes[row, column].set_title(side.upper() + ' terminal')
                else:
                    pass
                if scenario == 'fault':
                    axes[row, column].axvline(.1, color='gray', alpha=.4, linewidth=.8)
                    axes[row, column].axvline(.3, color='gray', alpha=.4, linewidth=.8)
                else:
                    pass
        axes[0, 0].legend()
        for column in range(3):
            axes[2, column].set_xlabel('Time (s)')
        figure.suptitle('ElmTr3: ' + scenario + ' RMS')
        figure.savefig(directory / ('elmtr3_' + scenario + '_overlay.png'), dpi=160)
        plt.close(figure)
        if scenario == 'fault':
            residual_figure: plt.Figure
            residual_axes: np.ndarray
            residual_figure, residual_axes = plt.subplots(3, 3, figsize=(14, 9), sharex=True,
                                                         layout='constrained')
            for row, (prefix, suffix, label) in enumerate((('v_', '_pu', 'Voltage (pu)'),
                                                           ('p_', '_mw', 'Active power (MW)'),
                                                           ('q_', '_mvar', 'Reactive power (MVAr)'))):
                for column, side in enumerate(('hv', 'mv', 'lv')):
                    field = prefix + side + suffix
                    aligned: np.ndarray = np.interp(local['time_s'], native['time_s'], native[field])
                    residual_axes[row, column].plot(local['time_s'], local[field] - aligned)
                    residual_axes[row, column].set_ylabel('VG − PF ' + label)
                    if row == 0:
                        residual_axes[row, column].set_title(side.upper() + ' terminal')
                    else:
                        pass
            for column in range(3):
                residual_axes[2, column].set_xlabel('Time (s)')
            residual_figure.suptitle('ElmTr3: MV fault residuals')
            residual_figure.savefig(directory / 'elmtr3_fault_residual.png', dpi=160)
            plt.close(residual_figure)
        else:
            pass


if __name__ == '__main__':
    main()
else:
    pass
