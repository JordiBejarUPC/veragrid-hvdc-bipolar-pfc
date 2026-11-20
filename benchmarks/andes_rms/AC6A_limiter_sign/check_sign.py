"""Compare actual CGMES AC6A field-limiter filter derivatives."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.excitation_systems.exc_ac6a import build_exc_a_c6_a_template
from VeraGridEngine.Templates.Rms.excitation_systems.exc_ieee_ac6a import build_exc_i_e_e_e_a_c6_a_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def sweep(block: Block, state_prefix: str, samples: np.ndarray) -> np.ndarray:
    """Evaluate a selected built filter-state equation at common inputs.

    :param block: Actual exciter block to inspect.
    :param state_prefix: Prefix identifying its field-limiter filter state.
    :param samples: Exciter voltages in per unit.
    :return: Filter-state derivatives for each voltage.
    """
    index: int = next(position for position, variable in enumerate(block.state_vars)
                      if variable.name.startswith(state_prefix))
    equation: Expr = block.state_eqs[index]
    variables: dict[str, Var] = dict((variable.name.rsplit('_', 1)[0], variable)
                                     for variable in equation.get_vars())
    values: dict[int, float] = dict((variable.uid, 0.0) for variable in variables.values())
    settings: dict[str, float] = dict(KE=1.6, KD=1.91, IfdPu=1.0, TH=0.08,
                                     VFELIM=19.0, VE1=7.4, VE2=5.55,
                                     SEVE1=0.214, SEVE2=0.044)
    for name, variable in variables.items():
        if name in settings:
            values[variable.uid] = settings[name]
        else:
            pass
    result: np.ndarray = np.empty_like(samples)
    for sample in range(samples.size):
        values[variables['VePu'].uid] = float(samples[sample])
        result[sample] = float(equation.eval_uid(values))
    return result


def main() -> None:
    """Save the common-input symbolic derivative sweep and figure.

    :return: None.
    """
    plt.switch_backend('Agg')
    samples: np.ndarray = np.linspace(1.0, 10.0, 181)
    first: np.ndarray = sweep(build_exc_a_c6_a_template(VarFactory()).block,
                               'FieldLimiterLeadLagPuState_', samples)
    second: np.ndarray = sweep(build_exc_i_e_e_e_a_c6_a_template(VarFactory()).block,
                                'FieldLimiterPuState_', samples)
    assert np.allclose(first, -second, rtol=1e-11, atol=1e-11)
    assert first[0] < 0.0 and second[0] > 0.0
    assert first[-1] > 0.0 and second[-1] < 0.0
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(exciter_voltage_pu=samples, exc_ac6a_filter_rate=first,
                      exc_ieee_ac6a_filter_rate=second)).to_csv(
        destination / 'limiter_filter_sweep.csv', index=False,
    )
    figure, axes = plt.subplots(figsize=(8, 4.5))
    axes.plot(samples, first, label='ExcAC6A actual state derivative')
    axes.plot(samples, second, label='ExcIEEEAC6A actual state derivative')
    axes.axhline(0.0, color='black', linewidth=0.7)
    axes.set(xlabel='Exciter voltage (pu)', ylabel='Limiter filter-state derivative (pu/s)',
             title='AC6A limiter filters at identical inputs and zero memory')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'limiter_filter_sweep.png', dpi=160)
    plt.close(figure)
    print('At Ve = 10:', first[-1], second[-1])


if __name__ == '__main__':
    main()
else:
    pass
