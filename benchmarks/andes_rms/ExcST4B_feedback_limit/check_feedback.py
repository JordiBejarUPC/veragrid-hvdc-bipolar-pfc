"""Evaluate ExcST4B's built field-feedback limit placement."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.excitation_systems.exc_ieee_st4b import ExcIEEEST4BParameters
from VeraGridEngine.Templates.Rms.excitation_systems.exc_st4b import build_exc_s_t4_b_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Sweep field voltage with interior PI bounds and prescribed regulator output.

    :return: None.
    """
    plt.switch_backend('Agg')
    block: Block = build_exc_s_t4_b_template(
        VarFactory(), parameters=ExcIEEEST4BParameters(kim=1.0, kpm=0.0, vmmin=-100.0, vmmax=100.0, kg=2.0),
        vgmax=5.0,
    ).block
    derivative: Expr = next(equation for variable, equation in zip(block.state_vars, block.state_eqs)
                            if variable.name.startswith('FieldIntegralPu_'))
    variables: dict[str, Var] = dict((v.name.rsplit('_ExcST4B', 1)[0], v) for v in derivative.get_vars())
    values: dict[int, float] = dict((v.uid, 0.0) for v in variables.values())
    settings: dict[str, float] = dict([
        ('KIM', 1.0), ('KPM', 0.0), ('KG', 2.0), ('VGMAX', 5.0),
        ('VMMIN', -100.0), ('VMMAX', 100.0), ('RegulatorPu', 10.0),
    ])
    for name, value in settings.items():
        values[variables[name].uid] = value
    voltages: np.ndarray = np.linspace(0.0, 7.0, 141)
    rates: np.ndarray = np.empty_like(voltages)
    for index in range(voltages.size):
        values[variables['EfdPu'].uid] = float(voltages[index])
        rates[index] = float(derivative.eval_uid(values))
    andes_form: np.ndarray = 10.0 - np.minimum(2.0 * voltages, 5.0)
    assert np.allclose(rates, 10.0 - 2.0 * np.minimum(voltages, 5.0))
    assert np.isclose(rates[60], 4.0) and np.isclose(andes_form[60], 5.0)
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(field_voltage=voltages, built_integral_rate=rates,
                      andes_form_integral_rate=andes_form)).to_csv(destination / 'feedback_sweep.csv', index=False)
    figure, axes = plt.subplots(figsize=(8, 4.5))
    axes.plot(voltages, rates, label='Built ExcST4B inner PI rate')
    axes.plot(voltages, andes_form, label='ANDES VG placement, unit integral gain', linestyle='--')
    axes.set(xlabel='Field voltage (pu)', ylabel='Inner PI integral rate',
             title='ExcST4B feedback with KG = 2 and VGMAX = 5')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'feedback_sweep.png', dpi=160)
    plt.close(figure)
    print('At field voltage 3:', rates[60], andes_form[60])


if __name__ == '__main__':
    main()
else:
    pass
