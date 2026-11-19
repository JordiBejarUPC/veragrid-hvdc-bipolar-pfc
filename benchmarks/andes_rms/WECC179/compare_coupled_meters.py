"""Compare coupled WECC179 frequency-meter states against saved ANDES runs."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import VeraGridEngine.api as gce


def main() -> None:
    """Compare meter trajectories, including the converged ANDES retry.

    :return: None.
    """
    plt.switch_backend('Agg')
    root: Path = Path(__file__).resolve().parent
    destination: Path = root / 'event_coupled_meters'
    grid: gce.MultiCircuit = gce.open_file(str(root / 'wecc179_coupled_meters.veragrid'))
    meters: pd.DataFrame = pd.read_excel(root / 'wecc_full.xlsx', sheet_name='BusFreq').sort_values('bus')
    andes: pd.DataFrame = pd.read_csv(root / 'event/ANDES/state_trajectory.csv')
    retry: pd.DataFrame = pd.read_csv(root / 'event/andes_retry_states.csv')
    replay: pd.DataFrame = pd.read_csv(root / 'event/frequency_meter_replay_trajectory.csv')
    baseline: pd.DataFrame = pd.read_csv(root / 'event/VeraGrid/state_trajectory.csv')
    veragrid: pd.DataFrame = pd.read_csv(destination / 'VeraGrid/state_trajectory.csv')
    times: np.ndarray = veragrid['time_s'].to_numpy(dtype=float)
    assert np.allclose(times, andes['time_s'], atol=1e-12, rtol=0.0)
    assert np.allclose(times, replay['time_s'], atol=1e-12, rtol=0.0)
    assert baseline.shape[1] == 508 and veragrid.shape[1] == 566
    assert np.allclose(baseline.iloc[:, 1:].to_numpy(dtype=float), veragrid.iloc[:, 59:].to_numpy(dtype=float),
                       atol=1e-9, rtol=0.0)
    retry_times: np.ndarray = retry['time_s'].to_numpy(dtype=float)
    retry_indices: np.ndarray = np.searchsorted(times, retry_times)
    retry_indices = np.minimum(retry_indices, len(times) - 1)
    previous: np.ndarray = np.maximum(retry_indices - 1, 0)
    retry_indices = np.where(np.abs(times[previous] - retry_times) < np.abs(times[retry_indices] - retry_times),
                             previous, retry_indices)
    assert np.max(np.abs(times[retry_indices] - retry_times)) < 1e-9
    keep: np.ndarray = ~np.isclose(retry_times, 0.2, atol=1e-10, rtol=0.0)
    assert int(np.sum(~keep)) == 1
    rows: list[dict[str, str | int | float]] = list()
    figure, axes = plt.subplots(2, 1, figsize=(8, 7), sharex=True)
    for position, (_, row) in enumerate(meters.iterrows(), start=1):
        bus: int = int(row['bus'])
        target = next(item for item in grid.buses if item.code == str(bus))
        assert any(child.name == f'BusFreq_{bus}' for child in target.rms_model.children)
        ordinal: int = int(str(row['idx']).split('_')[-1])
        for state_index, state in enumerate(('L_y', 'WO_x')):
            label: str = f'{state} BusFreq {ordinal}'
            column: str = f'{state}{position}'
            samples: np.ndarray = veragrid[column].to_numpy(dtype=float)
            difference: np.ndarray = samples - andes[label].to_numpy(dtype=float)
            retry_difference: np.ndarray = samples[retry_indices[keep]] - retry[label].to_numpy(dtype=float)[keep]
            replay_difference: np.ndarray = samples - replay[label].to_numpy(dtype=float)
            rows.append(dict(andes_variable=label, bus=bus, veragrid_state=column,
                             original_max_error=float(np.max(np.abs(difference))),
                             retry_max_error=float(np.max(np.abs(retry_difference))),
                             retry_rmse=float(np.sqrt(np.mean(retry_difference ** 2))),
                             max_difference_from_replay=float(np.max(np.abs(replay_difference)))))
            axes[state_index].plot(times, difference, linewidth=0.6)
    assert len(rows) == 58
    for index, state in enumerate(('L_y', 'WO_x')):
        axes[index].set(ylabel=f'{state} error', title=f'WECC179 coupled meter: {state}')
        axes[index].grid(True)
    axes[1].set_xlabel('Time (s)')
    figure.tight_layout()
    figure.savefig(destination / 'coupled_meter_errors.png', dpi=160)
    plt.close(figure)
    pd.DataFrame(rows).to_csv(destination / 'coupled_meter_metrics.csv', index=False)


if __name__ == '__main__':
    main()
else:
    pass
