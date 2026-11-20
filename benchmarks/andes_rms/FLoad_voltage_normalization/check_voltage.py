"""Compare built VeraGrid and ANDES frequency-load voltage responses."""
from pathlib import Path
import sys
from typing import Any

# Select the audited checkout rather than an unrelated installed ANDES version.
sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.load_characteristics.load_frequency_dependent import FrequencyLoadBuild
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Sweep actual generated active-power equations at nominal frequency.

    :return: None.
    """
    plt.switch_backend('Agg')
    destination: Path = Path(__file__).resolve().parent
    case_path: Path = destination.parent / 'WTARA1_initial_pitch/ieee14_wt3.xlsx'
    system: Any = andes.load(str(case_path), default_config=True, setup=False, autogen_stale=False)
    system.add('FLoad', dict(idx='audit_fload', pq=system.PQ.idx.v[0], ap=1.2, bp=1.2))
    andes.io.json.write(system, str(destination / 'andes_case.json'), overwrite=True)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    model: Any = system.FLoad
    # Fix the same prescribed initial power and initial voltage on both sides.
    model.pv0.v[:] = 1.0 / 0.95 ** 1.2
    model.ap.v[:] = 1.2
    model.bp.v[:] = 1.2
    model.f.v[:] = 1.0
    block: Block = FrequencyLoadBuild(VarFactory(), Pl0=1.0).block
    equation: Expr = block.algebraic_eqs[0]
    variables: dict[str, Var] = dict((variable.name, variable) for variable in equation.get_vars())
    values: dict[int, float] = dict((variable.uid, 0.0) for variable in variables.values())
    values[variables['Pl0'].uid] = 1.0
    values[variables['alpha_p'].uid] = 1.2
    values[variables['beta_p'].uid] = 1.2
    voltages: np.ndarray = np.linspace(0.8, 1.1, 151)
    results: np.ndarray = np.empty((2, voltages.size))
    for index, voltage in enumerate(voltages):
        model.v.v[:] = voltage
        model.a.e[:] = 0.0
        model.g_update()
        results[0, index] = float(model.a.e[0])
        values[variables['Vm'].uid] = float(voltage)
        results[1, index] = -float(equation.eval_uid(values))
    assert np.isclose(results[0, 75], 1.0)
    assert np.isclose(results[1, 75], 0.95 ** 1.2)
    pd.DataFrame(dict(voltage=voltages, andes_power=results[0], veragrid_power=results[1])).to_csv(
        destination / 'voltage_sweep.csv', index=False,
    )
    figure, axes = plt.subplots(figsize=(7, 4))
    axes.plot(voltages, results[0], label='ANDES FLoad')
    axes.plot(voltages, results[1], label='VeraGrid frequency load')
    axes.axvline(0.95, color='black', linewidth=0.7, label='Prescribed initial voltage')
    axes.set(xlabel='Terminal voltage (pu)', ylabel='Active power (pu)', title='Load voltage response at nominal frequency')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'voltage_sweep.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
