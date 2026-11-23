"""Plot the VeraGrid battery current before and after the voltage events."""
import csv
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt


def main() -> None:
    """Show the full response and the zero-current initialization interval.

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
    figure, axes = plt.subplots(2, 1, figsize=(10, 7), sharex=False)
    for filename, label in variants:
        with (folder / (filename + '_veragrid.csv')).open(newline='') as stream:
            rows: list[dict[str, str]] = list(csv.DictReader(stream))
        time: list[float] = [float(row['time_s']) for row in rows]
        current: list[float] = [float(row['battery_current_ka']) for row in rows]
        axes[0].plot(time, current, label=label, linewidth=1.2)
        axes[1].plot(time, current, label=label, linewidth=1.2)
    for axis in axes:
        axis.axhline(0.0, color='black', linewidth=0.6)
        axis.set_ylabel('Battery current (kA)')
        axis.grid(alpha=0.25)
    axes[0].axvline(.1, color='black', linewidth=.7, linestyle='--')
    axes[0].axvline(.2, color='black', linewidth=.7, linestyle='--')
    axes[0].set_xlim(0.0, .4)
    axes[0].set_title('Full voltage-step run')
    axes[0].legend(ncol=4, frameon=False)
    axes[1].set_xlim(0.0, .099)
    axes[1].set_ylim(-1e-9, 1e-9)
    axes[1].set_title('Before the first event: current remains zero')
    axes[1].set_xlabel('Time (s)')
    figure.tight_layout()
    figure.savefig(folder / 'veragrid_battery_current_initialization.png', dpi=170)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
