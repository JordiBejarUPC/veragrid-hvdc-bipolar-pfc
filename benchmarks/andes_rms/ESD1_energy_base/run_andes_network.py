"""Run a 10 MW ANDES ESD1 case and compare its SOC with VeraGrid."""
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


def main(power_mw: float, aligned_bus: bool) -> None:
    """Run ANDES at matched battery power and compare saved SOC trajectories.

    :param power_mw: Positive discharge or negative charge dispatch.
    :param aligned_bus: Compare with the VeraGrid case using the same battery bus.
    :return: None.
    """
    plt.switch_backend('Agg')
    root: Path = Path(__file__).resolve().parent
    system: Any = andes.load(str(root / 'andes_esd1_case.json'), default_config=True, setup=False, autogen_stale=False)
    index: int = list(system.PV.idx.v).index(6)
    system.PV.p0.v[index] = power_mw / 100.0
    suffix: str = '' if power_mw > 0.0 else '_charge'
    if aligned_bus:
        suffix = suffix + '_bus4'
    else:
        pass
    case: Path = root / f'andes_esd1_10mw{suffix}.json'
    andes.io.json.write(system, str(case), overwrite=True)
    configure_andes_system(system, 'IEEE14', 0.01, 2.0, 1e-10, 1000)
    disable_andes_case_events(system, 2.0)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    model: Any = system.ESD1
    assert set(model.states) == {'Ipout_y', 'Iqout_y', 'pIG_y'}
    initial_soc: float = float(model.pIG_y.v[0])
    initial_power: float = float(model.v.v[0] * model.Ipout_y.v[0])
    assert np.isclose(initial_power, power_mw / 100.0, atol=1e-8)
    assert bool(system.TDS.run(no_summary=True)) and bool(system.TDS.converged)
    times: np.ndarray = np.asarray(system.dae.ts.t, dtype=float)
    states: np.ndarray = np.asarray(system.dae.ts.x, dtype=float)
    algebraic: np.ndarray = np.asarray(system.dae.ts.y, dtype=float)
    soc: np.ndarray = states[:, int(model.pIG_y.a[0])]
    active_current: np.ndarray = states[:, int(model.Ipout_y.a[0])]
    reactive_current: np.ndarray = states[:, int(model.Iqout_y.a[0])]
    voltage: np.ndarray = algebraic[:, int(model.v.a[0])]
    power: np.ndarray = voltage * active_current
    saved: pd.DataFrame = pd.read_csv(root / f'network_soc_trajectory{suffix}.csv')
    indices: np.ndarray = np.minimum(np.searchsorted(saved['time_s'].to_numpy(dtype=float), times), len(saved) - 1)
    previous: np.ndarray = np.maximum(indices - 1, 0)
    saved_times: np.ndarray = saved['time_s'].to_numpy(dtype=float)
    indices = np.where(np.abs(saved_times[previous] - times) < np.abs(saved_times[indices] - times), previous, indices)
    assert np.max(np.abs(saved_times[indices] - times)) < 1e-9
    assert np.max(np.abs(power - saved['battery_power_pu'].to_numpy(dtype=float)[indices])) < 1e-7
    reference: np.ndarray = saved['andes_form_soc'].to_numpy(dtype=float)[indices]
    assert np.max(np.abs(soc - reference)) < 1e-8
    pd.DataFrame(dict(time_s=times, andes_soc=soc, andes_ip=active_current, andes_iq=reactive_current, andes_power_pu=power,
                      andes_voltage_pu=voltage, andes_reactive_power_pu=voltage * reactive_current,
                      veragrid_voltage_pu=saved['battery_voltage_pu'].to_numpy(dtype=float)[indices],
                      veragrid_reactive_power_pu=saved['battery_reactive_power_pu'].to_numpy(dtype=float)[indices],
                      veragrid_soc=saved['veragrid_soc'].to_numpy(dtype=float)[indices],
                      veragrid_ip=saved['veragrid_ip'].to_numpy(dtype=float)[indices],
                      veragrid_iq=saved['veragrid_iq'].to_numpy(dtype=float)[indices],
                      andes_form_soc=reference)).to_csv(root / f'paired_network_soc{suffix}.csv', index=False)
    comparisons: list[dict[str, str | float]] = list()
    for andes_name, veragrid_name, andes_values, veragrid_column in (
            ('Ipout_y', 'Ipout_y', active_current, 'veragrid_ip'),
            ('Iqout_y', 'Iqout_y', reactive_current, 'veragrid_iq'),
            ('pIG_y', 'Soc', soc, 'veragrid_soc')):
        difference: np.ndarray = saved[veragrid_column].to_numpy(dtype=float)[indices] - andes_values
        comparisons.append(dict(andes_state=andes_name, veragrid_state=veragrid_name,
                                first_compared_time_s=float(times[0]),
                                max_abs_error=float(np.max(np.abs(difference))),
                                rmse=float(np.sqrt(np.mean(difference ** 2)))))
    assert len(comparisons) == len(model.states) == 3
    pd.DataFrame(comparisons).to_csv(root / f'paired_state_metrics{suffix}.csv', index=False)
    figure, axes = plt.subplots(figsize=(7, 4))
    axes.plot(times, soc, label='ANDES ESD1')
    axes.plot(times, saved['veragrid_soc'].to_numpy(dtype=float)[indices], label='VeraGrid ESD1')
    axes.plot(times, reference, linestyle='--', label='ANDES-form energy balance')
    axes.set(xlabel='Time (s)', ylabel='SOC (pu)', title='ESD1 matched-dispatch network runs')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(root / f'paired_network_soc{suffix}.png', dpi=160)
    plt.close(figure)
    print('initial SOC', initial_soc, 'initial power', initial_power, 'samples', len(times))


if __name__ == '__main__':
    main(10.0, False)
    main(-10.0, False)
    main(10.0, True)
    main(-10.0, True)
else:
    pass
