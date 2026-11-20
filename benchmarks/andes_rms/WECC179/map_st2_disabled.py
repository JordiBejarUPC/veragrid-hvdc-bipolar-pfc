"""Account for disabled ST2CUT second-input states in the WECC fixture."""

from pathlib import Path

import numpy as np
import pandas as pd


def main() -> None:
    """Check disabled-mode workbook entries against saved ANDES trajectories.

    :return: None.
    """
    # Mode 0 makes the second transducer input zero; its zero-time output is zero.
    directory: Path = Path(__file__).resolve().parent / 'event'
    workbook: Path = Path(__file__).resolve().parent / 'wecc_full.xlsx'
    stabilizers: pd.DataFrame = pd.read_excel(workbook, sheet_name='ST2CUT')
    assert len(stabilizers) == 25
    assert (stabilizers['MODE2'] == 0).all() and (stabilizers['T2'] == 0).all()
    andes: pd.DataFrame = pd.read_csv(directory / 'ANDES/state_trajectory.csv')
    coverage: pd.DataFrame = pd.read_csv(directory / 'comparison_coverage.csv')
    rows: list[tuple[str, float]] = list()
    for _, stabilizer in stabilizers.iterrows():
        ordinal: int = int(str(stabilizer['idx']).rsplit('_', 1)[1])
        name: str = f'L2_y ST2CUT {ordinal}'
        maximum: float = float(np.max(np.abs(andes[name].to_numpy())))
        rows.append((name, maximum))
        mask: pd.Series = coverage['andes_variable'] == name
        assert int(mask.sum()) == 1
        assert coverage.loc[mask, 'method'].iloc[0] in ('unaccounted', 'disabled input zero')
        coverage.loc[mask, 'method'] = 'disabled input zero'
        coverage.loc[mask, 'veragrid_source'] = 'disabled second input (zero)'
        coverage.loc[mask, 'max_abs_error'] = maximum
        coverage.loc[mask, 'rmse'] = float(np.sqrt(np.mean(andes[name].to_numpy() ** 2)))
    assert len(rows) == 25 and max(row[1] for row in rows) == 0.0
    pd.DataFrame(rows, columns=['andes_variable', 'max_abs_error']).to_csv(
        directory / 'st2cut_disabled_input_metrics.csv', index=False,
    )
    coverage.to_csv(directory / 'comparison_coverage.csv', index=False)
    print('Disabled input values:', len(rows))
    print('Unaccounted states:', int((coverage['method'] == 'unaccounted').sum()))


if __name__ == '__main__':
    main()
else:
    pass
