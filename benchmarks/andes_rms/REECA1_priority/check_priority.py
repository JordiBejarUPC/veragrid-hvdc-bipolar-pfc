"""Compare REECA1 reactive-priority current capability after reactive clipping."""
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
from VeraGridEngine.Templates.Rms.renewable_controls.reeca1_current_limit import (
    Reeca1CurrentLimitSettings, Reeca1CurrentPriority, build_reeca1_current_limit_template,
)
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Sweep reactive requests with a prescribed 0.5 pu priority limit.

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
    model.Imax.v[:] = 1.0
    model.Iqmax.v[:] = 0.5
    model.Iqmin.v[:] = -0.5
    model.SWPQ.s0[:] = 1.0
    model.SWPQ.s1[:] = 0.0
    settings: Reeca1CurrentLimitSettings = Reeca1CurrentLimitSettings(
        imax=1.0, priority=Reeca1CurrentPriority.REACTIVE,
        reactive_curve=((0.1, 0.5), (1.2, 0.5)), active_curve=((0.1, 1.0), (1.2, 1.0)),
    )
    block: Block = build_reeca1_current_limit_template(VarFactory(), settings=settings).block
    index: int = next(i for i, var in enumerate(block.algebraic_vars) if var.name.startswith('LimitedActiveCommandPu_'))
    equation: Expr = block.algebraic_eqs[index]
    variables: dict[str, Var] = dict((var.name.rsplit('_', 1)[0], var) for var in equation.get_vars())
    values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
    for parameter, initial in block.event_dict.items():
        if parameter.uid in values and initial.value is not None:
            values[parameter.uid] = float(initial.value)
        else:
            pass
    values[variables['TerminalVoltagePu'].uid] = 1.0
    values[variables['ActiveCommandPu'].uid] = 1.0
    requests: np.ndarray = np.linspace(0.0, 1.0, 101)
    results: np.ndarray = np.empty((3, requests.size))
    for sample, request in enumerate(requests):
        model.IqHL_x.v[:] = request
        model.l_update_var(0.0)
        model.b_update()
        model.s_update_var()
        model.fThld2.v[:] = 0.0
        model.Ipmax.v[:] = 0.0
        model.Ipmax.e[:] = 0.0
        model.g_update()
        results[0, sample] = float(model.IqHL_y.v[0])
        results[1, sample] = float(model.Ipmax.e[0])
        values[variables['ReactiveCommandPu'].uid] = float(request)
        results[2, sample] = -float(equation.eval_uid(values))
    assert np.isclose(results[0, -1], 0.5)
    assert np.isclose(results[1, -1], np.sqrt(0.75))
    assert np.isclose(results[2, -1], 0.0)
    assert np.allclose(results[1, requests <= 0.5], results[2, requests <= 0.5])
    pd.DataFrame(dict(reactive_request=requests, andes_limited_reactive=results[0],
                      andes_active_ceiling=results[1], veragrid_active_output=results[2])).to_csv(
        destination / 'priority_sweep.csv', index=False,
    )
    figure, axes = plt.subplots(figsize=(7, 4))
    axes.plot(requests, results[1], label='ANDES active-current ceiling')
    axes.plot(requests, results[2], label='VeraGrid active output with request 1')
    axes.set(xlabel='Prescribed reactive-current request (pu)', ylabel='Active current (pu)',
             title='REECA1 reactive-priority capability, reactive limit 0.5 pu')
    axes.grid(True)
    axes.legend(fontsize=8)
    figure.tight_layout()
    figure.savefig(destination / 'priority_sweep.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
