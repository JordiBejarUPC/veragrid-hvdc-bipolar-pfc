"""Compare generated REPCA and ANDES plant-power filter derivatives."""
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
from VeraGridEngine.Templates.Rms.renewable_controls.repca import build_repca_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Sweep prescribed plant power at matched filter state, gain and time.

    :return: None.
    """
    plt.switch_backend('Agg')
    destination: Path = Path(__file__).resolve().parent
    source: Path = destination.parent / 'REECB_limit/ieee14_reecb1.json'
    system: Any = andes.load(str(source), default_config=True, setup=False, autogen_stale=False)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    model: Any = system.REPCA1
    model.Tp.v[:] = 1.0
    model.s4_y.v[:] = 0.8
    block: Block = build_repca_template(VarFactory()).block
    index: int = next(i for i, var in enumerate(block.state_vars) if var.name.startswith('ctrl.firstOrder1.y_'))
    equation: Expr = block.state_eqs[index]
    variables: dict[str, Var] = dict((var.name.rsplit('_', 1)[0], var) for var in equation.get_vars())
    values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
    values[variables['ctrl.firstOrder1.y'].uid] = 0.8
    values[variables['ctrl.firstOrder1.k'].uid] = 1.0
    values[variables['ctrl.firstOrder1.T'].uid] = 1.0
    p_input: Var = next(var for var in block.in_vars if var.name.startswith('ctrl.PRegPu_'))
    assert p_input.uid not in set(var.uid for var in equation.get_vars())
    power: np.ndarray = np.linspace(0.5, 1.1, 121)
    results: np.ndarray = np.empty((2, power.size))
    for sample, value in enumerate(power):
        model.Pline.v[:] = value
        model.s4_y.e[:] = 0.0
        model.f_update()
        results[0, sample] = float(model.s4_y.e[0] / model.Tp.v[0])
        values[p_input.uid] = float(value)
        results[1, sample] = float(equation.eval_uid(values))
    assert np.allclose(results[0], power - 0.8)
    assert np.allclose(results[1], 0.0)
    pd.DataFrame(dict(measured_power=power, andes_filter_rate=results[0],
                      generated_repca_filter_rate=results[1])).to_csv(destination / 'power_filter_sweep.csv', index=False)
    figure, axes = plt.subplots(figsize=(7, 4))
    axes.plot(power, results[0], label='ANDES REPCA1 power filter')
    axes.plot(power, results[1], label='Generated VeraGrid REPCA filter')
    axes.set(xlabel='Prescribed measured plant power (pu)', ylabel='Filter derivative (pu/s)',
             title='Plant power filter at state 0.8 and time constant 1 s')
    axes.grid(True)
    axes.legend(fontsize=8)
    figure.tight_layout()
    figure.savefig(destination / 'power_filter_sweep.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
