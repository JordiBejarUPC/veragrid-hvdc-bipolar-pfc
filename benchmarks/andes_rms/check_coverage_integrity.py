"""Validate saved state-coverage ledgers and identify direct source columns."""
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

from benchmarks.dynamics_andes.RMS.rms_results_comparison import map_simple_veragrid_labels
from benchmarks.dynamics_andes.RMS.rms_results_comparison import map_veragrid_labels_to_andes_style


def main() -> None:
    """Check state labels, numerical metrics and direct-match provenance.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    ledgers: list[Path] = sorted(root.glob('*/*/comparison_coverage.csv'))
    assert len(ledgers) == 11
    summary: list[dict[str, str | int]] = list()
    for ledger in ledgers:
        frame: pd.DataFrame = pd.read_csv(ledger)
        andes_path: Path = ledger.parent / 'ANDES/state_trajectory.csv'
        if andes_path.is_file():
            pass
        else:
            # The two controlled live-source runs reuse the original IEEE14 event.
            assert ledger.parent.name in ('event_live_rectifier', 'event_all_live_rectifiers')
            andes_path = root / 'IEEE14/event/ANDES/state_trajectory.csv'
        andes: pd.DataFrame = pd.read_csv(andes_path, nrows=0)
        veragrid: pd.DataFrame = pd.read_csv(ledger.parent / 'VeraGrid/state_trajectory.csv', nrows=0)
        andes_labels: list[str] = list(andes.columns[1:])
        veragrid_labels: list[str] = list(veragrid.columns[1:])
        # Require one ledger row per saved state and numerical error for each.
        assert not frame['andes_variable'].duplicated().any()
        assert set(frame['andes_variable']) == set(andes_labels)
        assert np.isfinite(frame['max_abs_error'].to_numpy(dtype=float)).all()
        assert np.isfinite(frame['rmse'].to_numpy(dtype=float)).all()
        assert (frame['max_abs_error'].to_numpy(dtype=float) >= 0.0).all()
        assert (frame['rmse'].to_numpy(dtype=float) >= 0.0).all()
        assert not frame['method'].isna().any()
        assert not frame['veragrid_source'].isna().any()
        assert not frame['method'].str.contains('unaccounted', case=False).any()
        algebraic: pd.DataFrame = pd.read_csv(ledger.parent / 'VeraGrid/algebraic_trajectory.csv', nrows=0)
        saved_algebraic: pd.DataFrame = frame.loc[frame['method'].str.startswith('saved algebraic')]
        assert set(saved_algebraic['veragrid_source']).issubset(set(algebraic.columns))
        replay: pd.DataFrame = frame.loc[frame['method'].str.startswith('offline meter replay')]
        if len(replay) > 0:
            replay_path: Path = ledger.parent / 'frequency_meter_replay_trajectory.csv'
            replay_header: pd.DataFrame = pd.read_csv(replay_path, nrows=0)
            assert set(replay['andes_variable']).issubset(set(replay_header.columns))
        else:
            pass
        mapped: list[str] = map_simple_veragrid_labels(
            map_veragrid_labels_to_andes_style(veragrid_labels), andes_labels,
        )
        counts: Counter[str] = Counter(mapped)
        source_by_label: dict[str, str] = dict(zip(mapped, veragrid_labels))
        direct: pd.DataFrame = frame.loc[frame['method'].str.startswith('coupled state'), ['andes_variable']].copy()
        # Duplicate mapped labels would make a source column ambiguous.
        for label in direct['andes_variable']:
            assert counts[label] == 1
        direct['veragrid_column'] = direct['andes_variable'].map(source_by_label)
        assert not direct['veragrid_column'].isna().any()
        direct.to_csv(ledger.parent / 'direct_state_sources.csv', index=False)
        summary.append(dict(scenario=str(ledger.parent.relative_to(root)),
                            andes_states=len(andes_labels), ledger_rows=len(frame),
                            direct_sources=len(direct), missing_rows=0,
                            duplicate_rows=0, ambiguous_direct_sources=0,
                            algebraic_sources=len(saved_algebraic), offline_replay_sources=len(replay),
                            andes_source=str(andes_path.relative_to(root))))
    pd.DataFrame(summary).to_csv(root / 'coverage_integrity_summary.csv', index=False)
    print('Validated', len(ledgers), 'ledgers and saved direct source-column maps.')


if __name__ == '__main__':
    main()
else:
    pass
