"""Compare actual REGCA1 active-current rate equations with LVPL inactive."""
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
    """Evaluate active-current rates for a prescribed positive current.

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
    model.Tg.v[:] = 0.1
    model.Rrpwr.v[:] = 1.0
    model.LVPL_y.v[:] = 9999.0
    settings: Regca1LowVoltageSettings = Regca1LowVoltageSettings(tg=0.1, rrpwr=1.0, lvplsw=False)
    block: Block = build_regca1_low_voltage_template(VarFactory(), settings=settings).block
    state_index: int = next(i for i, var in enumerate(block.state_vars)
                            if var.name.startswith('ConverterActiveCurrent_'))
    derivative: Expr = block.state_eqs[state_index]
    variables: dict[str, Var] = dict((var.name.rsplit('_', 1)[0], var) for var in derivative.get_vars())
    values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
    values[variables['TG'].uid] = 0.1
    values[variables['RRPWR'].uid] = 1.0
    values[variables['ConverterActiveCurrent'].uid] = 0.5
    commands: np.ndarray = np.linspace(0.5, 2.0, 151)
    andes_rates: np.ndarray = np.empty_like(commands)
    veragrid_rates: np.ndarray = np.empty_like(commands)
    for sample in range(commands.size):
        model.Ipcmd.v[:] = commands[sample]
        model.S0_y.v[:] = 0.5
        model.S0_y.e[:] = 0.0
        model.f_update()
        model.l_check_eq()
        assert float(model.S0_lim.zi[0]) == 1.0
        andes_rates[sample] = float(model.S0_y.e[0] / model.Tg.v[0])
        values[variables['IpCommand'].uid] = float(commands[sample])
        veragrid_rates[sample] = float(derivative.eval_uid(values))
    assert np.allclose(andes_rates, np.minimum((commands - 0.5) / 0.1, 10.0))
    assert np.allclose(veragrid_rates, np.minimum((commands - 0.5) / 0.1, 1.0))
    assert np.isclose(andes_rates[30], 3.0) and np.isclose(veragrid_rates[30], 1.0)
    pd.DataFrame(dict(command_pu=commands, andes_current_rate=andes_rates,
                      veragrid_current_rate=veragrid_rates)).to_csv(
        destination / 'active_rate_sweep.csv', index=False,
    )
    figure, axes = plt.subplots(figsize=(8, 4.5))
    axes.plot(commands, andes_rates, label='ANDES built limiter and equation')
    axes.plot(commands, veragrid_rates, label='VeraGrid built equation')
    axes.set(xlabel='Active-current command (pu)', ylabel='Current derivative (pu/s)',
             title='REGCA1 active-current recovery: Tg=0.1 s, Rrpwr=1')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'active_rate_sweep.png', dpi=160)
    plt.close(figure)
    print('At current 0.5 and command 0.8: ANDES 3 pu/s; VeraGrid 1 pu/s.')


if __name__ == '__main__':
    main()
else:
    pass
