"""Match ESD1 active power, voltage and reactive power in both network runs."""
from pathlib import Path
import sys
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, '/home/santi/Git/GitHub/andes')
sys.path.insert(0, '/home/santi/Git/eRoots/VeraGrid')
import andes
from benchmarks.dynamics_andes.RMS.generate_andes_rms_results import configure_andes_system, disable_andes_case_events


def main(charging: bool) -> None:
    """Adjust one ANDES bus load and compare the three battery states.

    :param charging: Select the -10 MW case rather than +10 MW.
    :return: None.
    """
    plt.switch_backend('Agg')
    root: Path = Path(__file__).resolve().parent
    suffix: str = '_charge' if charging else ''
    reference: pd.DataFrame = pd.read_csv(root / f'paired_network_soc{suffix}_bus4.csv')
    target_q: float = float(reference['veragrid_reactive_power_pu'].iloc[0])
    original_q: float = float(reference['andes_reactive_power_pu'].iloc[0])
    system: Any = andes.load(str(root / f'andes_esd1_10mw{suffix}_bus4.json'), default_config=True,
                             setup=False, autogen_stale=False)
    load_index: int = list(system.PQ.bus.v).index(4)
    original_load_q: float = float(system.PQ.q0.v[load_index])
    system.PQ.q0.v[load_index] = original_load_q + target_q - original_q
    case: Path = root / f'andes_esd1_10mw{suffix}_qmatched.json'
    andes.io.json.write(system, str(case), overwrite=True)
    configure_andes_system(system, 'IEEE14', 0.01, 2.0, 1e-10, 1000)
    disable_andes_case_events(system, 2.0)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    model: Any = system.ESD1
    assert set(model.states) == {'Ipout_y', 'Iqout_y', 'pIG_y'}
    assert bool(system.TDS.run(no_summary=True)) and bool(system.TDS.converged)
    times: np.ndarray = np.asarray(system.dae.ts.t, dtype=float)
    states: np.ndarray = np.asarray(system.dae.ts.x, dtype=float)
    algebraic: np.ndarray = np.asarray(system.dae.ts.y, dtype=float)
    voltage: np.ndarray = algebraic[:, int(model.v.a[0])]
    ip: np.ndarray = states[:, int(model.Ipout_y.a[0])]
    iq: np.ndarray = states[:, int(model.Iqout_y.a[0])]
    soc: np.ndarray = states[:, int(model.pIG_y.a[0])]
    assert np.allclose(times, reference['time_s'], atol=1e-9, rtol=0.0)
    assert np.max(np.abs(voltage - reference['veragrid_voltage_pu'])) < 1e-8
    assert np.max(np.abs(voltage * ip - reference['veragrid_ip'] * reference['veragrid_voltage_pu'])) < 1e-8
    assert np.max(np.abs(voltage * iq - reference['veragrid_reactive_power_pu'])) < 1e-8
    rows: list[dict[str, str | float]] = list()
    for name, andes_values, column in (('Ipout_y', ip, 'veragrid_ip'), ('Iqout_y', iq, 'veragrid_iq'),
                                       ('pIG_y', soc, 'veragrid_soc')):
        difference: np.ndarray = reference[column].to_numpy(dtype=float) - andes_values
        rows.append(dict(andes_state=name, veragrid_state='Soc' if name == 'pIG_y' else name,
                         max_abs_error=float(np.max(np.abs(difference))),
                         rmse=float(np.sqrt(np.mean(difference ** 2)))))
    pd.DataFrame(rows).to_csv(root / f'paired_state_metrics{suffix}_qmatched.csv', index=False)
    pd.DataFrame(dict(time_s=times, andes_voltage=voltage, andes_p=voltage * ip, andes_q=voltage * iq,
                      andes_ip=ip, andes_iq=iq, andes_soc=soc,
                      veragrid_voltage=reference['veragrid_voltage_pu'],
                      veragrid_p=reference['veragrid_voltage_pu'] * reference['veragrid_ip'],
                      veragrid_q=reference['veragrid_reactive_power_pu'], veragrid_ip=reference['veragrid_ip'],
                      veragrid_iq=reference['veragrid_iq'], veragrid_soc=reference['veragrid_soc'])).to_csv(
        root / f'paired_network_soc{suffix}_qmatched.csv', index=False)
    pd.DataFrame(dict(original_load_q_pu=[original_load_q], modified_load_q_pu=[float(system.PQ.q0.v[load_index])],
                      target_battery_q_pu=[target_q])).to_csv(root / f'qmatching_adjustment{suffix}.csv', index=False)
    figure, axes = plt.subplots(2, 1, figsize=(7, 6), sharex=True)
    axes[0].plot(times, ip, label='ANDES active current')
    axes[0].plot(times, reference['veragrid_ip'], linestyle='--', label='VeraGrid active current')
    axes[0].plot(times, iq, label='ANDES reactive current')
    axes[0].plot(times, reference['veragrid_iq'], linestyle='--', label='VeraGrid reactive current')
    axes[1].plot(times, soc, label='ANDES SOC')
    axes[1].plot(times, reference['veragrid_soc'], label='VeraGrid SOC')
    axes[0].set(ylabel='Current (pu)', title='ESD1 matched P, Q and voltage')
    axes[1].set(xlabel='Time (s)', ylabel='SOC (pu)')
    for axis in axes:
        axis.grid(True)
        axis.legend()
    figure.tight_layout()
    figure.savefig(root / f'paired_network_soc{suffix}_qmatched.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main(False)
    main(True)
else:
    pass
