"""Plot native and VeraGrid independent-source DC response."""

import csv
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np


def main() -> None:
    """Plot the voltage-step benchmark without altering source CSV files.

    :return: None.
    """
    folder: Path = Path(__file__).resolve().parent
    with (folder / 'base_independent_powerfactory.csv').open(newline='') as stream:
        native: list[dict[str, str]] = list(csv.DictReader(stream))
    with (folder / 'base_independent_veragrid_equipment.csv').open(newline='') as stream:
        veragrid: list[dict[str, str]] = list(csv.DictReader(stream))
    native_time: np.ndarray = np.array([float(row['time_s']) for row in native])
    veragrid_time: np.ndarray = np.array([float(row['time_s']) for row in veragrid])
    native_voltage: np.ndarray = np.array([float(row['dc_voltage_pu']) for row in native])
    veragrid_voltage: np.ndarray = np.array([float(row['dc_voltage_pu']) for row in veragrid])
    native_current: np.ndarray = np.array([float(row['battery_current_ka']) for row in native])
    veragrid_current: np.ndarray = np.array([float(row['battery_current_ka']) for row in veragrid])
    figure: plt.Figure
    axes: np.ndarray
    figure, axes = plt.subplots(2, 1, sharex=True, figsize=(9, 6))
    axes[0].plot(native_time, native_voltage, label='PowerFactory RMS', linewidth=1.0)
    axes[0].plot(veragrid_time, veragrid_voltage, label='VeraGrid equipment', linewidth=1.4)
    axes[0].set_ylabel('DC bus voltage (p.u.)')
    axes[0].legend(loc='best')
    axes[1].plot(native_time, native_current, label='PowerFactory RMS', linewidth=1.0)
    axes[1].plot(veragrid_time, veragrid_current, label='VeraGrid equipment', linewidth=1.4)
    axes[1].set_ylabel('Battery current (kA)')
    axes[1].set_xlabel('Time (s)')
    for axis in axes:
        axis.axvline(.1, color='0.45', linewidth=.8, linestyle=':')
        axis.grid(alpha=.25)
    figure.suptitle('ElmVscmono independent AC/DC source: battery voltage step')
    figure.tight_layout()
    figure.savefig(folder / 'independent_source_comparison.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
