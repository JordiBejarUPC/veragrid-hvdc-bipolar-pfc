"""Independent two-bus Explicit EMT checks for AC load templates."""
from __future__ import annotations

import sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))

import VeraGridEngine.api as gce
from VeraGridEngine.Simulations.EMT.emt_options import EmtOptions
from VeraGridEngine.Simulations.EMT.problems.emt_problem_dae import EmtProblemDae
from VeraGridEngine.Simulations.EMT.solvers.jit_symbolic_solver import JitSymbolicSolver
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowOptions
from VeraGridEngine.Templates.Emt.sources.balanced_source_emt_template import get_balanced_3ph_voltage_source_emt_template
from VeraGridEngine.Templates.Emt.load_characteristics.load_RLC_emt_template import get_shunt_c_emt_template, get_shunt_l_emt_template, get_shunt_r_emt_template, get_shunt_rlc_combo_emt_template
from VeraGridEngine.Templates.Emt.load_characteristics.load_exponential_emt_template import get_exponential_load_emt
from VeraGridEngine.Templates.Emt.load_characteristics.load_zip_emt_template import get_load_ZIP_emt_template
from VeraGridEngine.Templates.Emt.load_characteristics.load_zip_emt_multilinear_template import get_load_ZIP_emt_multilinear_template
from VeraGridEngine.Templates.Emt.line.pi_line_emt_template import get_pi_line_emt_template
from VeraGridEngine.Templates.Emt.buses.bus_emt_template import BusEmtTemplate, get_bus_emt_template
from VeraGridEngine.Utils.Symbolic.templates_common_functions import set_emt_model
from VeraGridEngine.enumerations import (
    DynamicIntegrationMethod, EmtInitializationMethod, EmtSolverTypes,
    ShuntConnectionType, SolverType, VarPowerFlowReferenceType,
)


