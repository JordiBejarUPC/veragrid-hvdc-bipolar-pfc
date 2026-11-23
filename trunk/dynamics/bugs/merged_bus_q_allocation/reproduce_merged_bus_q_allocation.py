"""Isolate generator Q reporting after ideal-switch topology reduction."""
from pathlib import Path
import sys

# Resolve this checkout without requiring an installed engine or environment edits.
sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "src"))

from VeraGridEngine.Devices.Branches.line import Line
from VeraGridEngine.Devices.Branches.switch import Switch
from VeraGridEngine.Devices.Injections.controllable_shunt import ControllableShunt
from VeraGridEngine.Devices.Injections.generator import Generator
from VeraGridEngine.Devices.Injections.load import Load
from VeraGridEngine.Devices.Substation.bus import Bus
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.IO.file_save import FileSave
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowDriver
from VeraGridEngine.Simulations.PowerFlow.power_flow_options import PowerFlowOptions
from VeraGridEngine.Simulations.PowerFlow.power_flow_results import PowerFlowResults
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.enumerations import ShuntControlMode, SolverType


def build_grid(behind_switch: bool, with_droop: bool) -> MultiCircuit:
    """Build electrically equivalent direct and switched terminal cases.

    :param behind_switch: Put the load and optional shunt on a separate bus.
    :param with_droop: Add a Q-V shunt to test post-reduction helper indices.
    :return: Network whose local generator regulates voltage without Q limiting.
    """
    grid: MultiCircuit = MultiCircuit(name="Merged-bus generator Q allocation", Sbase=100.0)
    reference: Bus = grid.add_bus(Bus(name="Reference", Vnom=110.0, is_slack=True))
    junction: Bus = grid.add_bus(Bus(name="Generator bus", Vnom=110.0))
    terminal: Bus
    if behind_switch:
        terminal = grid.add_bus(Bus(name="Load and shunt terminal", Vnom=110.0))
        grid.add_switch(Switch(name="Ideal closed switch", bus_from=junction, bus_to=terminal, active=True))
    else:
        terminal = junction
    grid.add_generator(reference, Generator(name="Reference generator", vset=1.0))
    grid.add_generator(junction, Generator(
        name="Local voltage regulator", P=0.0, vset=1.0, Qmin=-100.0, Qmax=100.0))
    grid.add_line(Line(name="Reference to generator bus", bus_from=reference,
                       bus_to=junction, r=0.01, x=0.08))
    grid.add_load(terminal, Load(name="Local load", P=40.0, Q=30.0))
    if with_droop:
        grid.add_controllable_shunt(terminal, ControllableShunt(
            name="Q-V shunt", B=0.0, Bmin=-100.0, Bmax=100.0,
            vset=1.01, qdroop=400.0, control_mode=ShuntControlMode.QVDroop,
            control_bus=terminal))
    else:
        pass
    return grid


def report_balance(grid: MultiCircuit) -> tuple[bool, float]:
    """Reconstruct generator Q independently from line, load and shunt powers.

    :param grid: Direct or switched case with optional droop injection.
    :return: Whether the converged solution balances, and reported generator Q.
    """
    options: PowerFlowOptions = PowerFlowOptions(
        solver_type=SolverType.NR, control_q=False, retry_with_other_methods=False,
        tolerance=1e-10, max_iter=50)
    driver: PowerFlowDriver = PowerFlowDriver(grid=grid, options=options)
    driver.run()
    results: PowerFlowResults = driver.results
    generator_q: float = float(results.gen_q[1])
    shunt_q: float = -float(results.shunt_q[0]) if len(grid.controllable_shunts) > 0 else 0.0
    line_q: float = float(results.St[0].imag)
    required_generator_q: float = line_q + grid.loads[0].Q - shunt_q
    mismatch: float = generator_q - required_generator_q
    balanced: bool = bool(results.converged) and abs(mismatch) < 1e-6
    print(f"converged={bool(results.converged)}, control_q=False")
    print(f"gen_q={generator_q:.9f}, required_gen_q={required_generator_q:.9f} MVAr")
    print(f"line_Q={line_q:.9f}, load_Q={grid.loads[0].Q:.9f}, shunt_injection_Q={shunt_q:.9f} MVAr")
    print(f"mismatch={mismatch:.9f} MVAr; balanced={balanced}")
    return balanced, generator_q


def main() -> None:
    """Compare equivalent topologies and save both switched GUI examples.

    :return: None.
    """
    all_balanced: bool = True
    with_droop: bool
    for with_droop in (False, True):
        direct: MultiCircuit = build_grid(behind_switch=False, with_droop=with_droop)
        switched: MultiCircuit = build_grid(behind_switch=True, with_droop=with_droop)
        print(f"\nDIRECT CASE; droop={with_droop}")
        direct_balanced: bool
        direct_q: float
        direct_balanced, direct_q = report_balance(direct)
        print(f"SWITCHED CASE; droop={with_droop}")
        switched_balanced: bool
        switched_q: float
        switched_balanced, switched_q = report_balance(switched)
        equivalent: bool = abs(direct_q - switched_q) < 1e-6
        all_balanced = all_balanced and direct_balanced and switched_balanced and equivalent
        print(f"Equivalent generator Q: {equivalent}")
        filename: str = "merged_bus_with_droop.veragrid" if with_droop else "merged_bus_load_only.veragrid"
        output: Path = Path(__file__).with_name(filename)
        save_log: Logger = FileSave(circuit=switched, file_name=str(output)).save()
        print(save_log)
        print(f"Saved GUI grid: {output}")
    assert all_balanced, "Merged topology changed generator Q allocation or broke physical reactive balance"


if __name__ == "__main__":
    main()
else:
    pass
