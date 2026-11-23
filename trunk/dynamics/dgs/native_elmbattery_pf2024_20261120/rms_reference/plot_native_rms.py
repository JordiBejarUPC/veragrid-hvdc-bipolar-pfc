"""Plot native PowerFactory ElmBattery voltage-step reference traces."""
import csv
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt


def main() -> None:
    """Plot current, DC voltage, and battery power for four R/L variants.

    :return: None.
    """
    folder: Path = Path(__file__).resolve().parent
    variants: tuple[tuple[str, str], ...] = (
        ('battery_rl', 'R + L'),
        ('battery_ideal', 'ideal'),
        ('battery_pure_inductance', 'L only'),
        ('battery_resistive', 'R only'),
    )
    figure: Any
    axes: Any
    figure, axes = plt.subplots(3, 1, figsize=(10, 8), sharex=True)
    columns: tuple[tuple[str, str], ...] = (
        ('battery_current_ka', 'Battery current (kA)'),
        ('dc_voltage_pu', 'DC voltage (p.u.)'),
        ('battery_power_mw', 'Battery power (MW)'),
    )
    # Read the native result columns without altering their time grid or signs.
    for filename, label in variants:
        with (folder / (filename + '_powerfactory.csv')).open(newline='') as stream:
            rows: list[dict[str, str]] = list(csv.DictReader(stream))
        time: list[float] = [float(row['time_s']) for row in rows]
        for index, (column, axis_label) in enumerate(columns):
            values: list[float] = [float(row[column]) for row in rows]
            axes[index].plot(time, values, label=label, linewidth=1.4)
            axes[index].set_ylabel(axis_label)
            axes[index].grid(alpha=0.25)
    # Mark both native parameter events on every signal panel.
    for axis in axes:
        axis.axvline(0.1, color='black', linewidth=0.8, linestyle='--')
        axis.axvline(0.2, color='black', linewidth=0.8, linestyle='--')
    axes[0].legend(ncol=4, frameon=False, loc='upper right')
    axes[-1].set_xlabel('Time (s)')
    figure.suptitle('PowerFactory 2024 ElmBattery: uset 1.00 → 1.02 → 1.00 p.u.')
    figure.tight_layout()
    figure.savefig(folder / 'native_battery_uset_step.png', dpi=170)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
