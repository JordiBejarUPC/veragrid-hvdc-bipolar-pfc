"""Verify IEEE39 coupled-meter state columns against compiled identities."""
from pathlib import Path
import sys

import pandas as pd

from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowOptions
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae import RmsProblemDae
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Var
import VeraGridEngine.api as gce

sys.path.insert(0, '/home/santi/Git/eRoots/VeraGrid')
from benchmarks.dynamics_andes.RMS.rms_simulation import build_rms_options, run_power_flow_twice


def main() -> None:
    """Rebuild the reopened case and map meter state UIDs to saved columns.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    grid: gce.MultiCircuit = gce.open_file(str(root / 'ieee39_coupled_meters.veragrid'))
    options: PowerFlowOptions = PowerFlowOptions(
        solver_type=gce.SolverType.NR, retry_with_other_methods=False, verbose=0,
        initialize_with_existing_solution=True, tolerance=1e-12, max_iter=25,
        control_q=False, control_taps_modules=False, control_taps_phase=False,
        control_remote_voltage=True, orthogonalize_controls=True,
        apply_temperature_correction=False, branch_impedance_tolerance_mode=gce.BranchImpedanceMode.Specified,
        distributed_slack=False, ignore_single_node_islands=False, trust_radius=1.0,
        backtracking_parameter=0.05, use_stored_guess=False, initialize_angles=False, generate_report=False,
    )
    pf, _, _ = run_power_flow_twice(grid=grid, options=options)
    problem: RmsProblemDae = RmsProblemDae(grid=grid, options=build_rms_options(0.001, 1.0, 1e-6, 1000), pf_results=pf)
    columns: list[str] = list(pd.read_csv(root / 'base_coupled_meters/VeraGrid/state_trajectory.csv', nrows=0).columns[1:])
    assert len(columns) == len(problem.state_vars) == 150
    meters: pd.DataFrame = pd.read_excel(root / 'ieee39_full.xlsx', sheet_name='BusFreq')
    rows: list[dict[str, str | int]] = list()
    for ordinal, (_, reference) in enumerate(meters.iterrows(), start=1):
        bus: int = int(reference['bus'])
        meter: Block = next(child for child in grid.buses[bus - 1].rms_model.children if child.name == f'BusFreq_{bus}')
        for state in meter.state_vars:
            position: int = next(index for index, var in enumerate(problem.state_vars) if var.uid == state.uid)
            expected: str = f'{state.name}{ordinal}'
            assert columns[position] == expected
            rows.append(dict(bus=bus, andes_meter=str(reference['idx']), state=state.name, uid=str(state.uid),
                             state_index=position, saved_column=columns[position]))
    assert len(rows) == 20
    pd.DataFrame(rows).to_csv(root / 'base_coupled_meters/coupled_meter_bindings.csv', index=False)

    # Check the 130 pre-existing state columns and workbook machine associations.
    old_columns: list[str] = list(pd.read_csv(root / 'base/VeraGrid/state_trajectory.csv', nrows=0).columns[1:])
    owners: dict[int, str] = dict()
    owner_buses: dict[int, int] = dict()
    assert len(set(generator.bus.idtag for generator in grid.generators)) == len(grid.generators)
    for generator in grid.generators:
        for child in generator.rms_model.get_all_blocks():
            for state in child.state_vars:
                owners[state.uid] = generator.name
                owner_buses[state.uid] = grid.buses.index(generator.bus) + 1
    machines: dict[str, str] = dict()
    machine_buses: dict[str, int] = dict()
    for sheet in ('GENROU', 'TGOV1N', 'IEEEX1'):
        source: pd.DataFrame = pd.read_excel(root / 'ieee39_full.xlsx', sheet_name=sheet)
        for _, row in source.iterrows():
            source_id: str = str(row['idx'])
            machines[source_id] = source_id if sheet == 'GENROU' else str(row['syn'])
            if sheet == 'GENROU':
                machine_buses[source_id] = int(row['bus'])
            else:
                pass
    stabilizers: pd.DataFrame = pd.read_excel(root / 'ieee39_full.xlsx', sheet_name='IEEEST')
    for _, row in stabilizers.iterrows():
        machines[str(row['idx'])] = machines[str(row['avr'])]
    old_rows: list[dict[str, str | int]] = list()
    for index, canonical_name in enumerate(old_columns):
        state: Var = problem.state_vars[index + 20]
        parts: list[str] = canonical_name.split()
        source_id: str = f'{parts[-2]}_{parts[-1]}'
        assert state.name == parts[0] and state.uid in owners
        assert owner_buses[state.uid] == machine_buses[machines[source_id]]
        old_rows.append(dict(andes_label=canonical_name, compiled_state=state.name, uid=str(state.uid),
                             owner=owners[state.uid], owner_bus=owner_buses[state.uid], andes_machine=machines[source_id],
                             saved_column=columns[index + 20], state_index=index + 20))
    assert len(old_rows) == 130
    pd.DataFrame(old_rows).to_csv(root / 'base_coupled_meters/other_state_bindings.csv', index=False)


if __name__ == '__main__':
    main()
else:
    pass
