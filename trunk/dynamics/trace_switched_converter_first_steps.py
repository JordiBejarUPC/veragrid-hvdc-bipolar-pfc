"""Audit the accepted integration intervals and gate updates over 30 microseconds."""

from pathlib import Path
import json

import numpy as np

from investigate_switched_startup import build_case


def main():
    case, problem = build_case(phase=-np.pi / 2)
    model = problem.grid.vsc_devices[0].emt_model
    names = ["i_A", "i_B", "i_C", "i_q", "i_d", "theta_pll", "v_A", "v_B", "v_C",
             "v_conv_a", "v_conv_b", "v_conv_c", "gate_a", "gate_b", "gate_c", "m_a", "m_b", "m_c"]
    indices = {name: problem.get_var_idx(case._find_name_in_block(name, model)) for name in names}
    gates = [problem.uid2idx_event_params[var.uid] for phase in "abc"
             for var in problem.get_runtime_mode_parameters() if var.name == f"gate_{phase}_mode"]
    rows, updates = [], []
    previous = [0.0, problem.get_x0().copy()]

    def values(x):
        return {name: float(x[index]) for name, index in indices.items()}

    class Trace:
        def update(self, t, x, params):
            before = params[gates].copy()
            result = problem.update(t, x, params)
            if not np.array_equal(before, params[gates]):
                updates.append(dict(t=float(t), before=before.tolist(), after=params[gates].tolist(), x=values(x)))
            return result

        def get_next_forced_event_time(self, t_prev, t_target):
            return problem.get_next_forced_event_time(t_prev, t_target)

        def commit_boundary(self, t, x, params):
            dt = t - previous[0]
            row = dict(start=previous[0], end=float(t), gates=params[gates].tolist(), x=values(x))
            row["di_dt"] = [(float(x[indices["i_" + phase]]) - float(previous[1][indices["i_" + phase]])) / dt
                            for phase in "ABC"]
            row["rhs"] = [2 * np.pi * 50 / 0.32 * (x[indices["v_" + phase]]
                          - x[indices["v_conv_" + phase.lower()]] - 0.02 * x[indices["i_" + phase]])
                          for phase in "ABC"]
            rows.append(row)
            previous[:] = [float(t), x.copy()]
            problem.commit_boundary(t, x, params)

    solver = case.JitSymbolicSolver(
        problem=problem, t0=0.0, t_end=30e-6, h=1e-6,
        method=case.DynamicIntegrationMethod.DaeBackEuler,
        pred_method=case.DynamicIntegrationMethod.OdeEuler, dense_threshold=0, verbose=False,
    )
    initial = values(problem.get_x0())
    t, y, dy, initialized, converged = solver.simulate(boundary_updater=Trace())
    assert initialized and converged
    output = Path(__file__).with_suffix(".json")
    output.write_text(json.dumps(dict(initial=initial, intervals=rows, gate_updates=updates), indent=2))
    print("initial", initial, flush=True)
    for row in rows:
        x = row["x"]
        print(f"{row['start']*1e6:10.6f} -> {row['end']*1e6:10.6f} us "
              f"gates={row['gates']} vconvA={x['v_conv_a']:+.7f} vbusA={x['v_A']:+.7f} "
              f"iA={x['i_A']:+.9f} iq={x['i_q']:+.9f} diA/dt={row['di_dt'][0]:+.5f} "
              f"balance_error={max(abs(np.array(row['di_dt'])-row['rhs'])):.3g}", flush=True)
    for row in updates:
        print(f"GATE UPDATE at {row['t']*1e6:.9f} us: {row['before']} -> {row['after']}; "
              f"iA={row['x']['i_A']:+.9f}, state_gate_alias={[row['x']['gate_'+phase] for phase in 'abc']}", flush=True)
    print(output, flush=True)


if __name__ == "__main__":
    main()
