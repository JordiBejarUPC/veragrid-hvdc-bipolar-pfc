"""Evaluate the actual PSS5 output residual around its configured limits."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.power_system_stabilizers.pss5 import build_pss5_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def sweep(adaptive: bool, requests: np.ndarray) -> np.ndarray:
    """Evaluate one constructed selector branch at fixed measured power.

    :param adaptive: Whether to enable the PSS5 adaptation branch.
    :param requests: Prescribed phase outputs in pu.
    :return: Stabilizer outputs obtained from the symbolic residual.
    """
    block: Block = build_pss5_template(VarFactory(), vadat=adaptive).block
    equation: Expr = next(item for item in block.algebraic_eqs
                          if any(variable.name.startswith('VsPu_') for variable in item.get_vars()))
    variables: dict[str, Var] = dict((variable.name.rsplit('_', 1)[0], variable)
                                     for variable in equation.get_vars())
    values: dict[int, float] = dict((variable.uid, 0.0) for variable in variables.values())
    settings: dict[str, float] = dict([('Pss5.vsmn', -0.1), ('Pss5.vsmx', 0.1),
                                     ('Pss5.kpss', 1.0), ('Pss5.pmm', 0.25),
                                     ('MeasuredPowerPu', 0.5)])
    for name, variable in variables.items():
        if name in settings:
            values[variable.uid] = settings[name]
        else:
            pass
    result: np.ndarray = np.empty_like(requests)
    for sample in range(requests.size):
        values[variables['Phase2Pu'].uid] = float(requests[sample])
        result[sample] = -float(equation.eval_uid(values))
    return result


def main() -> None:
    """Save the symbolic sweep and check zero and saturated requests.

    :return: None.
    """
    plt.switch_backend('Agg')
    requests: np.ndarray = np.linspace(-0.2, 0.2, 401)
    enabled: np.ndarray = sweep(True, requests)
    disabled: np.ndarray = sweep(False, requests)
    assert np.isclose(enabled[200], 0.05)
    assert np.isclose(enabled[-1], 0.15)
    assert np.isclose(disabled[200], 0.0)
    assert np.isclose(disabled[-1], 0.1)
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(phase_request_pu=requests, adaptation_enabled_pu=enabled,
                      adaptation_disabled_pu=disabled)).to_csv(
        destination / 'adaptation_sweep.csv', index=False,
    )
    figure, axes = plt.subplots(figsize=(8, 4.5))
    axes.plot(requests, enabled, label='Adaptation enabled')
    axes.plot(requests, disabled, label='Adaptation disabled')
    axes.axhline(0.1, color='black', linestyle='--', linewidth=0.7, label='Configured upper clip')
    axes.axhline(-0.1, color='black', linestyle='--', linewidth=0.7)
    axes.set(xlabel='Prescribed phase output (pu)', ylabel='PSS output (pu)',
             title='PSS5 symbolic output at measured power 0.5 pu')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'adaptation_sweep.png', dpi=160)
    plt.close(figure)
    print('At zero request:', enabled[200], 'at positive saturation:', enabled[-1])


if __name__ == '__main__':
    main()
else:
    pass
