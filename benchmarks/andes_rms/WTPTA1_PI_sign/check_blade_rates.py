"""Compare WTPTA1 blade rate and position limiting in the built models."""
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
from VeraGridEngine.Templates.Rms.renewable_controls.wtpta1_pitch import Wtpta1PitchSettings, build_wtpta1_pitch_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Sweep consistent PI output demands at three blade positions.

    :return: None.
    """
    plt.switch_backend('Agg')
    destination: Path = Path(__file__).resolve().parent
    system: Any = andes.load(str(destination.parent / 'WTARA1_initial_pitch/ieee14_wt3.xlsx'),
                             default_config=True, setup=False, autogen_stale=False)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    model: Any = system.WTPTA1
    model.Tp.v[:] = 0.3
    model.thmin.v[:] = 0.0
    model.thmax.v[:] = 30.0
    model.dthmin.v[:] = -5.0
    model.dthmax.v[:] = 5.0
    model.Kpw.v[:] = 0.0
    model.Kpc.v[:] = 0.0
    settings: Wtpta1PitchSettings = Wtpta1PitchSettings(tp=0.3, kpw=0.0, kpc=0.0)
    block: Block = build_wtpta1_pitch_template(VarFactory(), settings=settings).block
    state_index: int = next(i for i, var in enumerate(block.state_vars) if var.name.startswith('PitchAngleDeg_'))
    derivative: Expr = block.state_eqs[state_index]
    variables: dict[str, Var] = dict((var.name.rsplit('_', 1)[0], var) for var in derivative.get_vars())
    values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
    fixed: dict[str, float] = dict([
        ('TP', 0.3), ('TETAMIN', 0.0), ('TETAMAX', 30.0),
        ('RTETAMIN', -5.0), ('RTETAMAX', 5.0),
    ])
    for name, value in fixed.items():
        values[variables[name].uid] = value
    positions: np.ndarray = np.array([0.0, 5.0, 30.0])
    demands: np.ndarray = np.linspace(0.0, 60.0, 121)
    rows: list[dict[str, float]] = list()
    for position in positions:
        for demand in demands:
            # Each PI output is a valid value within its 0–30 degree output range.
            model.PIw_y.v[:] = demand / 2.0
            model.PIc_y.v[:] = demand / 2.0
            model.PIw_xi.v[:] = demand / 2.0
            model.PIc_xi.v[:] = demand / 2.0
            model.LG_y.v[:] = position
            model.LG_y.e[:] = 0.0
            model.f_update()
            model.l_check_eq()
            andes_rate: float = float(model.LG_y.e[0] / model.Tp.v[0])
            values[variables['PitchControlIntegral'].uid] = float(demand / 2.0)
            values[variables['PitchCompIntegral'].uid] = float(demand / 2.0)
            values[variables['PitchAngleDeg'].uid] = float(position)
            grid_rate: float = float(derivative.eval_uid(values))
            rows.append(dict(position=float(position), demand=float(demand),
                             andes_rate=andes_rate, veragrid_rate=grid_rate))
    frame: pd.DataFrame = pd.DataFrame(rows)
    probe: pd.DataFrame = frame.loc[(frame['position'] == 5.0) & (frame['demand'] == 8.0)]
    assert np.isclose(probe['andes_rate'].iloc[0], 10.0)
    assert np.isclose(probe['veragrid_rate'].iloc[0], 5.0)
    assert np.max(np.abs(frame['veragrid_rate'])) <= 5.0 + 1e-12
    assert np.isclose(np.max(frame['andes_rate']), 5.0 / 0.3)
    frame.to_csv(destination / 'blade_rate_comparison.csv', index=False)
    figure, axes = plt.subplots(1, 3, figsize=(13, 4), sharey=True)
    for index in range(positions.size):
        subset: pd.DataFrame = frame.loc[frame['position'] == positions[index]]
        axes[index].plot(subset['demand'], subset['andes_rate'], label='ANDES model')
        axes[index].plot(subset['demand'], subset['veragrid_rate'], linestyle='--', label='VeraGrid model')
        axes[index].set(xlabel='Sum of PI outputs (degrees)', title=f'Blade {positions[index]:g} degrees')
        axes[index].grid(True)
    axes[0].set_ylabel('Blade derivative (degrees/s)')
    axes[0].legend()
    figure.suptitle('WTPTA1 blade rate and position limits: Tp = 0.3 s')
    figure.tight_layout()
    figure.savefig(destination / 'blade_rate_comparison.png', dpi=160)
    plt.close(figure)
    print('At blade 5, demand 8: ANDES 10 deg/s, VeraGrid 5 deg/s.')


if __name__ == '__main__':
    main()
else:
    pass
