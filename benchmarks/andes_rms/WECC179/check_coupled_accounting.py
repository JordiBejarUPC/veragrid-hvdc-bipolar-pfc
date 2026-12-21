"""Cross-check WECC coupled-meter accounting against prior saved metrics."""
from pathlib import Path

import numpy as np
import pandas as pd


def main() -> None:
    """Verify original and retry metrics across the available comparisons.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    current: pd.DataFrame = pd.read_csv(root / 'event_coupled_meters/state_accounting.csv')
    original: pd.DataFrame = pd.read_csv(root / 'event/comparison_coverage.csv')
    retry: pd.DataFrame = pd.read_csv(root / 'event/retry_cross_engine_metrics.csv')
    meters: pd.DataFrame = pd.read_csv(root / 'event_coupled_meters/coupled_meter_metrics.csv')
    assert len(current) == len(original) == 708
    joined: pd.DataFrame = current.merge(original, on='andes_variable', validate='one_to_one')
    original_max_difference: float = float(np.max(np.abs(joined['original_max_error'] - joined['max_abs_error'])))
    original_rmse_difference: float = float(np.max(np.abs(joined['original_rmse'] - joined['rmse'])))
    direct: pd.DataFrame = current.merge(retry, left_on='andes_variable', right_on='state', validate='one_to_one')
    assert len(direct) == 507 and (direct['method'] == 'coupled state').all()
    retry_max_difference: float = float(np.max(np.abs(direct['retry_max_error'] - direct['max_abs_error'])))
    retry_rmse_difference: float = float(np.max(np.abs(direct['retry_rmse'] - direct['rmse'])))
    coupled_meters: pd.DataFrame = current.merge(meters, on='andes_variable', validate='one_to_one')
    assert len(coupled_meters) == 58 and (coupled_meters['method'] == 'coupled meter state').all()
    meter_retry_difference: float = float(np.max(np.abs(coupled_meters['retry_max_error_x'] - coupled_meters['retry_max_error_y'])))
    meter_rmse_difference: float = float(np.max(np.abs(coupled_meters['retry_rmse_x'] - coupled_meters['retry_rmse_y'])))
    assert max(original_max_difference, original_rmse_difference, retry_max_difference, retry_rmse_difference,
               meter_retry_difference, meter_rmse_difference) < 2e-12
    summary: pd.DataFrame = pd.DataFrame(list((
        dict(check='original_all', entries=708, max_metric_difference=original_max_difference, rmse_metric_difference=original_rmse_difference),
        dict(check='retry_direct', entries=507, max_metric_difference=retry_max_difference, rmse_metric_difference=retry_rmse_difference),
        dict(check='retry_meters', entries=58, max_metric_difference=meter_retry_difference, rmse_metric_difference=meter_rmse_difference),
    )))
    summary.to_csv(root / 'event_coupled_meters/accounting_crosscheck.csv', index=False)


if __name__ == '__main__':
    main()
else:
    pass
