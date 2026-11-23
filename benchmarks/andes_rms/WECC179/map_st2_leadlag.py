"""Reconstruct zero-time ST2CUT lead-lag states from VeraGrid signals."""

from pathlib import Path

import numpy as np
import pandas as pd

from VeraGridEngine.IO.file_open import FileOpen


def main() -> None:
    """Map bypassed lead-lag inputs using the saved coupled controller states.

    :return: None.
    """
    directory: Path = Path(__file__).resolve().parent / 'event'
    workbook: Path = Path(__file__).resolve().parent / 'wecc_full.xlsx'
    stabilizers: pd.DataFrame = pd.read_excel(workbook, sheet_name='ST2CUT')
    exciters: pd.DataFrame = pd.concat(
        [pd.read_excel(workbook, sheet_name=sheet)[['idx', 'syn']]
         for sheet in ('ESST3A', 'EXST1', 'ESDC2A')], ignore_index=True,
    )
    generators: pd.DataFrame = pd.read_excel(workbook, sheet_name='GENROU')
    linked: pd.DataFrame = stabilizers.merge(exciters, left_on='avr', right_on='idx',
                                             validate='many_to_one', suffixes=('', '_exciter'))
    linked = linked.merge(generators[['idx', 'gen', 'Sn']], left_on='syn', right_on='idx',
                          validate='many_to_one', suffixes=('', '_generator'))
    selected: pd.DataFrame = linked[(linked['T8'] == 0) | (linked['T10'] == 0)]
    assert len(selected) == 15 and (selected['MODE2'] == 0).all()
    assert (selected['T3'] > 0).all() and (selected['T4'] > 0).all() and (selected['T6'] > 0).all()
    system_base: float = float(FileOpen(str(directory.parent / 'wecc179.veragrid')).open().Sbase)
    andes: pd.DataFrame = pd.read_csv(directory / 'ANDES/state_trajectory.csv')
    states: pd.DataFrame = pd.read_csv(directory / 'VeraGrid/state_trajectory.csv')
    algebraic: pd.DataFrame = pd.read_csv(directory / 'VeraGrid/algebraic_trajectory.csv')
    coverage: pd.DataFrame = pd.read_csv(directory / 'comparison_coverage.csv')
    assert np.array_equal(andes.iloc[:, 0].to_numpy(), states.iloc[:, 0].to_numpy())
    assert np.array_equal(andes.iloc[:, 0].to_numpy(), algebraic.iloc[:, 0].to_numpy())
    rows: list[tuple[str, str, float, float]] = list()

    # Evaluate the benchmark's washout and lead-lag outputs using its actual states.
    for _, row in selected.iterrows():
        ordinal: int = int(str(row['idx']).rsplit('_', 1)[1])
        generator: int = int(row['gen'])
        if row['T1'] > 0:
            first: np.ndarray = states[f'L1_y ST2CUT {ordinal}'].to_numpy()
        elif row['MODE'] == 1:
            first = float(row['K1']) * (states[f'omega GENROU {generator}'].to_numpy() - 1.0)
        else:
            assert row['MODE'] == 3
            first = float(row['K1']) * algebraic[f'Te{generator}'].to_numpy() * system_base / float(row['Sn'])
        washout: np.ndarray = float(row['T3']) / float(row['T4']) * (
            first - states[f'WO_x ST2CUT {ordinal}'].to_numpy()
        )
        ll1_state: np.ndarray = states[f'LL1_x ST2CUT {ordinal}'].to_numpy()
        ll1: np.ndarray = ll1_state + float(row['T5']) / float(row['T6']) * (washout - ll1_state)
        if row['T8'] > 0:
            ll2_state: np.ndarray = states[f'LL2_x ST2CUT {ordinal}'].to_numpy()
            ll2: np.ndarray = ll2_state + float(row['T7']) / float(row['T8']) * (ll1 - ll2_state)
        else:
            assert row['T7'] == 0
            ll2 = ll1
        stage_names: tuple[str, ...] = ('LL2_x', 'LL3_x') if row['T8'] == 0 else ('LL3_x',)
        assert row['T10'] == 0 and row['T9'] == 0
        for stage in stage_names:
            name: str = f'{stage} ST2CUT {ordinal}'
            expected: np.ndarray = ll1 if stage == 'LL2_x' else ll2
            difference: np.ndarray = expected - andes[name].to_numpy()
            maximum: float = float(np.max(np.abs(difference)))
            rmse: float = float(np.sqrt(np.mean(difference * difference)))
            description: str = 'reconstructed LL1 output' if stage == 'LL2_x' else 'reconstructed LL2 output'
            rows.append((name, description, maximum, rmse))
            mask: pd.Series = coverage['andes_variable'] == name
            assert int(mask.sum()) == 1
            assert coverage.loc[mask, 'method'].iloc[0] in ('unaccounted', 'derived lead-lag signal')
            coverage.loc[mask, 'method'] = 'derived lead-lag signal'
            coverage.loc[mask, 'veragrid_source'] = description
            coverage.loc[mask, 'max_abs_error'] = maximum
            coverage.loc[mask, 'rmse'] = rmse
    assert len(rows) == 19
    pd.DataFrame(rows, columns=['andes_variable', 'veragrid_source', 'max_abs_error', 'rmse']).to_csv(
        directory / 'st2cut_leadlag_metrics.csv', index=False,
    )
    coverage.to_csv(directory / 'comparison_coverage.csv', index=False)
    print('Mapped lead-lag quantities:', len(rows))
    print('Maximum error:', max(row[2] for row in rows))
    print('Unaccounted states:', int((coverage['method'] == 'unaccounted').sum()))


if __name__ == '__main__':
    main()
else:
    pass
