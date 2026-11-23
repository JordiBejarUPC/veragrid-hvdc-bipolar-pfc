"""Compare the live-source WECC variant with the original and ANDES retry."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from benchmarks.dynamics_andes.RMS.rms_results_comparison import align_rotor_angle_reference
from benchmarks.dynamics_andes.RMS.rms_results_comparison import align_state_trajectories
from benchmarks.dynamics_andes.RMS.rms_results_comparison import calculate_per_state_frame


def main() -> None:
    """Save per-state errors and the affected exciter response.

    :return: None.
    """
    plt.switch_backend('Agg')
    root: Path = Path(__file__).resolve().parent
    output: Path = root / 'event_live_rectifier'
    andes: pd.DataFrame = pd.read_csv(root / 'event' / 'andes_retry_states.csv')
    baseline: pd.DataFrame = pd.read_csv(root / 'event' / 'VeraGrid' / 'state_trajectory.csv')
    modified: pd.DataFrame = pd.read_csv(output / 'VeraGrid' / 'state_trajectory.csv')
    times: np.ndarray = andes['time_s'].to_numpy()
    grid_times: np.ndarray = baseline['time_s'].to_numpy()
    assert np.array_equal(grid_times, modified['time_s'].to_numpy())
    indices: np.ndarray = np.minimum(np.searchsorted(grid_times, times), len(grid_times) - 1)
    previous: np.ndarray = np.maximum(indices - 1, 0)
    indices = np.where(np.abs(grid_times[previous] - times) < np.abs(grid_times[indices] - times),
                       previous, indices)
    assert np.max(np.abs(grid_times[indices] - times)) < 1e-9
    keep: np.ndarray = ~np.isclose(times, 0.2, atol=1e-10, rtol=0.0)
    andes = andes.loc[keep, ['time_s'] + [column for column in andes.columns if column != 'time_s']]
    baseline = baseline.iloc[indices[keep]].copy()
    modified = modified.iloc[indices[keep]].copy()
    baseline['time_s'] = andes['time_s'].to_numpy()
    modified['time_s'] = andes['time_s'].to_numpy()
    aligned_time, a_values, base_values, labels, missing_a, missing_v = align_state_trajectories(andes, baseline)
    aligned_time2, a_values2, modified_values, labels2, missing_a2, missing_v2 = align_state_trajectories(andes, modified)
    assert np.array_equal(aligned_time, aligned_time2) and np.array_equal(a_values, a_values2)
    assert labels == labels2 and missing_a == missing_a2 and missing_v == missing_v2
    assert len(labels) == 507 and len(missing_a) == 201 and len(missing_v) == 0
    base_values, base_offset = align_rotor_angle_reference(labels, a_values, base_values)
    modified_values, modified_offset = align_rotor_angle_reference(labels, a_values, modified_values)
    baseline_metrics: pd.DataFrame = calculate_per_state_frame(labels, aligned_time, a_values, base_values)
    modified_metrics: pd.DataFrame = calculate_per_state_frame(labels, aligned_time, a_values, modified_values)
    merged: pd.DataFrame = baseline_metrics[['state', 'max_abs_error', 'rmse']].merge(
        modified_metrics[['state', 'max_abs_error', 'rmse']], on='state', suffixes=('_baseline', '_live'),
        validate='one_to_one',
    )
    merged.to_csv(output / 'per_state_comparison.csv', index=False)
    name: str = 'LAW2_y ESST3A 26'
    column: int = labels.index(name)
    values: pd.DataFrame = pd.DataFrame(dict(
        time_s=aligned_time, andes=a_values[:, column], baseline=base_values[:, column],
        live_source=modified_values[:, column],
    ))
    values.to_csv(output / 'esst3a26_comparison.csv', index=False)
    figure, axes = plt.subplots(2, 1, figsize=(9, 7), sharex=True)
    axes[0].plot(aligned_time, a_values[:, column], label='ANDES converged retry')
    axes[0].plot(aligned_time, base_values[:, column], label='VeraGrid baseline', linestyle='--')
    axes[0].plot(aligned_time, modified_values[:, column], label='VeraGrid live source', linestyle=':')
    axes[0].set_ylabel(name)
    axes[0].legend()
    axes[1].plot(aligned_time, base_values[:, column] - a_values[:, column], label='Baseline error')
    axes[1].plot(aligned_time, modified_values[:, column] - a_values[:, column], label='Live-source error')
    axes[1].set(xlabel='Time (s)', ylabel='VeraGrid − ANDES')
    axes[1].legend()
    for axis in axes:
        axis.grid(True)
    figure.tight_layout()
    figure.savefig(output / 'esst3a26_comparison.png', dpi=160)
    plt.close(figure)
    print(merged.loc[merged['state'] == name].to_string(index=False))
    print('angle offsets', base_offset, modified_offset)


if __name__ == '__main__':
    main()
else:
    pass
