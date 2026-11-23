"""Repeat the WECC event with the measured floating-point terminal time."""
from pathlib import Path
import sys
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, '/home/santi/Git/GitHub/andes')
sys.path.insert(0, '/home/santi/Git/eRoots/VeraGrid')

import andes
from benchmarks.dynamics_andes.RMS.generate_andes_rms_results import configure_andes_system
from benchmarks.dynamics_andes.RMS.generate_andes_rms_results import disable_andes_case_events
from benchmarks.dynamics_andes.RMS.generate_andes_rms_results import perturb_first_andes_speed_state


def main() -> None:
    """Retry with the same event and compare the saved ANDES reference states.

    :return: None.
    """
    plt.switch_backend('Agg')
    destination: Path = Path(__file__).resolve().parent / 'event'
    diagnostic: pd.DataFrame = pd.read_csv(destination / 'andes_terminal_diagnostic.csv', index_col='metric')
    target: float = float(diagnostic.loc['last_stored_time', 'value'])
    case: Path = Path(__file__).resolve().parent / 'wecc_full.xlsx'
    system: Any = andes.load(str(case), default_config=True, setup=False, autogen_stale=False)
    configure_andes_system(system, 'WECC179', 0.001, 2.0, 1e-6, 1000)
    disable_andes_case_events(system, 2.0)
    assert bool(system.setup())
    assert bool(system.PFlow.run()) and bool(system.PFlow.run())
    system.TDS.init()
    system.TDS.config.tf = 0.2
    assert bool(system.TDS.run(no_summary=True)) and bool(system.TDS.converged)
    perturb_first_andes_speed_state(system, 1e-4, 'omega GENROU 1')
    system.TDS.config.tf = target
    success: bool = bool(system.TDS.run(no_summary=True))
    times: np.ndarray = np.asarray(system.dae.ts.t, dtype=float)
    values: np.ndarray = np.asarray(system.dae.ts.x, dtype=float)
    names: list[str] = list(system.dae.x_name)
    assert values.shape == (times.size, len(names))
    original: pd.DataFrame = pd.read_csv(destination / 'ANDES' / 'state_trajectory.csv')
    # Match physical sample times and labels, retaining the original data unchanged.
    assert len(set(names)) == len(names)
    assert set(names).issubset(set(original.columns))
    indices: np.ndarray = np.searchsorted(original.iloc[:, 0].to_numpy(), times)
    indices = np.minimum(indices, len(original) - 1)
    previous: np.ndarray = np.maximum(indices - 1, 0)
    original_times: np.ndarray = original.iloc[:, 0].to_numpy()
    indices = np.where(np.abs(original_times[previous] - times) < np.abs(original_times[indices] - times),
                       previous, indices)
    assert np.max(np.abs(original_times[indices] - times)) < 1e-9
    differences: np.ndarray = values - original[names].to_numpy()[indices]
    maxima: np.ndarray = np.max(np.abs(differences), axis=0)
    event_mask: np.ndarray = np.isclose(times, 0.2, atol=1e-10, rtol=0.0)
    assert int(np.sum(event_mask)) == 1
    off_event_maxima: np.ndarray = np.max(np.abs(differences[~event_mask]), axis=0)
    pd.DataFrame(values, columns=names).assign(time_s=times).to_csv(
        destination / 'andes_retry_states.csv', index=False,
    )
    pd.DataFrame(dict(state=names, max_abs_difference=maxima,
                      max_abs_difference_excluding_event=off_event_maxima)).to_csv(
        destination / 'andes_retry_metrics.csv', index=False,
    )
    pd.DataFrame(list((
        ('target_time', repr(target)), ('actual_last_time', repr(float(times[-1]))),
        ('raw_run_success', str(success)), ('raw_converged', str(bool(system.TDS.converged))),
        ('busted', str(bool(system.TDS.busted))), ('error_message', str(system.TDS.err_msg)),
        ('samples', str(times.size)), ('compared_states', str(len(names))),
        ('max_abs_difference', repr(float(np.max(maxima)))),
        ('max_abs_difference_excluding_event', repr(float(np.max(off_event_maxima)))),
    )), columns=['metric', 'value']).to_csv(destination / 'andes_retry_summary.csv', index=False)
    figure, axes = plt.subplots(figsize=(8, 4.5))
    axes.semilogy(times[~event_mask], np.maximum(np.max(np.abs(differences[~event_mask]), axis=1), 1e-18))
    axes.set(xlabel='Time (s)', ylabel='Maximum absolute state difference',
             title='WECC179 ANDES retry versus archived states, excluding event instant')
    axes.grid(True)
    figure.tight_layout()
    figure.savefig(destination / 'andes_retry_max_difference.png', dpi=160)
    plt.close(figure)
    print('success:', success, 'converged:', system.TDS.converged, 'busted:', system.TDS.busted,
          'samples:', times.size, 'maximum difference:', float(np.max(maxima)))


if __name__ == '__main__':
    main()
else:
    pass
