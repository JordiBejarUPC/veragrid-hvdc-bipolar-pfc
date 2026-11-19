"""Linearly sample the converged ANDES limit run on the VeraGrid time grid."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def main() -> None:
    """Preserve raw samples and create explicitly interpolated comparison tables.

    :return: None.
    """
    plt.switch_backend('Agg')
    root: Path = Path(__file__).resolve().parent / 'event_esst3a_limit'
    grid: pd.DataFrame = pd.read_csv(root / 'VeraGrid/state_trajectory.csv')
    target: np.ndarray = grid['time_s'].to_numpy(dtype=float)
    for kind in ('state', 'algebraic'):
        raw: pd.DataFrame = pd.read_csv(root / f'ANDES/{kind}_trajectory_raw.csv')
        times: np.ndarray = raw['time_s'].to_numpy(dtype=float)
        assert np.all(np.diff(times) > 0.0)
        assert abs(times[0] - target[0]) < 1e-12 and abs(times[-1] - target[-1]) < 1e-12
        assert np.min(np.abs(times - 0.2)) < 1e-10
        columns: dict[str, np.ndarray] = dict(time_s=target)
        for name in raw.columns:
            if name != 'time_s':
                columns[name] = np.interp(target, times, raw[name].to_numpy(dtype=float))
            else:
                pass
        pd.DataFrame(columns).to_csv(root / f'ANDES/{kind}_trajectory.csv', index=False)
    raw_state: pd.DataFrame = pd.read_csv(root / 'ANDES/state_trajectory_raw.csv')
    raw_time: np.ndarray = raw_state['time_s'].to_numpy(dtype=float)
    raw_lag: np.ndarray = raw_state['LAW2_y ESST3A 2'].to_numpy(dtype=float)
    grid_lag: np.ndarray = grid['LAW2_y ESST3A 2'].to_numpy(dtype=float)
    assert np.max(raw_lag) <= 0.43595 + 1e-12
    assert np.max(grid_lag) > 0.43595 + 0.0002
    pd.DataFrame(list((
        ('andes_raw_samples', float(len(raw_time))), ('veragrid_samples', float(len(target))),
        ('andes_min_step', float(np.min(np.diff(raw_time)))), ('andes_max_step', float(np.max(np.diff(raw_time)))),
        ('andes_law2_max', float(np.max(raw_lag))), ('veragrid_law2_max', float(np.max(grid_lag))),
        ('configured_upper', 0.43595),
    )), columns=['metric', 'value']).to_csv(root / 'limit_summary.csv', index=False)
    figure, axes = plt.subplots(figsize=(9, 4.5))
    axes.plot(raw_time, raw_lag, label='ANDES raw samples')
    axes.plot(target, grid_lag, linestyle='--', label='VeraGrid fixed-grid samples')
    axes.axhline(0.43595, color='black', linestyle=':', label='Configured upper limit')
    axes.set(xlabel='Time (s)', ylabel='LAW2 state (pu)', title='IEEE14 ESST3A LAW2 upper limit')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(root / 'limit_trajectory.png', dpi=160)
    plt.close(figure)
    print('ANDES raw samples:', len(raw_time), 'VeraGrid samples:', len(target),
          'maxima:', np.max(raw_lag), np.max(grid_lag))


if __name__ == '__main__':
    main()
else:
    pass
