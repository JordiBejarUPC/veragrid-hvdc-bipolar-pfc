"""Trace IEEE14 ESST3A rectifier and field differences in saved trajectories."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def main() -> None:
    """Save direct and reconstructed signals for ESST3A 2 in both runs.

    :return: None.
    """
    plt.switch_backend('Agg')
    root: Path = Path(__file__).resolve().parent
    workbook: Path = root.parent / 'GENROU_saturation/ieee14_full.xlsx'
    exciters: pd.DataFrame = pd.read_excel(workbook, sheet_name='ESST3A')
    record: pd.DataFrame = exciters.loc[exciters['idx'] == 'ESST3A_2']
    assert len(record) == 1 and str(record.iloc[0]['syn']) == 'GENROU_1'
    kc: float = float(record.iloc[0]['KC'])
    gain: float = float(record.iloc[0]['KM'])
    lag_time: float = float(record.iloc[0]['TM'])
    assert kc == 0.01 and gain == 8.0 and lag_time == 0.4
    for scenario in ('base', 'event'):
        destination: Path = root / scenario
        andes: pd.DataFrame = pd.read_csv(destination / 'ANDES/algebraic_trajectory.csv')
        grid: pd.DataFrame = pd.read_csv(destination / 'VeraGrid/algebraic_trajectory.csv')
        andes_state: pd.DataFrame = pd.read_csv(destination / 'ANDES/state_trajectory.csv')
        grid_state: pd.DataFrame = pd.read_csv(destination / 'VeraGrid/state_trajectory.csv')
        times: np.ndarray = andes['time_s'].to_numpy(dtype=float)
        assert np.allclose(times, grid['time_s'], rtol=0.0, atol=1e-12)
        assert np.allclose(times, andes_state['time_s'], rtol=0.0, atol=1e-12)
        assert np.allclose(times, grid_state['time_s'], rtol=0.0, atol=1e-12)
        andes_fex: np.ndarray = andes['FEX_y ESST3A 2'].to_numpy()
        grid_in: np.ndarray = grid['IN1'].to_numpy()
        assert np.min(np.abs(andes_fex)) > 0.01 and np.min(np.abs(grid_in)) > 0.001
        # Recover the source from two separately saved algebraic relationships.
        andes_ve: np.ndarray = andes['VB_x ESST3A 2'].to_numpy() / andes_fex
        grid_ve: np.ndarray = kc * grid['XadIfd1'].to_numpy() / grid_in
        andes_lag: np.ndarray = andes_state['LAW2_y ESST3A 2'].to_numpy()
        grid_lag: np.ndarray = grid_state['LAW2_y ESST3A 2'].to_numpy()
        error: np.ndarray = grid_lag - andes_lag
        input_error: np.ndarray = grid['vrs1'].to_numpy() - andes['vrs ESST3A 2'].to_numpy()
        step: np.ndarray = np.diff(times)
        residual: np.ndarray = ((lag_time + step) * error[1:] - lag_time * error[:-1]
                                - gain * step * input_error[1:])
        assert np.max(np.abs(residual)) < 1e-9
        assert np.allclose(andes['vf GENROU 1'], andes['vout ESST3A 2'], rtol=0.0, atol=1e-12)
        pd.DataFrame(dict(time_s=times, andes_ve_inferred=andes_ve, veragrid_ve_inferred=grid_ve,
                          andes_vb=andes['VB_x ESST3A 2'], veragrid_vb=grid['VB_y1'],
                          andes_field=andes['vf GENROU 1'], veragrid_field=grid['Vf1'],
                          andes_lag=andes_lag, veragrid_lag=grid_lag,
                          lag_error=error, regulator_input_error=input_error)).to_csv(
            destination / 'esst3a2_diagnostic_trajectory.csv', index=False,
        )
        peak: int = int(np.argmax(np.abs(error)))
        pd.DataFrame(list((
            ('andes_ve_range', float(np.ptp(andes_ve))),
            ('veragrid_ve_inferred_range', float(np.ptp(grid_ve))),
            ('max_ve_difference', float(np.max(np.abs(grid_ve - andes_ve)))),
            ('max_field_difference', float(np.max(np.abs(grid['Vf1'] - andes['vf GENROU 1'])))),
            ('max_lag_difference', float(np.max(np.abs(error)))),
            ('peak_lag_time_s', float(times[peak])),
            ('max_lag_backward_euler_residual', float(np.max(np.abs(residual)))),
        )), columns=['metric', 'value']).to_csv(destination / 'esst3a2_diagnostic_metrics.csv', index=False)
        figure, axes = plt.subplots(3, 1, figsize=(9, 9), sharex=True)
        axes[0].plot(times, andes_ve, label='ANDES inferred VE')
        axes[0].plot(times, grid_ve, linestyle='--', label='VeraGrid inferred VE')
        axes[0].set_ylabel('Rectifier source VE')
        axes[0].legend()
        axes[1].plot(times, grid['Vf1'] - andes['vf GENROU 1'])
        axes[1].set_ylabel('Field difference')
        axes[2].plot(times, error)
        axes[2].set(xlabel='Time (s)', ylabel='LAW2 difference')
        for axis in axes:
            axis.grid(True)
        figure.tight_layout()
        figure.savefig(destination / 'esst3a2_diagnostic.png', dpi=160)
        plt.close(figure)
        print(scenario, 'VE ranges:', np.ptp(andes_ve), np.ptp(grid_ve),
              'max lag residual:', np.max(np.abs(residual)))


if __name__ == '__main__':
    main()
else:
    pass
