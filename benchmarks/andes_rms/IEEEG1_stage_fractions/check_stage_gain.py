"""Compare actual IEEEG1 stage-output equations at two fraction sums."""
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
    """Evaluate both built shaft-output equations over common perturbations.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    base: np.ndarray = np.array([0.5, 0.0, 0.25, 0.0, 0.125, 0.0, 0.125, 0.0])
    sums: np.ndarray = np.array([1.0, 1.6])
    changes: np.ndarray = np.linspace(-0.1, 0.1, 81)
    results: np.ndarray = np.empty((sums.size * changes.size, 5))
    for group in range(sums.size):
        weights: np.ndarray = sums[group] * base
        system: Any = andes.load(str(root.parent / 'Kundur/kundur_ieee_no_shunt.json'),
                                 default_config=True, setup=False, autogen_stale=False)
        system.add('IEEEG1', dict(idx='g1', syn=1, K1=float(weights[0]), K2=float(weights[1]),
                                  K3=float(weights[2]), K4=float(weights[3]), K5=float(weights[4]),
                                  K6=float(weights[5]), K7=float(weights[6]), K8=float(weights[7]),
                                  PMAX=2.0, PMIN=0.0))
        andes.io.json.write(system, str(root / f'andes_fraction_{group}.json'), overwrite=True)
        assert bool(system.setup()) and bool(system.PFlow.run())
        system.TDS.init()
        assert bool(system.TDS.test_ok)
        model: Any = system.IEEEG1
        initial_power: float = float(model.tm0.v[0])
        assert np.isclose(initial_power, 7.0) and np.isclose(model.sumK18.v[0], sums[group])
        settings: MultiStageSteamGovernorParameters = MultiStageSteamGovernorParameters(
            fractions=tuple(float(value) for value in weights), maximum=18.0)
        block: Block = build_ieeeg1_template(VarFactory(), parameters=settings).block
        index: int = next(i for i, variable in enumerate(block.algebraic_vars) if variable.name == 'Pm1Pu_IEEEG1')
        equation: Expr = block.algebraic_eqs[index]
        variables: dict[str, Var] = dict((variable.name.split('_')[0], variable) for variable in equation.get_vars())
        values: dict[int, float] = dict((variable.uid, 0.0) for variable in variables.values())
        for stage in range(4):
            values[variables[f'K{2 * stage + 1}'].uid] = float(weights[2 * stage])
        for sample in range(changes.size):
            model.L4_y.v[:] = initial_power + changes[sample]
            model.L5_y.v[:] = initial_power + changes[sample]
            model.L6_y.v[:] = initial_power + changes[sample]
            model.L7_y.v[:] = initial_power + changes[sample]
            model.PHP.v[:] = 0.0
            model.PHP.e[:] = 0.0
            model.g_update()
            andes_output: float = float(model.PHP.e[0])
            for stage in range(4):
                values[variables[f'SteamStage{stage + 1}Pu'].uid] = initial_power / sums[group] + float(changes[sample])
            vera_output: float = -float(equation.eval_uid(values))
            results[group * changes.size + sample, :] = [sums[group], changes[sample], andes_output,
                                                        vera_output, vera_output - andes_output]
        assert np.isclose(results[group * changes.size + 40, 2], initial_power)
        assert np.isclose(results[group * changes.size + 40, 3], initial_power)
    assert np.allclose(results[:changes.size, 4], 0.0, atol=1e-12)
    assert np.allclose(results[changes.size:, 4], 0.6 * changes, atol=1e-12)
    frame: pd.DataFrame = pd.DataFrame(results, columns=['fraction_sum', 'stage_perturbation', 'andes_power',
                                                        'veragrid_power', 'power_difference'])
    frame.to_csv(root / 'stage_gain_sweep.csv', index=False)
    plt.switch_backend('Agg')
    figure, axes = plt.subplots(figsize=(7, 4))
    for total in sums:
        selected: pd.DataFrame = frame[frame['fraction_sum'] == total]
        axes.plot(selected['stage_perturbation'], selected['power_difference'], label=f'Fraction sum {total:g}')
    axes.set(xlabel='Common stage-state perturbation (pu)', ylabel='VeraGrid − ANDES shaft power (pu)',
             title='IEEEG1 stage-fraction normalization')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(root / 'stage_gain_sweep.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
