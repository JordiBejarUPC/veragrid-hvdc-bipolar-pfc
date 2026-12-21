"""Check EMT power equations at one balanced power-flow initialization point.

This is a model-level check: it evaluates authored runtime and explicit-init
power expressions using phase voltage/current phasors on the EMT system base.
"""

from __future__ import annotations

from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Emt.converters.emt_gfm_converter import build_emt_gfm_aggregated_model
from VeraGridEngine.Templates.Emt.synchronous_machines.generator_emt_type_template import (
    get_generator_emt_type_template,
    get_simple_generator_emt_template,
)


def _variable(block, name: str):
    candidates = block.algebraic_vars + block.in_vars
    matches = [var for var in candidates if var.name == name]
    if not matches:
        matches = [var for var in candidates if var.name.startswith(name + "_")]
    if len(matches) != 1:
        raise ValueError(f"Expected one {name} in {block.name}: {[var.name for var in matches]}")
    return matches[0]


def _power_equation(block, target, phase_name: str):
    matches = [eq for eq in block.algebraic_eqs
               if str(eq).startswith(f"({target.name}) - ") and phase_name in str(eq)]
    if len(matches) != 1:
        raise ValueError(f"Expected one {target.name} phase-power equation in {block.name}")
    return matches[0]


def main() -> None:
    rotation = np.exp(-2j * np.pi * np.arange(3) / 3)
    voltage = np.sqrt(2.0) * np.imag(rotation)
    current = np.sqrt(2.0) * np.imag((0.3 - 0.1j) * rotation)
    expected_p, expected_q = 0.3, 0.1
    cases = (
        ("simple", get_simple_generator_emt_template, "Pe", "Qe"),
        ("9-winding", get_generator_emt_type_template, "Pe", "Qe"),
        ("older GFM", build_emt_gfm_aggregated_model, "P", "Q"),
    )
    failures = []
    for label, factory, p_name, q_name in cases:
        model = factory(VarFactory())
        block = model.block if hasattr(model, "block") else model
        bindings = {}
        for phase, v, i in zip("ABC", voltage, current):
            bindings[_variable(block, f"v_{phase}").uid] = float(v)
            bindings[_variable(block, f"i_{phase}").uid] = float(i)
        if label == "older GFM":
            for phase, v, i in zip("ABC", voltage, current):
                bindings[_variable(block, f"P_{phase}").uid] = float(v * i / 3.0)
            va, vb, vc = voltage
            ia, ib, ic = current
            for phase, q in zip("ABC", ((vb - vc) * ia, (vc - va) * ib, (va - vb) * ic)):
                bindings[_variable(block, f"Q_{phase}").uid] = float(q / (3.0 * np.sqrt(3.0)))
        p_var = _variable(block, p_name)
        q_var = _variable(block, q_name)
        p_equation = _power_equation(block, p_var, "P_A" if label == "older GFM" else "v_A")
        q_equation = _power_equation(block, q_var, "Q_A" if label == "older GFM" else "v_A")
        bindings[p_var.uid] = 0.0
        bindings[q_var.uid] = 0.0
        runtime_p = -float(p_equation.eval_uid(bindings))
        runtime_q = -float(q_equation.eval_uid(bindings))
        init_p = None
        init_q = None
        if p_var in block.init_eqs and label != "older GFM":
            init_p = float(block.init_eqs[p_var].eval_uid(bindings))
        if q_var in block.init_eqs and label != "older GFM":
            init_q = float(block.init_eqs[q_var].eval_uid(bindings))
        if label == "older GFM":
            for phase in "ABC":
                for power in "PQ":
                    phase_var = _variable(block, f"{power}_{phase}")
                    initialized = float(block.init_eqs[phase_var].eval_uid(bindings))
                    if not np.isclose(initialized, bindings[phase_var.uid], atol=1e-10):
                        failures.append(f"{label} init {power}_{phase}")
        print(f"{label}: runtime P={runtime_p:.9g}, Q={runtime_q:.9g}; init P={init_p}, Q={init_q}")
        if not np.isclose(runtime_p, expected_p, atol=1e-10):
            failures.append(f"{label} P")
        if not np.isclose(runtime_q, expected_q, atol=1e-10):
            failures.append(f"{label} Q")
        if init_p is not None and not np.isclose(init_p, expected_p, atol=1e-10):
            failures.append(f"{label} init P")
        if init_q is not None and not np.isclose(init_q, expected_q, atol=1e-10):
            failures.append(f"{label} init Q")
    if failures:
        raise AssertionError("System-base mismatches: " + ", ".join(failures))


if __name__ == "__main__":
    main()
