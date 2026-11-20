"""Trace the saved WECC179 IEEEG1 17 valve and initialization difference."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def main() -> None:
    """Compare the saved initial torque and valve-rate trajectories.

    :return: None.
    """
    plt.switch_backend('Agg')
    destination: Path = Path(__file__).resolve().parent / 'event'
    workbook: Path = Path(__file__).resolve().parent / 'wecc_full.xlsx'
    governors: pd.DataFrame = pd.read_excel(workbook, sheet_name='IEEEG1')
    record: pd.DataFrame = governors.loc[governors['idx'] == 'IEEEG1_17']
    assert len(record) == 1 and str(record.iloc[0]['syn']) == 'GENROU_17'
    upper_rate: float = float(record.iloc[0]['UO'])
    lower_rate: float = float(record.iloc[0]['UC'])
    andes: pd.DataFrame = pd.read_csv(destination / 'ANDES/state_trajectory.csv')
    andes_alg: pd.DataFrame = pd.read_csv(destination / 'ANDES/algebraic_trajectory.csv')
    grid: pd.DataFrame = pd.read_csv(destination / 'VeraGrid/state_trajectory.csv')
    grid_alg: pd.DataFrame = pd.read_csv(destination / 'VeraGrid/algebraic_trajectory.csv')
    times: np.ndarray = andes['time_s'].to_numpy()
    assert np.array_equal(times, grid['time_s'].to_numpy())
    assert np.array_equal(times, andes_alg['time_s'].to_numpy())
    assert np.array_equal(times, grid_alg['time_s'].to_numpy())
    andes_valve: np.ndarray = andes['IAW_y IEEEG1 17'].to_numpy()
    grid_valve: np.ndarray = grid['IAW_y IEEEG1 17'].to_numpy()
    andes_rate: np.ndarray = andes_alg['vsl IEEEG1 17'].to_numpy()
    raw_andes_rate: np.ndarray = andes_alg['vs IEEEG1 17'].to_numpy()
    grid_rate: np.ndarray = grid_alg['vs17'].to_numpy()
    assert np.min(raw_andes_rate) > lower_rate and np.max(raw_andes_rate) < upper_rate
    assert np.allclose(andes_rate, raw_andes_rate, atol=1e-12, rtol=0.0)
    difference: np.ndarray = grid_valve - andes_valve
    initial_difference: float = float(difference[0])
    andes_initial_torque: float = float(andes_alg['te GENROU 17'].iloc[0])
    grid_initial_torque: float = float(grid_alg['Te17'].iloc[0])
    assert np.isclose(initial_difference, grid_initial_torque - andes_initial_torque, atol=1e-9, rtol=0.0)
    # Backward Euler should propagate the valve difference through the recorded rates.
    residual: np.ndarray = np.diff(difference) - np.diff(times) * (grid_rate[1:] - andes_rate[1:])
    assert np.max(np.abs(residual)) < 1e-9
    pd.DataFrame(dict(time_s=times, andes_valve=andes_valve, veragrid_valve=grid_valve,
                      valve_difference=difference, offset_removed=difference-initial_difference,
                      andes_valve_rate=andes_rate, veragrid_valve_rate=grid_rate)).to_csv(
        destination / 'ieeeg1_17_diagnostic_trajectory.csv', index=False,
    )
    metrics: list[tuple[str, float]] = list((
        ('andes_initial_torque', andes_initial_torque), ('veragrid_initial_torque', grid_initial_torque),
        ('initial_valve_difference', initial_difference),
        ('max_valve_difference', float(np.max(np.abs(difference)))),
        ('max_difference_change_from_initial', float(np.max(np.abs(difference - initial_difference)))),
        ('min_andes_unclipped_rate', float(np.min(raw_andes_rate))),
        ('max_andes_unclipped_rate', float(np.max(raw_andes_rate))),
        ('max_difference_equation_residual', float(np.max(np.abs(residual)))),
    ))
    pd.DataFrame(metrics, columns=['metric', 'value']).to_csv(
        destination / 'ieeeg1_17_diagnostic_metrics.csv', index=False,
    )
    figure, axes = plt.subplots(2, 1, figsize=(9, 7), sharex=True)
    axes[0].plot(times, difference, label='Valve difference')
    axes[0].axhline(initial_difference, linestyle='--', color='black', label='Initial difference')
    axes[0].set_ylabel('VeraGrid − ANDES valve')
    axes[0].legend()
    axes[1].plot(times, difference - initial_difference)
    axes[1].set(xlabel='Time (s)', ylabel='Change from initial error')
    for axis in axes:
        axis.grid(True)
    figure.tight_layout()
    figure.savefig(destination / 'ieeeg1_17_diagnostic.png', dpi=160)
    plt.close(figure)
    print('Initial difference:', initial_difference, 'max change:', np.max(np.abs(difference-initial_difference)))


if __name__ == '__main__':
    main()
else:
    pass
