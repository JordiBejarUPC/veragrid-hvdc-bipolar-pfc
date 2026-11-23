"""Compare built LCFB1 and TurbLCFB1 correction-limit placement."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.governors.lcfb1 import build_lcfb1_template, TurbineLoadControllerParameters
from VeraGridEngine.Templates.Rms.governors.turb_lcfb1 import build_turb_l_c_f_b1_template, TurbLCFB1Parameters
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Sweep integral memory while holding a matched positive error and gain.

    :return: None.
    """
    plt.switch_backend('Agg')
    standard: Block = build_lcfb1_template(
        VarFactory(), parameters=TurbineLoadControllerParameters(
            error_limit=0.2, proportional_gain=1.0, integral_gain=1.0, correction_limit=0.05,
        ),
    ).block
    cgmes: Block = build_turb_l_c_f_b1_template(
        VarFactory(), parameters=TurbLCFB1Parameters(emax=0.2, kp=1.0, ki=1.0, irmax=0.05, pbf=True),
    ).block
    standard_eq: Expr = next(equation for equation in standard.algebraic_eqs
                             if any(v.name.startswith('ReferenceCorrectionPu_') for v in equation.get_vars())
                             and any(v.name.startswith('IntegralMemoryPu_') for v in equation.get_vars()))
    cgmes_eq: Expr = next(equation for equation in cgmes.algebraic_eqs
                          if any(v.name.startswith('PrefPu_') for v in equation.get_vars()))
    first: dict[str, Var] = dict((v.name.rsplit('_LCFB1', 1)[0], v) for v in standard_eq.get_vars())
    second: dict[str, Var] = dict((v.name.rsplit('_TurbLCFB1', 1)[0], v) for v in cgmes_eq.get_vars())
    first_values: dict[int, float] = dict((v.uid, 0.0) for v in first.values())
    second_values: dict[int, float] = dict((v.uid, 0.0) for v in second.values())
    first_values[first['KP'].uid] = 1.0
    first_values[first['LRMAX'].uid] = 0.05
    first_values[first['LimitedErrorPu'].uid] = 0.1
    second_values[second['TurbLCFB1.kp'].uid] = 1.0
    second_values[second['TurbLCFB1.irmax'].uid] = 0.05
    second_values[second['TurbLCFB1.pbf'].uid] = 1.0
    second_values[second['LimitedErrorPu'].uid] = 0.1
    memory: np.ndarray = np.linspace(-0.05, 0.05, 201)
    standard_output: np.ndarray = np.empty_like(memory)
    cgmes_output: np.ndarray = np.empty_like(memory)
    # Outputs are fixed to zero so the negative algebraic residual is the computed reference.
    for index in range(memory.size):
        first_values[first['IntegralMemoryPu'].uid] = float(memory[index])
        second_values[second['LoadControlIntegralPu'].uid] = float(memory[index])
        standard_output[index] = -float(standard_eq.eval_uid(first_values))
        cgmes_output[index] = -float(cgmes_eq.eval_uid(second_values))
    assert np.allclose(standard_output, np.clip(0.1 + memory, -0.05, 0.05))
    assert np.allclose(cgmes_output, np.clip(0.05 + memory, -0.05, 0.05))
    assert np.isclose(standard_output[0], 0.05) and np.isclose(cgmes_output[0], 0.0)
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(integral_memory=memory, lcfb1_correction=standard_output,
                      turb_lcfb1_correction=cgmes_output)).to_csv(destination / 'correction_sweep.csv', index=False)
    figure, axes = plt.subplots(figsize=(8, 4.5))
    axes.plot(memory, standard_output, label='LCFB1 built output')
    axes.plot(memory, cgmes_output, label='TurbLCFB1 built output')
    axes.set(xlabel='Integral memory (pu)', ylabel='Reference correction (pu)',
             title='LCFB1 correction with proportional term +0.1 and limit ±0.05')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'correction_sweep.png', dpi=160)
    plt.close(figure)
    print('At integral memory -0.05:', standard_output[0], cgmes_output[0])


if __name__ == '__main__':
    main()
else:
    pass
