"""Recompute saved reduced IEEEST input and derivative comparison metrics."""
from pathlib import Path
import re

import numpy as np
import pandas as pd
import VeraGridEngine.api as gce


def main() -> None:
    """Validate derived stabilizer signals against archived trajectory samples.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    scenarios: tuple[Path, Path] = (root / 'IEEE39/base', root / 'WECC179/event')
    summary: list[dict[str, str | int | float]] = list()
    for scenario in scenarios:
        andes: pd.DataFrame = pd.read_csv(scenario / 'ANDES/state_trajectory.csv')
        grid: pd.DataFrame = pd.read_csv(scenario / 'VeraGrid/algebraic_trajectory.csv')
        ledger: pd.DataFrame = pd.read_csv(scenario / 'comparison_coverage.csv')
        assert np.allclose(andes['time_s'], grid['time_s'], rtol=0.0, atol=1e-12)
        case: gce.MultiCircuit = gce.open_file(str(scenario.parent / ('ieee39.veragrid' if scenario.parent.name == 'IEEE39' else 'wecc179.veragrid')))
        selected: pd.DataFrame = ledger.loc[
            ledger['andes_variable'].str.contains(' IEEEST ', regex=False)
            & ledger['method'].isin(('derived backward difference', 'derived input signal'))
        ]
        rows: list[dict[str, str | float]] = list()
        for _, row in selected.iterrows():
            label: str = str(row['andes_variable'])
            source: str = str(row['veragrid_source'])
            if scenario.parent.name == 'IEEE39':
                assert row['source_transform'] == 'backward difference of torque / (generator Snom/Sbase), omit first sample'
                generator_index: int = int(label.rsplit(' ', 1)[1]) - 1
                signal: np.ndarray = grid[source].to_numpy(dtype=float) / (case.generators[generator_index].Snom / case.Sbase)
            else:
                match: re.Match[str] | None = re.fullmatch(r'(Te\d+) \* ([\d.]+) / ([\d.]+)', source)
                assert match is not None
                signal = grid[match.group(1)].to_numpy(dtype=float) * float(match.group(2)) / float(match.group(3))
            if row['method'] == 'derived backward difference':
                samples: np.ndarray = np.diff(signal) / np.diff(grid['time_s'].to_numpy(dtype=float))
                reference: np.ndarray = andes[label].to_numpy(dtype=float)[1:]
            else:
                samples = signal
                reference = andes[label].to_numpy(dtype=float)
            error: np.ndarray = samples - reference
            maximum: float = float(np.max(np.abs(error)))
            rmse: float = float(np.sqrt(np.mean(error * error)))
            rows.append(dict(andes_variable=label, method=str(row['method']), source=source,
                             recomputed_max_abs_error=maximum, recorded_max_abs_error=float(row['max_abs_error']),
                             recomputed_rmse=rmse, recorded_rmse=float(row['rmse'])))
        result: pd.DataFrame = pd.DataFrame(rows)
        max_difference: float = float(np.max(np.abs(result['recomputed_max_abs_error'] - result['recorded_max_abs_error'])))
        rmse_difference: float = float(np.max(np.abs(result['recomputed_rmse'] - result['recorded_rmse'])))
        assert max_difference < 1e-12 and rmse_difference < 1e-12
        result.to_csv(scenario / 'stabilizer_derived_metrics_recomputed.csv', index=False)
        summary.append(dict(scenario=str(scenario.relative_to(root)), entries=len(result),
                            max_metric_difference=max_difference, rmse_metric_difference=rmse_difference))
        print(scenario.relative_to(root), len(result), max_difference, rmse_difference)
    pd.DataFrame(summary).to_csv(root / 'stabilizer_derived_metrics_recomputed_summary.csv', index=False)


if __name__ == '__main__':
    main()
else:
    pass
