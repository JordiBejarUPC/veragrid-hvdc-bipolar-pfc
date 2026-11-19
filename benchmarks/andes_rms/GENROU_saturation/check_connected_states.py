"""Compare connected GENROU state equations on mapped internal-base values."""
from pathlib import Path
import sys
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

# Select the audited local ANDES checkout.
sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.synchronous_machines.genrou_exc_gov_rms_template import get_genrou_rms_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Compare six actual differential equations under prescribed perturbations.

    :return: None.
    """
    plt.switch_backend('Agg')
    destination: Path = Path(__file__).resolve().parent
    system: Any = andes.load(str(destination / 'ieee14_full.xlsx'), default_config=True,
                             setup=False, autogen_stale=False)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    model: Any = system.GENROU
    assert float(model.ue.v[0]) == 1.0
    block: Block = get_genrou_rms_template(VarFactory()).block.children[0]
    names: tuple[str, ...] = ('delta', 'omega', 'e1q', 'e1d', 'e2d', 'e2q')
    mapping: dict[str, str] = dict([
        ('fn', 'fn'), ('omega', 'omega'), ('Tm', 'tm'), ('Te', 'te'), ('M', 'M'), ('D', 'D'),
        ('Vf', 'vf'), ('XadIfd', 'XadIfd'), ('XaqI1q', 'XaqI1q'),
        ('Td0_prime', 'Td10'), ('Tq0_prime', 'Tq10'), ('Td0_2prime', 'Td20'),
        ('Tq0_2prime', 'Tq20'), ('e1q', 'e1q'), ('e1d', 'e1d'), ('e2d', 'e2d'),
        ('e2q', 'e2q'), ('Id', 'Id'), ('Iq', 'Iq'), ('Xl', 'xl'),
        ('Xd_prime', 'xd1'), ('Xq_prime', 'xq1'),
    ])
    variables: dict[str, Var] = dict((var.name, var) for eq in block.state_eqs for var in eq.get_vars())
    values: dict[int, float] = dict((var.uid, float(model.__dict__[mapping[name]].v[0]))
                                    for name, var in variables.items())
    perturbed: dict[str, float] = dict([
        ('omega', 0.01), ('tm', 0.3), ('te', -0.2), ('vf', 0.4), ('XadIfd', -0.1),
        ('XaqI1q', 0.25), ('e1q', 0.15), ('e1d', -0.1), ('e2d', 0.2),
        ('e2q', -0.2), ('Id', 0.1), ('Iq', -0.1),
    ])
    initial: dict[str, float] = dict((name, float(model.__dict__[name].v[0])) for name in perturbed)
    trials: np.ndarray = np.linspace(-0.05, 0.05, 101)
    andes_rates: np.ndarray = np.empty((trials.size, len(names)))
    grid_rates: np.ndarray = np.empty_like(andes_rates)
    for sample in range(trials.size):
        for name, factor in perturbed.items():
            model.__dict__[name].v[0] = initial[name] + factor * trials[sample]
        for name in names:
            model.__dict__[name].e[:] = 0.0
        model.f_update()
        for index in range(len(names)):
            state: Any = model.__dict__[names[index]]
            if state.t_const is None:
                coefficient: float = 1.0
            else:
                coefficient = float(state.t_const.v[0])
            andes_rates[sample, index] = float(state.e[0] / coefficient)
        for name, variable in variables.items():
            values[variable.uid] = float(model.__dict__[mapping[name]].v[0])
        for index, equation in enumerate(block.state_eqs):
            grid_rates[sample, index] = float(equation.eval_uid(values))
    differences: np.ndarray = grid_rates - andes_rates
    assert np.max(np.abs(differences)) < 1e-12
    rows: list[dict[str, float | str]] = list()
    for sample in range(trials.size):
        for index in range(len(names)):
            rows.append(dict(perturbation=float(trials[sample]), state=names[index],
                             andes_rate=float(andes_rates[sample, index]),
                             veragrid_rate=float(grid_rates[sample, index]),
                             difference=float(differences[sample, index])))
    pd.DataFrame(rows).to_csv(destination / 'connected_state_rates.csv', index=False)
    figure, axes = plt.subplots(3, 2, figsize=(10, 9), sharex=True)
    for index in range(len(names)):
        axis: Any = axes[index // 2, index % 2]
        axis.plot(trials, andes_rates[:, index], label='ANDES')
        axis.plot(trials, grid_rates[:, index], linestyle='--', label='VeraGrid')
        axis.set(title=names[index], ylabel='Derivative')
        axis.grid(True)
    axes[0, 0].legend()
    axes[2, 0].set_xlabel('Prescribed perturbation scale')
    axes[2, 1].set_xlabel('Prescribed perturbation scale')
    figure.suptitle('Connected GENROU differential equations: mapped internal values')
    figure.tight_layout()
    figure.savefig(destination / 'connected_state_rates.png', dpi=160)
    plt.close(figure)
    print('Maximum absolute derivative difference:', float(np.max(np.abs(differences))))


if __name__ == '__main__':
    main()
else:
    pass
