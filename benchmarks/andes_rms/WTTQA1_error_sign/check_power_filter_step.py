"""Compare WTTQA1 instantaneous versus filtered power PI inputs on a step."""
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
from VeraGridEngine.Templates.Rms.renewable_controls.wttqa1_torque import (
    Wttqa1TorqueMode, Wttqa1TorqueSettings, build_wttqa1_torque_template,
)
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Evaluate a prescribed step with an independently advanced filter state.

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
    model.SWT.s0[:] = 0.0
    model.SWT.s1[:] = 1.0
    model.Tp.v[:] = 0.1
    model.wg.v[:] = 1.0
    model.Pref0.v[:] = 0.8
    settings: Wttqa1TorqueSettings = Wttqa1TorqueSettings(kip=1.0, tp=0.1, mode=Wttqa1TorqueMode.POWER_ERROR)
    block: Block = build_wttqa1_torque_template(VarFactory(), settings=settings).block
    filter_index: int = next(i for i, var in enumerate(block.state_vars) if var.name.startswith('FilteredElectricalPowerPu_'))
    integral_index: int = next(i for i, var in enumerate(block.state_vars) if var.name.startswith('TorqueIntegral_'))
    equations: tuple[Expr, Expr] = (block.state_eqs[filter_index], block.state_eqs[integral_index])
    variables: dict[str, Var] = dict((var.name.rsplit('_', 1)[0], var)
                                    for equation in equations for var in equation.get_vars())
    values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
    for parameter, initial in block.event_dict.items():
        if parameter.uid in values and initial.value is not None:
            values[parameter.uid] = float(initial.value)
        else:
            pass
    values[variables['TorqueIntegral'].uid] = 0.5
    values[variables['InitialPowerReferencePu'].uid] = 0.8
    values[variables['GeneratorSpeedPu'].uid] = 1.0
    times: np.ndarray = np.arange(101, dtype=float) * 0.01
    results: np.ndarray = np.empty((5, len(times)))
    filtered: float = 0.8
    for index, t in enumerate(times):
        power: float = 1.0 if t >= 0.2 else 0.8
        if index > 0:
            # Advance the shared first-order filter by backward Euler.
            filtered = (filtered + 0.1 * power) / 1.1
        else:
            pass
        model.Pe.v[:] = power
        model.s1_y.v[:] = filtered
        model.Tsel.v[:] = 0.0
        model.Tsel.e[:] = 0.0
        model.s1_y.e[:] = 0.0
        model.f_update()
        model.g_update()
        values[variables['ElectricalPowerPu'].uid] = power
        values[variables['FilteredElectricalPowerPu'].uid] = filtered
        results[0, index] = filtered
        results[1, index] = float(model.s1_y.e[0] / model.Tp.v[0])
        results[2, index] = float(equations[0].eval_uid(values))
        results[3, index] = float(model.Tsel.e[0])
        results[4, index] = -float(equations[1].eval_uid(values))
    assert np.allclose(results[1], results[2])
    assert np.isclose(results[3, 20], 0.2)
    assert np.isclose(results[4, 20], 0.2 / 11.0)
    pd.DataFrame(dict(time_s=times, filtered_power=results[0], andes_filter_rate=results[1],
                      veragrid_filter_rate=results[2], andes_pi_input=results[3],
                      negative_veragrid_pi_rate=results[4])).to_csv(destination / 'power_filter_step.csv', index=False)
    figure, axes = plt.subplots(figsize=(7, 4))
    axes.plot(times, results[3], label='ANDES selector error')
    axes.plot(times, results[4], label='Negative VeraGrid integral rate')
    axes.axvline(0.2, color='black', linewidth=0.7)
    axes.set(xlabel='Time (s)', ylabel='PI error after sign alignment', title='WTTQA1 prescribed power step')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'power_filter_step.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
