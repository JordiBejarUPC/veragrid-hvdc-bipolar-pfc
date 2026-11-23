"""Compare the built REECA1 active-power reference-filter derivatives."""
from pathlib import Path
import sys
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

# Select the audited ANDES checkout.
sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.renewable_controls.reeca1_active_power import Reeca1ActivePowerSettings, build_reeca1_active_power_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Sweep the prescribed reference error through both built filters.

    :return: None.
    """
    plt.switch_backend('Agg')
    destination: Path = Path(__file__).resolve().parent
    system: Any = andes.load(str(destination.parent / 'WTARA1_initial_pitch/ieee14_wt3.xlsx'),
                             default_config=True, setup=False, autogen_stale=False)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    model: Any = system.REECA1
    model.dPmin.v[:] = -1.0
    model.dPmax.v[:] = 1.0
    assert np.isclose(float(model.pfilt_y.t_const.v), 0.02)
    settings: Reeca1ActivePowerSettings = Reeca1ActivePowerSettings(dpmax=1.0, dpmin=-1.0)
    block: Block = build_reeca1_active_power_template(VarFactory(), settings=settings).block
    state_index: int = next(i for i, var in enumerate(block.state_vars) if var.name.startswith('PrefSlewPu_'))
    derivative: Expr = block.state_eqs[state_index]
    variables: dict[str, Var] = dict((var.name.rsplit('_', 1)[0], var) for var in derivative.get_vars())
    values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
    values[variables['DPMAX'].uid] = 1.0
    values[variables['DPMIN'].uid] = -1.0
    values[variables['PrefSlewPu'].uid] = 0.5
    errors: np.ndarray = np.linspace(-0.3, 1.5, 181)
    andes_rates: np.ndarray = np.empty_like(errors)
    veragrid_rates: np.ndarray = np.empty_like(errors)
    for sample in range(errors.size):
        model.Pref.v[:] = 0.5 + errors[sample]
        model.pfilt_y.v[:] = 0.5
        model.pfilt_y.e[:] = 0.0
        model.f_update()
        model.l_check_eq()
        andes_rates[sample] = float(model.pfilt_y.e[0] / model.pfilt_y.t_const.v)
        values[variables['PrefPu'].uid] = float(0.5 + errors[sample])
        veragrid_rates[sample] = float(derivative.eval_uid(values))
    assert np.allclose(andes_rates, np.clip(errors, -1.0, 1.0) / 0.02)
    assert np.allclose(veragrid_rates, np.clip(errors / 0.001, -1.0, 1.0))
    assert np.isclose(andes_rates[60], 15.0) and np.isclose(veragrid_rates[60], 1.0)
    assert np.isclose(andes_rates[-1], 50.0)
    pd.DataFrame(dict(reference_error=errors, andes_filter_rate=andes_rates,
                      veragrid_slew_rate=veragrid_rates)).to_csv(destination / 'pref_rate_sweep.csv', index=False)
    figure, axes = plt.subplots(figsize=(8, 4.5))
    axes.plot(errors, andes_rates, label='ANDES actual filter and limiter')
    axes.plot(errors, veragrid_rates, label='VeraGrid actual slew equation')
    axes.set(xlabel='Reference minus filter state (pu)', ylabel='State derivative (pu/s)',
             title='REECA1 reference-filter rate comparison')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'pref_rate_sweep.png', dpi=160)
    plt.close(figure)
    print('At reference error 0.3: ANDES 15 pu/s, VeraGrid 1 pu/s.')


if __name__ == '__main__':
    main()
else:
    pass
