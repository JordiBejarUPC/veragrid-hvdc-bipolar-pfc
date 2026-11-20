"""Check coupled IEEE14 saved columns against compiled state identities."""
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
    """Compile the reopened case and locate each coupled meter's state UIDs.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    grid: gce.MultiCircuit = gce.open_file(str(root / 'ieee14_coupled_meters.veragrid'))
    options: PowerFlowOptions = PowerFlowOptions(
        solver_type=gce.SolverType.NR, retry_with_other_methods=False, verbose=0,
        initialize_with_existing_solution=True, tolerance=1e-14, max_iter=25,
        control_q=False, control_taps_modules=False, control_taps_phase=False,
        control_remote_voltage=False, orthogonalize_controls=False,
        apply_temperature_correction=False, branch_impedance_tolerance_mode=gce.BranchImpedanceMode.Specified,
        distributed_slack=False, ignore_single_node_islands=False, trust_radius=1.0,
        backtracking_parameter=0.05, use_stored_guess=True, initialize_angles=False, generate_report=False,
    )
    pf, _, _ = run_power_flow_twice(grid=grid, options=options)
    problem: RmsProblemDae = RmsProblemDae(grid=grid, options=build_rms_options(0.001, 2.0, 1e-6, 1000), pf_results=pf)
    columns: list[str] = list(pd.read_csv(root / 'event_coupled_meters/VeraGrid/state_trajectory.csv', nrows=0).columns[1:])
    assert len(columns) == len(problem.state_vars) == 62
    rows: list[dict[str, str | int]] = list()
    workbook: Path = root.parent / 'GENROU_saturation/ieee14_full.xlsx'
    reference_meters: pd.DataFrame = pd.read_excel(workbook, sheet_name='BusFreq')
    for bus_index in range(3):
        meter: Block = next(child for child in grid.buses[bus_index].rms_model.children
                            if child.name == f'BusFreq_{bus_index + 1}')
        reference_meter: pd.DataFrame = reference_meters.loc[reference_meters['bus'] == bus_index + 1]
        assert len(reference_meter) == 1
        for state in meter.state_vars:
            position: int = next(index for index, var in enumerate(problem.state_vars) if var.uid == state.uid)
            expected: str = f'{state.name}{bus_index + 1}'
            assert columns[position] == expected
            rows.append(dict(bus=bus_index + 1, andes_meter=str(reference_meter.iloc[0]['idx']),
                             state=state.name, uid=str(state.uid),
                             state_index=position, saved_column=columns[position]))
    assert len(rows) == 6
    pd.DataFrame(rows).to_csv(root / 'event_coupled_meters/coupled_meter_bindings.csv', index=False)
    baseline: pd.DataFrame = pd.read_csv(root / 'event/VeraGrid/state_trajectory.csv', nrows=0)
    old_columns: list[str] = list(baseline.columns[1:])
    owners: dict[int, str] = dict()
    for generator in grid.generators:
        for child in generator.rms_model.get_all_blocks():
            for state in child.state_vars:
                owners[state.uid] = generator.name
    source_machines: dict[str, str] = dict()
    for model in ('GENROU', 'TGOV1', 'EXST1', 'ESST3A'):
        source: pd.DataFrame = pd.read_excel(workbook, sheet_name=model)
        for _, source_row in source.iterrows():
            source_id: str = str(source_row['idx'])
            source_machines[source_id] = source_id if model == 'GENROU' else str(source_row['syn'])
    original_rows: list[dict[str, str | int]] = list()
    for index, canonical_name in enumerate(old_columns):
        state: Var = problem.state_vars[index + 6]
        assert state.name == canonical_name.split()[0]
        assert state.uid in owners
        label_parts: list[str] = canonical_name.split()
        source_id: str = f'{label_parts[1]}_{label_parts[2]}'
        source_machine: str = source_machines[source_id]
        assert int(float(owners[state.uid])) == int(source_machine.split('_')[-1])
        original_rows.append(dict(andes_label=canonical_name, compiled_state=state.name, uid=str(state.uid),
                                  owner=owners[state.uid], andes_machine=source_machine,
                                  saved_column=columns[index + 6], state_index=index + 6))
    assert len(original_rows) == 56
    pd.DataFrame(original_rows).to_csv(root / 'event_coupled_meters/other_state_bindings.csv', index=False)

    # Locate the four reduced ANDES states in the coupled algebraic vector.
    algebraic_columns: list[str] = list(pd.read_csv(
        root / 'event_coupled_meters/VeraGrid/algebraic_trajectory.csv', nrows=0).columns[1:])
    assert len(algebraic_columns) == len(problem.algebraic_vars)
    algebraic_owners: dict[int, str] = dict()
    for generator in grid.generators:
        for child in generator.rms_model.get_all_blocks():
            for variable in child.algebraic_vars:
                algebraic_owners[variable.uid] = generator.name
    reference: pd.DataFrame = pd.read_excel(workbook, sheet_name='ESST3A')
    algebraic_rows: list[dict[str, str | int]] = list()
    matching: list[tuple[int, Var]] = list((index, variable) for index, variable in enumerate(problem.algebraic_vars)
                                           if variable.name == 'LAW1_y')
    assert len(matching) == len(reference) == 4
    for ordinal, (position, variable) in enumerate(matching):
        source_name: str = str(reference.iloc[ordinal]['idx'])
        machine_name: str = str(reference.iloc[ordinal]['syn'])
        owner: str = algebraic_owners[variable.uid]
        assert int(float(owner)) == int(machine_name.split('_')[-1])
        assert algebraic_columns[position] == f'LAW1_y{ordinal + 1}'
        algebraic_rows.append(dict(andes_variable=f"LAW1_y {source_name.replace('_', ' ')}", andes_machine=machine_name,
                                   uid=str(variable.uid), owner=owner, saved_column=algebraic_columns[position],
                                   algebraic_index=position))
    pd.DataFrame(algebraic_rows).to_csv(root / 'event_coupled_meters/algebraic_bindings.csv', index=False)


if __name__ == '__main__':
    main()
else:
    pass
