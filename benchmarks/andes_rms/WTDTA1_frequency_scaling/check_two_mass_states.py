"""Compare WTDTA1 two-mass state derivatives with mapped shaft coordinates."""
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
    """Evaluate matched speed and shaft-torque derivatives at prescribed points.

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
    model.H.v[:] = 4.0
    model.Ht2.v[:] = 4.8
    model.Hg2.v[:] = 3.2
    model.Freq1.v[:] = 2.0 * np.pi
    model.Kshaft.v[:] = model.calls.s['Kshaft'](*model.s_args['Kshaft'])
    stiffness: float = float(model.Kshaft.v[0])
    model.Dshaft.v[:] = 0.2
    model.DAMP.v[:] = 0.1
    model.w0.v[:] = 1.0
    model.Pm.v[:] = 0.9
    model.Pe.v[:] = 0.8
    settings: Wtdta1DriveTrainSettings = Wtdta1DriveTrainSettings(
        h=4.0, htfrac=0.6, freq1=1.0, dshaft=0.2, damp=0.1, nominal_frequency_hz=50.0,
    )
    block: Block = build_wtdta1_drive_train_template(VarFactory(), settings=settings).block
    state_names: tuple[str, str, str] = ('TurbineSpeedPu_', 'GeneratorSpeedPu_', 'ShaftTwistAngle_')
    equations: list[Expr] = list()
    for name in state_names:
        index: int = next(i for i, var in enumerate(block.state_vars) if var.name.startswith(name))
        equations.append(block.state_eqs[index])
    variables: dict[str, Var] = dict((var.name.rsplit('_', 1)[0], var)
                                    for equation in equations for var in equation.get_vars())
    values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
    for parameter, initial in block.event_dict.items():
        if parameter.uid in values and initial.value is not None:
            values[parameter.uid] = float(initial.value)
        else:
            pass
    values[variables['MechanicalPowerPu'].uid] = 0.9
    values[variables['ElectricalPowerPu'].uid] = 0.8
    values[variables['GeneratorSpeedPu'].uid] = 1.0
    speeds: np.ndarray = np.linspace(0.98, 1.02, 101)
    result: np.ndarray = np.empty((6, len(speeds)))
    for sample, speed in enumerate(speeds):
        shaft_torque: float = 0.7 + 5.0 * (float(speed) - 1.0)
        model.s1_y.v[:] = speed
        model.s2_y.v[:] = 1.0
        model.s3_y.v[:] = shaft_torque
        model.pd.v[:] = 0.2 * (speed - 1.0)
        model.s1_y.e[:] = 0.0
        model.s2_y.e[:] = 0.0
        model.s3_y.e[:] = 0.0
        model.f_update()
        result[0, sample] = float(model.s1_y.e[0] / model.Ht2.v[0])
        result[1, sample] = float(model.s2_y.e[0] / model.Hg2.v[0])
        result[2, sample] = float(model.s3_y.e[0])
        values[variables['TurbineSpeedPu'].uid] = float(speed)
        values[variables['ShaftTwistAngle'].uid] = shaft_torque * (2.0 * np.pi * 50.0) / stiffness
        result[3, sample] = float(equations[0].eval_uid(values))
        result[4, sample] = float(equations[1].eval_uid(values))
        result[5, sample] = float(equations[2].eval_uid(values)) * stiffness / (2.0 * np.pi * 50.0)
    assert np.allclose(result[:3], result[3:], atol=1e-12, rtol=0.0)
    pd.DataFrame(dict(turbine_speed=speeds, andes_turbine_rate=result[0], andes_generator_rate=result[1],
                      andes_shaft_torque_rate=result[2], veragrid_turbine_rate=result[3],
                      veragrid_generator_rate=result[4], veragrid_shaft_torque_rate=result[5])).to_csv(
        destination / 'two_mass_state_sweep.csv', index=False,
    )
    figure, axes = plt.subplots(3, 1, figsize=(7, 7), sharex=True)
    for index, label in enumerate(('Turbine speed rate', 'Generator speed rate', 'Shaft torque rate')):
        axes[index].plot(speeds, result[index], label='ANDES')
        axes[index].plot(speeds, result[index + 3], linestyle='--', label='VeraGrid mapped')
        axes[index].set_ylabel(label)
        axes[index].grid(True)
        axes[index].legend(fontsize=8)
    axes[0].set_title('WTDTA1 prescribed two-mass states')
    axes[2].set_xlabel('Turbine speed (pu)')
    figure.tight_layout()
    figure.savefig(destination / 'two_mass_state_sweep.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
