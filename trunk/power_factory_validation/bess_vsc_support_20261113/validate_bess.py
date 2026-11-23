"""Exercise native BESS exports without masking failed initialization or integration."""
import csv
import json
from pathlib import Path
from typing import Any

import numpy as np
import VeraGridEngine.api as gce
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Devices.Events.rms_events_group import RmsEventsGroup
from VeraGridEngine.enumerations import DynamicSimulationMode, RmsInitializationMethod
from VeraGridEngine.enumerations import VarPowerFlowReferenceType as Ref
from VeraGridEngine.IO.dgs.dgs_to_veragrid import dgs_to_circuit
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae import RmsProblemDae
from VeraGridEngine.Simulations.Rms.rms_options import RmsOptions
from VeraGridEngine.Simulations.Rms.numerical.back_euler_fx import BackEulerImplicitIntegration


def validate_bess(path: Path, output: Path) -> dict[str, Any]:
    """Retain the initial equation residuals and actual physical trajectory.

    :param path: Exact native DGS export.
    :param output: Local evidence directory.
    :return: Initialization and integration evidence.
    """
    output.mkdir(parents=True, exist_ok=True)
    logger: Logger = Logger()
    grid: gce.MultiCircuit = dgs_to_circuit(str(path), use_dynamic_information=True,
        dynamic_simulation_mode=DynamicSimulationMode.RMS, logger_=logger)
    pf: Any = gce.power_flow(grid, options=gce.PowerFlowOptions(tolerance=1e-9, max_iter=100, use_stored_guess=False))
    report: dict[str, Any] = dict(file=str(path), power_flow_converged=bool(pf.converged),
        converters=list(dict(name=device.name, active=device.active) for device in grid.vsc_devices))
    if pf.converged:
        problem: RmsProblemDae = RmsProblemDae(grid=grid, options=RmsOptions(time_step=.001,
            simulation_time=.4, max_iter=100, tolerance=1e-8,
            initialization_method=RmsInitializationMethod.Explicit), pf_results=pf, logger=logger)
        problem.set_events_group(RmsEventsGroup(name='Native BESS baseline'))
        initial: np.ndarray = problem.get_x0()
        derivatives: np.ndarray = np.zeros(problem.get_diff_var_number())
        problem.update_variable_params(t=0., x_snapshot=initial, scheduled_t=0.)
        problem.update_with_current_parameters(0., initial)
        residual: np.ndarray = problem.rhs_algebraic(initial, derivatives)
        report['initial_residuals'] = list(dict(index=int(index), residual=float(residual[index]),
            equation=str(problem._algebraic_eqs[index])) for index in np.argsort(np.abs(residual))[-12:])
        report['initial_states'] = list(dict(name=variable.name, value=float(initial[index]))
            for index, variable in enumerate(problem.state_vars))
        solver: BackEulerImplicitIntegration = BackEulerImplicitIntegration(problem, 0., .4, .001, max_iter=100, tolerance=1e-8)
        times: np.ndarray
        values: np.ndarray
        initialized: bool
        converged: bool
        times, values, initialized, converged = solver.simulate()
        report['initialized'] = bool(initialized)
        report['converged'] = bool(converged)
        report['final_time_s'] = float(times[-1])
        report['finite'] = bool(np.isfinite(values).all())
        columns: dict[str, np.ndarray] = dict(time_s=times)
        for device in grid.vsc_devices:
            for reference, label, scale in ((Ref.Pt, 'p_mw', -grid.Sbase), (Ref.Qt, 'q_mvar', -grid.Sbase), (Ref.Vmt, 'voltage_pu', 1.)):
                variable: Any = device.rms_model.external_mapping.get(reference, None)
                if variable is not None and variable.uid in problem.uid2idx_vars:
                    columns[label] = values[:, problem.uid2idx_vars[variable.uid]] * scale
                else:
                    pass
        trace: Path = output / (path.stem + '_veragrid.csv')
        with trace.open('w', newline='') as stream:
            writer: Any = csv.writer(stream)
            writer.writerow(columns)
            writer.writerows(zip(*columns.values()))
        report['trace'] = str(trace)
    else:
        pass
    report['diagnostics'] = list(dict(message=entry.msg, device=str(entry.device), value=str(entry.value)) for entry in logger.entries)
    return report


def main() -> None:
    """Record the coupled hold-modulation baseline including failures.

    :return: None.
    """
    directory: Path = Path(__file__).resolve().parent
    report: dict[str, Any] = validate_bess(directory / 'native_complete/bess_coupled_complete.dgs', directory / 'complete_diagnosis')
    (directory / 'complete_diagnosis/validation.json').write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    main()
else:
    pass
