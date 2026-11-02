"""Check switched VSC initial DAE residuals and rotating-frame derivatives."""

from __future__ import annotations

import argparse
import importlib.util
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
TEST_FILE = ROOT / "src/tests/EMT/test_emt_system_validation.py"


class CapturedProblem(Exception):
    """Stop the validation case once the initialized problem exists."""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--direct-pwm", action="store_true")
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location("emt_initialization_diagnostic", TEST_FILE)
    assert spec and spec.loader
    case = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(case)

    original_problem = case.EmtProblemDae
    original_template = case.get_switched_emt_converter
    captured = {}

    def capture_problem(*args_, **kwargs):
        captured["problem"] = original_problem(*args_, **kwargs)
        raise CapturedProblem

    if args.direct_pwm:
        from VeraGridEngine.Utils.Symbolic.symbolic import Const

        def direct_pwm_template(*args_, **kwargs):
            template = original_template(*args_, **kwargs)
            block = template.block
            for var in block.mode_dict:
                if var.name == "switching_enabled_mode":
                    block.mode_dict[var] = Const(1.0)
                elif var.name == "omega_sw_eff":
                    block.mode_dict[var] = Const(2.0 * np.pi * 1000.0)
            for var in block.init_eqs:
                if var.name == "switching_blend":
                    block.init_eqs[var] = Const(1.0)
            block.procedural_logic = [
                entry for entry in block.procedural_logic
                if entry.name not in ("startup_handover", "startup_carrier_handover")
            ]
            return template

        case.get_switched_emt_converter = direct_pwm_template
    case.EmtProblemDae = capture_problem
    try:
        try:
            case.test_switched_vsc_emt_passes_validation_and_switches_gates()
        except CapturedProblem:
            pass
    finally:
        case.EmtProblemDae = original_problem
        case.get_switched_emt_converter = original_template

    problem = captured["problem"]
    vsc = problem.grid.vsc_devices[0]
    x0, dx0 = problem.get_x0(), problem.get_dx0()
    problem.reset_boundary_update_state(0.0)
    full_params = np.concatenate((
        problem.event_params_values.copy(),
        np.asarray([const.value for const in problem.get_parameters_values()], dtype=float),
    ))
    problem.emt_boundary_update(0.0, x0.copy(), full_params)
    bindings = {uid: float(x0[idx]) for uid, idx in problem.uid2idx_vars.items()}
    bindings.update({uid: float(dx0[idx]) for uid, idx in problem.uid2idx_diff.items()})
    bindings.update({uid: float(full_params[idx]) for uid, idx in problem.uid2idx_event_params.items()})
    bindings.update({uid: float(problem.get_parameters_values()[idx].value) for uid, idx in problem.uid2idx_params.items()})
    bindings[problem.glob_time.uid] = 0.0


    algebraic = np.asarray([float(eq.eval_uid(bindings)) for eq in problem.get_algebraic_eqs()])
    state_rhs = np.asarray([float(eq.eval_uid(bindings)) for eq in problem.get_state_eqs()])
    state_rhs_by_uid = {var.uid: value for var, value in zip(problem.get_state_vars(), state_rhs)}
    diff_by_base = {var.base_var.uid: dx0[problem.get_diff_var_idx(var)] for var in problem.get_diff_vars() if var.base_var is not None}
    state_residual = np.asarray([
        diff_by_base[var.uid] - value
        for var, value in zip(problem.get_state_vars(), state_rhs)
    ])
    report = problem.initialization_report
    print(f"mode={'direct PWM' if args.direct_pwm else 'averaged startup'}; gate modes updated at t=0")
    print(f"initialization={report.method_used}, status={report.status}, report_residual={report.final_residual_inf:.9g}")
    for var in problem.get_variable_parameters() + problem.get_runtime_mode_parameters():
        if var.name in ("omega_sw", "omega_sw_eff", "omega_sw_handover_value", "t_enable_sw"):
            print(f"runtime {var.name}={bindings[var.uid]:.9g}")
    print(f"algebraic_residual_inf={np.max(np.abs(algebraic)):.9g}, state_residual_inf={np.max(np.abs(state_residual)):.9g}")
    for idx in np.argsort(np.abs(algebraic))[-8:][::-1]:
        print(f"  algebraic[{idx}]={algebraic[idx]:+.9g}: {str(problem.get_algebraic_eqs()[idx])[:130]}")

    def value(name: str) -> float:
        var = case._find_name_in_block(name, vsc.emt_model)
        return float(x0[problem.get_var_idx(var)])

    theta, i_d, i_q = value("theta_pll"), value("i_d"), value("i_q")
    omega = 2.0 * np.pi * problem.grid.fBase
    for phase_name, shift in (("i_A", 0.0), ("i_B", -2.0 * np.pi / 3.0), ("i_C", 2.0 * np.pi / 3.0)):
        phase_var = case._find_name_in_block(phase_name, vsc.emt_model)
        measured = state_rhs_by_uid[phase_var.uid]
        expected = omega * (np.cos(theta + shift) * i_d + np.sin(theta + shift) * i_q)
        print(f"{phase_name}: derivative={measured:.9g}, steady_rotation={expected:.9g}, error={measured-expected:+.9g}")
    for name in ("m_a", "m_b", "m_c", "gate_a", "gate_b", "gate_c", "v_ref_a_raw", "v_ref_b_raw", "v_ref_c_raw", "v_conv_a", "v_conv_b", "v_conv_c", "v_dc", "xi_vdc", "xi_q", "P_f", "Q_f", "xi_id", "xi_iq", "switching_blend"):
        var = case._find_name_in_block(name, vsc.emt_model)
        if var is not None and var.uid in problem.uid2idx_vars:
            print(f"initial {name}={float(x0[problem.get_var_idx(var)]):+.9g}")
        if var is not None and var.uid in diff_by_base:
            print(f"d_{name}: seeded={diff_by_base[var.uid]:+.9g}, runtime={state_rhs_by_uid[var.uid]:+.9g}")
    for var in problem.get_runtime_mode_parameters():
        if var.name in ("gate_a_mode", "gate_b_mode", "gate_c_mode"):
            print(f"runtime {var.name}={bindings[var.uid]:+.9g}")
    state_vars = problem.get_state_vars()
    for idx in range(len(state_vars) - 2):
        a, b, c = state_vars[idx:idx + 3]
        if not (a.name.endswith("_A") and b.name == a.name[:-2] + "_B" and c.name == a.name[:-2] + "_C"):
            continue
        values = np.asarray([x0[problem.get_var_idx(var)] for var in (a, b, c)])
        actual = np.asarray([state_rhs_by_uid[var.uid] for var in (a, b, c)])
        expected = (omega / np.sqrt(3.0)) * np.asarray([
            values[2] - values[1], values[0] - values[2], values[1] - values[0],
        ])
        print(f"rotation {a.name} state_index={idx}: max_error={np.max(np.abs(actual - expected)):.9g}, sum={np.sum(values):+.9g}")
    transformer = problem.grid.transformers2w[0]
    for var, const in zip(problem.get_constant_parameters(), problem.get_parameters_values()):
        if var.name.startswith("trafo_"):
            print(f"mapped transformer parameter {var.name}={const.value}")
    for block in transformer.emt_model.get_all_blocks():
        for var, const in block.parameters.items():
            if var.name.startswith("trafo_"):
                print(f"transformer parameter {var.name}={const.value}")
    for bus in problem.grid.buses:
        for phase in ("A", "B", "C"):
            var = case._find_name_in_block(f"v_{phase}", bus.emt_model)
            if var is not None and var.uid in problem.uid2idx_vars:
                print(f"bus {bus.name} v_{phase}={x0[problem.get_var_idx(var)]:.12g}")
    for name in ("trafo_r1", "trafo_r2", "trafo_l1", "trafo_l2", "trafo_m", "trafo_gm", "trafo_tap_ratio", "vf_A", "vt_A", "i_f_A", "i_t_A", "if_A", "it_A"):
        var = case._find_name_in_block(name, transformer.emt_model)
        if var is None:
            continue
        if var.uid in problem.uid2idx_vars:
            item = float(x0[problem.get_var_idx(var)])
        elif var.uid in problem.uid2idx_params:
            item = float(problem.get_parameters_values()[problem.uid2idx_params[var.uid]].value)
        else:
            continue
        print(f"transformer {name}={item:.12g}")


if __name__ == "__main__":
    main()
