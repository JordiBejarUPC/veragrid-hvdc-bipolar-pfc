"""Compare actual ESST3A LAW2 derivatives at configured state limits."""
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
from VeraGridEngine.Templates.Rms.synchronous_machines.genrou_exc_gov_rms_template import get_esst3a_rms_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Sweep regulator input at both stops and an interior state.

    :return: None.
    """
    plt.switch_backend('Agg')
    destination: Path = Path(__file__).resolve().parent
    system: Any = andes.load(str(destination.parent / 'GENROU_saturation/ieee14_full.xlsx'),
                             default_config=True, setup=False, autogen_stale=False)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    model: Any = system.ESST3A
    model.KM.v[0] = 1.0
    model.TM.v[0] = 0.4
    model.VMMIN.v[0] = 0.0
    model.VMMAX.v[0] = 1.0
    block: Block = get_esst3a_rms_template(VarFactory()).block.children[0]
    state_index: int = next(i for i, var in enumerate(block.state_vars) if var.name == 'LAW2_y')
    derivative: Expr = block.state_eqs[state_index]
    variables: dict[str, Var] = dict((var.name, var) for var in derivative.get_vars())
    values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
    values[variables['KM'].uid] = 1.0
    values[variables['TM'].uid] = 0.4
    states: np.ndarray = np.array([0.0, 0.5, 1.0])
    demands: np.ndarray = np.linspace(-1.0, 2.0, 121)
    rows: list[dict[str, float]] = list()
    for state in states:
        for demand in demands:
            model.vrs.v[0] = demand
            model.LAW2_y.v[0] = state
            model.LAW2_y.e[:] = 0.0
            model.f_update()
            model.l_check_eq()
            andes_rate: float = float(model.LAW2_y.e[0] / model.TM.v[0])
            values[variables['vrs'].uid] = float(demand)
            values[variables['LAW2_y'].uid] = float(state)
            grid_rate: float = float(derivative.eval_uid(values))
            rows.append(dict(state=float(state), vrs=float(demand), andes_rate=andes_rate,
                             veragrid_rate=grid_rate))
    frame: pd.DataFrame = pd.DataFrame(rows)
    upper: pd.DataFrame = frame.loc[(frame['state'] == 1.0) & (frame['vrs'] == 2.0)]
    lower: pd.DataFrame = frame.loc[(frame['state'] == 0.0) & (frame['vrs'] == -1.0)]
    assert np.isclose(upper['andes_rate'].iloc[0], 0.0) and np.isclose(upper['veragrid_rate'].iloc[0], 2.5)
    assert np.isclose(lower['andes_rate'].iloc[0], 0.0) and np.isclose(lower['veragrid_rate'].iloc[0], -2.5)
    interior: pd.DataFrame = frame.loc[frame['state'] == 0.5]
    assert np.allclose(interior['andes_rate'], interior['veragrid_rate'])
    frame.to_csv(destination / 'law2_limit_sweep.csv', index=False)
    figure, axes = plt.subplots(1, 3, figsize=(13, 4), sharey=True)
    for index in range(states.size):
        subset: pd.DataFrame = frame.loc[frame['state'] == states[index]]
        axes[index].plot(subset['vrs'], subset['andes_rate'], label='ANDES')
        axes[index].plot(subset['vrs'], subset['veragrid_rate'], linestyle='--', label='VeraGrid connected')
        axes[index].set(xlabel='vrs (pu)', title=f'LAW2 state {states[index]:g} pu')
        axes[index].grid(True)
    axes[0].set_ylabel('LAW2 derivative (pu/s)')
    axes[0].legend()
    figure.suptitle('ESST3A LAW2 upper/lower limit response')
    figure.tight_layout()
    figure.savefig(destination / 'law2_limit_sweep.png', dpi=160)
    plt.close(figure)
    print('At upper stop with outward input: ANDES 0, VeraGrid 2.5 pu/s.')


if __name__ == '__main__':
    main()
else:
    pass
