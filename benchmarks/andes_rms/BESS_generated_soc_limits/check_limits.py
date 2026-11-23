"""Evaluate generated BESSCB SOC-dependent active-current limits."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.battery_energy_storage.besscbcurrentsourcenoplantcontrol import build_besscbcurrentsourcenoplantcontrol_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import BinOp, Expr, Var


def main() -> None:
    """Sweep SOC through the actual cascaded maximum/minimum residuals.

    :return: None.
    """
    plt.switch_backend('Agg')
    block: Block = build_besscbcurrentsourcenoplantcontrol_template(VarFactory()).block
    upper: Expr = next(e for e in block.algebraic_eqs if isinstance(e, BinOp)
                       and isinstance(e.left, Var) and '.ipMaxPu_' in e.left.name)
    lower: Expr = next(e for e in block.algebraic_eqs if isinstance(e, BinOp)
                       and isinstance(e.left, Var) and '.ipMinPu_' in e.left.name)
    variables: dict[str, Var] = dict()
    for equation in (upper, lower):
        for variable in equation.get_vars():
            variables[variable.name.rsplit('_', 1)[0]] = variable
    values: dict[int, float] = dict((v.uid, 0.0) for v in variables.values())
    settings: dict[str, float] = dict([
        ('bess.reecC.currentLimitsCalculation1.IMaxPu', 1.0),
        ('bess.reecC.IpmaxFromUPu.y[1]', 1.0),
        ('bess.reecC.currentLimitsCalculation1.SOCMinPu', 0.2),
        ('bess.reecC.currentLimitsCalculation1.SOCMaxPu', 0.8),
    ])
    for name, value in settings.items():
        values[variables[name].uid] = value
    soc: np.ndarray = np.linspace(0.0, 1.0, 201)
    upper_values: np.ndarray = np.empty_like(soc)
    lower_values: np.ndarray = np.empty_like(soc)
    for index in range(soc.size):
        values[variables['bess.reecC.limiter4.y'].uid] = float(soc[index])
        values[variables['bess.reecC.currentLimitsCalculation1.ipMaxPu'].uid] = 0.0
        upper_values[index] = -float(upper.eval_uid(values))
        values[variables['bess.reecC.currentLimitsCalculation1.ipMaxPu'].uid] = float(upper_values[index])
        lower_values[index] = -float(lower.eval_uid(values))
    assert np.isclose(upper_values[20], 0.0) and np.isclose(lower_values[20], 0.0)
    assert np.isclose(upper_values[100], 1.0) and np.isclose(lower_values[100], -1.0)
    assert np.isclose(upper_values[180], 1.0) and np.isclose(lower_values[180], 0.0)
    andes_upper: np.ndarray = np.where(soc < 0.2, 0.0, 1.0)
    andes_lower: np.ndarray = np.where(soc > 0.8, 0.0, -1.0)
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(soc=soc, built_upper=upper_values, built_lower=lower_values,
                      andes_form_upper=andes_upper, andes_form_lower=andes_lower)).to_csv(
        destination / 'soc_limit_sweep.csv', index=False,
    )
    figure, axes = plt.subplots(figsize=(8, 4.5))
    axes.plot(soc, upper_values, label='Built upper limit')
    axes.plot(soc, lower_values, label='Built lower limit')
    axes.plot(soc, andes_lower, linestyle='--', label='ANDES-form lower limit')
    axes.axvline(0.2, color='grey', linestyle=':')
    axes.axvline(0.8, color='grey', linestyle=':')
    axes.set(xlabel='State of charge', ylabel='Active-current limit (pu)',
             title='Generated BESSCB SOC limits, zero reactive command')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'soc_limit_sweep.png', dpi=160)
    plt.close(figure)
    print('At SOC 0.1: generated limits', lower_values[20], upper_values[20],
          'ANDES-form lower', andes_lower[20])


if __name__ == '__main__':
    main()
else:
    pass
