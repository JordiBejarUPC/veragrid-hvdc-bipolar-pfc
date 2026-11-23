"""Check generated PSS washout-time parameter wiring."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.power_system_stabilizers.psskundur import build_psskundur_template
from VeraGridEngine.Templates.Rms.power_system_stabilizers.pss1aomega import build_pss1aomega_template
from VeraGridEngine.Templates.Rms.power_system_stabilizers.pss1apgen import build_pss1apgen_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var


def main() -> None:
    """Vary registered times and evaluate the built washout memory derivative.

    :return: None.
    """
    plt.switch_backend('Agg')
    blocks: tuple[Block, ...] = (
        build_psskundur_template(VarFactory()).block,
        build_pss1aomega_template(VarFactory()).block,
        build_pss1apgen_template(VarFactory()).block,
    )
    times: np.ndarray = np.linspace(1.0, 20.0, 77)
    rates: np.ndarray = np.empty((len(times), len(blocks)))
    dependencies: list[tuple[str, str, int, int]] = list()
    for index, block in enumerate(blocks):
        declared: Var = next(v for v in block.event_dict if v.name.startswith(('pss.tW_', 'pss.t5_')))
        for parameter in block.event_dict:
            if parameter.name.startswith(('pss.tW_', 'pss.t5_', 'pss.A1_', 'pss.A2_')):
                equation_uses: int = sum(parameter.uid in {v.uid for v in e.get_vars()}
                                         for e in block.state_eqs + block.algebraic_eqs)
                event_uses: int = sum(parameter.uid in {v.uid for v in e.get_vars()}
                                      for e in block.event_dict.values())
                dependencies.append((block.name, parameter.name, equation_uses, event_uses))
                assert equation_uses == 0 and event_uses == 0
            else:
                pass
        internal: Var = next(v for v in block.event_dict if v.name.startswith('pss.washout.derivative.T_'))
        time_setting: Expr = block.event_dict[internal]
        assert isinstance(time_setting, Const) and time_setting.value == 10.0
        assert all(declared.uid not in {v.uid for v in expression.get_vars()}
                   for expression in block.state_eqs + block.algebraic_eqs + list(block.event_dict.values()))
        equation: Expr = next(e for v, e in zip(block.state_vars, block.state_eqs)
                              if v.name.startswith('pss.washout.derivative.x_'))
        variables: dict[str, Var] = dict((v.name.rsplit('_', 1)[0], v) for v in equation.get_vars())
        values: dict[int, float] = dict((v.uid, 0.0) for v in variables.values())
        values[internal.uid] = float(time_setting.value)
        signal: Var = next(v for v in equation.get_vars() if v.name.startswith(('pss.gain.y_', 'pss.gainPSS.y_')))
        values[signal.uid] = 1.0
        for position, time in enumerate(times):
            block.event_dict[declared] = Const(float(time))
            rates[position, index] = float(equation.eval_uid(values))
    assert np.allclose(rates, 0.1)
    expected: np.ndarray = 1.0 / times
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dependencies, columns=['block', 'parameter', 'runtime_equation_uses', 'event_expression_uses']).to_csv(
        destination / 'parameter_dependencies.csv', index=False,
    )
    pd.DataFrame(dict(requested_washout_time_s=times, kundur_rate=rates[:, 0], omega_rate=rates[:, 1],
                      pgen_rate=rates[:, 2], matched_washout_form=expected)).to_csv(
        destination / 'washout_time_sweep.csv', index=False,
    )
    figure, axes = plt.subplots(figsize=(8, 4.5))
    axes.plot(times, rates[:, 0], label='All three built PSS memory derivatives')
    axes.plot(times, expected, linestyle='--', label='Unit residual / requested time')
    axes.set(xlabel='Registered washout time (s)', ylabel='Memory derivative (pu/s)',
             title='Generated stabilizer washout parameter wiring')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'washout_time_sweep.png', dpi=160)
    plt.close(figure)
    print('All three built derivatives remain:', rates[0].tolist())


if __name__ == '__main__':
    main()
else:
    pass
