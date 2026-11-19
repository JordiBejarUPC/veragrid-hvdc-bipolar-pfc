"""Recompute saved-algebraic and offline replay coverage metrics."""
from pathlib import Path

import numpy as np
import pandas as pd
import VeraGridEngine.api as gce


def main() -> None:
    """Compare archived mapped samples against their recorded error metrics.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    ledgers: list[Path] = sorted(root.glob('*/*/comparison_coverage.csv'))
    assert len(ledgers) == 11
    summaries: list[dict[str, str | int | float]] = list()
    for path in ledgers:
        ledger: pd.DataFrame = pd.read_csv(path)
        if path.parent.parent.name == 'IEEE39':
            grid: gce.MultiCircuit = gce.open_file(str(path.parent.parent / 'ieee39.veragrid'))
        else:
            grid = gce.MultiCircuit()
        andes_path: Path = path.parent / 'ANDES/state_trajectory.csv'
        if andes_path.is_file():
            pass
        else:
            assert path.parent.name in ('event_live_rectifier', 'event_all_live_rectifiers')
            andes_path = root / 'IEEE14/event/ANDES/state_trajectory.csv'
        andes: pd.DataFrame = pd.read_csv(andes_path)
        algebraic: pd.DataFrame = pd.read_csv(path.parent / 'VeraGrid/algebraic_trajectory.csv')
        assert np.allclose(andes['time_s'], algebraic['time_s'], atol=1e-12, rtol=0.0)
        replay_path: Path = path.parent / 'frequency_meter_replay_trajectory.csv'
        if replay_path.is_file():
            replay: pd.DataFrame = pd.read_csv(replay_path)
            assert np.allclose(andes['time_s'], replay['time_s'], atol=1e-12, rtol=0.0)
        else:
            replay = pd.DataFrame()
        rows: list[dict[str, str | float]] = list()
        for _, row in ledger.iterrows():
            label: str = str(row['andes_variable'])
            method: str = str(row['method'])
            source: str = str(row['veragrid_source'])
            if method.startswith('saved algebraic'):
                samples: np.ndarray = algebraic[source].to_numpy(dtype=float)
                if path.parent.parent.name == 'IEEE39' and ' IEEEST ' in label:
                    assert row['source_transform'] == 'divide by generator Snom/Sbase'
                    generator_index: int = int(label.rsplit(' ', 1)[1]) - 1
                    samples = samples / (grid.generators[generator_index].Snom / grid.Sbase)
                else:
                    pass
            elif method.startswith('offline meter replay'):
                samples = replay[label].to_numpy(dtype=float)
            else:
                samples = np.empty(0)
            if samples.size > 0:
                difference: np.ndarray = samples - andes[label].to_numpy(dtype=float)
                maximum: float = float(np.max(np.abs(difference)))
                rmse: float = float(np.sqrt(np.mean(difference * difference)))
                rows.append(dict(andes_variable=label, method=method, source=source,
                                 recomputed_max_abs_error=maximum, recorded_max_abs_error=float(row['max_abs_error']),
                                 recomputed_rmse=rmse, recorded_rmse=float(row['rmse'])))
            else:
                pass
        if len(rows) > 0:
            result: pd.DataFrame = pd.DataFrame(rows)
            max_difference: float = float(np.max(np.abs(result['recomputed_max_abs_error'] - result['recorded_max_abs_error'])))
            rmse_difference: float = float(np.max(np.abs(result['recomputed_rmse'] - result['recorded_rmse'])))
            assert max_difference < 1e-12
            assert rmse_difference < 1e-12
            result.to_csv(path.parent / 'nondirect_metrics_recomputed.csv', index=False)
            summaries.append(dict(scenario=str(path.parent.relative_to(root)), entries=len(result),
                                  max_metric_difference=max_difference, rmse_metric_difference=rmse_difference))
            print(path.parent.relative_to(root), len(result), max_difference, rmse_difference)
        else:
            pass
    pd.DataFrame(summaries).to_csv(root / 'nondirect_metrics_recomputed_summary.csv', index=False)


if __name__ == '__main__':
    main()
else:
    pass
