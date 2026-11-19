"""Compare actual ST2CUT washout equations for zero and positive T3."""
from pathlib import Path
import sys
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.power_system_stabilizers.st2cut_stabilizer_rms_template import (
    St2cutInputMode, get_st2cut_stabilizer_rms_template,
)
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var

sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes


def main() -> None:
    """Evaluate actual washout outputs and state rates at prescribed values.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    source: Path = root / 'ieee14_full.xlsx'
    template: Block = get_st2cut_stabilizer_rms_template(
        VarFactory(), St2cutInputMode.ROTOR_SPEED, True, False, False).block
    block: Block = next(child for child in template.children if any(variable.name == 'WO_x' for variable in child.state_vars))
    washout_rate: Expr = next(eq for variable, eq in zip(block.state_vars, block.state_eqs) if variable.name == 'WO_x')
    leadlag_rate: Expr = next(eq for variable, eq in zip(block.state_vars, block.state_eqs) if variable.name == 'LL1_x')
    variables: dict[str, Var] = dict((variable.name, variable) for expr in (washout_rate, leadlag_rate)
                                     for variable in expr.get_vars())
    values: dict[int, float] = dict((variable.uid, 0.0) for variable in variables.values())
    values[variables['L1_y'].uid] = 0.5
    values[variables['T4'].uid] = 1.0
    values[variables['T6'].uid] = 0.1
    factors: np.ndarray = np.array([0.0, 1.0])
    states: np.ndarray = np.linspace(-0.5, 0.5, 101)
    results: np.ndarray = np.empty((factors.size * states.size, 6))
    for group, factor in enumerate(factors):
        system: Any = andes.load(str(source), default_config=True, setup=False, autogen_stale=False)
        system.add('ST2CUT', dict(idx='audit', avr='EXST1_1', MODE=1, MODE2=0, K1=1,
                                  T1=0.1, T2=0, T3=float(factor), T4=1, T5=0, T6=0.1,
                                  T7=0, T8=0, T9=0, T10=0, LSMAX=10, LSMIN=-10))
        andes.io.json.write(system, str(root / f'andes_st2cut_t3_{factor:g}.json'), overwrite=True)
        assert bool(system.setup()) and bool(system.PFlow.run())
        system.TDS.init()
        assert bool(system.TDS.test_ok)
        model: Any = system.ST2CUT
        assert np.isclose(model.WO_LT.z1[0], 1.0 if factor == 0 else 0.0)
        model.IN.v[:] = 0.5
        values[variables['T3'].uid] = float(factor)
        for index, state in enumerate(states):
            model.WO_x.v[:] = state
            model.WO_y.v[:] = 0.0
            model.WO_y.e[:] = 0.0
            model.WO_x.e[:] = 0.0
            model.g_update()
            model.f_update()
            andes_output: float = float(model.WO_y.e[0] / model.T4.v[0])
            andes_rate: float = float(model.WO_x.e[0] / model.T4.v[0])
            values[variables['WO_x'].uid] = float(state)
            vera_output: float = float(leadlag_rate.eval_uid(values)) * 0.1
            vera_rate: float = float(washout_rate.eval_uid(values))
            results[group * states.size + index, :] = [factor, state, andes_output, vera_output, andes_rate, vera_rate]
        assert np.allclose(results[group * states.size:(group + 1) * states.size, 4], 0.5 - states, atol=1e-12)
        assert np.allclose(results[group * states.size:(group + 1) * states.size, 4],
                           results[group * states.size:(group + 1) * states.size, 5], atol=1e-12)
    assert np.allclose(results[:states.size, 2], states, atol=1e-12)
    assert np.allclose(results[:states.size, 3], 0.0, atol=1e-12)
    assert np.allclose(results[states.size:, 2], results[states.size:, 3], atol=1e-12)
    frame: pd.DataFrame = pd.DataFrame(results, columns=['T3', 'washout_state', 'andes_output',
                                                         'veragrid_output', 'andes_state_rate', 'veragrid_state_rate'])
    frame.to_csv(root / 'washout_sweep.csv', index=False)
    plt.switch_backend('Agg')
    figure, axes = plt.subplots(1, 2, figsize=(9, 4), sharey=True)
    for index, factor in enumerate(factors):
        selected: pd.DataFrame = frame[frame['T3'] == factor]
        axes[index].plot(selected['washout_state'], selected['andes_output'], label='ANDES')
        axes[index].plot(selected['washout_state'], selected['veragrid_output'], linestyle='--', label='VeraGrid')
        axes[index].set(xlabel='Washout state (pu)', title=f'T3={factor:g}, input=0.5')
        axes[index].grid(True)
        axes[index].legend()
    axes[0].set_ylabel('Washout output (pu)')
    figure.tight_layout()
    figure.savefig(root / 'washout_sweep.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
