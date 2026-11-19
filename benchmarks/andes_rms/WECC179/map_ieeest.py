"""Compare zero-time IEEEST filter quantities in the WECC benchmark."""

from pathlib import Path

import numpy as np
import pandas as pd

from VeraGridEngine.IO.file_open import FileOpen


def main() -> None:
    """Check workbook topology and reconstruct algebraic and derivative signals.

    :return: None.
    """
    directory: Path = Path(__file__).resolve().parent / 'event'
    workbook: Path = Path(__file__).resolve().parent / 'wecc_full.xlsx'
    stabilizers: pd.DataFrame = pd.read_excel(workbook, sheet_name='IEEEST')
    zero_columns: list[str] = ['A1', 'A2', 'A3', 'A4', 'A5', 'A6', 'T1', 'T2']
    assert len(stabilizers) == 4 and (stabilizers['MODE'] == 3).all()
    assert (stabilizers[zero_columns] == 0).all().all()
    exciters: pd.DataFrame = pd.concat(
        [pd.read_excel(workbook, sheet_name=sheet)[['idx', 'syn']]
         for sheet in ('ESST3A', 'EXST1', 'ESDC2A')], ignore_index=True,
    )
    generators: pd.DataFrame = pd.read_excel(workbook, sheet_name='GENROU')
    linked: pd.DataFrame = stabilizers.merge(exciters, left_on='avr', right_on='idx',
                                             validate='many_to_one', suffixes=('', '_exciter'))
    linked = linked.merge(generators[['idx', 'gen', 'Sn']], left_on='syn', right_on='idx',
                          validate='many_to_one', suffixes=('', '_generator'))
    assert len(linked) == 4
    system_base: float = float(FileOpen(str(directory.parent / 'wecc179.veragrid')).open().Sbase)
    andes: pd.DataFrame = pd.read_csv(directory / 'ANDES/state_trajectory.csv')
    algebraic: pd.DataFrame = pd.read_csv(directory / 'VeraGrid/algebraic_trajectory.csv')
    coverage: pd.DataFrame = pd.read_csv(directory / 'comparison_coverage.csv')
    times: np.ndarray = algebraic.iloc[:, 0].to_numpy()
    assert np.array_equal(times, andes.iloc[:, 0].to_numpy())
    rows: list[tuple[str, str, str, float, float]] = list()

    # Direct outputs equal the power input; derivative states use backward differences.
    for _, row in linked.iterrows():
        ordinal: int = int(str(row['idx']).rsplit('_', 1)[1])
        source: str = f"Te{int(row['gen'])}"
        signal: np.ndarray = algebraic[source].to_numpy() * system_base / float(row['Sn'])
        derivative: np.ndarray = np.diff(signal) / np.diff(times)
        for component in ('F1_y', 'F2_x2', 'LL1_x', 'F1_x', 'F2_x1'):
            name: str = f'{component} IEEEST {ordinal}'
            is_derivative: bool = component in ('F1_x', 'F2_x1')
            if is_derivative:
                difference: np.ndarray = derivative - andes[name].to_numpy()[1:]
                method: str = 'derived backward difference'
            else:
                difference = signal - andes[name].to_numpy()
                method = 'derived input signal'
            maximum: float = float(np.max(np.abs(difference)))
            rmse: float = float(np.sqrt(np.mean(difference * difference)))
            rows.append((name, source, method, maximum, rmse))
            mask: pd.Series = coverage['andes_variable'] == name
            assert int(mask.sum()) == 1
            assert coverage.loc[mask, 'method'].iloc[0] in ('unaccounted', method)
            coverage.loc[mask, 'method'] = method
            coverage.loc[mask, 'veragrid_source'] = f'{source} * {system_base} / {float(row["Sn"])}'
            coverage.loc[mask, 'max_abs_error'] = maximum
            coverage.loc[mask, 'rmse'] = rmse
    assert len(rows) == 20
    pd.DataFrame(rows, columns=['andes_variable', 'veragrid_source', 'method', 'max_abs_error', 'rmse']).to_csv(
        directory / 'ieeest_filter_metrics.csv', index=False,
    )
    coverage.to_csv(directory / 'comparison_coverage.csv', index=False)
    print('Mapped filter quantities:', len(rows))
    print('Maximum error:', max(row[3] for row in rows))
    print('Unaccounted states:', int((coverage['method'] == 'unaccounted').sum()))


if __name__ == '__main__':
    main()
else:
    pass
