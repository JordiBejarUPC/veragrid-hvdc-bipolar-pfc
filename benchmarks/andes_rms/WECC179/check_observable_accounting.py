"""Cross-check the full WECC accounting with coupled stabilizer observables."""
from pathlib import Path

import numpy as np
import pandas as pd


def main() -> None:
    """Compare all rows and the independently evaluated observable metrics.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    earlier: pd.DataFrame = pd.read_csv(root / 'event_coupled_meters/state_accounting.csv')
    current: pd.DataFrame = pd.read_csv(root / 'event_stabilizer_observables/state_accounting.csv')
    observed: pd.DataFrame = pd.read_csv(root / 'event_stabilizer_observables/stabilizer_observable_metrics.csv')
    assert len(earlier) == len(current) == 708
    joined: pd.DataFrame = current.merge(earlier, on='andes_variable', validate='one_to_one')
    max_difference: float = float(np.max(np.abs(joined['retry_max_error_x'] - joined['retry_max_error_y'])))
    rmse_difference: float = float(np.max(np.abs(joined['retry_rmse_x'] - joined['retry_rmse_y'])))
    selected: pd.DataFrame = current.merge(observed, on='andes_variable', validate='one_to_one')
    assert len(selected) == 35 and (selected['method'] == 'coupled algebraic observable').all()
    observed_max_difference: float = float(np.max(np.abs(selected['retry_max_error_x'] - selected['retry_max_error_y'])))
    observed_rmse_difference: float = float(np.max(np.abs(selected['retry_rmse_x'] - selected['retry_rmse_y'])))
    assert max(max_difference, rmse_difference) < 2e-10
    assert max(observed_max_difference, observed_rmse_difference) < 1e-12
    summary: pd.DataFrame = pd.DataFrame(list((
        dict(check='previous_all', entries=708, max_metric_difference=max_difference, rmse_metric_difference=rmse_difference),
        dict(check='direct_observables', entries=35, max_metric_difference=observed_max_difference, rmse_metric_difference=observed_rmse_difference),
    )))
    summary.to_csv(root / 'event_stabilizer_observables/accounting_crosscheck.csv', index=False)
    newest: pd.DataFrame = pd.read_csv(root / 'event_input_observables/state_accounting.csv')
    input_metrics: pd.DataFrame = pd.read_csv(root / 'event_input_observables/input_observable_metrics.csv')
    compared: pd.DataFrame = newest.merge(current, on='andes_variable', validate='one_to_one')
    assert len(compared) == 708
    newest_max_difference: float = float(np.max(np.abs(compared['retry_max_error_x'] - compared['retry_max_error_y'])))
    newest_rmse_difference: float = float(np.max(np.abs(compared['retry_rmse_x'] - compared['retry_rmse_y'])))
    input_rows: pd.DataFrame = newest.merge(input_metrics, on='andes_variable', validate='one_to_one')
    assert len(input_rows) == 37 and (input_rows['method'] == 'coupled algebraic observable').all()
    input_max_difference: float = float(np.max(np.abs(input_rows['retry_max_error_x'] - input_rows['retry_max_error_y'])))
    input_rmse_difference: float = float(np.max(np.abs(input_rows['retry_rmse_x'] - input_rows['retry_rmse_y'])))
    assert max(newest_max_difference, newest_rmse_difference) < 2e-10
    assert max(input_max_difference, input_rmse_difference) < 1e-12
    pd.DataFrame(list((
        dict(check='previous_all', entries=708, max_metric_difference=newest_max_difference, rmse_metric_difference=newest_rmse_difference),
        dict(check='direct_inputs', entries=37, max_metric_difference=input_max_difference, rmse_metric_difference=input_rmse_difference),
    ))).to_csv(root / 'event_input_observables/accounting_crosscheck.csv', index=False)


if __name__ == '__main__':
    main()
else:
    pass
