"""Compare WTTQA1 PI state derivatives for a prescribed voltage-dip flag."""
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
from VeraGridEngine.Templates.Rms.renewable_controls.wttqa1_torque import build_wttqa1_torque_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Evaluate actual PI residuals with a manually matched input error.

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
    model.Kip.v[:] = 1.0
    model.Temin.v[:] = 0.0
    model.Temax.v[:] = 1.2
    model.PI_xi.v[:] = 0.5
    model.l_update_var(0.0)
    assert not any('dip' in name.lower() for name in model.calls.f_args)
    block: Block = build_wttqa1_torque_template(VarFactory()).block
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
    values[variables['SpeedReferencePu'].uid] = 1.0
    errors: np.ndarray = np.linspace(-0.1, 0.1, 101)
    results: np.ndarray = np.empty((4, errors.size))
    for dip in (0, 1):
        system.REECA1.Volt_dip.v[:] = dip
        values[variables['VoltageDipFlag'].uid] = float(dip)
        for index, error in enumerate(errors):
            # Set equal PI errors directly; physical error conventions are compared separately.
            model.Tsel.v[:] = error
            model.PI_xi.e[:] = 0.0
            model.f_update()
            model.l_check_eq()
            results[2 * dip, index] = float(model.PI_xi.e[0])
            values[variables['GeneratorSpeedPu'].uid] = 1.0 + float(error)
            results[2 * dip + 1, index] = float(equation.eval_uid(values))
    assert np.allclose(results[0], errors) and np.allclose(results[2], errors)
    assert np.allclose(results[1], errors) and np.allclose(results[3], 0.0)
    pd.DataFrame(dict(pi_error=errors, andes_no_dip=results[0], veragrid_no_dip=results[1],
                      andes_dip=results[2], veragrid_dip=results[3])).to_csv(
        destination / 'fault_freeze_sweep.csv', index=False,
    )
    figure, axes = plt.subplots(figsize=(7, 4))
    axes.plot(errors, results[2], label='ANDES during prescribed dip')
    axes.plot(errors, results[3], label='VeraGrid during prescribed dip')
    axes.set(xlabel='Prescribed PI error', ylabel='Integral derivative', title='WTTQA1 torque PI during a dip')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'fault_freeze_sweep.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
