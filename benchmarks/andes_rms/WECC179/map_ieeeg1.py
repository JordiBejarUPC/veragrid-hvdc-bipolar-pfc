"""Compare WECC zero-time IEEEG1 stages with their retained upstream state."""

from pathlib import Path

import numpy as np
import pandas as pd


def main() -> None:
    """Map only stages whose fixture times and VeraGrid reductions are known.

    :return: None.
    """
    # Verify the source times before applying the benchmark builder's reduction.
    directory: Path = Path(__file__).resolve().parent / 'event'
    workbook: Path = Path(__file__).resolve().parent / 'wecc_full.xlsx'
    governors: pd.DataFrame = pd.read_excel(workbook, sheet_name='IEEEG1')
    assert len(governors) == 29
    assert (governors['T5'] == 0).all() and (governors['T6'] == 0).all()
    andes: pd.DataFrame = pd.read_csv(directory / 'ANDES/state_trajectory.csv')
    veragrid: pd.DataFrame = pd.read_csv(directory / 'VeraGrid/state_trajectory.csv')
    coverage: pd.DataFrame = pd.read_csv(directory / 'comparison_coverage.csv')
    assert np.array_equal(andes.iloc[:, 0].to_numpy(), veragrid.iloc[:, 0].to_numpy())
    rows: list[tuple[str, str, float, float]] = list()

    # T5 and T6 both bypass to L4; T7 also bypasses only when T7 is zero.
    for _, governor in governors.iterrows():
        ordinal: int = int(str(governor['idx']).rsplit('_', 1)[1])
        stages: tuple[str, ...] = ('L5_y', 'L6_y', 'L7_y') if governor['T7'] == 0 else ('L5_y', 'L6_y')
        upstream: str = f'L4_y IEEEG1 {ordinal}'
        for stage in stages:
            name: str = f'{stage} IEEEG1 {ordinal}'
            difference: np.ndarray = veragrid[upstream].to_numpy() - andes[name].to_numpy()
            maximum: float = float(np.max(np.abs(difference)))
            rmse: float = float(np.sqrt(np.mean(difference * difference)))
            rows.append((name, upstream, maximum, rmse))
            mask: pd.Series = coverage['andes_variable'] == name
            assert int(mask.sum()) == 1
            assert coverage.loc[mask, 'method'].iloc[0] in ('unaccounted', 'reduced coupled state')
            coverage.loc[mask, 'method'] = 'reduced coupled state'
            coverage.loc[mask, 'veragrid_source'] = upstream
            coverage.loc[mask, 'max_abs_error'] = maximum
            coverage.loc[mask, 'rmse'] = rmse
    assert len(rows) == 59
    pd.DataFrame(rows, columns=['andes_variable', 'veragrid_source', 'max_abs_error', 'rmse']).to_csv(
        directory / 'ieeeg1_reduced_stage_metrics.csv', index=False,
    )
    coverage.to_csv(directory / 'comparison_coverage.csv', index=False)
    print('Mapped stages:', len(rows))
    print('Maximum error:', max(row[2] for row in rows))
    print('Unaccounted states:', int((coverage['method'] == 'unaccounted').sum()))


if __name__ == '__main__':
    main()
else:
    pass
