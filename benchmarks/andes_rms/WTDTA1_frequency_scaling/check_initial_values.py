"""Compare local WTDTA1 initialization expressions at non-unit speeds."""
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
    """Evaluate mapped initial speeds, shaft torque and equilibrium residuals.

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
    model.Pe0.v[:] = 0.8
    model.Pe.v[:] = 0.8
    model.Pm.v[:] = 0.8
    model.pd.v[:] = 0.0
    settings: Wtdta1DriveTrainSettings = Wtdta1DriveTrainSettings(
        h=4.0, htfrac=0.6, freq1=1.0, dshaft=0.2, damp=0.1, nominal_frequency_hz=50.0,
    )
    block: Block = build_wtdta1_drive_train_template(VarFactory(), settings=settings).block
    prefixes: tuple[str, ...] = ('TurbineSpeedPu_', 'GeneratorSpeedPu_', 'ShaftTwistAngle_',
                                 'GeneratorRotorAngleDeviation_')
    states: list[Var] = list(next(var for var in block.state_vars if var.name.startswith(prefix)) for prefix in prefixes)
    init_equations: list[Expr] = list(block.init_eqs[var] for var in states)
    variables: dict[str, Var] = dict((var.name.rsplit('_', 1)[0], var)
                                    for equation in init_equations for var in equation.get_vars())
    values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
    for parameter, initial in block.event_dict.items():
        if parameter.uid in values and initial.value is not None:
            values[parameter.uid] = float(initial.value)
        else:
            pass
    values[variables['ElectricalPowerPu'].uid] = 0.8
    speeds: np.ndarray = np.linspace(0.9, 1.1, 101)
    result: np.ndarray = np.empty((7, len(speeds)))
    for sample, speed in enumerate(speeds):
        model.wr0.v[:] = speed
        model.w0.v[:] = speed
        andes_values: list[float] = list(float(model.calls.ia[name](*model.ia_args[name])[0])
                                         for name in ('s1_y', 's2_y', 's3_y'))
        model.s1_y.v[:] = andes_values[0]
        model.s2_y.v[:] = andes_values[1]
        model.s3_y.v[:] = andes_values[2]
        model.s1_y.e[:] = 0.0
        model.s2_y.e[:] = 0.0
        model.s3_y.e[:] = 0.0
        model.f_update()
        values[variables['InitialSpeedPu'].uid] = float(speed)
        initialized: list[float] = list(float(eq.eval_uid(values)) for eq in init_equations)
        result[0, sample] = andes_values[0]
        result[1, sample] = andes_values[1]
        result[2, sample] = andes_values[2]
        result[3, sample] = initialized[0]
        result[4, sample] = initialized[1]
        result[5, sample] = initialized[2] * stiffness / (2.0 * np.pi * 50.0)
        result[6, sample] = max(abs(float(model.s1_y.e[0])), abs(float(model.s2_y.e[0])), abs(float(model.s3_y.e[0])))
        assert initialized[3] == 0.0
    assert np.allclose(result[0:3], result[3:6], atol=1e-12, rtol=0.0)
    assert np.max(result[6]) < 1e-12
    pd.DataFrame(dict(speed=speeds, andes_turbine=result[0], andes_generator=result[1], andes_shaft=result[2],
                      veragrid_turbine=result[3], veragrid_generator=result[4], veragrid_shaft=result[5],
                      max_andes_residual=result[6])).to_csv(destination / 'initial_state_sweep.csv', index=False)
    figure, axes = plt.subplots(figsize=(7, 4))
    axes.plot(speeds, result[2], label='ANDES initialized shaft torque')
    axes.plot(speeds, result[5], linestyle='--', label='VeraGrid mapped twist')
    axes.set(xlabel='Prescribed initial speed (pu)', ylabel='Initial shaft torque (pu)',
             title='WTDTA1 initialization with Pe=Pm=0.8 pu')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'initial_state_sweep.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
