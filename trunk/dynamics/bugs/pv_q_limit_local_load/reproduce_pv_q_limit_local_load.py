"""Reproduce loss of local load Q when a PV generator reaches its Q limit."""

from pathlib import Path
import sys

# Resolve this checkout so the example also runs without an installed engine.
sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "src"))

from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Devices.Branches.line import Line
from VeraGridEngine.Devices.Injections.generator import Generator
from VeraGridEngine.Devices.Injections.load import Load
from VeraGridEngine.Devices.Substation.bus import Bus
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.IO.file_save import FileSave
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowDriver
from VeraGridEngine.Simulations.PowerFlow.power_flow_options import PowerFlowOptions
from VeraGridEngine.Simulations.PowerFlow.power_flow_results import PowerFlowResults
from VeraGridEngine.enumerations import SolverType


def build_grid(load_q_mvar: float) -> MultiCircuit:
    """Build two buses with a limited PV generator sharing a bus with a load.

    :param load_q_mvar: Local load reactive consumption in MVAr.
    :return: Circuit containing one line, two generators and one load.
    """
    grid: MultiCircuit = MultiCircuit(name="PV Q limit with local load", Sbase=100.0)
    reference: Bus = grid.add_bus(Bus(name="Reference", Vnom=110.0, is_slack=True))
    target: Bus = grid.add_bus(Bus(name="PV generator and local load", Vnom=110.0))
    # A high PV target makes the generator reach its upper reactive limit.
    grid.add_generator(reference, Generator(name="Reference generator", vset=1.0))
    grid.add_generator(target, Generator(
        name="Limited PV generator", P=10.0, vset=1.1, Qmin=-10.0, Qmax=20.0))
    grid.add_load(target, Load(name="Local load", P=40.0, Q=load_q_mvar))
    grid.add_line(Line(name="Reference to PV bus", bus_from=reference,
                       bus_to=target, r=0.01, x=0.1))
    return grid


def report_balance(grid: MultiCircuit) -> bool:
    """Solve and compare physical device Q with the actual line terminal flow.

    :param grid: Two-bus reproduction circuit.
    :return: Whether PF converged and the local reactive balance is satisfied.
    """
    options: PowerFlowOptions = PowerFlowOptions(
        solver_type=SolverType.NR, control_q=True, retry_with_other_methods=False,
        tolerance=1e-9, max_iter=50)
    driver: PowerFlowDriver = PowerFlowDriver(grid=grid, options=options)
    driver.run()
    results: PowerFlowResults = driver.results
    generator_q: float = float(results.gen_q[1])
    load_q: float = float(grid.loads[0].Q)
    expected_net_q: float = generator_q - load_q
    # St is positive for power leaving the target bus into the line.
    branch_net_q: float = float(results.St[0].imag)
    mismatch: float = branch_net_q - expected_net_q
    balanced: bool = abs(mismatch) < 1e-5
    print(f"\nLocal load Q:                {load_q:12.6f} MVAr")
    print(f"PF converged:               {bool(results.converged)}")
    print(f"Generator Q (limits -10,20): {generator_q:12.6f} MVAr")
    print(f"Expected bus Q = gen - load:{expected_net_q:12.6f} MVAr")
    print(f"Reported bus Q:             {results.Sbus[1].imag:12.6f} MVAr")
    print(f"Line terminal Q leaving bus:{branch_net_q:12.6f} MVAr")
    print(f"Physical Q mismatch:        {mismatch:12.6f} MVAr")
    if balanced:
        print("BALANCED")
    else:
        print("BUG REPRODUCED: converged PF does not balance device reactive power.")
    return bool(results.converged) and balanced


def main() -> None:
    """Compare a zero-Q control case and a loaded case, saving the latter.

    :return: None.
    """
    # The zero-Q case establishes that the missing term is the local load Q.
    reference_grid: MultiCircuit = build_grid(load_q_mvar=0.0)
    reference_balanced: bool = report_balance(grid=reference_grid)
    loaded_grid: MultiCircuit = build_grid(load_q_mvar=30.0)
    output_path: Path = Path(__file__).with_name("pv_q_limit_local_load.veragrid")
    save_log: Logger = FileSave(circuit=loaded_grid, file_name=str(output_path)).save()
    print(save_log)
    loaded_balanced: bool = report_balance(grid=loaded_grid)
    print(f"\nSaved GUI grid: {output_path}")
    print(f"Control balanced: {reference_balanced}; loaded case balanced: {loaded_balanced}")


if __name__ == "__main__":
    main()
else:
    pass
