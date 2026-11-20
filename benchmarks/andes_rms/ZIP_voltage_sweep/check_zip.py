"""Compare initialized ANDES ZIP and VeraGrid ZIP voltage equations."""
from pathlib import Path
import sys
from typing import Any

# Select the audited checkout rather than an installed ANDES package.
sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.load_characteristics.load_zip_template import ZIPLoadBuild
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Evaluate P and Q at fixed solved-base parameters over a voltage sweep.

    :return: None.
    """
    plt.switch_backend('Agg')
    destination: Path = Path(__file__).resolve().parent
    case_path: Path = destination.parent / 'WTARA1_initial_pitch/ieee14_wt3.xlsx'
    system: Any = andes.load(str(case_path), default_config=True, setup=False, autogen_stale=False)
    system.add('ZIP', dict(idx='audit_zip', pq=system.PQ.idx.v[0],
                           kpp=80.0, kpi=10.0, kpz=10.0, kqp=80.0, kqi=10.0, kqz=10.0))
    andes.io.json.write(system, str(destination / 'andes_case.json'), overwrite=True)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    model: Any = system.ZIP
    initial_v: float = float(model.v0.v[0])
    initial_p: float = float(model.p0.v[0])
    initial_q: float = float(model.q0.v[0])
    block: Block = ZIPLoadBuild(VarFactory(), Pl0=initial_p, Ql0=initial_q).block
    equations: list[Expr] = list(block.algebraic_eqs)
    variables: dict[str, Var] = dict()
    for equation in equations:
        for variable in equation.get_vars():
            variables[variable.name] = variable
    values: dict[int, float] = dict((variable.uid, 0.0) for variable in variables.values())
    values[variables['P0'].uid] = initial_p
    values[variables['Q0'].uid] = initial_q
    values[variables['V0'].uid] = initial_v
    for name in ('a1', 'a2', 'a4', 'a5'):
        values[variables[name].uid] = 0.1
    for name in ('a3', 'a6'):
        values[variables[name].uid] = 0.8
    voltages: np.ndarray = initial_v * np.linspace(0.7, 1.2, 151)
    results: np.ndarray = np.empty((4, voltages.size))
    for index, voltage in enumerate(voltages):
        model.v.v[:] = voltage
        model.a.e[:] = 0.0
        model.v.e[:] = 0.0
        model.g_update()
        results[0, index] = float(model.a.e[0])
        results[1, index] = float(model.v.e[0])
        values[variables['Vm'].uid] = float(voltage)
        results[2, index] = -float(equations[0].eval_uid(values))
        results[3, index] = -float(equations[1].eval_uid(values))
    assert np.allclose(results[0], results[2], atol=1e-12, rtol=0.0)
    assert np.allclose(results[1], results[3], atol=1e-12, rtol=0.0)
    pd.DataFrame(dict(voltage=voltages, andes_p=results[0], andes_q=results[1],
                      veragrid_p=results[2], veragrid_q=results[3])).to_csv(destination / 'sweep.csv', index=False)
    figure, axes = plt.subplots(2, 1, figsize=(7, 6), sharex=True)
    for row, label in enumerate(('P (pu)', 'Q (pu)')):
        axes[row].plot(voltages, results[row], label='ANDES')
        axes[row].plot(voltages, results[row + 2], linestyle='--', label='VeraGrid')
        axes[row].axvline(initial_v, color='black', linewidth=0.7)
        axes[row].set(ylabel=label)
        axes[row].grid(True)
        axes[row].legend()
    axes[0].set_title('ZIP power with matching initial point and fractions')
    axes[1].set_xlabel('Terminal voltage (pu)')
    figure.tight_layout()
    figure.savefig(destination / 'sweep.png', dpi=160)
    plt.close(figure)
    print('Maximum P/Q absolute errors:', np.max(np.abs(results[0] - results[2])),
          np.max(np.abs(results[1] - results[3])))


if __name__ == '__main__':
    main()
else:
    pass
