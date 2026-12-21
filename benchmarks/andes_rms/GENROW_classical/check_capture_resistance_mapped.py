"""Check GENROW's field and torque capture with nonzero armature resistance."""
from pathlib import Path
import sys
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import VeraGridEngine.api as gce
from VeraGridEngine.Devices.Events.rms_events_group import RmsEventsGroup
from VeraGridEngine.IO.file_save import FileSave
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowOptions
from VeraGridEngine.Simulations.Rms.numerical.back_euler_fx import BackEulerImplicitIntegration
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae import RmsProblemDae
from VeraGridEngine.Templates.Rms.synchronous_machines.genrow2_rms_template import get_genrow2_rms_template
from VeraGridEngine.Templates.Rms.synchronous_machines.genrow3_rms_template import get_genrow3_rms_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Var

sys.path.insert(0, '/home/santi/Git/GitHub/andes')
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import andes
from benchmarks.dynamics_andes.RMS.generate_andes_rms_results import configure_andes_system, disable_andes_case_events
from benchmarks.dynamics_andes.RMS.rms_simulation import build_rms_options, run_power_flow_twice


def main() -> None:
    """Save each connected fixture and compare both mapped machine states.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    for variant in (int(sys.argv[1]),):
        system: Any = andes.load(str(root / 'andes_kundur.json'), default_config=True,
                                 setup=False, autogen_stale=False)
        system.GENCLS.ra.v[0] = 0.005
        andes.io.json.write(system, str(root / f'andes_genrow{variant}_resistance_mapped.json'), overwrite=True)
        configure_andes_system(system, 'Kundur', 0.01, 0.1, 1e-9, 1000)
        disable_andes_case_events(system, 0.1)
        assert bool(system.setup()) and bool(system.PFlow.run())
        system.TDS.init()
        assert bool(system.TDS.test_ok)
        model: Any = system.GENCLS
        assert set(model.states) == {'delta', 'omega'}
        initial: np.ndarray = np.asarray([model.delta.v[0], model.omega.v[0] + 0.001], dtype=float)
        system.dae.x[int(model.omega.a[0])] += 0.001
        system.vars_to_models()
        grid: gce.MultiCircuit = gce.open_file(str(root.parent / 'Kundur/kundur.veragrid'))
        generator: gce.Generator = grid.generators[0]
        old: Block = next(child for child in generator.rms_model.children if any(
            variable.name == 'omega' for variable in child.state_vars))
        if variant == 2:
            machine: Block = get_genrow2_rms_template(grid.var_factory).block
        else:
            machine = get_genrow3_rms_template(grid.var_factory).block
        # Preserve the host's bus and injection identities when replacing the child.
        for name in ('Vm', 'Va', 'P_g', 'Q_g'):
            new_var: Var = next(item for group in (machine.in_vars, machine.algebraic_vars)
                                for item in group if item.name == name)
            old_var: Var = next(item for group in (old.in_vars, old.algebraic_vars)
                                for item in group if item.name == name)
            grid.var_factory.add_connection(new_var, old_var)
        settings: dict[str, float] = dict(R1=float(model.ra.v[0]), X1=float(model.xd1.v[0]),
                                         frequ=float(system.config.freq), M=float(model.M.v[0]),
                                         D=float(model.D.v[0]), vf=float(model.vf.v[0]),
                                         tm0=float(model.tm.v[0]), omega_ref=1.0, Kp=0.0, Ki=0.0)
        # The generator's API mapping supplies R1 during initialization.
        generator.R1 = settings['R1']
        pd.DataFrame(dict(parameter=list(settings.keys()), value=list(settings.values()))).to_csv(
            root / f'genrow{variant}_resistance_mapped_parameters.csv', index=False)
        for collection in (machine.parameters, machine.event_dict):
            for variable in collection:
                value: float | None = settings.get(variable.name, None)
                if value is not None and variable.name not in ('vf', 'tm0'):
                    collection[variable] = grid.var_factory.add_const(value)
                else:
                    pass
        for index, variable in enumerate(machine.state_vars):
            machine.init_eqs[variable] = Const(float(initial[index]))
        generator.rms_model.children.remove(old)
        generator.rms_model.children.append(machine)
        case: Path = root / f'kundur_genrow{variant}_resistance_mapped_step.veragrid'
        assert not FileSave(circuit=grid, file_name=str(case)).save().has_errors()
        grid = gce.open_file(str(case))
        options: PowerFlowOptions = PowerFlowOptions(
            solver_type=gce.SolverType.NR, retry_with_other_methods=False, verbose=0,
            initialize_with_existing_solution=True, tolerance=1e-6, max_iter=25,
            control_q=False, control_taps_modules=True, control_taps_phase=True,
            control_remote_voltage=True, orthogonalize_controls=True,
            apply_temperature_correction=True, branch_impedance_tolerance_mode=gce.BranchImpedanceMode.Specified,
            distributed_slack=False, ignore_single_node_islands=False, trust_radius=1.0,
            backtracking_parameter=0.05, use_stored_guess=False, initialize_angles=False, generate_report=False)
        power_flow, _, _ = run_power_flow_twice(grid=grid, options=options)
        problem: RmsProblemDae = RmsProblemDae(grid=grid, options=build_rms_options(0.01, 0.1, 1e-9, 1000),
                                               pf_results=power_flow)
        captured: Block = next(child for child in grid.generators[0].rms_model.children if any(
            variable.name == 'omega' for variable in child.state_vars))
        capture_rows: list[dict[str, str | float]] = list()
        for name in ('vf', 'tm0'):
            parameter: Var = next(item for item in captured.event_dict if item.name == name)
            captured_value: float | None = problem.event_params_init_dict.get(parameter.uid, None)
            assert captured_value is not None
            capture_rows.append(dict(parameter=name, veragrid=captured_value, andes=settings[name],
                                     difference=captured_value - settings[name]))
            print(name, 'captured:', captured_value, 'ANDES:', settings[name], flush=True)
        captures: pd.DataFrame = pd.DataFrame(capture_rows)
        captures.to_csv(root / f'genrow{variant}_resistance_mapped_values.csv', index=False)
        assert np.max(np.abs(captures['difference'])) < 1e-6
        problem.set_events_group(RmsEventsGroup(name='GENROW speed step'))
        problem.reset_boundary_update_state(0.0)
        generator = grid.generators[0]
        machine = next(child for child in generator.rms_model.children if any(
            variable.name == 'omega' for variable in child.state_vars))
        for reference in (gce.VarPowerFlowReferenceType.P, gce.VarPowerFlowReferenceType.Q):
            assert generator.rms_model.external_mapping[reference].uid == machine.external_mapping[reference].uid
        for reference in (gce.VarPowerFlowReferenceType.Vm, gce.VarPowerFlowReferenceType.Va):
            assert generator.bus.rms_model.external_mapping[reference].uid == machine.external_mapping[reference].uid
        for index, variable in enumerate(machine.state_vars):
            problem.init_guess[variable.uid] = float(initial[index])
        indices: list[int] = list(problem.uid2idx_vars[variable.uid] for variable in machine.state_vars)
        solver: BackEulerImplicitIntegration = BackEulerImplicitIntegration(
            problem=problem, t0=0.0, t_end=0.1, h=0.01, max_iter=1000, tolerance=1e-9)
        times, values, initialized, converged = solver.simulate()
        print('GENROW', variant, 'initialized', initialized, 'converged', converged, flush=True)
        assert initialized and converged
        vera: np.ndarray = np.asarray(values, dtype=float)[:, indices]
        assert bool(system.TDS.run(no_summary=True)) and bool(system.TDS.converged)
        andes_time: np.ndarray = np.asarray(system.dae.ts.t, dtype=float)
        andes_x: np.ndarray = np.asarray(system.dae.ts.x, dtype=float)
        andes_values: np.ndarray = np.column_stack((andes_x[:, int(model.delta.a[0])],
                                                    andes_x[:, int(model.omega.a[0])]))
        assert andes_time[0] > 0.0 and andes_time[-1] >= times[-1] - 1e-9
        compared: np.ndarray = np.column_stack([np.interp(times, np.concatenate(([0.0], andes_time)),
                                                         np.concatenate(([initial[index]], andes_values[:, index])))
                                                for index in range(2)])
        pd.DataFrame(dict(time_s=andes_time, delta=andes_values[:, 0], omega=andes_values[:, 1])).to_csv(
            root / f'genrow{variant}_resistance_mapped_andes_raw.csv', index=False)
        pd.DataFrame(dict(time_s=times, andes_delta=compared[:, 0], veragrid_delta=vera[:, 0],
                          andes_omega=compared[:, 1], veragrid_omega=vera[:, 1])).to_csv(
            root / f'genrow{variant}_resistance_mapped_comparison.csv', index=False)
        errors: np.ndarray = np.max(np.abs(vera - compared), axis=0)
        assert np.ptp(vera[:, 0]) > 1e-3 and np.max(errors) < 1e-6
        pd.DataFrame(dict(andes_state=['delta', 'omega'], veragrid_state=['delta', 'omega'],
                          max_abs_error=errors)).to_csv(root / f'genrow{variant}_resistance_mapped_metrics.csv', index=False)
        print('GENROW', variant, 'maximum state errors:', errors, flush=True)
        plt.switch_backend('Agg')
        figure, axes = plt.subplots(2, 1, figsize=(7, 6), sharex=True)
        for index, label in enumerate(('Rotor angle (rad)', 'Speed (pu)')):
            axes[index].plot(times, vera[:, index], label=f'VeraGrid GENROW{variant}')
            axes[index].plot(times, compared[:, index], linestyle='--', label='ANDES GENCLS')
            axes[index].set_ylabel(label)
            axes[index].grid(True)
            axes[index].legend()
        axes[-1].set_xlabel('Time (s)')
        figure.tight_layout()
        figure.savefig(root / f'genrow{variant}_resistance_mapped_comparison.png', dpi=160)
        plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