def run_case(kind: str, trace: dict | None = None) -> tuple[complex, float, complex]:
    grid = gce.MultiCircuit(name=f"two_bus_{kind}", Sbase=10.0, fbase=50.0)
    source_bus = gce.Bus(name="source", Vnom=10.0, is_slack=True)
    load_bus = gce.Bus(name="load", Vnom=10.0)
    grid.add_bus(source_bus)
    grid.add_bus(load_bus)
    generator = gce.Generator(name="source", vset=1.0, Snom=grid.Sbase, freq=50.0)
    reactive = kind in {"inductor", "capacitor", "combo_l", "combo_c"}
    q_mvar = 3.0 if kind in {"inductor", "combo_l"} else -3.0 if kind in {"capacitor", "combo_c"} else 0.0
    load = gce.Load(name="load", P=0.0 if reactive else 3.0, Q=q_mvar,
                    P1=0.0 if reactive else 1.0, P2=0.0 if reactive else 1.0,
                    P3=0.0 if reactive else 1.0,
                    Q1=q_mvar / 3.0, Q2=q_mvar / 3.0, Q3=q_mvar / 3.0)
    load.conn = ShuntConnectionType.GroundedStar
    line = gce.Line(name="line", bus_from=source_bus, bus_to=load_bus,
                    r=0.005, x=0.02, b=0.0, rate=100.0)
    grid.add_generator(source_bus, generator)
    grid.add_load(load_bus, load)
    grid.add_line(line)
    for bus in grid.buses:
        get_bus_emt_template(grid, bus)
    if kind.startswith("combo_"):
        load_bus.emt_model = BusEmtTemplate(
            vf=grid.var_factory, mask=[True, True, True, True],
            name="load_with_neutral_emt",
        ).block

    pf = gce.power_flow(grid=grid, options=PowerFlowOptions(
        solver_type=SolverType.NR, tolerance=1e-9, max_iter=50,
    ))
    assert pf.converged, kind

    source_model = get_balanced_3ph_voltage_source_emt_template(
        grid.var_factory, amplitude_value=np.sqrt(2.0),
        frequency_hz=50.0, source_conductance_value=1000.0,
    ).block
    line_model = get_pi_line_emt_template(
        grid.var_factory, phN=False, phA=True, phB=True, phC=True,
    ).block
    factories = {
        "zip": get_load_ZIP_emt_template,
        "zip_ml": get_load_ZIP_emt_multilinear_template,
        "exponential": get_exponential_load_emt,
        "resistor": get_shunt_r_emt_template,
        "inductor": get_shunt_l_emt_template,
        "capacitor": get_shunt_c_emt_template,
    }
    if kind.startswith("combo_"):
        load_model = get_shunt_rlc_combo_emt_template(
            grid.var_factory, phA=True, phB=True, phC=True,
            include_r=kind == "combo_r", include_l=kind == "combo_l",
            include_c=kind == "combo_c", connection_type=ShuntConnectionType.GroundedStar,
        ).block
    else:
        load_model = factories[kind](grid.var_factory, phA=True, phB=True, phC=True).block
    if kind == "exponential":
        for block in load_model.get_all_blocks():
            for var in list(block.event_dict):
                if var.name in {"a", "b"}:
                    block.event_dict[var] = grid.var_factory.add_const(0.0)

    set_emt_model(generator, source_model, grid.var_factory)
    set_emt_model(line, line_model, grid.var_factory)
    set_emt_model(load, load_model, grid.var_factory)
    options = EmtOptions(time_step=1e-5, simulation_time=0.03,
                         solver_type=EmtSolverTypes.Symbolic,
                         integration_method=DynamicIntegrationMethod.DaeBackEuler,
                         initialization_method=EmtInitializationMethod.Explicit,
                         tolerance=1e-6, verbose=0)
    problem = EmtProblemDae(grid=grid, options=options, pf_results=pf, pf_results_3ph=None)
    current_a = load.emt_model.external_mapping[VarPowerFlowReferenceType.i_A]
    assert current_a is not None
    pf_voltage = complex(pf.voltage[grid.buses.index(load_bus)])
    pf_s = (load.P + 1j * load.Q) / grid.Sbase
    expected_i_a = float(np.sqrt(2.0) * np.imag(-np.conj(pf_s / pf_voltage)))
    seeded_i_a = float(problem.get_x0()[problem.get_var_idx(current_a)])
    if abs(seeded_i_a - expected_i_a) > 0.02:
        raise AssertionError(f"{kind}: t=0 current {seeded_i_a:.5f}, PF {expected_i_a:.5f}")
    solver = JitSymbolicSolver(problem=problem, t0=0.0, t_end=0.03,
                               h=options.time_step, method=options.integration_method,
                               pred_method=DynamicIntegrationMethod.OdeEuler,
                               dense_threshold=0, verbose=False)
    t, y, _, _, _ = solver.simulate(boundary_updater=problem)
    mapping = load.emt_model.external_mapping
    v = []
    i = []
    for phase in "ABC":
        voltage = load_bus.emt_model.external_mapping[getattr(VarPowerFlowReferenceType, f"v_{phase}")]
        current = mapping[getattr(VarPowerFlowReferenceType, f"i_{phase}")]
        assert current is not None, f"{kind} phase {phase} has no current mapping"
        v.append(y[:, problem.get_var_idx(voltage)])
        i.append(y[:, problem.get_var_idx(current)])
    total_power = -np.sum(np.asarray(v) * np.asarray(i), axis=0) / 3.0
    settled = (t >= 0.01) & (t < 0.03)
    angle = 2.0 * np.pi * grid.fBase * t[settled]
    phasor_v = np.sqrt(2.0) * (
        np.mean(np.asarray(v)[:, settled] * np.sin(angle), axis=1)
        + 1j * np.mean(np.asarray(v)[:, settled] * np.cos(angle), axis=1))
    phasor_i = np.sqrt(2.0) * (
        np.mean(np.asarray(i)[:, settled] * np.sin(angle), axis=1)
        + 1j * np.mean(np.asarray(i)[:, settled] * np.cos(angle), axis=1))
    emt_s = -np.mean(phasor_v * np.conj(phasor_i))
    pf_s = (load.P + 1j * load.Q) / grid.Sbase
    if not np.isfinite(emt_s) or abs(emt_s - pf_s) > 0.03:
        raise AssertionError(f"{kind}: EMT S {emt_s:.5f}, PF {pf_s:.5f}")
    if trace is not None:
        trace.update(time=t.copy(), voltage_a=np.asarray(v[0]).copy(),
                     current_a=np.asarray(i[0]).copy(), power=total_power.copy(),
                     pf_voltage=pf_voltage, pf_power=pf_s)
    return complex(pf_s), float(total_power[0]), complex(emt_s)


if __name__ == "__main__":
    for case in ("zip", "zip_ml", "exponential", "resistor", "inductor", "capacitor", "combo_r", "combo_l", "combo_c"):
        print(case, "PF/t0/settled", run_case(case), flush=True)
