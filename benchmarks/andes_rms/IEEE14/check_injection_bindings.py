"""Audit connected scalar-DAE input bindings in the saved IEEE14 case."""
from pathlib import Path
import sys
from typing import Any

import pandas as pd

from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowOptions
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae import RmsProblemDae
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Var
import VeraGridEngine.api as gce
from benchmarks.dynamics_andes.RMS.rms_simulation import build_rms_options, run_power_flow_twice


def main() -> None:
    """Compare each injection input's compiled location with its bus variable.

    :return: None.
    """
    case_path: Path = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent / 'ieee14.veragrid'
    destination: Path = case_path.parent
    grid: gce.MultiCircuit = gce.open_file(str(case_path))
    is_kundur: bool = destination.name == 'Kundur'
    is_ieee39: bool = destination.name == 'IEEE39'
    is_npcc: bool = destination.name == 'NPCC140'
    is_wecc: bool = destination.name == 'WECC179'
    options: PowerFlowOptions = PowerFlowOptions(
        solver_type=gce.SolverType.NR, retry_with_other_methods=False, verbose=0,
        initialize_with_existing_solution=True,
        tolerance=1e-6 if is_kundur else (1e-12 if is_ieee39 else (1e-10 if is_npcc else (1e-9 if is_wecc else 1e-14))),
        max_iter=50 if is_npcc or is_wecc else 25,
        control_q=False, control_taps_modules=is_kundur, control_taps_phase=is_kundur,
        control_remote_voltage=is_kundur or is_ieee39, orthogonalize_controls=is_kundur or is_ieee39 or is_npcc or is_wecc,
        apply_temperature_correction=is_kundur,
        branch_impedance_tolerance_mode=gce.BranchImpedanceMode.Specified,
        distributed_slack=False, ignore_single_node_islands=False,
        trust_radius=1.0, backtracking_parameter=0.05, use_stored_guess=not (is_kundur or is_ieee39 or is_npcc or is_wecc),
        initialize_angles=False, generate_report=False,
    )
    pf, _, _ = run_power_flow_twice(grid=grid, options=options)
    problem: RmsProblemDae = RmsProblemDae(
        grid=grid, options=build_rms_options(0.001, 1.0, 1e-6, 1000), pf_results=pf,
    )
    rows: list[dict[str, Any]] = list()
    for device in grid.get_injection_devices_iter():
        if device.bus is not None:
            for block in device.rms_model.get_all_blocks():
                for signal in block.in_vars:
                    bus_signal: Var | None = device.bus.rms_model.external_mapping.get(signal.ref, None)
                    if bus_signal is not None:
                        input_binding: str | None = problem._compiler_names_dict.get(signal.uid, None)
                        bus_binding: str | None = problem._compiler_names_dict.get(bus_signal.uid, None)
                        rows.append(dict(device=device.name, block=block.name, signal=signal.name,
                                         reference=str(signal.ref), input_binding=input_binding,
                                         bus_binding=bus_binding, same_symbol=signal.uid == bus_signal.uid,
                                         match=input_binding is not None and input_binding == bus_binding))
                    else:
                        pass
        else:
            pass
    result: pd.DataFrame = pd.DataFrame(rows)
    assert len(result) > 0
    result.to_csv(destination / 'injection_input_bindings.csv', index=False)
    print('Checked:', len(result), 'mismatches:', int((~result['match']).sum()))
    branch_rows: list[dict[str, Any]] = list()
    for branch in grid.get_branches_iter(add_vsc=False, add_hvdc=False, add_switch=True):
        # Match explicit polar terminal mappings to the corresponding bus coordinates.
        terminals: tuple[tuple[Any, Any, Any], ...] = (
            (gce.VarPowerFlowReferenceType.Vmf, branch.bus_from, gce.VarPowerFlowReferenceType.Vm),
            (gce.VarPowerFlowReferenceType.Vaf, branch.bus_from, gce.VarPowerFlowReferenceType.Va),
            (gce.VarPowerFlowReferenceType.Vmt, branch.bus_to, gce.VarPowerFlowReferenceType.Vm),
            (gce.VarPowerFlowReferenceType.Vat, branch.bus_to, gce.VarPowerFlowReferenceType.Va),
        )
        for reference, bus, bus_reference in terminals:
            terminal_signal: Var | None = branch.rms_model.external_mapping.get(reference, None)
            bus_signal = bus.rms_model.external_mapping.get(bus_reference, None)
            if terminal_signal is not None and bus_signal is not None:
                terminal_binding: str | None = problem._compiler_names_dict.get(terminal_signal.uid, None)
                bus_binding = problem._compiler_names_dict.get(bus_signal.uid, None)
                branch_rows.append(dict(branch=branch.name, terminal=str(reference),
                                        terminal_binding=terminal_binding, bus_binding=bus_binding,
                                        same_symbol=terminal_signal.uid == bus_signal.uid,
                                        match=terminal_binding is not None and terminal_binding == bus_binding))
            else:
                pass
    branch_result: pd.DataFrame = pd.DataFrame(branch_rows)
    assert len(branch_result) > 0
    branch_result.to_csv(destination / 'branch_terminal_bindings.csv', index=False)
    print('Branch terminals checked:', len(branch_result), 'mismatches:', int((~branch_result['match']).sum()))


if __name__ == '__main__':
    main()
else:
    pass
