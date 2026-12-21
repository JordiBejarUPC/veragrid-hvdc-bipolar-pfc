# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Reconcile the DFIG RMS v5 initialization and refine it with pseudo-transient.

Run this file with the repository root and ``src`` configured as Python source
roots, as ``run_dfig_rms.py``.

1. Model adjustments, from ``run_dfig_rms.prepare_model``: the 34 audited
   algebraic signals (47 ``init_eqs`` entries), the 16 LPF state seeds and the
   8 ``dpos``/``qpos`` output seeds. States with a constant ``inc()`` are kept.
2. Explicit initialization and reconciliation, from ``run_dfig_rms.reconcile``:
   engine projection, LPF re-seeding rounds and the hybr continuation. The
   result is stored in ``problem.init_guess``.
3. Pseudo-transient initialization of the GSC and stator models, started from
   that ``init_guess``. It is the engine's ``init_pseudo_transient``, the same
   function the RMS constructor calls for ``RmsInitializationMethod.PseudoTransient``,
   called directly because the constructor always starts from its own explicit
   seeds. Its first attempt uses the supplied seeds; later attempts are the
   engine's random restarts.

Only the initialization is computed; nothing is simulated.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np

import VeraGridEngine.api as gce
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Devices.Events.rms_events_group import RmsEventsGroup
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Devices.Parents.injection_parent import InjectionParent
from VeraGridEngine.IO.dgs.dgs_to_veragrid import dgs_to_circuit
from VeraGridEngine.Simulations.Rms.initialization import init_pseudo_transient
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae import RmsProblemDae
from VeraGridEngine.Simulations.Rms.rms_options import RmsOptions
from VeraGridEngine.Utils.Symbolic.symbolic import Var
from VeraGridEngine.enumerations import DynamicSimulationMode, RmsInitializationMethod
from trunk.dynamics.dgs_DFIG_T4_results.run_dfig_rms import TrialProblem, prepare_model, reconcile


class PointSummary:
    """
    Consistency figures of one candidate initial point.
    """
    __slots__ = ("algebraic_residual", "max_state_rate", "stator_vm", "gsc_vm", "shared_signals", "largest_rates")

    def __init__(self, problem: RmsProblemDae, grid: MultiCircuit, x: np.ndarray) -> None:
        """
        Evaluate the steady-state residuals and the DFIG signals at one point.

        :param problem: RMS problem.
        :param grid: Circuit that owns the DFIG buses.
        :param x: State and algebraic vector.
        """
        dx: np.ndarray = np.zeros(problem.get_diff_var_number(), dtype=float)
        rates: np.ndarray = problem.rhs_state(x, dx)
        self.algebraic_residual: float = float(np.max(np.abs(problem.rhs_algebraic(x, dx))))
        self.max_state_rate: float = float(np.max(np.abs(rates)))
        self.stator_vm: float = get_bus_magnitude(problem, grid, x, "DFIG_Stator__Bus")
        self.gsc_vm: float = get_bus_magnitude(problem, grid, x, "DFIG_GSC_Bus")
        self.shared_signals: Dict[str, float] = dict()
        variable: Var
        for variable in problem._algebraic_vars:
            index: int | None = problem.uid2idx_vars.get(variable.uid, None)
            if variable.name in ("Es_dg0", "Es_qg0", "Pr0", "Pl0") and index is not None:
                self.shared_signals[variable.name] = float(x[index])
            else:
                pass
        self.largest_rates: List[Dict[str, float | str]] = list()
        row: int
        for row in np.argsort(np.abs(rates))[::-1][:8]:
            state: Var = problem._state_vars[row]
            self.largest_rates.append(dict(name=state.name, value=float(x[problem.uid2idx_vars[state.uid]]),
                                           rate=float(rates[row])))

    def to_dict(self) -> Dict[str, object]:
        """
        Return the summary as JSON-ready data.

        :return: Summary fields.
        """
        return dict(algebraic_residual=self.algebraic_residual, max_state_rate=self.max_state_rate,
                    stator_vm=self.stator_vm, gsc_vm=self.gsc_vm, shared_signals=self.shared_signals,
                    largest_rates=self.largest_rates)


def get_bus_magnitude(problem: RmsProblemDae, grid: MultiCircuit, x: np.ndarray, bus_name: str) -> float:
    """
    Return the RMS voltage magnitude of one bus.

    :param problem: RMS problem.
    :param grid: Circuit that owns the bus.
    :param x: State and algebraic vector.
    :param bus_name: Bus name.
    :return: Voltage magnitude, NaN when the bus has no solver variable.
    """
    magnitude: float = float("nan")
    for bus in grid.buses:
        if bus.name == bus_name:
            for block in bus.rms_model.get_all_blocks():
                variable: Var
                for variable in block.algebraic_vars:
                    index: int | None = problem.uid2idx_vars.get(variable.uid, None)
                    if variable.name == "Vm" and index is not None:
                        magnitude = float(x[index])
                    else:
                        pass
        else:
            pass
    return magnitude


