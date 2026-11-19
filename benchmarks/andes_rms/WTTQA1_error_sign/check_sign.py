"""Compare actual WTTQA1 torque PI error selections."""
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
from VeraGridEngine.Templates.Rms.renewable_controls.wttqa1_torque import (
    Wttqa1TorqueMode, Wttqa1TorqueSettings, build_wttqa1_torque_template,
)
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Evaluate both generated error paths at prescribed interior conditions.

    :return: None.
    """
    plt.switch_backend('Agg')
    destination: Path = Path(__file__).resolve().parent
    case: Path = destination.parent / 'WTARA1_initial_pitch/ieee14_wt3.xlsx'
    system: Any = andes.load(str(case), default_config=True, setup=False, autogen_stale=False)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    model: Any = system.WTTQA1
    modes: tuple[Wttqa1TorqueMode, Wttqa1TorqueMode] = (Wttqa1TorqueMode.SPEED_ERROR, Wttqa1TorqueMode.POWER_ERROR)
    deviations: np.ndarray = np.linspace(-0.1, 0.1, 101)
    results: np.ndarray = np.empty((4, deviations.size))
    for mode_index, mode in enumerate(modes):
        settings: Wttqa1TorqueSettings = Wttqa1TorqueSettings(kip=1.0, mode=mode)
        block: Block = build_wttqa1_torque_template(VarFactory(), settings=settings).block
        index: int = next(i for i, var in enumerate(block.state_vars) if var.name.startswith('TorqueIntegral_'))
        equation: Expr = block.state_eqs[index]
        variables: dict[str, Var] = dict((var.name.rsplit('_', 1)[0], var) for var in equation.get_vars())
        values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
        for parameter, initial in block.event_dict.items():
            if parameter.uid in values and initial.value is not None:
                values[parameter.uid] = float(initial.value)
            else:
                pass
        values[variables['TorqueIntegral'].uid] = 0.5
        model.SWT.s0[:] = float(mode_index == 0)
        model.SWT.s1[:] = float(mode_index == 1)
        model.s2_y.v[:] = 1.0
        model.Pref0.v[:] = 0.8
        for sample, deviation in enumerate(deviations):
            if mode is Wttqa1TorqueMode.SPEED_ERROR:
                model.wg.v[:] = 1.0 + deviation
                model.Pe.v[:] = 0.8
                values[variables['GeneratorSpeedPu'].uid] = 1.0 + float(deviation)
                values[variables['SpeedReferencePu'].uid] = 1.0
            else:
                model.wg.v[:] = 1.0
                model.Pe.v[:] = 0.8 + deviation
                values[variables['GeneratorSpeedPu'].uid] = 1.0
                values[variables['FilteredElectricalPowerPu'].uid] = 0.8 + float(deviation)
                values[variables['InitialPowerReferencePu'].uid] = 0.8
            model.Tsel.v[:] = 0.0
            model.Tsel.e[:] = 0.0
            model.g_update()
            results[2 * mode_index, sample] = float(model.Tsel.e[0])
            results[2 * mode_index + 1, sample] = float(equation.eval_uid(values))
    assert np.allclose(results[0], -deviations) and np.allclose(results[1], deviations)
    assert np.allclose(results[2], deviations) and np.allclose(results[3], -deviations)
    pd.DataFrame(dict(deviation=deviations, andes_speed_error=results[0], veragrid_speed_integral_rate=results[1],
                      andes_power_error=results[2], veragrid_power_integral_rate=results[3])).to_csv(
        destination / 'error_sign_sweep.csv', index=False,
    )
    figure, axes = plt.subplots(2, 1, figsize=(7, 6), sharex=True)
    for mode_index, title in enumerate(('Speed-error mode', 'Power-error mode')):
        axes[mode_index].plot(deviations, results[2 * mode_index], label='ANDES PI input')
        axes[mode_index].plot(deviations, results[2 * mode_index + 1], label='VeraGrid integral rate, KIP=1')
        axes[mode_index].set(ylabel='Error / rate', title=title)
        axes[mode_index].grid(True)
        axes[mode_index].legend(fontsize=8)
    axes[1].set_xlabel('Prescribed deviation (pu)')
    figure.tight_layout()
    figure.savefig(destination / 'error_sign_sweep.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
