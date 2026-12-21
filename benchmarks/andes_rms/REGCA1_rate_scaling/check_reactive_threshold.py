"""Compare REGCA1 reactive recovery selection near zero initial Q."""
from pathlib import Path
import sys
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

# Use the audited ANDES checkout.
sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.renewable_controls.regca1_low_voltage import Regca1LowVoltageSettings, build_regca1_low_voltage_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Evaluate both current-rate branches near zero initial reactive power.

    :return: None.
    """
    plt.switch_backend('Agg')
    destination: Path = Path(__file__).resolve().parent
    system: Any = andes.load(str(destination.parent / 'WTARA1_initial_pitch/ieee14_wt3.xlsx'),
                             default_config=True, setup=False, autogen_stale=False)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    model: Any = system.REGCA1
    model.Tg.v[:] = 1.0
    model.Iqrmax.v[:] = 1.0
    model.Iqrmin.v[:] = -1.0
    settings: Regca1LowVoltageSettings = Regca1LowVoltageSettings(tg=1.0, iqrmax=1.0, iqrmin=-1.0)
    block: Block = build_regca1_low_voltage_template(VarFactory(), settings=settings).block
    state_index: int = next(i for i, var in enumerate(block.state_vars)
                            if var.name.startswith('ConverterReactiveCurrent_'))
    derivative: Expr = block.state_eqs[state_index]
    variables: dict[str, Var] = dict((var.name.rsplit('_', 1)[0], var) for var in derivative.get_vars())
    values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
    values[variables['TG'].uid] = 1.0
    values[variables['IQRMAX'].uid] = 1.0
    values[variables['IQRMIN'].uid] = -1.0
    values[variables['ConverterReactiveCurrent'].uid] = 0.5
    q_values: np.ndarray = np.array([-2e-9, -1e-9, -0.5e-9, 0.0, 0.5e-9, 1e-9, 2e-9])
    raw_rates: np.ndarray = np.array([-3.0, 3.0])
    rows: list[dict[str, float]] = list()
    for initial_q in q_values:
        model.q0gt0.v[:] = float(initial_q > 0.0)
        model.q0lt0.v[:] = float(initial_q < 0.0)
        values[variables['InitialReactivePower'].uid] = float(initial_q)
        for raw_rate in raw_rates:
            mapped_command: float = 0.5 + raw_rate
            model.Iqcmd.v[:] = -mapped_command
            model.S1_y.v[:] = 0.5
            model.S1_y.e[:] = 0.0
            model.f_update()
            model.l_check_eq()
            andes_rate: float = float(model.S1_y.e[0] / model.Tg.v[0])
            values[variables['IqCommand'].uid] = mapped_command
            grid_rate: float = float(derivative.eval_uid(values))
            rows.append(dict(initial_q=float(initial_q), raw_rate=float(raw_rate),
                             andes_rate=andes_rate, veragrid_rate=grid_rate))
    frame: pd.DataFrame = pd.DataFrame(rows)
    tiny_positive: pd.DataFrame = frame.loc[(frame['initial_q'] == 0.5e-9) & (frame['raw_rate'] == 3.0)]
    tiny_negative: pd.DataFrame = frame.loc[(frame['initial_q'] == -0.5e-9) & (frame['raw_rate'] == -3.0)]
    assert np.isclose(tiny_positive['andes_rate'].iloc[0], 1.0)
    assert np.isclose(tiny_positive['veragrid_rate'].iloc[0], 3.0)
    assert np.isclose(tiny_negative['andes_rate'].iloc[0], -1.0)
    assert np.isclose(tiny_negative['veragrid_rate'].iloc[0], -3.0)
    frame.to_csv(destination / 'reactive_q_threshold.csv', index=False)
    figure, axes = plt.subplots(2, 1, figsize=(8, 7), sharex=True)
    for index in range(raw_rates.size):
        subset: pd.DataFrame = frame.loc[frame['raw_rate'] == raw_rates[index]]
        axes[index].plot(subset['initial_q'] * 1e9, subset['andes_rate'], marker='o', label='ANDES')
        axes[index].plot(subset['initial_q'] * 1e9, subset['veragrid_rate'], marker='x', label='VeraGrid')
        axes[index].set(ylabel='Current rate (pu/s)', title=f'Unrestricted rate {raw_rates[index]:g} pu/s')
        axes[index].grid(True)
    axes[0].legend()
    axes[1].set_xlabel('Prescribed initial Q (10⁻⁹ pu)')
    figure.tight_layout()
    figure.savefig(destination / 'reactive_q_threshold.png', dpi=160)
    plt.close(figure)
    print('At initial Q ±0.5e-9 and outward rates ±3: ANDES ±1, VeraGrid ±3 pu/s.')


if __name__ == '__main__':
    main()
else:
    pass
