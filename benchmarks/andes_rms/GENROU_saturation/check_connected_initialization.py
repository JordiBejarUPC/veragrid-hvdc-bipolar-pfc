"""Compare connected GENROU initialization against an ANDES power flow."""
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
    """Evaluate VeraGrid initial expressions at five ANDES operating points.

    :return: None.
    """
    plt.switch_backend('Agg')
    destination: Path = Path(__file__).resolve().parent
    system: Any = andes.load(str(destination / 'ieee14_full.xlsx'), default_config=True,
                             setup=False, autogen_stale=False)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    model: Any = system.GENROU
    block: Block = get_genrou_rms_template(VarFactory()).block.children[0]
    mapping: dict[str, str] = dict([
        ('Vm', 'v'), ('Va', 'a'), ('Vd', 'vd'), ('Vq', 'vq'), ('Pg', 'Pe'), ('Qg', 'Qe'),
        ('Te', 'te'), ('Tm', 'tm'), ('Vf', 'vf'), ('Ra', 'ra'), ('Xd', 'xd'), ('Xq', 'xq'),
        ('Xd_prime', 'xd1'), ('Xq_prime', 'xq1'), ('Xd_2prime', 'xd2'), ('Xq_2prime', 'xq2'),
        ('Xl', 'xl'),
    ])
    variables: dict[str, Var] = dict((var.name, var) for eq in block.init_eqs.values() for var in eq.get_vars())
    rows: list[dict[str, str | int | float]] = list()
    for machine in range(model.n):
        assert float(model.ue.v[machine]) == 1.0
        values: dict[int, float] = dict((var.uid, float(model.__dict__[mapping.get(name, name)].v[machine]))
                                       for name, var in variables.items())
        for variable, expression in block.init_eqs.items():
            andes_name: str = mapping.get(variable.name, variable.name)
            target: Any = model.__dict__.get(andes_name, None)
            assert target is not None
            andes_value: float = float(target.v[machine])
            grid_value: float = float(expression.eval_uid(values))
            rows.append(dict(machine=machine + 1, variable=variable.name, andes_value=andes_value,
                             veragrid_initial_expression=grid_value, difference=grid_value - andes_value))
    frame: pd.DataFrame = pd.DataFrame(rows)
    maximum: float = float(np.max(np.abs(frame['difference'].to_numpy())))
    assert model.n == 5
    assert maximum < 1e-12
    frame.to_csv(destination / 'connected_initialization.csv', index=False)
    frame['absolute_difference'] = np.abs(frame['difference'].to_numpy())
    grouped: pd.Series = frame.groupby('variable')['absolute_difference'].max()
    figure, axes = plt.subplots(figsize=(10, 5))
    axes.bar(grouped.index, grouped.to_numpy())
    axes.set_yscale('symlog', linthresh=1e-17)
    axes.set(ylabel='Maximum absolute difference',
             title='Connected GENROU initial expressions at ANDES operating points')
    axes.tick_params(axis='x', rotation=60)
    axes.grid(True, axis='y')
    figure.tight_layout()
    figure.savefig(destination / 'connected_initialization.png', dpi=160)
    plt.close(figure)
    print('Machines:', model.n, 'initial values:', len(frame), 'maximum difference:', maximum)


if __name__ == '__main__':
    main()
else:
    pass
