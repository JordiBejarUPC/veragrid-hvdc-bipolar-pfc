"""Compare saved IEEE14 GENROU algebraic trajectories between both engines."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def main() -> None:
    """Save per-variable electrical comparisons for the base and event runs.

    :return: None.
    """
    plt.switch_backend('Agg')
    root: Path = Path(__file__).resolve().parent
    mapping: dict[str, str] = dict([
        ('vd', 'Vd'), ('vq', 'Vq'), ('Id', 'Id'), ('Iq', 'Iq'), ('Pe', 'Pg'), ('Qe', 'Qg'),
        ('te', 'Te'), ('tm', 'Tm'), ('vf', 'Vf'), ('psid', 'psid'), ('psiq', 'psiq'),
        ('psi2d', 'psi2d'), ('psi2q', 'psi2q'), ('psi2', 'psi2'), ('Se', 'Se'),
        ('XadIfd', 'XadIfd'), ('XaqI1q', 'XaqI1q'),
    ])
    for scenario in ('base', 'event'):
        destination: Path = root / scenario
        andes: pd.DataFrame = pd.read_csv(destination / 'ANDES/algebraic_trajectory.csv')
        veragrid: pd.DataFrame = pd.read_csv(destination / 'VeraGrid/algebraic_trajectory.csv')
        times: np.ndarray = andes['time_s'].to_numpy(dtype=float)
        assert np.allclose(times, veragrid['time_s'], rtol=0.0, atol=1e-12)
        rows: list[dict[str, str | int | float]] = list()
        for andes_name, grid_name in mapping.items():
            for machine in range(1, 6):
                andes_column: str = f'{andes_name} GENROU {machine}'
                grid_column: str = f'{grid_name}{machine}'
                difference: np.ndarray = veragrid[grid_column].to_numpy(dtype=float) - andes[andes_column].to_numpy(dtype=float)
                rows.append(dict(machine=machine, andes_variable=andes_column, veragrid_column=grid_column,
                                 initial_abs_error=abs(float(difference[0])),
                                 max_abs_error=float(np.max(np.abs(difference))),
                                 rmse=float(np.sqrt(np.mean(difference * difference)))))
        frame: pd.DataFrame = pd.DataFrame(rows)
        assert len(frame) == 85
        assert np.isfinite(frame['max_abs_error']).all()
        frame.to_csv(destination / 'genrou_algebraic_metrics.csv', index=False)
        worst: pd.DataFrame = frame.nlargest(4, 'max_abs_error')
        figure, axes = plt.subplots(4, 1, figsize=(9, 10), sharex=True)
        for index in range(len(worst)):
            row: pd.Series = worst.iloc[index]
            andes_column = str(row['andes_variable'])
            grid_column = str(row['veragrid_column'])
            axes[index].plot(times, andes[andes_column], label='ANDES')
            axes[index].plot(times, veragrid[grid_column], linestyle='--', label='VeraGrid')
            axes[index].set_ylabel(andes_column)
            axes[index].grid(True)
        axes[0].legend()
        axes[-1].set_xlabel('Time (s)')
        figure.suptitle(f'IEEE14 {scenario}: largest GENROU algebraic differences')
        figure.tight_layout()
        figure.savefig(destination / 'genrou_algebraic_comparison.png', dpi=160)
        plt.close(figure)
        print(scenario, 'compared', len(frame), 'max error', frame['max_abs_error'].max(),
              'max initial error', frame['initial_abs_error'].max())


if __name__ == '__main__':
    main()
else:
    pass
