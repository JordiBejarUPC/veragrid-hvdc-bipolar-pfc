"""Compare the converged ANDES retry with the saved coupled VeraGrid run."""
from pathlib import Path
import sys

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, '/home/santi/Git/eRoots/VeraGrid')

from benchmarks.dynamics_andes.RMS.rms_results_comparison import align_rotor_angle_reference
from benchmarks.dynamics_andes.RMS.rms_results_comparison import align_state_trajectories
from benchmarks.dynamics_andes.RMS.rms_results_comparison import calculate_error_metrics
from benchmarks.dynamics_andes.RMS.rms_results_comparison import calculate_per_state_frame


def main() -> None:
    """Align saved physical states and exclude the event-time side mismatch.

    :return: None.
    """
    plt.switch_backend('Agg')
    destination: Path = Path(__file__).resolve().parent / 'event'
    retry: pd.DataFrame = pd.read_csv(destination / 'andes_retry_states.csv')
    veragrid: pd.DataFrame = pd.read_csv(destination / 'VeraGrid' / 'state_trajectory.csv')
    # Match by nearest stored time and check the small final-time offset explicitly.
    times: np.ndarray = retry['time_s'].to_numpy()
    grid_times: np.ndarray = veragrid['time_s'].to_numpy()
    indices: np.ndarray = np.searchsorted(grid_times, times)
    indices = np.minimum(indices, len(grid_times) - 1)
    previous: np.ndarray = np.maximum(indices - 1, 0)
    indices = np.where(np.abs(grid_times[previous] - times) < np.abs(grid_times[indices] - times),
                       previous, indices)
    assert np.max(np.abs(grid_times[indices] - times)) < 1e-9
    keep: np.ndarray = ~np.isclose(times, 0.2, atol=1e-10, rtol=0.0)
    assert int(np.sum(~keep)) == 1
    # The retry preserves the pre-event sample while the VeraGrid export is post-event.
    retry = retry.loc[keep, ['time_s'] + [column for column in retry.columns if column != 'time_s']]
    grid_frame: pd.DataFrame = veragrid.iloc[indices[keep]].copy()
    grid_frame['time_s'] = retry['time_s'].to_numpy()
    aligned_time: np.ndarray
    andes_values: np.ndarray
    grid_values: np.ndarray
    labels: list[str]
    andes_unmatched: list[str]
    grid_unmatched: list[str]
    aligned_time, andes_values, grid_values, labels, andes_unmatched, grid_unmatched = align_state_trajectories(
        retry, grid_frame,
    )
    assert len(labels) == 507 and len(andes_unmatched) == 201 and not grid_unmatched
    grid_values, angle_offset = align_rotor_angle_reference(labels, andes_values, grid_values)
    metrics: pd.DataFrame = calculate_per_state_frame(labels, aligned_time, andes_values, grid_values)
    metrics.to_csv(destination / 'retry_cross_engine_metrics.csv', index=False)
    max_error: float
    mean_error: float
    rmse: float
    normalized_rmse: float
    max_error, mean_error, rmse, normalized_rmse = calculate_error_metrics(andes_values, grid_values)
    pd.DataFrame(list((
        ('samples', str(len(aligned_time))), ('paired_coupled_states', str(len(labels))),
        ('initial_state_only_unmatched_andes', str(len(andes_unmatched))),
        ('initial_state_only_unmatched_veragrid', str(len(grid_unmatched))),
        ('angle_offset_rad', repr(float(angle_offset))), ('max_abs_error', repr(max_error)),
        ('mean_abs_error', repr(mean_error)), ('rmse', repr(rmse)),
        ('event_instant', 'excluded: pre/post-step storage differs'),
    )), columns=['metric', 'value']).to_csv(destination / 'retry_cross_engine_summary.csv', index=False)
    worst: str = str(metrics.sort_values('max_abs_error', ascending=False).iloc[0]['state'])
    column: int = labels.index(worst)
    figure, axes = plt.subplots(2, 1, figsize=(9, 7), sharex=True)
    axes[0].plot(aligned_time, andes_values[:, column], label='ANDES converged retry')
    axes[0].plot(aligned_time, grid_values[:, column], linestyle='--', label='VeraGrid saved run')
    axes[0].set_ylabel(worst)
    axes[0].legend()
    axes[1].plot(aligned_time, grid_values[:, column] - andes_values[:, column])
    axes[1].set(xlabel='Time (s)', ylabel='VeraGrid − ANDES')
    for axis in axes:
        axis.grid(True)
    figure.tight_layout()
    figure.savefig(destination / 'retry_cross_engine_largest_error.png', dpi=160)
    plt.close(figure)
    print('samples', len(aligned_time), 'paired', len(labels), 'max error', max_error, 'rmse', rmse,
          'largest error state', worst)


if __name__ == '__main__':
    main()
else:
    pass
