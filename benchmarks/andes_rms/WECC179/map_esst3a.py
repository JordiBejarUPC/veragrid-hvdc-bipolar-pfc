"""Compare WECC zero-TA exciter states with saved VeraGrid algebraics."""

from pathlib import Path

import numpy as np
import pandas as pd


def main() -> None:
    """Validate fixture order and map each zero-time regulator quantity.

    :return: None.
    """
    # The benchmark constructs exciters in generator order, not model ordinal order.
    directory: Path = Path(__file__).resolve().parent / 'event'
    workbook: Path = Path(__file__).resolve().parent / 'wecc_full.xlsx'
    generators: pd.DataFrame = pd.read_excel(workbook, sheet_name='GENROU').sort_values('gen')
    exciters: pd.DataFrame = pd.read_excel(workbook, sheet_name='ESST3A')
    assert len(exciters) == 4 and (exciters['TA'] == 0).all()
    ordered: pd.DataFrame = generators[['idx']].merge(
        exciters[['idx', 'syn']], left_on='idx', right_on='syn',
        how='inner', validate='one_to_one', suffixes=('_generator', '_exciter'),
    )
    assert len(ordered) == 4
    andes: pd.DataFrame = pd.read_csv(directory / 'ANDES/state_trajectory.csv')
    veragrid: pd.DataFrame = pd.read_csv(directory / 'VeraGrid/algebraic_trajectory.csv')
    coverage: pd.DataFrame = pd.read_csv(directory / 'comparison_coverage.csv')
    assert np.array_equal(andes.iloc[:, 0].to_numpy(), veragrid.iloc[:, 0].to_numpy())
    rows: list[tuple[str, str, float, float]] = list()

    # Compare the regulator output, which becomes algebraic when TA is zero.
    for index in range(len(ordered)):
        ordinal: int = int(str(ordered.iloc[index]['idx_exciter']).rsplit('_', 1)[1])
        name: str = f'LAW1_y ESST3A {ordinal}'
        signal: str = f'LAW1_y{index + 1}'
        difference: np.ndarray = veragrid[signal].to_numpy() - andes[name].to_numpy()
        maximum: float = float(np.max(np.abs(difference)))
        rmse: float = float(np.sqrt(np.mean(difference * difference)))
        rows.append((name, signal, maximum, rmse))
        mask: pd.Series = coverage['andes_variable'] == name
        assert int(mask.sum()) == 1
        assert coverage.loc[mask, 'method'].iloc[0] in ('unaccounted', 'saved algebraic')
        coverage.loc[mask, 'method'] = 'saved algebraic'
        coverage.loc[mask, 'veragrid_source'] = signal
        coverage.loc[mask, 'max_abs_error'] = maximum
        coverage.loc[mask, 'rmse'] = rmse
    pd.DataFrame(rows, columns=['andes_variable', 'veragrid_source', 'max_abs_error', 'rmse']).to_csv(
        directory / 'esst3a_algebraic_metrics.csv', index=False,
    )
    coverage.to_csv(directory / 'comparison_coverage.csv', index=False)
    print('Mapped algebraic values:', len(rows))
    print('Maximum error:', max(row[2] for row in rows))
    print('Unaccounted states:', int((coverage['method'] == 'unaccounted').sum()))


if __name__ == '__main__':
    main()
else:
    pass
