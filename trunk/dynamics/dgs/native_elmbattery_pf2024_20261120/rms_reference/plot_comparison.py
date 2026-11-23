"""Compare native PowerFactory and VeraGrid ElmBattery voltage-step traces."""
import csv
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np


def main() -> None:
    """Plot directly comparable current and terminal voltage signals.

    :return: None.
    """
    folder: Path = Path(__file__).resolve().parent
    variants: tuple[tuple[str, str], ...] = (
        ('battery_rl', 'R + L'), ('battery_ideal', 'ideal'),
        ('battery_pure_inductance', 'L only'), ('battery_resistive', 'R only'),
    )
    figure: Any
    axes: Any
    figure, axes = plt.subplots(2, 4, figsize=(17, 7), sharex=True)
    for column, (name, label) in enumerate(variants):
        with (folder / (name + '_powerfactory.csv')).open(newline='') as stream:
            native_rows: list[dict[str, str]] = list(csv.DictReader(stream))
        with (folder / (name + '_veragrid.csv')).open(newline='') as stream:
            veragrid_rows: list[dict[str, str]] = list(csv.DictReader(stream))
        native_time: np.ndarray = np.array([float(row['time_s']) for row in native_rows])
        veragrid_time: np.ndarray = np.array([float(row['time_s']) for row in veragrid_rows])
        for index, (signal, ylabel) in enumerate((('battery_current_ka', 'Battery current (kA)'), ('dc_voltage_pu', 'DC voltage (p.u.)'))):
            native_values: np.ndarray = np.array([float(row[signal]) for row in native_rows])
            veragrid_values: np.ndarray = np.array([float(row[signal]) for row in veragrid_rows])
            axis: Any = axes[index, column]
            axis.plot(native_time, native_values, label='PowerFactory', linewidth=1.4)
            axis.plot(veragrid_time, veragrid_values, label='VeraGrid independent source', linewidth=1.3, alpha=0.85)
            axis.axvline(.1, color='black', linewidth=.7, linestyle='--')
            axis.axvline(.2, color='black', linewidth=.7, linestyle='--')
            axis.set_ylabel(ylabel)
            axis.grid(alpha=.25)
            if index == 0:
                axis.set_title(label)
            else:
                axis.set_xlabel('Time (s)')
            interpolated: np.ndarray = np.interp(veragrid_time, native_time, native_values)
            error: float = float(np.sqrt(np.mean((veragrid_values - interpolated) ** 2)))
            print(name, signal, 'RMSE', error)
    axes[0, 0].legend(frameon=False)
    figure.suptitle('ElmBattery uset step: PowerFactory RMS vs VeraGrid independent-source equipment')
    figure.tight_layout()
    figure.savefig(folder / 'powerfactory_vs_veragrid_uset_step.png', dpi=170)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
