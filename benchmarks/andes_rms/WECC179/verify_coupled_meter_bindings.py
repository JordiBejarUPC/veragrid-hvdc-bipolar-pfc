"""Verify WECC179 meter trajectory columns against compiled state identities."""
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
    """Compile the reopened case and identify the 58 bus-meter states.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    grid: gce.MultiCircuit = gce.open_file(str(root / 'wecc179_coupled_meters.veragrid'))
    options: PowerFlowOptions = PowerFlowOptions(
        solver_type=gce.SolverType.NR, retry_with_other_methods=False,
        verbose=0, initialize_with_existing_solution=True, tolerance=1e-9,
        max_iter=50, control_q=False, control_taps_modules=False,
        control_taps_phase=False, control_remote_voltage=False,
        orthogonalize_controls=True, apply_temperature_correction=False,
        branch_impedance_tolerance_mode=gce.BranchImpedanceMode.Specified,
        distributed_slack=False, ignore_single_node_islands=False,
        trust_radius=1.0, backtracking_parameter=0.05, use_stored_guess=False,
        initialize_angles=False, generate_report=False,
    )
    pf, _, _ = run_power_flow_twice(grid=grid, options=options)
    problem: RmsProblemDae = RmsProblemDae(grid=grid, options=build_rms_options(0.001, 2.0, 1e-6, 1000), pf_results=pf)
    columns: list[str] = list(pd.read_csv(root / 'event_coupled_meters/VeraGrid/state_trajectory.csv', nrows=0).columns[1:])
    assert len(columns) == len(problem.state_vars) == 565
    meters: pd.DataFrame = pd.read_excel(root / 'wecc_full.xlsx', sheet_name='BusFreq').sort_values('bus')
    rows: list[dict[str, str | int]] = list()
    for ordinal, (_, reference) in enumerate(meters.iterrows(), start=1):
        bus: int = int(reference['bus'])
        target = next(item for item in grid.buses if item.code == str(bus))
        meter: Block = next(child for child in target.rms_model.children if child.name == f'BusFreq_{bus}')
        for state in meter.state_vars:
            position: int = next(index for index, var in enumerate(problem.state_vars) if var.uid == state.uid)
            assert columns[position] == f'{state.name}{ordinal}'
            rows.append(dict(bus=bus, andes_meter=str(reference['idx']), state=state.name, uid=str(state.uid),
                             state_index=position, saved_column=columns[position]))
    assert len(rows) == 58
    pd.DataFrame(rows).to_csv(root / 'event_coupled_meters/coupled_meter_bindings.csv', index=False)

    # Check original state names and generator ownership against the workbook.
    old_names: list[str] = list(pd.read_csv(root / 'event/VeraGrid/state_trajectory.csv', nrows=0).columns[1:])
    owners: dict[int, str] = dict()
    owner_buses: dict[int, int] = dict()
    assert len(set(generator.bus.idtag for generator in grid.generators)) == len(grid.generators)
    for generator in grid.generators:
        for child in generator.rms_model.get_all_blocks():
            for state in child.state_vars:
                owners[state.uid] = generator.name
                owner_buses[state.uid] = int(generator.bus.code)
    workbook: Path = root / 'wecc_full.xlsx'
    generator_rows: pd.DataFrame = pd.read_excel(workbook, sheet_name='GENROU')
    machine_buses: dict[str, int] = dict((str(row['idx']), int(row['bus'])) for _, row in generator_rows.iterrows())
    machines: dict[str, str] = dict((key, key) for key in machine_buses)
    for sheet in ('IEEEG1', 'ESDC2A', 'EXST1', 'ESST3A'):
        source: pd.DataFrame = pd.read_excel(workbook, sheet_name=sheet)
        for _, row in source.iterrows():
            machines[str(row['idx'])] = str(row['syn'])
    for sheet in ('IEEEST', 'ST2CUT'):
        source = pd.read_excel(workbook, sheet_name=sheet)
        for _, row in source.iterrows():
            machines[str(row['idx'])] = machines[str(row['avr'])]
    original: list[dict[str, str | int]] = list()
    for index, label in enumerate(old_names):
        state: Var = problem.state_vars[index + 58]
        parts: list[str] = label.split()
        source_id: str = f'{parts[-2]}_{parts[-1]}'
        assert state.name == parts[0] and state.uid in owners
        assert owner_buses[state.uid] == machine_buses[machines[source_id]]
        original.append(dict(andes_label=label, compiled_state=state.name, uid=str(state.uid),
                             owner=owners[state.uid], owner_bus=owner_buses[state.uid],
                             andes_machine=machines[source_id], saved_column=columns[index + 58], state_index=index + 58))
    assert len(original) == 507
    pd.DataFrame(original).to_csv(root / 'event_coupled_meters/other_state_bindings.csv', index=False)
    algebraic_columns: list[str] = list(pd.read_csv(root / 'event_coupled_meters/VeraGrid/algebraic_trajectory.csv',
                                                    nrows=0).columns[1:])
    assert len(algebraic_columns) == len(problem.algebraic_vars)
    algebraic_owners: dict[int, int] = dict()
    for generator in grid.generators:
        for child in generator.rms_model.get_all_blocks():
            for variable in child.algebraic_vars:
                algebraic_owners[variable.uid] = int(generator.bus.code)
    reference: pd.DataFrame = pd.read_excel(workbook, sheet_name='ESST3A')
    matching: list[tuple[int, Var]] = list((index, variable) for index, variable in enumerate(problem.algebraic_vars)
                                           if variable.name == 'LAW1_y')
    assert len(matching) == len(reference) == 4
    algebraic_rows: list[dict[str, str | int]] = list()
    for ordinal, (position, variable) in enumerate(matching):
        source_id: str = str(reference.iloc[ordinal]['idx'])
        machine: str = str(reference.iloc[ordinal]['syn'])
        assert algebraic_owners[variable.uid] == machine_buses[machine]
        assert algebraic_columns[position] == f'LAW1_y{ordinal + 1}'
        algebraic_rows.append(dict(andes_variable=f"LAW1_y {source_id.replace('_', ' ')}", andes_machine=machine,
                                   uid=str(variable.uid), owner_bus=algebraic_owners[variable.uid],
                                   saved_column=algebraic_columns[position], algebraic_index=position))
    pd.DataFrame(algebraic_rows).to_csv(root / 'event_coupled_meters/algebraic_bindings.csv', index=False)
    torque_rows: list[dict[str, str | int]] = list()
    for ordinal, generator in enumerate(grid.generators, start=1):
        torque: Var = next(variable for child in generator.rms_model.get_all_blocks() for variable in child.out_vars
                           if variable.name == 'Te')
        position: int = next(index for index, variable in enumerate(problem.algebraic_vars) if variable.uid == torque.uid)
        assert algebraic_columns[position] == f'Te{ordinal}'
        torque_rows.append(dict(generator=generator.name, bus=int(generator.bus.code), uid=str(torque.uid),
                                saved_column=algebraic_columns[position], algebraic_index=position))
    assert len(torque_rows) == 29
    pd.DataFrame(torque_rows).to_csv(root / 'event_coupled_meters/torque_bindings.csv', index=False)


if __name__ == '__main__':
    main()
else:
    pass
