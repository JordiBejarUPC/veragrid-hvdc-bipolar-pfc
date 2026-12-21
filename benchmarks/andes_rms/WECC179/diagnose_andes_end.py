"""Inspect the precise terminal state of the ANDES WECC event run."""

from pathlib import Path
import sys
from typing import Any

import numpy as np
import pandas as pd

sys.path.insert(0, '/home/santi/Git/GitHub/andes')
sys.path.insert(0, '/home/santi/Git/eRoots/VeraGrid')

import andes
from benchmarks.dynamics_andes.RMS.generate_andes_rms_results import configure_andes_system
from benchmarks.dynamics_andes.RMS.generate_andes_rms_results import disable_andes_case_events
from benchmarks.dynamics_andes.RMS.generate_andes_rms_results import perturb_first_andes_speed_state


def main() -> None:
    """Repeat the ANDES event and record exact solver termination information.

    :return: None.
    """
    # Use the same case and settings as the saved run without overwriting it.
    case: Path = Path(__file__).resolve().parent / 'wecc_full.xlsx'
    system: Any = andes.load(str(case), default_config=True, setup=False, autogen_stale=False)
    configure_andes_system(system, 'WECC179', 0.001, 2.0, 1e-6, 1000)
    disabled: list[str] = disable_andes_case_events(system, 2.0)
    assert bool(system.setup())
    assert bool(system.PFlow.run()) and bool(system.PFlow.run())
    system.TDS.init()
    system.TDS.config.tf = 0.2
    assert bool(system.TDS.run(no_summary=True)) and bool(system.TDS.converged)
    perturb_first_andes_speed_state(system, 1e-4, 'omega GENROU 1')
    system.TDS.config.tf = 2.0
    run_success: bool = bool(system.TDS.run(no_summary=True))
    stored_times: np.ndarray = np.asarray(system.dae.ts.t, dtype=float)
    assert len(stored_times) >= 2
    assert int(system.Output.n) == 0
    stored_states: np.ndarray = np.asarray(system.dae.ts.x, dtype=float)
    stored_algebraics: np.ndarray = np.asarray(system.dae.ts.y, dtype=float)
    assert stored_states.shape[1] == system.dae.n and stored_algebraics.shape[1] == system.dae.m

    # Re-evaluate the final accepted point with the preceding stored state.
    system.dae.x[:] = stored_states[-1]
    system.dae.y[:] = stored_algebraics[-1]
    system.dae.t = float(stored_times[-1])
    system.vars_to_models()
    system.TDS.fg_update(system.exist.pflow_tds)
    step: float = float(stored_times[-1] - stored_times[-2])
    differential_residual: np.ndarray = system.dae.Tf * (stored_states[-1] - stored_states[-2]) - step * system.dae.f
    for limiter in system.antiwindups:
        for key, _, equation_value in limiter.x_set:
            np.put(differential_residual, key, equation_value)
    max_differential_residual: float = float(np.max(np.abs(differential_residual)))
    max_algebraic_residual: float = float(np.max(np.abs(system.dae.g)))
    results: list[tuple[str, str]] = list((
        ('raw_run_success', str(run_success)),
        ('raw_converged', str(bool(system.TDS.converged))),
        ('busted', str(bool(system.TDS.busted))),
        ('error_message', str(system.TDS.err_msg)),
        ('solver_time', format(float(system.dae.t), '.17g')),
        ('target_time', format(float(system.TDS.config.tf), '.17g')),
        ('last_stored_time', format(float(stored_times[-1]), '.17g')),
        ('previous_stored_time', format(float(stored_times[-2]), '.17g')),
        ('target_minus_last', format(float(system.TDS.config.tf - stored_times[-1]), '.17g')),
        ('last_step_size', format(float(system.TDS.h), '.17g')),
        ('stored_sample_count', str(len(stored_times))),
        ('disabled_events', ','.join(disabled)),
        ('recomputed_backward_euler_max_residual', format(max_differential_residual, '.17g')),
        ('recomputed_algebraic_max_residual', format(max_algebraic_residual, '.17g')),
    ))
    destination: Path = Path(__file__).resolve().parent / 'event' / 'andes_terminal_diagnostic.csv'
    pd.DataFrame(results, columns=['metric', 'value']).to_csv(destination, index=False)
    for key, value in results:
        print(key, value)


if __name__ == '__main__':
    main()
else:
    pass
