"""Compare WTDTA1 one-mass reduction with ANDES's zero-inertia constraint."""
from pathlib import Path
import sys
from typing import Any

# Select the audited local ANDES checkout.
sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.renewable_controls.wtdta1_drive_train import (
    Wtdta1DriveTrainSettings, build_wtdta1_drive_train_template,
)
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Evaluate both generator rates on the ANDES zero-turbine-inertia constraint.

    :return: None.
    """
    plt.switch_backend('Agg')
    destination: Path = Path(__file__).resolve().parent
    case: Path = destination.parent / 'WTARA1_initial_pitch/ieee14_wt3.xlsx'
    system: Any = andes.load(str(case), default_config=True, setup=False, autogen_stale=False)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    model: Any = system.WTDTA1
    model.Ht2.v[:] = 0.0
    model.Hg2.v[:] = 8.0
    model.Kshaft.v[:] = 0.0
    model.Dshaft.v[:] = 0.2
    model.DAMP.v[:] = 0.1
    model.w0.v[:] = 1.0
    model.Pm.v[:] = 0.9
    model.Pe.v[:] = 0.8
    model.s2_y.v[:] = 1.0
    settings: Wtdta1DriveTrainSettings = Wtdta1DriveTrainSettings(h=4.0, htfrac=0.0, damp=0.1)
    block: Block = build_wtdta1_drive_train_template(VarFactory(), settings=settings).block
    index: int = next(i for i, var in enumerate(block.state_vars) if var.name.startswith('GeneratorSpeedPu_'))
    equation: Expr = block.state_eqs[index]
    variables: dict[str, Var] = dict((var.name.rsplit('_', 1)[0], var) for var in equation.get_vars())
    values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
    for parameter, initial in block.event_dict.items():
        if parameter.uid in values and initial.value is not None:
            values[parameter.uid] = float(initial.value)
        else:
            pass
    values[variables['MechanicalPowerPu'].uid] = 0.9
    values[variables['ElectricalPowerPu'].uid] = 0.8
    values[variables['GeneratorSpeedPu'].uid] = 1.0
    speeds: np.ndarray = np.linspace(0.95, 1.05, 101)
    result: np.ndarray = np.empty((4, len(speeds)))
    for index, turbine_speed in enumerate(speeds):
        damping_torque: float = 0.2 * (float(turbine_speed) - 1.0)
        shaft_torque: float = 0.9 / float(turbine_speed) - damping_torque
        model.s1_y.v[:] = turbine_speed
        model.s3_y.v[:] = shaft_torque
        model.pd.v[:] = damping_torque
        model.s1_y.e[:] = 0.0
        model.s2_y.e[:] = 0.0
        model.s3_y.e[:] = 0.0
        model.f_update()
        result[0, index] = float(model.s1_y.e[0])
        result[1, index] = float(model.s2_y.e[0] / model.Hg2.v[0])
        result[2, index] = float(model.s3_y.e[0])
        result[3, index] = float(equation.eval_uid(values))
    assert np.allclose(result[0], 0.0, atol=1e-14)
    assert np.allclose(result[2], 0.0, atol=1e-14)
    assert np.isclose(result[1, 50], result[3, 50])
    assert not np.isclose(result[1, 60], result[3, 60])
    pd.DataFrame(dict(turbine_speed=speeds, andes_zero_mass_residual=result[0], andes_generator_rate=result[1],
                      andes_shaft_rate=result[2], veragrid_generator_rate=result[3])).to_csv(
        destination / 'one_mass_sweep.csv', index=False,
    )
    figure, axes = plt.subplots(figsize=(7, 4))
    axes.plot(speeds, result[1], label='ANDES with zero-mass constraint')
    axes.plot(speeds, result[3], label='VeraGrid one-mass reduction')
    axes.axvline(1.0, color='black', linewidth=0.7, label='Generator speed')
    axes.set(xlabel='Prescribed ANDES turbine speed (pu)', ylabel='Generator-speed derivative (pu/s)',
             title='WTDTA1 one-mass limiting case')
    axes.grid(True)
    axes.legend(fontsize=8)
    figure.tight_layout()
    figure.savefig(destination / 'one_mass_sweep.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
