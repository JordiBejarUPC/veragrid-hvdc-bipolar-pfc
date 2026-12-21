"""Compare Kundur relative rotor angles from archived engine trajectories."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def main() -> None:
    """Measure relative angles and their changes for both saved scenarios.

    :return: None.
    """
    plt.switch_backend('Agg')
    root: Path = Path(__file__).resolve().parent
    scenarios: tuple[str, str] = ('base', 'event')
    # Relative angles remove one shared reference while retaining machine offsets.
    for scenario in scenarios:
        directory: Path = root / scenario
        andes: pd.DataFrame = pd.read_csv(directory / 'ANDES/state_trajectory.csv')
        veragrid: pd.DataFrame = pd.read_csv(directory / 'VeraGrid/state_trajectory.csv')
        times: np.ndarray = andes['time_s'].to_numpy(dtype=float)
        assert np.allclose(times, veragrid['time_s'].to_numpy(dtype=float), atol=1e-12, rtol=0.0)
        results: list[dict[str, float | int]] = list()
        figure, axes = plt.subplots(2, 1, figsize=(8, 7), sharex=True)
        for machine in range(2, 5):
            andes_angle: np.ndarray = (andes[f'delta GENCLS {machine}'] - andes['delta GENCLS 1']).to_numpy(dtype=float)
            veragrid_angle: np.ndarray = (veragrid[f'delta{machine}'] - veragrid['delta1']).to_numpy(dtype=float)
            error: np.ndarray = veragrid_angle - andes_angle
            change_error: np.ndarray = error - error[0]
            results.append(dict(machine=machine, initial_error_rad=float(error[0]),
                                max_absolute_error_rad=float(np.max(np.abs(error))),
                                max_change_error_rad=float(np.max(np.abs(change_error)))))
            axes[0].plot(times, error, label=f'Machine {machine} − 1')
            axes[1].plot(times, change_error, label=f'Machine {machine} − 1')
        axes[0].set(ylabel='Relative-angle error (rad)', title=f'Kundur {scenario}: relative rotor-angle errors')
        axes[1].set(xlabel='Time (s)', ylabel='Change error (rad)')
        for axis in axes:
            axis.grid(True)
            axis.legend()
        figure.tight_layout()
        figure.savefig(directory / 'relative_angle_error.png', dpi=160)
        plt.close(figure)
        pd.DataFrame(results).to_csv(directory / 'relative_angle_metrics.csv', index=False)


if __name__ == '__main__':
    main()
else:
    pass
