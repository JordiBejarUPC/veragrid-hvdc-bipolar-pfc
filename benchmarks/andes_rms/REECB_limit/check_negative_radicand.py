"""Compare REECB current-circle handling beyond the prescribed current limit."""
from pathlib import Path
import sys
from typing import Any

# Select the audited ANDES checkout.
sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.renewable_controls.reecb import build_reecb_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Sweep prescribed active current across a unit current-circle radius.

    :return: None.
    """
    plt.switch_backend('Agg')
    destination: Path = Path(__file__).resolve().parent
    system: Any = andes.load(str(destination / 'ieee14_reecb1.json'), default_config=True,
                             setup=False, autogen_stale=False)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    model: Any = system.REECB1
    model.Imaxr.v[:] = 1.0
    # Permit the deliberately prescribed out-of-circle limiter input.
    model.Ipmax.v[:] = 2.0
    model.SWPQ.s0[:] = 0.0
    model.SWPQ.s1[:] = 1.0
    block: Block = build_reecb_template(VarFactory()).block
    bound: Var = next(var for var in block.algebraic_vars if var.name == 'ctrl.IqMin.y_REECB')
    equation: Expr = block.algebraic_eqs[block.algebraic_vars.index(bound)]
    variables: dict[str, Var] = dict((var.name, var) for var in equation.get_vars())
    values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
    values[variables['ctrl.currentLimitsCalculation1.IMaxPu_REECB'].uid] = 1.0
    currents: np.ndarray = np.linspace(0.8, 1.2, 81)
    andes_cap: np.ndarray = np.empty_like(currents)
    grid_cap: np.ndarray = np.empty_like(currents)
    for sample, current in enumerate(currents):
        model.IpHL_x.v[:] = current
        model.l_update_var(0.0)
        model.b_update()
        model.s_update_var()
        model.Iqmax.v[:] = 0.0
        model.Iqmax.e[:] = 0.0
        model.g_update()
        andes_cap[sample] = float(model.Iqmax.e[0])
        values[variables['ctrl.firstOrder3.y_REECB'].uid] = float(current)
        try:
            grid_cap[sample] = -float(equation.eval_uid(values))
        except ValueError:
            grid_cap[sample] = np.nan
    assert np.isclose(andes_cap[-1], 0.0)
    assert np.isnan(grid_cap[currents > 1.0]).all()
    assert np.allclose(andes_cap[currents < 0.999], grid_cap[currents < 0.999])
    pd.DataFrame(dict(active_current=currents, andes_capability=andes_cap,
                      veragrid_capability=grid_cap, veragrid_value_error=np.isnan(grid_cap))).to_csv(
        destination / 'negative_radicand_sweep.csv', index=False,
    )
    figure, axes = plt.subplots(figsize=(7, 4))
    axes.plot(currents, andes_cap, label='ANDES capability')
    axes.plot(currents, grid_cap, linestyle='--', label='VeraGrid capability where evaluable')
    axes.axvline(1.0, color='black', linewidth=0.7, label='Prescribed current limit')
    axes.set(xlabel='Prescribed active-current signal (pu)', ylabel='Reactive capability (pu)',
             title='REECB current-circle boundary')
    axes.grid(True)
    axes.legend(fontsize=8)
    figure.tight_layout()
    figure.savefig(destination / 'negative_radicand_sweep.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
