"""Evaluate the REECA1 power-order lag with and without a voltage dip."""
from pathlib import Path
import sys
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

# Use the audited local ANDES checkout.
sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.renewable_controls.reeca1_active_power import Reeca1ActivePowerSettings, build_reeca1_active_power_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Sweep prescribed Pord demand and the ANDES voltage-dip flag.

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
    model.Tpord.v[:] = 0.2
    model.PMIN.v[:] = 0.0
    model.PMAX.v[:] = 1.0
    settings: Reeca1ActivePowerSettings = Reeca1ActivePowerSettings(tpord=0.2, pmin=0.0, pmax=1.0)
    block: Block = build_reeca1_active_power_template(VarFactory(), settings=settings).block
    state_index: int = next(i for i, var in enumerate(block.state_vars) if var.name.startswith('PordPu_'))
    derivative: Expr = block.state_eqs[state_index]
    variables: dict[str, Var] = dict((var.name.rsplit('_', 1)[0], var) for var in derivative.get_vars())
    values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
    values[variables['TPORD'].uid] = 0.2
    values[variables['PMIN'].uid] = 0.0
    values[variables['PMAX'].uid] = 1.0
    values[variables['PordPu'].uid] = 0.5
    demands: np.ndarray = np.linspace(0.2, 0.8, 61)
    normal: np.ndarray = np.empty_like(demands)
    frozen: np.ndarray = np.empty_like(demands)
    veragrid: np.ndarray = np.empty_like(demands)
    for sample in range(demands.size):
        model.Psel.v[:] = demands[sample]
        model.s5_y.v[:] = 0.5
        model.Volt_dip.v[:] = 0.0
        model.s5_y.e[:] = 0.0
        model.f_update()
        model.l_check_eq()
        normal[sample] = float(model.s5_y.e[0] / model.Tpord.v[0])
        model.Volt_dip.v[:] = 1.0
        model.s5_y.e[:] = 0.0
        model.f_update()
        model.l_check_eq()
        frozen[sample] = float(model.s5_y.e[0] / model.Tpord.v[0])
        values[variables['PrefPu'].uid] = float(demands[sample])
        veragrid[sample] = float(derivative.eval_uid(values))
    assert np.allclose(normal, veragrid)
    assert np.allclose(frozen, 0.0)
    assert np.isclose(normal[-1], 1.5)
    pd.DataFrame(dict(pord_demand=demands, andes_normal_rate=normal,
                      andes_dip_rate=frozen, veragrid_rate=veragrid)).to_csv(
        destination / 'pord_freeze_sweep.csv', index=False,
    )
    figure, axes = plt.subplots(figsize=(8, 4.5))
    axes.plot(demands, normal, label='ANDES, dip flag 0')
    axes.plot(demands, frozen, label='ANDES, dip flag 1')
    axes.plot(demands, veragrid, linestyle='--', label='VeraGrid catalog stage')
    axes.set(xlabel='Prescribed Pord demand (pu)', ylabel='Pord derivative (pu/s)',
             title='REECA1 power-order lag under a voltage-dip flag')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'pord_freeze_sweep.png', dpi=160)
    plt.close(figure)
    print('At demand 0.8: ANDES normal', normal[-1], 'dip', frozen[-1], 'VeraGrid', veragrid[-1])


if __name__ == '__main__':
    main()
else:
    pass
