"""Compare built GovHydro4 damping with the related ANDES HYGOV4 term."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.governors.gov_hydro4 import build_gov_hydro4_template, GovHydro4Parameters, GovHydro4TurbineKind
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Evaluate the actual output residual with prescribed zero hydraulic power.

    :return: None.
    """
    plt.switch_backend('Agg')
    block: Block = build_gov_hydro4_template(VarFactory(), parameters=GovHydro4Parameters(
        model=GovHydro4TurbineKind.simple, dturb=0.1,
    )).block.children[0]
    equation: Expr = next(item for item in block.algebraic_eqs
                          if any(v.name.startswith('PmPu_') for v in item.get_vars()))
    variables: dict[str, Var] = dict((v.name.rsplit('_GovHydro4', 1)[0], v) for v in equation.get_vars())
    values: dict[int, float] = dict((v.uid, 0.0) for v in variables.values())
    values[variables['GovHydro4.at'].uid] = 1.0
    values[variables['GovHydro4.mwbase'].uid] = 100.0
    values[variables['GovHydro4.dturb'].uid] = 0.1
    values[variables['TurbineHeadPu'].uid] = 1.0
    values[variables['SpeedDeviationPu'].uid] = 0.01
    actual: float = -float(equation.eval_uid(values))
    gates: np.ndarray = np.linspace(0.0, 1.0, 101)
    built: np.ndarray = np.full_like(gates, actual)
    andes_term: np.ndarray = -0.1 * 0.01 * gates
    assert np.isclose(actual, -0.001)
    assert np.isclose(andes_term[50], -0.0005)
    assert not any(v.name.startswith('GateOpeningPu_') for v in equation.get_vars())
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(gate_pu=gates, built_output_damping_pu=built,
                      andes_hygov4_damping_expression_pu=andes_term)).to_csv(
        destination / 'damping_sweep.csv', index=False,
    )
    figure, axes = plt.subplots(figsize=(8, 4.5))
    axes.plot(gates, built, label='Built GovHydro4 damping')
    axes.plot(gates, andes_term, label='ANDES HYGOV4 damping expression')
    axes.set(xlabel='Gate opening (pu)', ylabel='Damping contribution (pu)',
             title='Turbine damping with speed deviation 0.01 and Dturb 0.1')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'damping_sweep.png', dpi=160)
    plt.close(figure)
    print('GovHydro4 damping:', actual, 'ANDES expression at gate 0.5:', andes_term[50])


if __name__ == '__main__':
    main()
else:
    pass
