"""Diagnose the largest WECC179 ESST3A state discrepancy from saved signals."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def main() -> None:
    """Compare rectifier supply, lag input and lag error on the saved grid.

    :return: None.
    """
    plt.switch_backend('Agg')
    destination: Path = Path(__file__).resolve().parent / 'event'
    workbook: Path = Path(__file__).resolve().parent / 'wecc_full.xlsx'
    exciters: pd.DataFrame = pd.read_excel(workbook, sheet_name='ESST3A')
    record: pd.DataFrame = exciters.loc[exciters['idx'] == 'ESST3A_26']
    assert len(record) == 1 and str(record.iloc[0]['syn']) == 'GENROU_1'
    gain: float = float(record.iloc[0]['KM'])
    lag_time: float = float(record.iloc[0]['TM'])
    assert gain == 8.0 and lag_time == 0.4 and float(record.iloc[0]['TA']) == 0.0
    andes_state: pd.DataFrame = pd.read_csv(destination / 'ANDES/state_trajectory.csv')
    andes_algebraic: pd.DataFrame = pd.read_csv(destination / 'ANDES/algebraic_trajectory.csv')
    grid_state: pd.DataFrame = pd.read_csv(destination / 'VeraGrid/state_trajectory.csv')
    grid_algebraic: pd.DataFrame = pd.read_csv(destination / 'VeraGrid/algebraic_trajectory.csv')
    times: np.ndarray = andes_state['time_s'].to_numpy()
    assert np.array_equal(times, andes_algebraic['time_s'].to_numpy())
    assert np.array_equal(times, grid_state['time_s'].to_numpy())
    assert np.array_equal(times, grid_algebraic['time_s'].to_numpy())
    andes_lag: np.ndarray = andes_state['LAW2_y ESST3A 26'].to_numpy()
    grid_lag: np.ndarray = grid_state['LAW2_y ESST3A 26'].to_numpy()
    assert np.min(np.abs(andes_lag)) > 0.01
    # ANDES exports field voltage and lag output; their ratio recovers the supply.
    andes_supply: np.ndarray = andes_algebraic['vout ESST3A 26'].to_numpy() / andes_lag
    grid_supply: np.ndarray = grid_algebraic['VB_y1'].to_numpy()
    andes_input: np.ndarray = andes_algebraic['vrs ESST3A 26'].to_numpy()
    grid_input: np.ndarray = grid_algebraic['vrs1'].to_numpy()
    error: np.ndarray = grid_lag - andes_lag
    input_error: np.ndarray = grid_input - andes_input
    step: np.ndarray = np.diff(times)
    # Both recorded outputs satisfy the unrestricted backward-Euler lag relation.
    residual: np.ndarray = ((lag_time + step) * error[1:] - lag_time * error[:-1]
                            - gain * step * input_error[1:])
    assert np.max(np.abs(residual)) < 1e-9
    frame: pd.DataFrame = pd.DataFrame(dict(
        time_s=times, andes_rectifier_supply=andes_supply, veragrid_rectifier_supply=grid_supply,
        andes_vrs=andes_input, veragrid_vrs=grid_input,
        andes_lag=andes_lag, veragrid_lag=grid_lag, lag_error=error,
    ))
    frame.to_csv(destination / 'esst3a26_diagnostic_trajectory.csv', index=False)
    peak: int = int(np.argmax(np.abs(error)))
    metrics: list[tuple[str, float]] = list((
        ('peak_lag_error', float(error[peak])), ('peak_lag_error_time_s', float(times[peak])),
        ('max_vrs_error', float(np.max(np.abs(input_error)))),
        ('andes_supply_range', float(np.ptp(andes_supply))),
        ('veragrid_supply_range', float(np.ptp(grid_supply))),
        ('max_lag_difference_equation_residual', float(np.max(np.abs(residual)))),
    ))
    pd.DataFrame(metrics, columns=['metric', 'value']).to_csv(
        destination / 'esst3a26_diagnostic_metrics.csv', index=False,
    )
    figure, axes = plt.subplots(3, 1, figsize=(9, 9), sharex=True)
    axes[0].plot(times, andes_supply, label='ANDES supply (field / lag)')
    axes[0].plot(times, grid_supply, label='VeraGrid VB_y', linestyle='--')
    axes[0].set_ylabel('Rectifier supply')
    axes[0].legend()
    axes[1].plot(times, input_error)
    axes[1].set_ylabel('VeraGrid − ANDES vrs')
    axes[2].plot(times, error)
    axes[2].set(xlabel='Time (s)', ylabel='VeraGrid − ANDES LAW2')
    for axis in axes:
        axis.grid(True)
    figure.tight_layout()
    figure.savefig(destination / 'esst3a26_diagnostic.png', dpi=160)
    plt.close(figure)
    print('Peak lag error:', error[peak], 'at', times[peak], 's; max lag residual:', np.max(np.abs(residual)))


if __name__ == '__main__':
    main()
else:
    pass
