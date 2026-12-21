# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Initialize the ideal-source DFIG with the engine's pseudo-transient method.

Run this file with the repository root and ``src`` configured as Python source
roots, as ``run_dfig_rms.py``.

The circuit is ``DFIG_RMS_v5_ideal_sources.veragrid``, written by
``build_dfig_ideal_sources_veragrid.py``: the GSC and stator are slack
Generators, so the power flow fixes their bus voltage and allocates them the
power the RMS model starts from.

The file already carries the initialization adjustments of
``run_dfig_rms.prepare_model`` in its ``init_eqs``.

1. Power flow.
2. RMS problem with ``RmsInitializationMethod.Explicit``: every model's
   ``init_eqs`` fill ``problem.init_guess``. That is the seed.
3. The engine's ``init_pseudo_transient`` for the GSC and the stator, the
   function the RMS constructor calls for ``RmsInitializationMethod.PseudoTransient``,
   called directly from that seed. Inside the constructor it would only see
   the power-flow values, because ``init_guess`` holds no model value yet.
   While it runs, every state whose derivative is a non-zero constant is
   suspended (its derivative set to zero): those are the DSL timers
   ``x. = 1`` of the two FRT blocks, which can never be at equilibrium and
   which a later event resets. The original derivatives are restored afterwards,
   so the simulated model is unchanged.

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
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae import RmsProblemDae
from VeraGridEngine.Simulations.Rms.rms_options import RmsOptions
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
from VeraGridEngine.enumerations import RmsInitializationMethod
from trunk.dynamics.dgs_DFIG_T4_results.run_dfig_rms_reconcile_pseudo_transient import PointSummary, run_pseudo_transient


def count_seeded_variables(problem: RmsProblemDae, device: InjectionParent) -> List[int]:
    """
    Count the solver variables of one device model and those with a non-zero seed.

    :param problem: RMS problem whose ``init_guess`` holds the seed.
    :param device: Device whose RMS model is counted.
    :return: Number of solver variables and number of them seeded with a non-zero value.
    """
    total: int = 0
    seeded: int = 0
    for block in device.rms_model.get_all_blocks():
        variable: Var
        for variable in list(block.state_vars) + list(block.algebraic_vars):
            if variable.uid in problem.uid2idx_vars:
                total += 1
                value: float | None = problem.init_guess.get(variable.uid, None)
                if value is not None and value != 0.0:
                    seeded += 1
                else:
                    pass
            else:
                pass
    return list((total, seeded))


def suspend_timer_states(devices: List[InjectionParent]) -> List[Tuple[Block, int, Expr]]:
    """
    Set to zero every state derivative that is a non-zero constant.

    A state whose derivative is a constant other than zero is a timer: it
    cannot reach an equilibrium, so it is left out of the steady-state search.

    :param devices: Devices whose RMS models are searched.
    :return: Block, state position and original derivative of each suspended state.
    """
    suspended: List[Tuple[Block, int, Expr]] = list()
    device: InjectionParent
    for device in devices:
        for block in device.rms_model.get_all_blocks():
            position: int
            for position in range(len(block.state_eqs)):
                derivative: Expr = block.state_eqs[position]
                if isinstance(derivative, Const) and derivative.value is not None and derivative.value != 0.0:
                    suspended.append((block, position, derivative))
                    block.state_eqs[position] = Const(0.0)
                    print(f"TIMER SUSPENDED {device.name}: {block.name}.{block.state_vars[position].name} "
                          f"(derivative {derivative.value})", flush=True)
                else:
                    pass
    return suspended


def restore_timer_states(suspended: List[Tuple[Block, int, Expr]]) -> None:
    """
    Restore the derivatives set to zero by ``suspend_timer_states``.

    :param suspended: Block, state position and original derivative of each suspended state.
    :return: None.
    """
    block: Block
    position: int
    derivative: Expr
    for block, position, derivative in suspended:
        block.state_eqs[position] = derivative


def main(output_directory: Path | None = None) -> None:
    """
    Open the ideal-source DFIG, adjust its model and try the pseudo-transient initialization.

    :param output_directory: Artifact destination, or None for the local result folder.
    :return: None. The initialization report is printed and saved as ``initialization.json``.
    """
    here: Path = Path(__file__).resolve().parent
    output: Path = (here / "DFIG_RMS_v5_ideal_sources_pseudo_transient"
                    if output_directory is None else output_directory.resolve())
    output.mkdir(parents=True, exist_ok=True)

    grid: MultiCircuit = gce.open_file(str(here / "DFIG_RMS_v5_ideal_sources.veragrid"))

    # The power flow fixes the source bus voltages and allocates the source powers.
    pf: gce.PowerFlowResults = gce.power_flow(grid)
    print(f"POWER FLOW converged={bool(pf.converged)}", flush=True)
    assert pf.converged

    logger: Logger = Logger()
    options: RmsOptions = RmsOptions(time_step=0.001, simulation_time=5.0, tolerance=1e-6,
                                     use_block_string_cache=False,
                                     initialization_method=RmsInitializationMethod.Explicit,
                                     verbose=1)
    problem: RmsProblemDae = RmsProblemDae(grid, options, pf, logger=logger)
    problem.set_events_group(RmsEventsGroup(name="DFIG without events"))
    seed: np.ndarray = problem.get_x0()
    before: PointSummary = PointSummary(problem, grid, seed)
    print(f"EXPLICIT SEED |g|={before.algebraic_residual:.3e}, max |dx/dt|={before.max_state_rate:.3e}", flush=True)

    # The DFIG devices, in circuit order.
    devices: List[InjectionParent] = list()
    device: InjectionParent
    for device in grid.get_injection_devices_iter():
        if device.idtag in ("965", "966"):
            devices.append(device)
        else:
            pass

    # Pseudo-transient for the GSC and the stator from the explicit seed, timers suspended.
    suspended: List[Tuple[Block, int, Expr]] = suspend_timer_states(devices)
    attempts: List[Dict[str, object]] = list()
    for device in devices:
        counts: List[int] = count_seeded_variables(problem, device)
        print(f"SEED {device.name}: {counts[1]} of {counts[0]} variables non-zero", flush=True)
        success: bool
        message: str
        success, message = run_pseudo_transient(problem, device)
        attempts.append(dict(device=device.name, variables=counts[0], seeded=counts[1],
                             converged=success, message=message))
        print(f"PSEUDO-TRANSIENT {device.name}: converged={success} {message}", flush=True)
    restore_timer_states(suspended)

    # get_x0 rebuilds the start vector from init_guess.
    refined: np.ndarray = problem.get_x0()
    after: PointSummary = PointSummary(problem, grid, refined)
    print(f"AFTER PSEUDO-TRANSIENT |g|={after.algebraic_residual:.3e}, "
          f"max |dx/dt|={after.max_state_rate:.3e}", flush=True)
    report: Dict[str, object] = dict(explicit_seed=before.to_dict(), pseudo_transient=attempts,
                                     after_pseudo_transient=after.to_dict(),
                                     largest_change=float(np.max(np.abs(refined - seed))))
    (output / "initialization.json").write_text(json.dumps(report, indent=2))
    logger.to_csv(output / "diagnostics.csv")
    print(f"RESULT {json.dumps(report)}", flush=True)


if __name__ == "__main__":
    main()
