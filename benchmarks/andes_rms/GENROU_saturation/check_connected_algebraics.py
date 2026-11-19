"""Compare mapped algebraic residuals of connected GENROU implementations."""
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
from VeraGridEngine.Utils.Symbolic.symbolic import Var


def main() -> None:
    """Compare the built scalar constraints under mapped internal values.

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
    mapping: dict[str, str] = dict([
        ('Vm', 'v'), ('Va', 'a'), ('Vd', 'vd'), ('Vq', 'vq'), ('Pg', 'Pe'), ('Qg', 'Qe'),
        ('Te', 'te'), ('Ra', 'ra'), ('Xd', 'xd'), ('Xq', 'xq'), ('Xd_prime', 'xd1'),
        ('Xq_prime', 'xq1'), ('Xd_2prime', 'xd2'), ('Xq_2prime', 'xq2'), ('Xl', 'xl'),
    ])
    variables: dict[str, Var] = dict((var.name, var) for eq in block.algebraic_eqs for var in eq.get_vars())
    names: list[str] = list(var.name for var in block.algebraic_vars)
    states: dict[str, float] = dict([
        ('delta', 0.1), ('v', 0.02), ('a', -0.03), ('vd', 0.1), ('vq', -0.1),
        ('Id', 0.2), ('Iq', -0.15), ('Pe', 0.2), ('Qe', -0.1), ('psid', 0.15),
        ('psiq', -0.1), ('te', 0.1), ('psi2d', 0.15), ('psi2q', -0.12),
        ('psi2', 0.08), ('Se', 0.02), ('XadIfd', 0.2), ('XaqI1q', -0.15),
        ('e1q', 0.1), ('e1d', -0.1), ('e2d', 0.12), ('e2q', -0.12),
    ])
    initial: dict[str, float] = dict((name, float(model.__dict__[name].v[0])) for name in states)
    trials: np.ndarray = np.linspace(-0.05, 0.05, 101)
    andes_residuals: np.ndarray = np.empty((trials.size, len(names)))
    veragrid: np.ndarray = np.empty_like(andes_residuals)
    values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
    for sample in range(trials.size):
        for name, factor in states.items():
            model.__dict__[name].v[0] = initial[name] + factor * trials[sample]
        model.l_update_var(0.0)
        for name in names:
            andes_name: str = mapping.get(name, name)
            model.__dict__[andes_name].e[:] = 0.0
        model.g_update()
        for index, name in enumerate(names):
            andes_name = mapping.get(name, name)
            andes_residuals[sample, index] = float(model.__dict__[andes_name].e[0])
        for name, variable in variables.items():
            if name == 'psi2_diag_ref':
                values[variable.uid] = float(model.psi2.v[0])
            elif name == 'Se_diag_ref':
                values[variable.uid] = float(model.Se.v[0])
            else:
                andes_name = mapping.get(name, name)
                values[variable.uid] = float(model.__dict__[andes_name].v[0])
        for index, equation in enumerate(block.algebraic_eqs):
            veragrid[sample, index] = float(equation.eval_uid(values))
    differences: np.ndarray = veragrid - andes_residuals
    maximum: np.ndarray = np.max(np.abs(differences), axis=0)
    print('Maximum differences by constraint:', dict(zip(names, maximum)))
    assert np.max(maximum) < 1e-12
    rows: list[dict[str, float | str]] = list()
    for sample in range(trials.size):
        for index in range(len(names)):
            rows.append(dict(perturbation=float(trials[sample]), constraint=names[index],
                             andes_residual=float(andes_residuals[sample, index]),
                             veragrid_residual=float(veragrid[sample, index]),
                             difference=float(differences[sample, index])))
    pd.DataFrame(rows).to_csv(destination / 'connected_algebraic_residuals.csv', index=False)
    figure, axes = plt.subplots(figsize=(10, 5))
    axes.bar(names, maximum)
    axes.set_yscale('symlog', linthresh=1e-17)
    axes.set(ylabel='Maximum absolute residual difference',
             title='Connected GENROU mapped algebraic residuals')
    axes.tick_params(axis='x', rotation=60)
    axes.grid(True, axis='y')
    figure.tight_layout()
    figure.savefig(destination / 'connected_algebraic_residuals.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
