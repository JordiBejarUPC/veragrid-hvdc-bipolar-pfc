"""Compare REPCA1 PI responses during a prescribed voltage freeze."""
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
from VeraGridEngine.Templates.Rms.renewable_controls.repca1_reactive_plant import build_repca1_reactive_plant_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Evaluate frozen PI behavior for prescribed retained and live errors.

    :return: None.
    """
    plt.switch_backend('Agg')
    destination: Path = Path(__file__).resolve().parent
    case: Path = destination.parent / 'REECB_limit/ieee14_reecb1.json'
    system: Any = andes.load(str(case), default_config=True, setup=False, autogen_stale=False)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    model: Any = system.REPCA1
    model.Kp.v[:] = 1.0
    model.Ki.v[:] = 1.0
    model.s2_xi.v[:] = 0.3
    # Capture the pre-fault error through ANDES's actual VarHold service.
    model.zf.v[:] = 0.0
    model.enf.v[:] = 0.1
    model.eHld.v[:] = model.eHld.check()
    model.zf.v[:] = 1.0
    block: Block = build_repca1_reactive_plant_template(VarFactory()).block
    state_index: int = next(i for i, var in enumerate(block.state_vars) if var.name.startswith('PlantReactiveIntegral_'))
    algebraic_index: int = next(i for i, var in enumerate(block.algebraic_vars) if var.name.startswith('PlantReactiveCommandPu_'))
    derivative: Expr = block.state_eqs[state_index]
    command: Expr = block.algebraic_eqs[algebraic_index]
    variables: dict[str, Var] = dict((var.name.rsplit('_', 1)[0], var)
                                    for equation in (derivative, command) for var in equation.get_vars())
    values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
    for parameter, initial in block.event_dict.items():
        if parameter.uid in values and initial.value is not None:
            values[parameter.uid] = float(initial.value)
        else:
            pass
    values[variables['PlantReactiveIntegral'].uid] = 0.3
    values[variables['FilteredPlantReactivePowerPu'].uid] = 0.0
    values[variables['MonitoredVoltagePu'].uid] = 0.4
    errors: np.ndarray = np.linspace(-0.2, 0.2, 81)
    results: np.ndarray = np.empty((4, errors.size))
    for index, error in enumerate(errors):
        model.enf.v[:] = error
        model.eHld.v[:] = model.eHld.check()
        model.s2_ys.v[:] = 0.4
        model.s2_y.v[:] = 0.4
        model.s2_xi.e[:] = 0.0
        model.f_update()
        results[0, index] = float(model.s2_xi.e[0])
        model.s2_ys.v[:] = 0.0
        model.s2_ys.e[:] = 0.0
        model.g_update()
        results[1, index] = float(model.s2_ys.e[0])
        values[variables['PlantReactiveOrderPu'].uid] = float(error)
        values[variables['PlantReactiveCommandPu'].uid] = 0.0
        results[2, index] = float(derivative.eval_uid(values))
        results[3, index] = -float(command.eval_uid(values))
    assert np.allclose(results[0], 0.1)
    assert np.allclose(results[1], 0.4)
    assert np.allclose(results[2], 0.0)
    assert np.allclose(results[3], 0.3 + errors)
    pd.DataFrame(dict(live_error=errors, andes_integral_rate=results[0], andes_pi_sum=results[1],
                      veragrid_integral_rate=results[2], veragrid_pi_command=results[3])).to_csv(
        destination / 'freeze_sweep.csv', index=False,
    )
    figure, axes = plt.subplots(2, 1, figsize=(7, 6), sharex=True)
    for index, label in enumerate(('Integrator rate', 'PI sum / command')):
        axes[index].plot(errors, results[index], label='ANDES')
        axes[index].plot(errors, results[index + 2], label='VeraGrid')
        axes[index].set_ylabel(label)
        axes[index].grid(True)
        axes[index].legend()
    axes[0].set_title('REPCA1 freeze with pre-fault error 0.1')
    axes[1].set_xlabel('Prescribed live error')
    figure.tight_layout()
    figure.savefig(destination / 'freeze_sweep.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
