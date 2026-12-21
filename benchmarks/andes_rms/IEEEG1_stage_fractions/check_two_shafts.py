"""Compare actual two-shaft IEEEG1 output equations at matched settings."""
from pathlib import Path
import sys
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.governors.ieeeg1 import MultiStageSteamGovernorParameters, build_ieeeg1_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var

sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes


def main() -> None:
    """Compare both shaft equations with two connected ANDES generators.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    base: np.ndarray = np.array([0.25, 0.25, 0.15, 0.15, 0.06, 0.06, 0.04, 0.04])
    sums: np.ndarray = np.array([1.0, 1.6])
    changes: np.ndarray = np.linspace(-0.1, 0.1, 81)
    results: np.ndarray = np.empty((sums.size * changes.size, 6))
    for group in range(sums.size):
        weights: np.ndarray = sums[group] * base
        system: Any = andes.load(str(root.parent / 'Kundur/kundur_ieee_no_shunt.json'),
                                 default_config=True, setup=False, autogen_stale=False)
        system.add('IEEEG1', dict(idx='dual', syn=1, syn2=2, K1=float(weights[0]), K2=float(weights[1]),
                                  K3=float(weights[2]), K4=float(weights[3]), K5=float(weights[4]),
                                  K6=float(weights[5]), K7=float(weights[6]), K8=float(weights[7]),
                                  PMAX=2.0, PMIN=0.0))
        andes.io.json.write(system, str(root / f'andes_two_shafts_{group}.json'), overwrite=True)
        assert bool(system.setup()) and bool(system.PFlow.run())
        system.TDS.init()
        assert bool(system.TDS.test_ok)
        model: Any = system.IEEEG1
        total_power: float = float(model.tm012.v[0])
        assert np.isclose(model.tm0.v[0], 7.0) and np.isclose(model.tm02.v[0], 7.0)
        assert np.isclose(total_power, 14.0) and np.isclose(model.sumK18.v[0], sums[group])
        settings: MultiStageSteamGovernorParameters = MultiStageSteamGovernorParameters(
            fractions=tuple(float(value) for value in weights), maximum=36.0)
        block: Block = build_ieeeg1_template(VarFactory(), parameters=settings).block
        equations: list[Expr] = list(equation for variable, equation in zip(block.algebraic_vars, block.algebraic_eqs)
                                     if variable.name in ('Pm1Pu_IEEEG1', 'Pm2Pu_IEEEG1'))
        assert len(equations) == 2
        variables: dict[str, Var] = dict((variable.name.split('_')[0], variable)
                                         for equation in equations for variable in equation.get_vars())
        values: dict[int, float] = dict((variable.uid, 0.0) for variable in variables.values())
        for index in range(8):
            values[variables[f'K{index + 1}'].uid] = float(weights[index])
        for sample in range(changes.size):
            model.L4_y.v[:] = total_power + changes[sample]
            model.L5_y.v[:] = total_power + changes[sample]
            model.L6_y.v[:] = total_power + changes[sample]
            model.L7_y.v[:] = total_power + changes[sample]
            model.PHP.v[:] = 0.0
            model.PLP.v[:] = 0.0
            model.PHP.e[:] = 0.0
            model.PLP.e[:] = 0.0
            model.g_update()
            for stage in range(4):
                values[variables[f'SteamStage{stage + 1}Pu'].uid] = total_power / sums[group] + float(changes[sample])
            results[group * changes.size + sample, :] = [sums[group], changes[sample],
                float(model.PHP.e[0]), -float(equations[0].eval_uid(values)),
                float(model.PLP.e[0]), -float(equations[1].eval_uid(values))]
        assert np.allclose(results[group * changes.size + 40, 2:], 7.0, atol=1e-12)
    assert np.allclose(results[:changes.size, 2], results[:changes.size, 3], atol=1e-12)
    assert np.allclose(results[:changes.size, 4], results[:changes.size, 5], atol=1e-12)
    assert np.allclose(results[changes.size:, 3] - results[changes.size:, 2], 0.3 * changes, atol=1e-12)
    assert np.allclose(results[changes.size:, 5] - results[changes.size:, 4], 0.3 * changes, atol=1e-12)
    frame: pd.DataFrame = pd.DataFrame(results, columns=['fraction_sum', 'stage_perturbation',
        'andes_shaft_1', 'veragrid_shaft_1', 'andes_shaft_2', 'veragrid_shaft_2'])
    frame.to_csv(root / 'two_shaft_sweep.csv', index=False)
    plt.switch_backend('Agg')
    figure, axes = plt.subplots(figsize=(7, 4))
    selected: pd.DataFrame = frame[frame['fraction_sum'] == 1.6]
    axes.plot(selected['stage_perturbation'], selected['veragrid_shaft_1'] - selected['andes_shaft_1'],
              label='First shaft')
    axes.plot(selected['stage_perturbation'], selected['veragrid_shaft_2'] - selected['andes_shaft_2'],
              linestyle='--', label='Second shaft')
    axes.set(xlabel='Common stage perturbation (pu)', ylabel='VeraGrid − ANDES power (pu)',
             title='IEEEG1 two-shaft output, fraction sum 1.6')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(root / 'two_shaft_sweep.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