def run_pseudo_transient(problem: RmsProblemDae, device: InjectionParent) -> Tuple[bool, str]:
    """
    Refine ``problem.init_guess`` with the engine's pseudo-transient for one device.

    The arguments are those the RMS constructor passes for
    ``RmsInitializationMethod.PseudoTransient``. On success the solved values
    replace ``problem.init_guess``; on failure it is left unchanged.

    :param problem: RMS problem whose ``init_guess`` holds the reconciled point.
    :param device: Device whose RMS model is initialized.
    :return: Success flag and the engine message on failure.
    """
    success: bool = True
    message: str = ""
    try:
        problem.init_guess = init_pseudo_transient(
            mdl=device.rms_model,
            sys_vars=problem.sys_vars,
            variable_parameters=problem._variable_parameters,
            event_parameters_eqs=problem._event_parameters_eqs0,
            constant_parameters=problem._constant_parameters,
            init_guess=problem.init_guess,
            uid2idx_vars=problem._uid2idx_vars,
            uid2idx_params=problem._uid2idx_params,
            uid2idx_event_params=problem._uid2idx_event_params,
            compiler_names_dict=problem._compiler_names_dict,
            alias_names_dict=problem._alias_names_dict,
            VARIABLE_PARAMS_NAME=problem.VARIABLE_PARAMS_NAME,
            TIME_NAME=problem.TIME_NAME,
            VARS_NAME=problem.VARS_NAME,
            DIFF_NAME=problem.DIFF_NAME,
            CONSTANT_PARAMS_NAME=problem.CONSTANT_PARAMS_NAME,
            dtau0=1.0,
            max_iter=max(500, int(problem.options.max_iter)),
            tol=min(1e-8, problem.options.tolerance),
            verbose=bool(problem.options.verbose > 0),
            sparse_solver_backend_provider=problem.get_sparse_solver_backend_provider())
    except RuntimeError as error:
        # All fifty engine attempts failed; keep the reconciled point.
        success = False
        message = str(error)
    return success, message


def main(output_directory: Path | None = None) -> None:
    """
    Import the DFIG, reconcile its initialization and refine it with pseudo-transient.

    :param output_directory: Artifact destination, or None for the local result folder.
    :return: None. The report is printed and saved as ``pseudo_transient.json``.
    """
    repository: Path = Path(__file__).resolve().parents[3]
    output: Path = (Path(__file__).resolve().parent / "DFIG_RMS_v5_reconcile_pseudo_transient"
                    if output_directory is None else output_directory.resolve())
    output.mkdir(parents=True, exist_ok=True)
    reference: Path = repository / "trunk/dynamics/DFIG_RMS_v5_powerfactory_reference"

    # Import with the current parser, exactly as run_dfig_rms.py.
    logger: Logger = Logger()
    grid: MultiCircuit = dgs_to_circuit(str(reference / "DFIG_RMS_v5_Export_complete.dgs"),
                                        use_dynamic_information=True,
                                        dynamic_simulation_mode=DynamicSimulationMode.RMS, logger_=logger)

    # Model adjustments: audited algebraic inits and LPF seeds.
    filters: List[Tuple[Var, Var]] = prepare_model(grid, repository / "trunk/dynamics/DFIG_RMS_v5_initialization_audit.md", output)

    pf: gce.PowerFlowResults = gce.power_flow(grid)
    bus2: int = next(index for index, bus in enumerate(grid.buses) if bus.name == "BUS2")
    print(f"POWER FLOW converged={bool(pf.converged)}, BUS2={pf.voltage[bus2]}", flush=True)
    assert pf.converged and abs(abs(pf.voltage[bus2]) - 1.0) < 1e-6

    # Explicit initialization and reconciliation; the result lands in init_guess.
    options: RmsOptions = RmsOptions(time_step=0.001, simulation_time=5.0, tolerance=1e-6,
                                     use_block_string_cache=False,
                                     initialization_method=RmsInitializationMethod.Explicit)
    problem: TrialProblem = TrialProblem(grid, options, pf, logger=logger)
    problem.set_events_group(RmsEventsGroup(name="DFIG without events"))
    reconciled: np.ndarray = reconcile(problem, filters, output)
    before: PointSummary = PointSummary(problem, grid, reconciled)
    print(f"RECONCILED |g|={before.algebraic_residual:.3e}, max |dx/dt|={before.max_state_rate:.3e}", flush=True)

    # Pseudo-transient for the GSC and the stator, in circuit order, from init_guess.
    attempts: List[Dict[str, object]] = list()
    device: InjectionParent
    for device in grid.get_injection_devices_iter():
        if device.idtag in ("965", "966"):
            success: bool
            message: str
            success, message = run_pseudo_transient(problem, device)
            attempts.append(dict(device=device.name, converged=success, message=message))
            print(f"PSEUDO-TRANSIENT {device.name}: converged={success} {message}", flush=True)
        else:
            pass

    # get_x0 rebuilds the start vector from init_guess.
    refined: np.ndarray = problem.get_x0()
    after: PointSummary = PointSummary(problem, grid, refined)
    print(f"AFTER PSEUDO-TRANSIENT |g|={after.algebraic_residual:.3e}, "
          f"max |dx/dt|={after.max_state_rate:.3e}", flush=True)

    report: Dict[str, object] = dict(reconciled=before.to_dict(), pseudo_transient=attempts,
                                     after_pseudo_transient=after.to_dict(),
                                     largest_change=float(np.max(np.abs(refined - reconciled))))
    (output / "pseudo_transient.json").write_text(json.dumps(report, indent=2))
    logger.to_csv(output / "diagnostics.csv")
    print(f"RESULT {json.dumps(report)}", flush=True)


if __name__ == "__main__":
    main()
