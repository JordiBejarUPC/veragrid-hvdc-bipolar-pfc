"""Compare zero-time ST2CUT speed transducers to VeraGrid rotor speeds."""

from pathlib import Path

import numpy as np
import pandas as pd

from VeraGridEngine.IO.file_open import FileOpen


def main() -> None:
    """Resolve fixture links and reconstruct the selected speed-input signals.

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
    selected: pd.DataFrame = stabilizers[(stabilizers['MODE'].isin((1, 3))) & (stabilizers['T1'] == 0)]
    linked: pd.DataFrame = selected.merge(exciters, left_on='avr', right_on='idx',
                                          validate='many_to_one', suffixes=('', '_exciter'))
    linked = linked.merge(generators[['idx', 'gen', 'Sn']], left_on='syn', right_on='idx',
                          validate='many_to_one', suffixes=('', '_generator'))
    assert len(linked) == 16
    system_base: float = float(FileOpen(str(directory.parent / 'wecc179.veragrid')).open().Sbase)
    andes: pd.DataFrame = pd.read_csv(directory / 'ANDES/state_trajectory.csv')
    veragrid: pd.DataFrame = pd.read_csv(directory / 'VeraGrid/state_trajectory.csv')
    algebraic: pd.DataFrame = pd.read_csv(directory / 'VeraGrid/algebraic_trajectory.csv')
    coverage: pd.DataFrame = pd.read_csv(directory / 'comparison_coverage.csv')
    assert np.array_equal(andes.iloc[:, 0].to_numpy(), veragrid.iloc[:, 0].to_numpy())
    rows: list[tuple[str, str, float, float]] = list()

    # With T1=0, L1 equals the selected speed or machine-base power input times K1.
    for _, row in linked.iterrows():
        stabilizer_number: int = int(str(row['idx']).rsplit('_', 1)[1])
        generator_number: int = int(row['gen'])
        name: str = f'L1_y ST2CUT {stabilizer_number}'
        source: str
        derived: np.ndarray
        if row['MODE'] == 1:
            source = f'omega GENROU {generator_number}'
            derived = float(row['K1']) * (veragrid[source].to_numpy() - 1.0)
            source_description: str = f"{float(row['K1'])} * ({source} - 1)"
        else:
            source = f'Te{generator_number}'
            derived = float(row['K1']) * algebraic[source].to_numpy() * system_base / float(row['Sn'])
            source_description = f"{float(row['K1'])} * {source} * {system_base} / {float(row['Sn'])}"
        difference: np.ndarray = derived - andes[name].to_numpy()
        maximum: float = float(np.max(np.abs(difference)))
        rmse: float = float(np.sqrt(np.mean(difference * difference)))
        rows.append((name, source, maximum, rmse))
        mask: pd.Series = coverage['andes_variable'] == name
        assert int(mask.sum()) == 1
        assert coverage.loc[mask, 'method'].iloc[0] in ('unaccounted', 'derived speed signal', 'derived input signal')
        coverage.loc[mask, 'method'] = 'derived input signal'
        coverage.loc[mask, 'veragrid_source'] = source_description
        coverage.loc[mask, 'max_abs_error'] = maximum
        coverage.loc[mask, 'rmse'] = rmse
    pd.DataFrame(rows, columns=['andes_variable', 'veragrid_source', 'max_abs_error', 'rmse']).to_csv(
        directory / 'st2cut_speed_metrics.csv', index=False,
    )
    coverage.to_csv(directory / 'comparison_coverage.csv', index=False)
    print('Mapped speed and power inputs:', len(rows))
    print('Maximum error:', max(row[2] for row in rows))
    print('Unaccounted states:', int((coverage['method'] == 'unaccounted').sum()))


if __name__ == '__main__':
    main()
else:
    pass
