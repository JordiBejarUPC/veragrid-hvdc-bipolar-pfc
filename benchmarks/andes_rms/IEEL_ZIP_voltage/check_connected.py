"""Save and inspect an IEEL wrapper attached to an IEEE14 load."""
from pathlib import Path
import sys

import pandas as pd
import VeraGridEngine.api as gce
from VeraGridEngine.Devices.Events.rms_events_group import RmsEventsGroup
from VeraGridEngine.IO.file_save import FileSave
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowOptions
from VeraGridEngine.Simulations.Rms.numerical.back_euler_fx import BackEulerImplicitIntegration
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae import RmsProblemDae
from VeraGridEngine.Templates.Rms.excitation_limiters.ieel import build_ieel_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.templates_common_functions import set_rms_model

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from benchmarks.dynamics_andes.RMS.rms_simulation import build_rms_options, run_power_flow_twice


def main() -> None:
    """Attach the unmodified IEEL wrapper and attempt problem compilation.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    grid: gce.MultiCircuit = gce.open_file(str(root.parent / 'IEEE14/ieee14.veragrid'))
    load: gce.Load = grid.loads[0]
    template = build_ieel_template(grid.var_factory)
    block: Block = template.block
    set_rms_model(device=load, model=block, var_factory=grid.var_factory)
    case: Path = root / 'ieee14_ieel_unmodified.veragrid'
    assert not FileSave(circuit=grid, file_name=str(case)).save().has_errors()
    grid = gce.open_file(str(case))
    load = grid.loads[0]
    block = load.rms_model
    bus_voltage = load.bus.rms_model.external_mapping[gce.VarPowerFlowReferenceType.Vm]
    pd.DataFrame(dict(variable=list(variable.name for variable in block.in_vars),
                      uid=list(str(variable.uid) for variable in block.in_vars),
                      reference=list(str(variable.ref) for variable in block.in_vars),
                      shares_bus_voltage=list(variable.uid == bus_voltage.uid for variable in block.in_vars))).to_csv(
        root / 'connected_input_bindings.csv', index=False)
    print('Template device type:', template.tpe, 'attached device type:', load.device_type, flush=True)
    print('External mapping:', block.external_mapping, flush=True)
    print('Input shares bus voltage:', any(variable.uid == bus_voltage.uid for variable in block.in_vars), flush=True)
    options: PowerFlowOptions = PowerFlowOptions(
        solver_type=gce.SolverType.NR, retry_with_other_methods=False, verbose=0,
        initialize_with_existing_solution=True, tolerance=1e-14, max_iter=25,
        control_q=False, control_taps_modules=False, control_taps_phase=False,
        control_remote_voltage=False, orthogonalize_controls=False,
        apply_temperature_correction=False, branch_impedance_tolerance_mode=gce.BranchImpedanceMode.Specified,
        distributed_slack=False, ignore_single_node_islands=False, trust_radius=1.0,
        backtracking_parameter=0.05, use_stored_guess=True, initialize_angles=False, generate_report=False)
    power_flow, _, _ = run_power_flow_twice(grid=grid, options=options)
    problem: RmsProblemDae = RmsProblemDae(grid=grid, options=build_rms_options(0.01, 0.1, 1e-8, 100),
                                           pf_results=power_flow)
    print('Compiled states:', len(problem.state_vars), 'algebraics:', len(problem.algebraic_vars), flush=True)
    print('Output UIDs included:', list(variable.uid in problem.uid2idx_vars for variable in block.out_vars), flush=True)
    pd.DataFrame(dict(variable=list(variable.name for variable in block.in_vars),
                      uid=list(str(variable.uid) for variable in block.in_vars),
                      compiler_bound=list(variable.uid in problem._compiler_names_dict for variable in block.in_vars))).to_csv(
        root / 'connected_compiler_bindings.csv', index=False)
    problem.set_events_group(RmsEventsGroup(name='IEEL initialization'))
    problem.reset_boundary_update_state(0.0)
    solver: BackEulerImplicitIntegration = BackEulerImplicitIntegration(
        problem=problem, t0=0.0, t_end=0.1, h=0.01, max_iter=100, tolerance=1e-8)
    times, _, initialized, converged = solver.simulate()
    print('Initialized:', initialized, 'Converged:', converged, 'Returned times:', times, flush=True)


if __name__ == '__main__':
    main()
else:
    pass
