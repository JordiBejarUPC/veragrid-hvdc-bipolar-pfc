"""Compare the controlled IEEE14 live-source rerun with the saved baseline."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from benchmarks.dynamics_andes.RMS.rms_results_comparison import align_rotor_angle_reference
from benchmarks.dynamics_andes.RMS.rms_results_comparison import align_state_trajectories
from benchmarks.dynamics_andes.RMS.rms_results_comparison import calculate_per_state_frame


def main() -> None:
    """Compare directly matched states and the affected field-voltage signal.

    :return: None.
    """
    plt.switch_backend('Agg')
    root: Path = Path(__file__).resolve().parent
    output: Path = root / 'event_esst3a_limit'
    andes: pd.DataFrame = pd.read_csv(root / 'event_esst3a_limit/ANDES/state_trajectory.csv')
    baseline: pd.DataFrame = pd.read_csv(root / 'event_all_live_rectifiers/VeraGrid/state_trajectory.csv')
    live: pd.DataFrame = pd.read_csv(output / 'VeraGrid/state_trajectory.csv')
    times, andes_values, baseline_values, labels, missing_andes, missing_grid = align_state_trajectories(andes, baseline)
    live_times, live_andes_values, live_values, live_labels, live_missing_andes, live_missing_grid = align_state_trajectories(andes, live)
    assert np.array_equal(times, live_times) and np.array_equal(andes_values, live_andes_values)
    assert labels == live_labels and missing_andes == live_missing_andes and missing_grid == live_missing_grid
    assert len(labels) == 56 and len(missing_andes) == 10 and len(missing_grid) == 0
    baseline_values, baseline_offset = align_rotor_angle_reference(labels, andes_values, baseline_values)
    live_values, live_offset = align_rotor_angle_reference(labels, andes_values, live_values)
    baseline_metrics: pd.DataFrame = calculate_per_state_frame(labels, times, andes_values, baseline_values)
    live_metrics: pd.DataFrame = calculate_per_state_frame(labels, times, andes_values, live_values)
    merged: pd.DataFrame = baseline_metrics[['state', 'max_abs_error', 'rmse']].merge(
        live_metrics[['state', 'max_abs_error', 'rmse']], on='state', suffixes=('_baseline', '_live'),
        validate='one_to_one',
    )
    merged.to_csv(output / 'per_state_comparison.csv', index=False)
    state_name: str = 'LAW2_y ESST3A 2'
    column: int = labels.index(state_name)
    andes_algebraic: pd.DataFrame = pd.read_csv(root / 'event_esst3a_limit/ANDES/algebraic_trajectory.csv')
    baseline_algebraic: pd.DataFrame = pd.read_csv(root / 'event_all_live_rectifiers/VeraGrid/algebraic_trajectory.csv')
    live_algebraic: pd.DataFrame = pd.read_csv(output / 'VeraGrid/algebraic_trajectory.csv')
    assert np.allclose(times, andes_algebraic['time_s'], rtol=0.0, atol=1e-12)
    assert np.allclose(times, baseline_algebraic['time_s'], rtol=0.0, atol=1e-12)
    assert np.allclose(times, live_algebraic['time_s'], rtol=0.0, atol=1e-12)
    andes_field: np.ndarray = andes_algebraic['vf GENROU 1'].to_numpy(dtype=float)
    baseline_field: np.ndarray = baseline_algebraic['Vf1'].to_numpy(dtype=float)
    live_field: np.ndarray = live_algebraic['Vf1'].to_numpy(dtype=float)
    pd.DataFrame(dict(time_s=times, andes_lag=andes_values[:, column], baseline_lag=baseline_values[:, column],
                      live_lag=live_values[:, column], andes_field=andes_field, baseline_field=baseline_field,
                      live_field=live_field)).to_csv(output / 'esst3a2_comparison.csv', index=False)
    metrics: pd.DataFrame = merged.loc[merged['state'] == state_name]
    assert len(metrics) == 1
    base_field_error: float = float(np.max(np.abs(baseline_field - andes_field)))
    live_field_error: float = float(np.max(np.abs(live_field - andes_field)))
    pd.DataFrame(list((
        ('baseline_angle_offset', float(baseline_offset)), ('live_angle_offset', float(live_offset)),
        ('baseline_field_max_error', base_field_error), ('live_field_max_error', live_field_error),
        ('baseline_lag_max_error', float(metrics['max_abs_error_baseline'].iloc[0])),
        ('live_lag_max_error', float(metrics['max_abs_error_live'].iloc[0])),
    )), columns=['metric', 'value']).to_csv(output / 'esst3a2_summary.csv', index=False)
    exciter_rows: list[dict[str, str | int | float]] = list()
    for ordinal, machine in ((2, 1), (3, 3), (4, 4), (5, 5)):
        label: str = f'LAW2_y ESST3A {ordinal}'
        selected: pd.DataFrame = merged.loc[merged['state'] == label]
        assert len(selected) == 1
        reference_field: np.ndarray = andes_algebraic[f'vf GENROU {machine}'].to_numpy(dtype=float)
        base_field: np.ndarray = baseline_algebraic[f'Vf{machine}'].to_numpy(dtype=float)
        changed_field: np.ndarray = live_algebraic[f'Vf{machine}'].to_numpy(dtype=float)
        exciter_rows.append(dict(exciter=ordinal, machine=machine,
                                 baseline_lag_max=float(selected['max_abs_error_baseline'].iloc[0]),
                                 live_lag_max=float(selected['max_abs_error_live'].iloc[0]),
                                 baseline_field_max=float(np.max(np.abs(base_field - reference_field))),
                                 live_field_max=float(np.max(np.abs(changed_field - reference_field)))))
    exciters: pd.DataFrame = pd.DataFrame(exciter_rows)
    exciters.to_csv(output / 'all_exciters_summary.csv', index=False)
    print(exciters.to_string(index=False))
    figure, axes = plt.subplots(2, 1, figsize=(9, 7), sharex=True)
    axes[0].plot(times, baseline_values[:, column] - andes_values[:, column], label='Baseline')
    axes[0].plot(times, live_values[:, column] - andes_values[:, column], label='Live source')
    axes[0].set_ylabel('LAW2 error')
    axes[0].legend()
    axes[1].plot(times, baseline_field - andes_field, label='Baseline')
    axes[1].plot(times, live_field - andes_field, label='Live source')
    axes[1].set(xlabel='Time (s)', ylabel='Field-voltage error')
    axes[1].legend()
    for axis in axes:
        axis.grid(True)
    figure.tight_layout()
    figure.savefig(output / 'esst3a2_comparison.png', dpi=160)
    plt.close(figure)
    print(metrics.to_string(index=False))
    print('field maximum error:', base_field_error, '->', live_field_error)


if __name__ == '__main__':
    main()
else:
    pass
