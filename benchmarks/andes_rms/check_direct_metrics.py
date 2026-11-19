"""Recompute archived direct state metrics from the two saved trajectories."""
from pathlib import Path

import numpy as np
import pandas as pd

from benchmarks.dynamics_andes.RMS.rms_results_comparison import align_rotor_angle_reference


def main() -> None:
    """Recompute per-state errors with the original angle-reference rule.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    mappings: list[Path] = sorted(root.glob('*/*/direct_state_sources.csv'))
    assert len(mappings) == 11
    summary: list[dict[str, str | int | float]] = list()
    for path in mappings:
        mapping: pd.DataFrame = pd.read_csv(path)
        ledger: pd.DataFrame = pd.read_csv(path.parent / 'comparison_coverage.csv').set_index('andes_variable')
        andes_path: Path = path.parent / 'ANDES/state_trajectory.csv'
        if andes_path.is_file():
            pass
        else:
            assert path.parent.name in ('event_live_rectifier', 'event_all_live_rectifiers')
            andes_path = root / 'IEEE14/event/ANDES/state_trajectory.csv'
        andes: pd.DataFrame = pd.read_csv(andes_path)
        veragrid: pd.DataFrame = pd.read_csv(path.parent / 'VeraGrid/state_trajectory.csv')
        assert np.allclose(andes['time_s'], veragrid['time_s'], rtol=0.0, atol=1e-12)
        labels: list[str] = mapping['andes_variable'].tolist()
        sources: list[str] = mapping['veragrid_column'].tolist()
        andes_values: np.ndarray = andes[labels].to_numpy(dtype=float)
        veragrid_values: np.ndarray = veragrid[sources].to_numpy(dtype=float)
        veragrid_values, angle_offset = align_rotor_angle_reference(labels, andes_values, veragrid_values)
        errors: np.ndarray = veragrid_values - andes_values
        maxima: np.ndarray = np.max(np.abs(errors), axis=0)
        rmses: np.ndarray = np.sqrt(np.mean(errors * errors, axis=0))
        recorded_maxima: np.ndarray = ledger.loc[labels, 'max_abs_error'].to_numpy(dtype=float)
        recorded_rmses: np.ndarray = ledger.loc[labels, 'rmse'].to_numpy(dtype=float)
        max_discrepancy: float = float(np.max(np.abs(maxima - recorded_maxima)))
        rmse_discrepancy: float = float(np.max(np.abs(rmses - recorded_rmses)))
        assert max_discrepancy < 1e-15
        assert rmse_discrepancy < 1e-15
        print(path.parent.relative_to(root), 'states', len(labels), 'max metric difference', max_discrepancy,
              'rmse metric difference', rmse_discrepancy)
        pd.DataFrame(dict(andes_variable=labels, veragrid_column=sources,
                          recomputed_max_abs_error=maxima, recorded_max_abs_error=recorded_maxima,
                          recomputed_rmse=rmses, recorded_rmse=recorded_rmses)).to_csv(
            path.parent / 'direct_metrics_recomputed.csv', index=False,
        )
        summary.append(dict(scenario=str(path.parent.relative_to(root)), states=len(labels),
                            samples=len(andes), angle_offset_rad=float(angle_offset),
                            max_metric_difference=max_discrepancy, rmse_metric_difference=rmse_discrepancy))
    pd.DataFrame(summary).to_csv(root / 'direct_metrics_recomputed_summary.csv', index=False)


if __name__ == '__main__':
    main()
else:
    pass
