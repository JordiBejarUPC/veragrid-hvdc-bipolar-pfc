"""Compare CGMES ExcIEEEST3A regulator-state limits with ANDES ESST3A."""
from pathlib import Path
import sys
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

# Select the audited local ANDES checkout.
sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.excitation_systems.exc_ieee_st3a import ExcIEEEST3AParameters, build_exc_i_e_e_e_s_t3_a_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Compare actual regulator-state derivatives at and within bounds.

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
    model.KA.v[0] = 1.0
    model.TA.v[0] = 0.5
    model.VRMIN.v[0] = -1.0
    model.VRMAX.v[0] = 1.0
    parameters: ExcIEEEST3AParameters = ExcIEEEST3AParameters(ta=0.5, ka=1.0, vrmin=-1.0, vrmax=1.0)
    block: Block = build_exc_i_e_e_e_s_t3_a_template(VarFactory(), parameters=parameters).block.children[0]
    index: int = next(i for i, var in enumerate(block.state_vars) if var.name.startswith('VRState_'))
    derivative: Expr = block.state_eqs[index]
    variables: dict[str, Var] = dict((var.name, var) for var in derivative.get_vars())
    values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
    values[variables['TA'].uid] = 0.5
    states: np.ndarray = np.array([-1.0, 0.0, 1.0])
    demands: np.ndarray = np.linspace(-2.0, 2.0, 161)
    rows: list[dict[str, float]] = list()
    for state in states:
        for demand in demands:
            model.LL_y.v[0] = demand
            model.LAW1_y.v[0] = state
            model.LAW1_y.e[:] = 0.0
            model.f_update()
            model.l_check_eq()
            andes_rate: float = float(model.LAW1_y.e[0] / model.TA.v[0])
            values[variables['LAW1_y'].uid] = float(demand)
            values[variables['VRState_ExcIEEEST3A'].uid] = float(state)
            grid_rate: float = float(derivative.eval_uid(values))
            rows.append(dict(state=float(state), demand=float(demand),
                             andes_rate=andes_rate, veragrid_rate=grid_rate))
    frame: pd.DataFrame = pd.DataFrame(rows)
    upper: pd.DataFrame = frame.loc[(frame['state'] == 1.0) & (frame['demand'] == 2.0)]
    lower: pd.DataFrame = frame.loc[(frame['state'] == -1.0) & (frame['demand'] == -2.0)]
    assert np.isclose(upper['andes_rate'].iloc[0], 0.0) and np.isclose(upper['veragrid_rate'].iloc[0], 2.0)
    assert np.isclose(lower['andes_rate'].iloc[0], 0.0) and np.isclose(lower['veragrid_rate'].iloc[0], -2.0)
    interior: pd.DataFrame = frame.loc[frame['state'] == 0.0]
    assert np.allclose(interior['andes_rate'], interior['veragrid_rate'])
    frame.to_csv(destination / 'regulator_limit_sweep.csv', index=False)
    figure, axes = plt.subplots(1, 3, figsize=(13, 4), sharey=True)
    for index in range(states.size):
        subset: pd.DataFrame = frame.loc[frame['state'] == states[index]]
        axes[index].plot(subset['demand'], subset['andes_rate'], label='ANDES LAW1')
        axes[index].plot(subset['demand'], subset['veragrid_rate'], linestyle='--', label='CGMES VR state')
        axes[index].set(xlabel='Regulator demand (pu)', title=f'State {states[index]:g} pu')
        axes[index].grid(True)
    axes[0].set_ylabel('State derivative (pu/s)')
    axes[0].legend()
    figure.tight_layout()
    figure.savefig(destination / 'regulator_limit_sweep.png', dpi=160)
    plt.close(figure)
    print('At upper stop and demand 2: ANDES 0, CGMES wrapper 2 pu/s.')


if __name__ == '__main__':
    main()
else:
    pass
