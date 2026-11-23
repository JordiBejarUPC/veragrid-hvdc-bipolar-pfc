"""Compare CGMES ExcST1A and ANDES ESST1A input feedback equations."""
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
from VeraGridEngine.Templates.Rms.excitation_systems.exc_st1a import ExcST1AParameters, build_exc_s_t1_a_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Evaluate matched prescribed feedback at the voltage-error stage.

    :return: None.
    """
    plt.switch_backend('Agg')
    destination: Path = Path(__file__).resolve().parent
    system: Any = andes.load(str(destination / 'ieee14_esst1a.xlsx'), default_config=True,
                             setup=False, autogen_stale=False)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    model: Any = system.ESST1A
    model.vref.v[:] = 1.3
    model.LG_y.v[:] = 1.0
    model.WF_y.v[:] = 0.1
    model.SG.v[:] = 0.0
    model.UEL.v[:] = 0.0
    model.Vs.v[:] = 0.0
    model.vi.v[:] = 0.0
    model.vi.e[:] = 0.0
    model.g_update()
    andes_input: float = float(model.vi.e[0])
    assert np.isclose(andes_input, 0.2)
    settings: ExcST1AParameters = ExcST1AParameters(kf=2.0, tf=1.0)
    block: Block = build_exc_s_t1_a_template(VarFactory(), parameters=settings).block
    error_var: Var = next(var for var in block.algebraic_vars if var.name.startswith('VoltageErrorPu_'))
    input_var: Var = next(var for var in block.algebraic_vars if var.name.startswith('RegulatorInputPu_'))
    error_eq: Expr = block.algebraic_eqs[block.algebraic_vars.index(error_var)]
    input_eq: Expr = block.algebraic_eqs[block.algebraic_vars.index(input_var)]
    variables: dict[str, Var] = dict((var.name.rsplit('_', 1)[0], var)
                                    for group in (error_eq.get_vars(), input_eq.get_vars()) for var in group)
    values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
    values[variables['UsRefPu'].uid] = 1.3
    values[variables['CompensatedVoltagePu'].uid] = 1.0
    values[variables['FeedbackPu'].uid] = 0.1
    values[variables['VIMIN'].uid] = -999.0
    values[variables['VIMAX'].uid] = 999.0
    error: float = -float(error_eq.eval_uid(values))
    assert np.isclose(error, 0.2)
    values[variables['VoltageErrorPu'].uid] = error
    gains: np.ndarray = np.linspace(0.0, 3.0, 121)
    result: np.ndarray = np.empty_like(gains)
    for sample in range(gains.size):
        values[variables['KF'].uid] = float(gains[sample])
        result[sample] = -float(input_eq.eval_uid(values))
    assert np.allclose(result, 0.2 - 0.1 * gains)
    assert np.isclose(result[80], 0.0)
    pd.DataFrame(dict(kf=gains, veragrid_regulator_input=result,
                      andes_voltage_error=np.full_like(gains, andes_input))).to_csv(
        destination / 'feedback_sweep.csv', index=False,
    )
    figure, axes = plt.subplots(figsize=(8, 4.5))
    axes.plot(gains, result, label='CGMES ExcST1A built regulator input')
    axes.plot(gains, np.full_like(gains, andes_input), label='ANDES ESST1A voltage-error residual')
    axes.set(xlabel='CGMES KF parameter', ylabel='Regulator input (pu)',
             title='ExcST1A feedback subtraction at fixed feedback signal')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'feedback_sweep.png', dpi=160)
    plt.close(figure)
    print('At KF=2 and feedback 0.1: ANDES', andes_input, 'CGMES', result[80])


if __name__ == '__main__':
    main()
else:
    pass
