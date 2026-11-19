"""Compare actual REECA1 reactive injection before final current limiting."""
from pathlib import Path
import sys
from typing import Any

# Use the audited local ANDES checkout.
sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.renewable_controls.reeca1_voltage_support import (
    Reeca1VoltageSupportSettings, build_reeca1_voltage_support_template,
)
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Sweep equal voltage-error signals during a prescribed dip.

    :return: None.
    """
    plt.switch_backend('Agg')
    destination: Path = Path(__file__).resolve().parent
    case: Path = destination.parent / 'WTARA1_initial_pitch/ieee14_wt3.xlsx'
    system: Any = andes.load(str(case), default_config=True, setup=False, autogen_stale=False)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    model: Any = system.REECA1
    model.Kqv.v[:] = 2.0
    model.Volt_dip.v[:] = 1.0
    model.fThld.v[:] = 0.0
    settings: Reeca1VoltageSupportSettings = Reeca1VoltageSupportSettings(kqv=2.0, iql1=-0.2, iqh1=0.2)
    block: Block = build_reeca1_voltage_support_template(VarFactory(), settings=settings).block
    index: int = next(i for i, var in enumerate(block.algebraic_vars) if var.name.startswith('FaultReactiveCurrentPu_'))
    equation: Expr = block.algebraic_eqs[index]
    variables: dict[str, Var] = dict((var.name.rsplit('_', 1)[0], var) for var in equation.get_vars())
    values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
    for parameter, initial in block.event_dict.items():
        if parameter.uid in values and initial.value is not None:
            values[parameter.uid] = float(initial.value)
        else:
            pass
    values[variables['TerminalVoltagePu'].uid] = 0.8
    values[variables['ReferenceVoltagePu'].uid] = 1.0
    errors: np.ndarray = np.linspace(-0.4, 0.4, 161)
    results: np.ndarray = np.empty((2, errors.size))
    for index, error in enumerate(errors):
        model.dbV_y.v[:] = error
        model.Iqinj.v[:] = 0.0
        model.Iqinj.e[:] = 0.0
        model.g_update()
        results[0, index] = float(model.Iqinj.e[0])
        values[variables['FilteredVoltagePu'].uid] = 1.0 - float(error)
        results[1, index] = -float(equation.eval_uid(values))
    assert np.allclose(results[0], 2.0 * errors)
    assert np.allclose(results[1], np.clip(2.0 * errors, -0.2, 0.2))
    pd.DataFrame(dict(voltage_error=errors, andes_injection=results[0], veragrid_injection=results[1])).to_csv(
        destination / 'injection_sweep.csv', index=False,
    )
    figure, axes = plt.subplots(figsize=(7, 4))
    axes.plot(errors, results[0], label='ANDES injection before total limit')
    axes.plot(errors, results[1], label='VeraGrid injection before total limit')
    axes.set(xlabel='Prescribed post-deadband voltage error (pu)', ylabel='Reactive injection (pu)',
             title='REECA1 fault injection with individual limits ±0.2')
    axes.grid(True)
    axes.legend(fontsize=8)
    figure.tight_layout()
    figure.savefig(destination / 'injection_sweep.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
