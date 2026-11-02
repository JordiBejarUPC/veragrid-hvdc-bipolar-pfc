"""Compare Thevenin EMT generator power with three-phase power-flow units."""

from __future__ import annotations

from pathlib import Path
import importlib.util
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from VeraGridEngine.Simulations.EMT.solvers.jit_symbolic_solver import JitSymbolicSolver
from VeraGridEngine.enumerations import DynamicIntegrationMethod, TheveninSourceVoltageMode


def main() -> None:
    test_path = ROOT / "src/tests/EMT/test_thevenin_abc_contract.py"
    spec = importlib.util.spec_from_file_location("thevenin_abc_contract", test_path)
    assert spec and spec.loader
    case = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(case)
    problem, generator = case._build_source_case(TheveninSourceVoltageMode.Balanced)
    model = generator.emt_model
    variables = {var.name: var for block in model.get_all_blocks()
                 for var in block.state_vars + block.algebraic_vars}
    indices = {name: problem.get_var_idx(variables[name])
               for name in ("Pe", "Qe", "i_A", "i_B", "i_C")}

    solver = JitSymbolicSolver(
        problem=problem, t0=0.0, t_end=1e-3, h=5e-6,
        method=DynamicIntegrationMethod.DaeTrapezoidal,
        pred_method=DynamicIntegrationMethod.OdeEuler,
        dense_threshold=0, verbose=False,
    )
    time, states, _, initialized, converged = solver.simulate(boundary_updater=problem)
    if not initialized or not converged:
        raise RuntimeError(f"EMT generator run failed: initialized={initialized}, converged={converged}")

    pe = states[:, indices["Pe"]]
    qe = states[:, indices["Qe"]]
    pf_p = float(np.real(problem.power_flow_results.Sbus[0]) / problem.grid.Sbase)
    pf_q = float(np.imag(problem.power_flow_results.Sbus[0]) / problem.grid.Sbase)
    print(f"PF generator bus power={pf_p:.9g} pu")
    print(f"EMT Pe initial={pe[0]:.9g}, final={pe[-1]:.9g} pu")
    print(f"PF generator bus reactive power={pf_q:.9g} pu")
    print(f"EMT Qe initial={qe[0]:.9g}, final={qe[-1]:.9g} pu")
    load_model = problem.grid.loads[0].emt_model
    load_block = load_model.children[0]
    load_power = np.zeros(len(time))
    for voltage, current in zip(load_block.in_vars, load_block.out_vars):
        load_power -= states[:, problem.get_var_idx(voltage)] * states[:, problem.get_var_idx(current)]
    print(f"R-load sum(-v*i) initial={load_power[0]:.9g}, final={load_power[-1]:.9g} pu")
    print(f"R-load sum(-v*i)/3 initial={load_power[0]/3:.9g}, final={load_power[-1]/3:.9g} pu")
    print(f"samples={len(time)}, initialized={initialized}, converged={converged}")

    fig, axes = plt.subplots(2, 1, figsize=(9, 6), sharex=True)
    axes[0].plot(time * 1e3, pe, label="Generator Pe (system base)")
    axes[0].axhline(pf_p, color="black", ls="--", label="PF bus P / Sbase")
    axes[0].set_ylabel("Active power (pu)")
    axes[0].legend()
    for name in ("i_A", "i_B", "i_C"):
        axes[1].plot(time * 1e3, states[:, indices[name]], label=name)
    axes[1].set_ylabel("Phase current (pu)")
    axes[1].set_xlabel("Time (ms)")
    axes[1].legend()
    for axis in axes:
        axis.grid(alpha=0.3)
    fig.tight_layout()
    path = Path(__file__).with_name("emt_generator_power_convention.png")
    fig.savefig(path, dpi=160)
    plt.close(fig)
    print(f"plot={path}")


if __name__ == "__main__":
    main()
